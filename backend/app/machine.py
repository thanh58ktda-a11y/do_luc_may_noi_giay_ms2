"""Một luồng đọc PLC cho MỘT máy nối giấy (FEAT-002: 5 máy, 5 luồng).

- Đọc `poll_hz` lần/giây (mặc định 8 Hz, một vòng khoảng 70–80 ms, đo 08/12/2026).
- PLC này mất mạng / treo chỉ ảnh hưởng máy này, các máy khác vẫn chạy.
- Lưu DB qua hàng đợi của DbWriter, không bao giờ chờ DB:
  * mẫu thường: 1 mẫu / `save_period_s` → samples2
  * mẫu dày: từ X10 − `splice_pre_s` (lấy trong bộ đệm RAM) tới X10 + `splice_post_s`,
    mọi vòng đọc → splice_samples. Hai lần nối chồng nhau thì khoảng tự gộp, không ghi trùng.
- X10 lên 1 → tự tạo sự kiện nối (events, kèm mã máy).
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from datetime import datetime, timedelta

from .analysis import AUTO_NOTE_PREFIX, DIGITAL_KEYS, SIGNAL_KEYS, evaluate
from .modbus_client import ModbusDevice
from .tags import MachineSpec, TagConfig

log = logging.getLogger(__name__)

PROBE_OFFLINE_S = 2.0  # mất PLC (≥ 3 lần lỗi liên tiếp): chỉ thử lại mỗi 2 s
RING_S = 600  # bộ đệm RAM 10 phút (cho đoạn trước nối và cho /recent ở GĐ2)
STATS_N = 4800  # thống kê thời gian vòng đọc của khoảng 10 phút gần nhất

# Tên tag trong config/tags.json (theo ngõ vào PLC) → khóa tín hiệu dùng trong code/DB.
TAG_ALIASES = {"x10_splice": "splice_sig", "x6_left": "at_left", "x9_right": "at_right"}


class MachineCollector:
    def __init__(self, spec: MachineSpec, cfg: TagConfig, sink, device: ModbusDevice | None = None):
        self.spec = spec
        self.code = spec.code
        self.cfg = cfg
        self.sink = sink  # có .put(kind, machine, row)
        self.dev = device or ModbusDevice(spec.device)
        self.period = 1.0 / cfg.poll_hz
        self.ring: deque[dict] = deque(maxlen=int(cfg.poll_hz * RING_S) + 16)
        self.live: dict | None = None
        self.status = {"connected": False, "error": "", "last_ok": None}
        self.last_splice: dict | None = None
        self.cycle_ms: deque[float] = deque(maxlen=STATS_N)
        self.reads_ok = 0
        self.reads_fail = 0
        self._lock = threading.Lock()
        self._fails = 0
        self._probe_after = 0.0
        self._prev_splice: bool | None = None
        self._last_save = float("-inf")
        self._splice_until: datetime | None = None
        self._splice_saved: datetime | None = None  # ts mẫu dày cuối cùng đã đưa vào hàng đợi
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._mono = time.monotonic  # thay được trong test (đồng hồ giả)

    # ------------------------------------------------------------ life
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name=f"plc-{self.code}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
        self.dev.close()

    @property
    def burst_active(self) -> bool:
        return self._splice_until is not None and datetime.now() <= self._splice_until

    def stats(self) -> dict:
        """Tốc độ đọc thật: thời gian vòng (p50/p95/max, ms) và % vòng xong trong 1 nhịp."""
        with self._lock:
            d = sorted(self.cycle_ms)
        if not d:
            return {"n": 0, "reads_ok": self.reads_ok, "reads_fail": self.reads_fail}

        def pct(q: float) -> float:
            return round(d[min(len(d) - 1, int(q * len(d)))], 1)

        within = sum(1 for x in d if x <= self.period * 1000) / len(d) * 100
        return {"n": len(d), "p50_ms": pct(0.5), "p95_ms": pct(0.95), "max_ms": round(d[-1], 1),
                "within_period_pct": round(within, 1), "target_hz": self.cfg.poll_hz,
                "reads_ok": self.reads_ok, "reads_fail": self.reads_fail}

    def recent(self, seconds: float) -> list[dict]:
        cutoff = datetime.now() - timedelta(seconds=seconds)
        with self._lock:
            return [r for r in self.ring if r["ts"] >= cutoff]

    # ------------------------------------------------------------ loop
    def _run(self) -> None:
        next_at = time.monotonic()
        while not self._stop.is_set():
            next_at += self.period
            try:
                self.tick()
            except Exception:
                log.exception("Lỗi vòng đọc máy %s", self.code)
            wait = next_at - time.monotonic()
            if wait > 0:
                self._stop.wait(wait)
            else:
                next_at = time.monotonic()  # chậm hơn nhịp: đọc tiếp ngay, không dồn nhịp

    def tick(self, now: datetime | None = None) -> dict:
        mono = self._mono()
        ts = now or datetime.now()
        values: dict = {k: None for k in (*SIGNAL_KEYS, *DIGITAL_KEYS)}
        ok = False
        if mono >= self._probe_after:
            t0 = time.perf_counter()
            vals, ok = self.dev.read()
            dt = (time.perf_counter() - t0) * 1000
            if ok:
                self.reads_ok += 1
                self._fails = 0
                self._probe_after = 0.0
                with self._lock:
                    self.cycle_ms.append(dt)
                self.status.update(connected=True, error="", last_ok=ts.isoformat(timespec="seconds"))
                for k, v in vals.items():
                    k = TAG_ALIASES.get(k, k)
                    if k in values:
                        values[k] = v
            else:
                self.reads_fail += 1
                self._fails += 1
                self.status.update(connected=False, error=self.dev.last_error)
                if self._fails >= 3:
                    self._probe_after = self._mono() + PROBE_OFFLINE_S

        row = {"ts": ts, **values, "ok": ok, "sim": False}
        alerts = evaluate(row, self.spec.thresholds)

        if ok:
            splice = bool(values.get("splice_sig"))
            # Mất PLC thì quên trạng thái trước để khi kết nối lại không sinh sườn lên giả.
            if splice and self._prev_splice is False:
                self._on_splice(ts, row)
                alerts.append({"level": "info", "code": "splice_start",
                               "text": f"Bắt đầu nối giấy – ghi dày {self.cfg.splice_pre_s:.0f} s trước + "
                                       f"{self.cfg.splice_post_s:.0f} s sau"})
            self._prev_splice = splice
            with self._lock:
                self.ring.append(row)
            if self._splice_until is not None and ts <= self._splice_until:
                self._put_splice(row)
            if mono - self._last_save >= self.cfg.save_period_s - 1e-6:
                # Giữ nhịp 1 s không lệch dồn (vòng 125 ms không chia hết sai số); mất PLC lâu thì bắt lại.
                nxt = self._last_save + self.cfg.save_period_s
                self._last_save = nxt if mono - nxt < self.cfg.save_period_s else mono
                self.sink.put("s1", self.code, row)
        else:
            self._prev_splice = None

        self.live = {**row, "alerts": alerts, "burst": self.burst_active, "machine": self.code,
                     "provisional": self.spec.provisional}
        return row

    def _put_splice(self, row: dict) -> None:
        if self._splice_saved is None or row["ts"] > self._splice_saved:
            self.sink.put("s2", self.code, row)
            self._splice_saved = row["ts"]

    def _on_splice(self, ts: datetime, row: dict) -> None:
        self.last_splice = {"ts": ts, **{k: row.get(k) for k in SIGNAL_KEYS}}
        self.sink.put("ev", self.code, {"ts": ts, "kind": "splice",
                                        "note": f"{AUTO_NOTE_PREFIX} X10 = 1 (tín hiệu nối giấy)"})
        start = ts - timedelta(seconds=self.cfg.splice_pre_s)
        with self._lock:
            before = [r for r in self.ring if r["ts"] >= start]
        for r in before:  # đoạn trước nối lấy từ RAM, bỏ những mẫu đã ghi của lần nối trước
            self._put_splice(r)
        until = ts + timedelta(seconds=self.cfg.splice_post_s)
        self._splice_until = max(self._splice_until or until, until)
