"""Kiểm tra FIX-001. Chạy từ gốc repo:

    PYTHONPATH=backend .venv/Scripts/python.exe .orchestration/work/FIX-001-su-kien-va-du-lieu-mo-phong/test_logs/check_fix001.py

MySQL chỉ ĐỌC (sự kiện id 8–12 ngày 08/12/2026). Phần ghi sự kiện chạy trên bộ đệm giả,
không ghi gì vào DB, không kết nối PLC.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from types import SimpleNamespace

from fastapi import HTTPException

from app import api
from app.analysis import AUTO_NOTE_PREFIX
from app.collector import Collector
from app.config import get_settings
from app.tags import load_config

PASS = 0


def check(name: str, cond: bool, detail: object = "") -> None:
    global PASS
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f" -> {detail}" if detail != "" else ""))
    if not cond:
        sys.exit(1)
    PASS += 1


class FakeBuffer:
    def __init__(self):
        self.samples, self.events, self._id = [], [], 0

    def add_samples(self, rows):
        self.samples.extend(rows)

    def add_event(self, kind, ts, note=""):
        self._id -= 1
        ev = {"id": self._id, "ts": ts, "kind": kind, "note": note}
        self.events.append(ev)
        return ev

    def list_events(self, limit):
        return list(self.events)[-limit:][::-1]

    def samples_window(self, a, b):
        return [r for r in self.samples if a <= r["ts"] <= b]

    def count(self):
        return len(self.samples)


class FakeDevice:
    def __init__(self, seq):
        self.seq, self.last_error = list(seq), ""

    def read(self):
        x10 = self.seq.pop(0)
        if x10 is None:
            self.last_error = "giả lập mất PLC"
            return {}, False
        return {"speed_mpm": 180.0, "splice_sig": x10, "dancer_pos": 2500.0}, True


def make_collector(seq=None) -> Collector:
    c = Collector(cfg=load_config(), settings=get_settings(), db_ok=False, buffer=FakeBuffer())
    c._db_retry_after = float("inf")  # không đụng MySQL thật
    if seq is not None:
        c.devices = {"plc": FakeDevice(seq)}
    return c


# ---------------------------------------------------------------- B1 collector (không còn mô phỏng)
print("== B1: collector — mất PLC thì để trống ==")
import app.collector as _colmod
check("Không còn hàm mô phỏng trong collector", not hasattr(Collector, "_simulate"))
c = make_collector([None] * 10)
for _ in range(4):
    c._tick()
with c._lock:
    c._flush_locked()
vals_ = [c.live.get(k) for k in ("speed_mpm", "dancer_pos", "brake_a", "torque_pct")]
check("Mất PLC: số trên dashboard để trống (None)", all(v is None for v in vals_), vals_)
check("Mất PLC: live.ok = False, sim = False", c.live["ok"] is False and c.live["sim"] is False)
check("Mất PLC: cảnh báo 'MẤT KẾT NỐI PLC' mức serious",
      any(a["code"] == "offline" and a["level"] == "serious" for a in c.live["alerts"]), c.live["alerts"])
check("Mất PLC: không lưu mẫu, không sinh sự kiện", c.buffer.samples == [] and c.buffer.events == [])
check("Mất PLC ≥ 3 lần: giãn nhịp dò lại 2 s", c._probe_after > 0, c._probe_after)
reads_before = len(c.devices["plc"].seq)
c._tick()
check("Trong lúc giãn nhịp: không gọi đọc PLC mỗi tick", len(c.devices["plc"].seq) == reads_before)

# R3-02: PLC đọc lỗi mất 3 s (timeout) → mốc dò lại tính từ lúc đọc xong
_rt = _colmod.time
fclock = [5000.0]


class SlowDeadDevice:
    last_error = ""

    def read(self):
        fclock[0] += 3.0  # giả lập timeout 3 s
        self.last_error = "timeout giả"
        return {}, False


_colmod.time = SimpleNamespace(monotonic=lambda: fclock[0])
try:
    c = make_collector()
    c.devices = {"plc": SlowDeadDevice()}
    for _ in range(3):
        c._tick()
    after_read = fclock[0]
finally:
    _colmod.time = _rt
check("PLC chậm: mốc dò lại = lúc đọc xong + 2 s", abs(c._probe_after - (after_read + 2.0)) < 1e-6,
      (c._probe_after, after_read))

# Thật: 0,1 (sự kiện) ,1, mất PLC, 1 (không được sinh sự kiện giả), 0, 1 (sự kiện)
c = make_collector([False, True, True, None, True, False, True])
for _ in range(7):
    c._tick()
    c._probe_after = 0.0
with c._lock:
    c._flush_locked()
notes = [e["note"] for e in c.buffer.events]
check("PLC thật: đúng 2 sự kiện nối tự động (không sinh sườn giả sau khi mất PLC)",
      len(notes) == 2, notes)
check("Sự kiện tự động có tiền tố 'Tự động:'", all(n.startswith(AUTO_NOTE_PREFIX) for n in notes))
check("Chỉ lưu mẫu ok=1, sim=0",
      bool(c.buffer.samples) and all(r["ok"] and not r["sim"] for r in c.buffer.samples),
      len(c.buffer.samples))

# trigger_burst không đẩy mẫu cũ (burst_pre_s = 0)
c = make_collector([True] * 3)
c._tick()
check("trigger_burst không ghi mẫu trước X10", c.trigger_burst() == 0)

# ---------------------------------------------------------------- nhịp lưu mẫu (yêu cầu bổ sung)
print("== Nhịp lưu: 3 s bình thường, X10 → 500 ms trong 30 s ==")
import app.collector as _col
_real_time, _real_dt = _col.time, _col.datetime
clock = [1000.0]
_base = datetime(2026, 12, 8, 9, 0, 0)
_col.time = SimpleNamespace(monotonic=lambda: clock[0])
_col.datetime = SimpleNamespace(now=lambda: _base + timedelta(seconds=clock[0] - 1000.0))
try:
    # 20 Hz trong 70 s, X10 lên 1 tại giây 20 (giữ 1 trong 2 s)
    seq_ = [(20.0 <= i / 20 < 22.0) for i in range(70 * 20)]
    c = make_collector(seq_)
    saved_t = []
    for i in range(70 * 20):
        clock[0] = 1000.0 + i / 20
        c._tick()
    with c._lock:
        c._flush_locked()
finally:
    _col.time, _col.datetime = _real_time, _real_dt
rows_ = c.buffer.samples
t0_ = rows_[0]["ts"]
secs = [round((r["ts"] - t0_).total_seconds()) for r in rows_]
burst = [r for r in rows_ if r["is_burst"]]
normal = [r for r in rows_ if not r["is_burst"]]
print("   giây đã lưu:", secs)
check("Bình thường: cách nhau 3 s", all(abs((b["ts"] - a["ts"]).total_seconds() - 3) < 0.2
      for a, b in zip(normal, normal[1:]) if (b["ts"] - a["ts"]).total_seconds() < 10), len(normal))
check("X10: 60 mẫu cách 500 ms trong 30 s (giây 20 → 49,5)", len(burst) == 60
      and all(abs((b["ts"] - a["ts"]).total_seconds() - 0.5) < 0.06 for a, b in zip(burst, burst[1:])), len(burst))
check("Mẫu tại đúng lúc X10 được lưu", any(r["splice_sig"] for r in burst))
check("Không lưu mẫu trước X10 dày hơn 3 s (burst_pre_s=0)",
      all(not r["is_burst"] for r in rows_ if r["ts"] < burst[0]["ts"]))
check("Tổng số mẫu 70 s ≈ 7 + 60 + 7", 70 <= len(rows_) <= 80, len(rows_))

# Tên tag thật trong config/tags.json là x10_splice / x6_left / x9_right → phải map sang
# splice_sig / at_left / at_right (trước đây bị bỏ nên X10 không bao giờ được nhận).
class TagNameDevice:
    last_error = ""

    def __init__(self, seq):
        self.seq = list(seq)

    def read(self):
        x10 = self.seq.pop(0)
        return {"speed_mpm": 180.0, "dancer_pos": 2500.0, "x10_splice": x10,
                "x6_left": True, "x9_right": False}, True


c = make_collector()
c.devices = {"plc": TagNameDevice([False, True, True])}
for _ in range(3):
    c._tick()
with c._lock:
    c._flush_locked()
check("Tên tag x10_splice → splice_sig, sinh sự kiện nối tự động",
      c.live["splice_sig"] is True and len(c.buffer.events) == 1, (c.live["splice_sig"], c.buffer.events))
check("Tên tag x6_left/x9_right → at_left/at_right",
      c.live["at_left"] is True and c.live["at_right"] is False, (c.live["at_left"], c.live["at_right"]))
check("X10 bật ghi dày", c.burst_active, c.burst_active)

# ---------------------------------------------------------------- kết nối Modbus (chỉ đọc PLC thật)
print("== Kết nối Modbus tự mở socket ==")
import dataclasses as _dc
from app.modbus_client import ModbusDevice
_spec = next(iter(load_config().devices.values()))
_dev = ModbusDevice(_spec)
_v, _ok = _dev.read()
check("Đọc PLC thật qua socket tự mở", _ok and _v.get("speed_mpm") is not None, _v.get("speed_mpm"))
_v, _ok = _dev.read()
check("Lần đọc thứ 2 dùng lại kết nối", _ok)
_bad = ModbusDevice(_dc.replace(_spec, host="192.168.111.254"))
_v, _ok = _bad.read()
check("Không kết nối được → lỗi có lý do thật", (not _ok) and "TimeoutError" in _bad.last_error, _bad.last_error)

# ---------------------------------------------------------------- B2 phân tích
print("== B2: phân tích chỉ dùng số thật ==")
t0 = datetime(2026, 12, 8, 10, 0, 0)


def rows(speeds, sim=False, start=-5):
    return [{"ts": t0 + timedelta(seconds=start + i), "speed_mpm": v, "ok": True, "sim": sim}
            for i, v in enumerate(speeds)]


pc = api._post_check(rows([180] * 5 + [150, 60, 3, 0] + [0] * 30), t0, "break")
check("Đứt + tốc độ tụt → ok_zero", pc["verdict"] == "ok_zero", pc["text"])
pc = api._post_check(rows([180] * 40), t0, "break")
check("Đứt + tốc độ không giảm (đủ 30 s) → break_unconfirmed", pc["verdict"] == "break_unconfirmed", pc["text"])
recent = datetime.now() - timedelta(seconds=15)
recent_rows = [{"ts": recent + timedelta(seconds=i - 5), "speed_mpm": 180, "ok": True, "sim": False}
               for i in range(20)]
pc = api._post_check(recent_rows, recent, "break")
check("Đứt mới 15 s, chưa đủ 30 s dữ liệu → pending", pc["verdict"] == "pending", pc["text"])
pc = api._post_check(rows([180] * 15), t0, "break")
check("Đứt cũ, số thật dừng ở giây 9 (mất PLC) → gap", pc["verdict"] == "gap", pc["text"])
pc = api._post_check(rows([180] * 40, sim=True), t0, "break")
check("Chỉ có mẫu mô phỏng → no_real_data", pc["verdict"] == "no_real_data", pc["text"])
pc = api._post_check(rows([180] * 40), t0, "splice")
check("Nối + máy vẫn chạy (đủ 30 s) → still_running", pc["verdict"] == "still_running", pc["text"])

# R3-01: nhịp lưu 3 s, mẫu lệch pha so với mốc sự kiện → vẫn kết luận được, không "gap"
def rows3(phase, speed=180, until=34, skip=None):
    out, k = [], -2
    while True:
        t = phase + 3 * k
        if t > until:
            break
        if not (skip and skip[0] <= t <= skip[1]):
            out.append({"ts": t0 + timedelta(seconds=t), "speed_mpm": speed, "ok": True, "sim": False})
        k += 1
    return out


for ph in (0, 0.5, 1.2, 2.9):
    pc = api._post_check(rows3(ph), t0, "splice")
    check(f"Nhịp 3 s, pha {ph}: nối + máy chạy → still_running (không gap)",
          pc["verdict"] == "still_running", pc["text"])
    pc = api._post_check(rows3(ph), t0, "break")
    check(f"Nhịp 3 s, pha {ph}: đứt + tốc độ không giảm → break_unconfirmed",
          pc["verdict"] == "break_unconfirmed", pc["text"])
pc = api._post_check(rows3(1.2, skip=(8, 22)), t0, "splice")
check("Nhịp 3 s nhưng hở ~15 s giữa chừng (mất PLC) → gap", pc["verdict"] == "gap", pc["text"])
pc = api._post_check(rows3(1.2, until=20), t0, "splice")
check("Nhịp 3 s, sự kiện cũ, số dừng ở giây ~19 → gap", pc["verdict"] == "gap", pc["text"])
# R4-01: máy dừng ở 28,5 s, nhịp 3 s (mẫu 27,2 → 30,2) → không cáo buộc late_zero
_r = [{"ts": t0 + timedelta(seconds=1.2 + 3 * k), "speed_mpm": (180 if 1.2 + 3 * k < 28.5 else 0),
       "ok": True, "sim": False} for k in range(-2, 12)]
pc = api._post_check(_r, t0, "break")
check("R4-01: dừng ở 28,5 s, nhịp 3 s → zero_near_limit (không late_zero)",
      pc["verdict"] == "zero_near_limit", pc["text"])
_r = [{"ts": t0 + timedelta(seconds=1.2 + 3 * k), "speed_mpm": (180 if 1.2 + 3 * k < 32 else 0),
       "ok": True, "sim": False} for k in range(-2, 13)]
pc = api._post_check(_r, t0, "break")
check("R4-01: dừng ở 32 s (mẫu trước đã ≥ 30 s) → late_zero", pc["verdict"] == "late_zero", pc["text"])
check("Cửa sổ nạp sau sự kiện ≥ 30 s + 1 nhịp 3 s", api._fetch_post_s(15) >= 34, api._fetch_post_s(15))

mixed = sorted(rows([100] * 10) + rows([999] * 10, sim=True), key=lambda r: r["ts"])
for r in mixed:
    r.update(dancer_pos=2500, torque_pct=20)
real, check_rows, q = api._split({"ts_dt": t0}, mixed, 15)
check("Cửa sổ trộn: chỉ giữ mẫu thật, verdict mixed",
      q["verdict"] == "mixed" and all(not r["sim"] for r in real) and q["real"] == 10, q)

# ---------------------------------------------------------------- dữ liệu thật trong DB (chỉ đọc)
print("== Đối chiếu sự kiện thật 08/12/2026 (chỉ đọc MySQL) ==")
api.collector = SimpleNamespace(cfg=load_config(), buffer=FakeBuffer(), live=None)
for eid, label in ((8, "15:35:10 Đứt"), (9, "15:35:12 Nối"), (10, "15:35:14 Đứt"),
                   (11, "15:36:00 Nối tự động"), (12, "15:37:30 Nối tự động")):
    w = api.event_window(eid, pre=10, post=15)
    a = api.event_anomalies(eid, pre=10, post=15)
    print(f"   id={eid} {label}: quality={w['data_quality']} post_check={w['post_check']['verdict']} "
          f"anomalies={a['total']} points={len(w['points'])}")
    check(f"id={eid}: sim_only, không phân tích số giả",
          w["data_quality"]["verdict"] == "sim_only" and w["count"] == 0 and a["total"] == 0
          and w["post_check"]["verdict"] == "no_real_data")
ev = {e["id"]: e for e in api.list_events(limit=50)["events"]}
check("Danh sách sự kiện: id 8–12 gắn data=sim",
      all(ev[i]["data"] == "sim" for i in (8, 9, 10, 11, 12)),
      {i: ev[i]["data"] for i in (8, 9, 10, 11, 12)})

# R1-01: truy vấn nhãn data phải dùng index range, không quét toàn bảng
import time as _time
from sqlalchemy import text as _text
from app.db import engine as _engine
evs_ = [{"id": e["id"], "ts_dt": datetime.fromisoformat(e["ts"])} for e in list(ev.values())[:50]]
from sqlalchemy.dialects import mysql as _mysql
sql_ = str(api._events_data_query(evs_).compile(dialect=_mysql.dialect(), compile_kwargs={"literal_binds": True}))
with _engine.connect() as cn_:
    plan_ = [dict(r._mapping) for r in cn_.execute(_text("EXPLAIN " + sql_))]
types_ = sorted({str(r.get("type")) for r in plan_ if r.get("table") == "samples"})
check("EXPLAIN nhãn data: samples chỉ dùng range (không type=ALL)", types_ == ["range"], types_)
t_ = _time.perf_counter(); api.list_events(limit=50); ms_ = (_time.perf_counter() - t_) * 1000
check("GET /api/events?limit=50 < 300 ms", ms_ < 300, f"{ms_:.0f} ms")

# R5-01: dòng MySQL phải mang at_left để quy tắc "xe con ở cữ trái" chạy khi phân tích lại
from app.analysis import detect_anomalies
from app.models import Sample as _Sample
_s = [_Sample(ts=t0 + timedelta(seconds=i), speed_mpm=180, dancer_pos=2500, at_left=(i >= 2),
              ok=True, sim=False, is_burst=False) for i in range(4)]
_rows = [api._row_from_sample(x) for x in _s]
check("R5-01: _row_from_sample có at_left", _rows[2]["at_left"] is True, _rows[2].get("at_left"))
_rules = [x["rule"] for x in detect_anomalies(_rows, api.collector.cfg.thresholds if api.collector else load_config().thresholds)]
check("R5-01: detect_anomalies trên dòng MySQL báo at_left", "at_left" in _rules, _rules)

# R5-02: sự kiện X10 thật id 44 — mẫu 500 ms trùng ts (cột DATETIME giây) phải theo thứ tự id
_ev44, _rows44 = api._load_event(44, 10, 15)
_dups = len(_rows44) - len({r["ts"] for r in _rows44})
check("R5-02: sự kiện 44 nạp theo ts tăng dần", all(a["ts"] <= b["ts"] for a, b in zip(_rows44, _rows44[1:])), _dups)
print(f"   sự kiện 44: {len(_rows44)} mẫu, {_dups} mẫu trùng ts (cột DB chỉ lưu tới giây)")

# ---------------------------------------------------------------- B3 chặn bấm trùng (bộ đệm giả)
print("== B3: chặn bấm trùng (không ghi DB) ==")


def no_db():
    raise RuntimeError("không dùng MySQL trong bài kiểm tra ghi")


real_session = api.Session
api.Session = no_db
try:
    buf = FakeBuffer()
    api.collector = SimpleNamespace(cfg=load_config(), buffer=buf, live={"ok": True, "sim": False},
                                    trigger_burst=lambda: 0)
    buf.add_event("splice", datetime.now(), f"{AUTO_NOTE_PREFIX} X10 = 1 (tín hiệu nối giấy)")
    burst_calls = []
    api.collector.trigger_burst = lambda *a: burst_calls.append(a) or 0
    r1 = api.add_event(api.EventIn(kind="break", note=""))
    check("Sự kiện tự động trước đó không chặn bấm tay", r1["kind"] == "break" and r1["note"] == "", r1)
    check("Bấm tay không bật ghi dày", burst_calls == [])
    try:
        api.add_event(api.EventIn(kind="splice", note=""))
        check("Bấm Nối 0 s sau Đứt → 409", False)
    except HTTPException as exc:
        check("Bấm Nối 0 s sau Đứt → 409", exc.status_code == 409, exc.detail)
    r_note = api.add_event(api.EventIn(kind="note", note="ghi chú"))
    check("Ghi chú (note) không bị chặn", r_note["kind"] == "note")
    buf.events[-2]["ts"] -= timedelta(seconds=11)  # đẩy lần Đứt về 11 s trước
    r2 = api.add_event(api.EventIn(kind="splice", note=""))
    check("Sau 10 s được ghi lại", r2["kind"] == "splice")

    buf2 = FakeBuffer()
    api.collector = SimpleNamespace(cfg=load_config(), buffer=buf2, live={"ok": False, "sim": True},
                                    trigger_burst=lambda: 0)
    r3 = api.add_event(api.EventIn(kind="break", note="đứt ở lô 3"))
    check("Mất PLC: vẫn ghi, gắn '[lúc ghi: mất PLC]'",
          r3["note"] == "đứt ở lô 3 [lúc ghi: mất PLC]", r3["note"])
finally:
    api.Session = real_session

print(f"\nTẤT CẢ ĐẠT: {PASS} mục")
