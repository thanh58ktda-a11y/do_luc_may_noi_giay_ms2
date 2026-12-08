"""Vòng thu thập: đọc PLC 20 lần/giây (dashboard trực tiếp, bắt X10).

Lưu MySQL: chạy bình thường 1 mẫu / save_period_s (3 s); khi X10 lên 1 thì
1 mẫu / burst_period_s (1 s) trong burst_post_s (30 s) kể từ X10 — cấu hình ở
config/tags.json. Bấm tay Nối/Đứt trên dashboard chỉ ghi sự kiện, không ghi dày.

X10 = 1 → tự tạo Event(kind="splice") trong bảng events, không cần bấm tay.

Không có chế độ mô phỏng (anh Dũng bỏ 08/12/2026): mất PLC thì số để trống,
dashboard hiện "—" và cảnh báo mất kết nối, không lưu gì vào DB.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import insert

from .analysis import AUTO_NOTE_PREFIX, DIGITAL_KEYS, SIGNAL_KEYS, evaluate
from .buffer import JsonBuffer
from .config import Settings
from .db import Session, init_db
from .models import Event, Sample
from .modbus_client import ModbusDevice
from .tags import TagConfig

log = logging.getLogger(__name__)

PROBE_OFFLINE_S = 2.0  # mất PLC: thử kết nối lại mỗi 2 giây

# Tên tag trong config/tags.json (đặt theo ngõ vào PLC) → khóa tín hiệu dùng trong
# code/DB. Thiếu ánh xạ này thì X10/X6/X9 đọc được nhưng bị bỏ (splice_sig luôn rỗng).
TAG_ALIASES = {"x10_splice": "splice_sig", "x6_left": "at_left", "x9_right": "at_right"}


@dataclass
class _Item:
    row: dict
    saved: bool = False


@dataclass
class Collector:
    cfg: TagConfig
    settings: Settings
    db_ok: bool
    buffer: JsonBuffer

    devices: dict[str, ModbusDevice] = field(init=False)
    ring: deque[_Item] = field(init=False)
    status: dict[str, dict] = field(init=False)
    live: dict | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.devices = {n: ModbusDevice(d) for n, d in self.cfg.devices.items()}
        self.ring = deque(maxlen=max(120, self.cfg.poll_hz * 60))
        self.status = {
            name: {"connected": False, "error": "", "last_ok": None} for name in self.devices
        }
        self.period = 1.0 / self.cfg.poll_hz
        self._lock = threading.Lock()
        self._pending: list[dict] = []
        self._pending_events: list[dict] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._burst_until = 0.0
        self._last_flush = 0.0
        self._last_slow = 0.0
        self._last_db_err = 0.0
        self._fails = {name: 0 for name in self.devices}
        self._probe_after = 0.0
        self._prev_splice: bool | None = None
        self.last_splice: dict | None = None
        self._db_retry_after = 0.0

    # ------------------------------------------------------------------ life
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="collector", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
        with self._lock:
            self._flush_locked()

    def trigger_burst(self, seconds: float | None = None) -> int:
        """Ghi dày sau X10 (burst_post_s giây); burst_pre_s > 0 thì kèm các mẫu trước đó."""
        seconds = seconds if seconds is not None else self.cfg.burst_post_s
        cutoff = datetime.now() - timedelta(seconds=self.cfg.burst_pre_s)
        with self._lock:
            self._burst_until = max(self._burst_until, time.monotonic() + seconds)
            self._last_slow = float("-inf")  # lưu ngay mẫu tại lúc X10
            queued = 0
            if self.cfg.burst_pre_s <= 0:
                return 0
            for item in self.ring:
                if item.row.get("sim") or not item.row.get("ok"):
                    continue  # chỉ ghi dày số PLC thật
                if not item.saved and item.row["ts"] >= cutoff:
                    item.saved = True
                    self._pending.append({**item.row, "is_burst": True})
                    queued += 1
            return queued

    @property
    def burst_active(self) -> bool:
        return time.monotonic() < self._burst_until

    # ------------------------------------------------------------------ loop
    def _run(self) -> None:
        next_at = time.monotonic()
        while not self._stop.is_set():
            next_at += self.period
            try:
                self._tick()
            except Exception:
                log.exception("Lỗi trong vòng thu thập")
            wait = next_at - time.monotonic()
            if wait > 0:
                self._stop.wait(wait)
            else:
                next_at = time.monotonic()

    def _tick(self) -> None:
        ts = datetime.now()
        values: dict = {k: None for k in (*SIGNAL_KEYS, *DIGITAL_KEYS)}
        ok_any = False
        mono = time.monotonic()

        # Mất PLC (≥ 3 lần lỗi liên tiếp) thì chỉ dò lại mỗi PROBE_OFFLINE_S giây:
        # mỗi lần dò có thể chặn vài giây (timeout kết nối), và các tick giữa hai
        # lần dò để trống số (ok = False) — dashboard hiện "—", không lưu DB.
        if mono >= self._probe_after:
            for name, dev in self.devices.items():
                vals, ok = dev.read()
                status = self.status[name]
                status["connected"] = ok
                if ok:
                    status["last_ok"] = ts.isoformat(timespec="seconds")
                    status["error"] = ""
                    self._fails[name] = 0
                    for k, v in vals.items():
                        k = TAG_ALIASES.get(k, k)
                        if k in values:
                            values[k] = v
                    ok_any = True
                else:
                    self._fails[name] += 1
                    status["error"] = dev.last_error
            if ok_any or not self.devices:
                self._probe_after = 0.0
            elif all(f >= 3 for f in self._fails.values()):
                # Tính từ lúc đọc xong (đọc lỗi có thể mất vài giây timeout).
                self._probe_after = time.monotonic() + PROBE_OFFLINE_S

        row = {"ts": ts, **{k: values.get(k) for k in (*SIGNAL_KEYS, *DIGITAL_KEYS)},
               "ok": ok_any, "sim": False}
        alerts = evaluate(row, self.cfg.thresholds)

        # X10 lên 1 = bắt đầu nối giấy. Mất PLC thì quên trạng thái trước để khi
        # kết nối lại không sinh sườn lên giả.
        if ok_any:
            splice = bool(values.get("splice_sig"))
            if splice and self._prev_splice is False:
                self.last_splice = {"ts": ts, **{k: row.get(k) for k in SIGNAL_KEYS}}
                self._queue_event("splice", f"{AUTO_NOTE_PREFIX} X10 = 1 (tín hiệu nối giấy)")
                self.trigger_burst()
                alerts.append(
                    {"level": "info", "code": "splice_start", "text": (f"Bắt đầu nối giấy – ghi dày {self.cfg.burst_period_s * 1000:.0f} ms/mẫu "
                             f"trong {self.cfg.burst_post_s:.0f} s")}
                )
            self._prev_splice = splice
        else:
            self._prev_splice = None

        with self._lock:
            item = _Item(row)
            self.ring.append(item)
            burst = mono < self._burst_until
            # Chỉ lưu khi đọc được PLC; mất PLC thì không có gì để lưu.
            period = self.cfg.burst_period_s if burst else self.cfg.save_period_s
            if ok_any and mono - self._last_slow >= period - 1e-6:
                self._last_slow = mono
                item.saved = True
                self._pending.append({**row, "is_burst": burst})
            if (self._pending or self._pending_events) and (
                len(self._pending) >= 60 or mono - self._last_flush >= 0.5
            ):
                self._flush_locked()

        self.live = {**row, "alerts": alerts, "burst": burst}

    def _queue_event(self, kind: str, note: str) -> None:
        with self._lock:
            self._pending_events.append({"ts": datetime.now(), "kind": kind, "note": note})

    # --------------------------------------------------------------- storage
    def _flush_locked(self) -> None:
        if not self._pending and not self._pending_events:
            return
        rows, self._pending = self._pending, []
        events, self._pending_events = self._pending_events, []
        self._last_flush = time.monotonic()
        if not rows and not events:
            return

        mono = time.monotonic()
        wrote_db = False
        # Chưa có MySQL (hoặc DB vừa lỗi) → thử lại định kỳ; khi thành công tự chuyển sang DB.
        if mono >= self._db_retry_after:
            if not self.db_ok:
                self.db_ok = init_db()
                self._db_retry_after = mono + 60.0
                if self.db_ok:
                    log.info("Đã kết nối được MySQL – chuyển sang ghi database")
            if self.db_ok:
                try:
                    with Session() as session:
                        if rows:
                            session.execute(insert(Sample), rows)
                        if events:
                            session.execute(insert(Event), events)
                        session.commit()
                    wrote_db = True
                    self._db_retry_after = 0.0
                except Exception as exc:
                    self._db_retry_after = mono + 10.0
                    if mono - self._last_db_err > 30:
                        log.warning("Ghi MySQL thất bại, tạm ghi bộ đệm JSON: %s", exc)
                        self._last_db_err = mono

        if not wrote_db:
            if rows:
                self.buffer.add_samples(rows)
            for ev in events:
                self.buffer.add_event(ev["kind"], ev["ts"], ev["note"])
