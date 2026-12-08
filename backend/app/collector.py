"""Vòng thu thập: đọc PLC 20 lần/giây, ghi MySQL 1 lần/giây,
và 20 lần/giây trong 10 giây trước + 15 giây sau mỗi lần nối giấy (X10).

X10 = 1 → tự tạo Event(kind="splice") trong bảng events, không cần bấm tay.
"""

from __future__ import annotations

import logging
import math
import random
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import insert

from .analysis import DIGITAL_KEYS, SIGNAL_KEYS, evaluate
from .buffer import JsonBuffer
from .config import Settings
from .db import Session, init_db
from .models import Event, Sample
from .modbus_client import ModbusDevice
from .tags import TagConfig

log = logging.getLogger(__name__)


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
        self._simulating = False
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
        """Ghi dày quanh sự kiện: đẩy các mẫu 10 giây trước vào hàng đợi ghi."""
        seconds = seconds if seconds is not None else self.cfg.burst_post_s
        cutoff = datetime.now() - timedelta(seconds=self.cfg.burst_pre_s)
        with self._lock:
            self._burst_until = max(self._burst_until, time.monotonic() + seconds)
            queued = 0
            for item in self.ring:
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
        mode = self.settings.simulate.lower()
        mono = time.monotonic()

        # Đang mô phỏng thì chỉ dò lại thiết bị mỗi 5 giây (tránh chặn vòng đọc).
        if mode != "on" and mono >= self._probe_after:
            for name, dev in self.devices.items():
                vals, ok = dev.read()
                status = self.status[name]
                status["connected"] = ok
                if ok:
                    status["last_ok"] = ts.isoformat(timespec="seconds")
                    status["error"] = ""
                    self._fails[name] = 0
                    values.update({k: v for k, v in vals.items() if k in values})
                    ok_any = True
                else:
                    self._fails[name] += 1
                    status["error"] = dev.last_error

        sim = mode == "on" or (
            mode != "off"
            and not ok_any
            and bool(self.devices)
            and (self._simulating or all(f >= 3 for f in self._fails.values()))
        )
        if sim:
            self._simulating = True
            values.update(self._simulate(ts.timestamp()))
            if mode != "on":
                self._probe_after = mono + 5.0
        elif ok_any:
            self._simulating = False
            self._probe_after = 0.0

        row = {"ts": ts, **{k: values.get(k) for k in (*SIGNAL_KEYS, *DIGITAL_KEYS)},
               "ok": ok_any, "sim": sim}
        alerts = evaluate(row, self.cfg.thresholds)

        # X10 lên 1 = bắt đầu nối giấy.
        splice = bool(values.get("splice_sig"))
        if splice and self._prev_splice is False:
            self.last_splice = {"ts": ts, **{k: row.get(k) for k in SIGNAL_KEYS}}
            self._queue_event("splice", "Tự động: X10 = 1 (tín hiệu nối giấy)")
            self.trigger_burst()
            alerts.append(
                {"level": "info", "code": "splice_start", "text": "Bắt đầu nối giấy – ghi dày 20 Hz"}
            )
        self._prev_splice = splice

        with self._lock:
            item = _Item(row)
            self.ring.append(item)
            burst = mono < self._burst_until
            if (ok_any or sim) and (burst or mono - self._last_slow >= 1.0):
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

    # -------------------------------------------------------------- simulate
    def _simulate(self, t: float) -> dict:
        """Dữ liệu mô phỏng có chu kỳ cạn kho → nối (X10) → hồi."""
        cycle = 90.0
        p = t % cycle
        splice = p < 3.0
        speed = 180 + 35 * math.sin(t / 30) + random.uniform(-2, 2)
        ratio = 72 + 6 * math.sin(t / 45)
        base = 1000 * ratio / 100
        if p < 75:
            dancer = 3200 - (p / 75) * 1700
        else:
            dancer = 1500 + ((p - 75) / 15) * 1700
        torque_pct = 18 + 10 * (1 - dancer / 3400) + random.uniform(-0.5, 0.5)
        p_out = max(0.0, (1700 - dancer) * 0.6)
        pid_out = p_out * ratio / 100
        out_vl = base + pid_out
        torque_ao = torque_pct * 80
        return {
            "speed_mpm": round(speed),
            "speed_raw": round(speed * 24),
            "dancer_pos": round(dancer),
            "diameter_mm": round(880 - (t % 600) * 0.05),
            "dia_scale": 154,
            "torque_pct": round(torque_pct),
            "kp": 500,
            "p_out": round(p_out),
            "p_ratio": round(ratio),
            "pid_out": round(pid_out),
            "base_max": 1000,
            "base_out": round(base),
            "out_vl": 4096 if splice else round(out_vl),
            "brake_a": 4096 if splice else round(out_vl),
            "brake_b": round(3839 + random.uniform(-20, 20)),
            "torque_ao": 4000 if splice else round(torque_ao),
            "speed_ao": 1100,
            "splice_sig": splice,
            "at_left": dancer <= 1500,
            "at_right": dancer >= 3300,
            "run": not splice,
            "auto_mode": True,
        }
