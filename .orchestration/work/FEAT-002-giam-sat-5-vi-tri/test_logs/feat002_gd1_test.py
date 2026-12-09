"""FEAT-002 GĐ1 — kiểm thử theo bảng đối chiếu plan.md §7.

Chạy (từ thư mục gốc dự án):
    PYTHONPATH=backend .venv/Scripts/python.exe .orchestration/work/FEAT-002-giam-sat-5-vi-tri/test_logs/feat002_gd1_test.py
Phần DB chỉ chạy khi có DB thử:  TEST_DB=paper_tension_test  (KHÔNG BAO GIỜ chạy trên DB thật).

Không đọc/ghi PLC thật: dùng thiết bị giả. Không đụng backend đang chạy.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

FAILS: list[str] = []
sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định cp1252


def check(name: str, cond: bool, detail: str = "") -> None:
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
    if not cond:
        FAILS.append(name)


# ---------------------------------------------------------------- A. cấu hình
from app.modbus_client import ModbusDevice  # noqa: E402
from app.tags import load_config, parse_config  # noqa: E402

cfg = load_config()
check("A1 thứ tự 5 máy GM→SB→MB→SC→MC", list(cfg.machines) == ["GM", "SB", "MB", "SC", "MC"], str(list(cfg.machines)))
check("A2 IP đúng", {c: m.host for c, m in cfg.machines.items()} == {
    "GM": "192.168.111.16", "SB": "192.168.111.15", "MB": "192.168.111.14",
    "SC": "192.168.111.13", "MC": "192.168.111.12"})
check("A3 chỉ SC có ngưỡng đã kiểm chứng", [c for c, m in cfg.machines.items() if not m.provisional] == ["SC"])
dev = ModbusDevice(cfg.machines["GM"].device)
check("A4 coil không vắt qua X|M (1006–1010 riêng, M4–M1023 gộp)",
      [(a, b) for a, b, _ in dev._coils] == [(1006, 1011), (2004, 3024)], str([(a, b) for a, b, _ in dev._coils]))
check("A5 vòng nhanh 5 lần hỏi, ĐK cuộn đọc chậm", dev.requests == 5 and [(a, b) for a, b, _ in dev._slow] == [(1004, 1005), (7020, 7021)])
check("A6 8 Hz · lưu 1 s · giữ 60 ngày / 365 ngày",
      (cfg.poll_hz, cfg.save_period_s, cfg.samples_days, cfg.splice_days) == (8.0, 1.0, 60, 365))
raw = json.loads(Path("config/tags.json").read_text(encoding="utf-8"))
raw["profile"]["holding"]["speed_mpm"]["scale"] = 0.1
try:
    parse_config(raw)
    check("A7 từ chối tag scale ≠ 1 (DB lưu SMALLINT)", False)
except ValueError:
    check("A7 từ chối tag scale ≠ 1 (DB lưu SMALLINT)", True)

# ---------------------------------------------------------------- B. phân vùng (#10, đồng hồ giả)
from app.partitions import plan_changes  # noqa: E402

D = lambda s: datetime.fromisoformat(s)  # noqa: E731
day_parts = [(f"p202612{d:02d}", D(f"2026-12-{d + 1:02d}")) for d in range(8, 16)] + [("pmax", None)]
add, drop = plan_changes(day_parts, "day", date(2026, 12, 25), 60)
check("B1 backend tắt 10 ngày: thêm đủ phân vùng liền mạch 16/12 → hôm nay+7",
      add[0] == ("p20261216", D("2026-12-17")) and add[-1][1] == D("2027-01-02") and len(add) == 17 and not drop,
      f"{add[0]} … {add[-1]} ({len(add)}), drop={drop}")
parts_after = day_parts[:-1] + add + [("pmax", None)]
add2, drop2 = plan_changes(parts_after, "day", date(2027, 2, 10), 60)
check("B2 hạn 60 ngày: xoá đúng phân vùng có mốc ≤ 12/12/2026",
      drop2 == ["p20261208", "p20261209", "p20261210", "p20261211"], str(drop2))
mon_parts = [("p202612", D("2027-01-01")), ("p202701", D("2027-02-01")), ("pmax", None)]
add3, drop3 = plan_changes(mon_parts, "month", date(2027, 1, 28), 365)
check("B3 bảng nối theo tháng: cuối tháng 1 thêm tháng 2", add3 == [("p202702", D("2027-03-01"))] and not drop3, str(add3))
add4, drop4 = plan_changes(mon_parts + [], "month", date(2028, 1, 15), 365)
check("B4 hạn 365 ngày: xoá tháng 12/2026 khi sang 15/01/2028", "p202612" in drop4, str(drop4))

# ---------------------------------------------------------------- C. luồng đọc 1 máy (#5 #6 #7)
from app.machine import MachineCollector  # noqa: E402

BASE = {"speed_mpm": 150.0, "speed_raw": 100.0, "dancer_pos": 2900.0, "diameter_mm": 1000.0,
        "dia_scale": 1.0, "torque_pct": 25.0, "kp": 10.0, "p_out": 0.0, "p_ratio": 50.0,
        "pid_out": 100.0, "base_max": 900.0, "base_out": 400.0, "out_vl": 600.0, "brake_a": 600.0,
        "brake_b": 2800.0, "torque_ao": 2000.0, "speed_ao": 1100.0,
        "x10_splice": False, "x6_left": False, "x9_right": False, "run": True, "auto_mode": True}


class FakeDev:
    def __init__(self, fail=False, delay=0.0):
        self.x10 = False
        self.fail = fail
        self.delay = delay
        self.last_error = ""

    def read(self):
        if self.delay:
            time.sleep(self.delay)
        if self.fail:
            self.last_error = "TimeoutError: giả lập mất mạng"
            return {}, False
        return {**BASE, "x10_splice": self.x10}, True

    def close(self):
        pass


class Sink:
    def __init__(self):
        self.items = []
        self.lock = threading.Lock()

    def put(self, kind, machine, row):
        with self.lock:
            self.items.append((kind, machine, row))

    def of(self, kind):
        return [r for k, m, r in self.items if k == kind]


def run_sim(x10_at: list[tuple[float, float]], total_s: float, hz: float = 8.0):
    """Mô phỏng nhịp 8 Hz bằng đồng hồ giả. x10_at: [(bắt đầu, độ dài giây)]."""
    sink, fd = Sink(), FakeDev()
    mc = MachineCollector(cfg.machines["MB"], cfg, sink, device=fd)
    clock = {"t": 1000.0}
    mc._mono = lambda: clock["t"]
    t_base = datetime(2026, 12, 9, 10, 0, 0)
    step = 1.0 / hz
    n = int(total_s * hz)
    for i in range(n):
        t = i * step
        fd.x10 = any(a <= t < a + d for a, d in x10_at)
        mc.tick(now=t_base + timedelta(seconds=t))
        clock["t"] += step
    return sink, t_base


sink, t_base = run_sim([(60.0, 2.0)], 120.0)
s2 = [r["ts"] for r in sink.of("s2")]
t0 = t_base + timedelta(seconds=60)
check("C1 (#5) có 1 sự kiện nối", len(sink.of("ev")) == 1)
check("C2 (#5) mẫu dày từ t0−10 s tới t0+40 s",
      min(s2) == t0 - timedelta(seconds=10) and max(s2) == t0 + timedelta(seconds=40), f"{min(s2):%H:%M:%S.%f}→{max(s2):%H:%M:%S.%f}")
check("C3 (#5) khoảng 400 mẫu dày, không trùng ts, cách nhau 125 ms",
      len(s2) == 401 and len(set(s2)) == len(s2), f"{len(s2)} mẫu")
s1 = sink.of("s1")
check("C4 mẫu thường đúng 1 mẫu/giây", len(s1) == 120, f"{len(s1)} mẫu / 120 s")

sink, t_base = run_sim([(60.0, 2.0), (73.0, 2.0)], 150.0)
s2 = [r["ts"] for r in sink.of("s2")]
t0 = t_base + timedelta(seconds=60)
gaps = max((b - a).total_seconds() for a, b in zip(s2, s2[1:]))
check("C5 (#6) 2 lần nối cách 13 s: 2 sự kiện, 1 khoảng liền t0−10…t0+53, không trùng",
      len(sink.of("ev")) == 2 and min(s2) == t0 - timedelta(seconds=10)
      and max(s2) == t0 + timedelta(seconds=53) and len(set(s2)) == len(s2) and gaps <= 0.126,
      f"{len(s2)} mẫu, khe lớn nhất {gaps:.3f} s")

sink, t_base = run_sim([(30.0, 0.125)], 80.0)
check("C6 (#7) X10 nháy 1 vòng: 1 sự kiện + khoảng mẫu dày", len(sink.of("ev")) == 1 and len(sink.of("s2")) > 300,
      f"{len(sink.of('s2'))} mẫu dày")

# ---------------------------------------------------------------- D. 1 PLC mất mạng (#8, thời gian thật 6 s)
sinks, mcs = {}, {}
for code in cfg.machines:
    sinks[code] = Sink()
    fd = FakeDev(fail=True, delay=1.0) if code == "MB" else FakeDev(delay=0.075)  # vòng thật khoảng 75 ms
    mcs[code] = MachineCollector(cfg.machines[code], cfg, sinks[code], device=fd)
for m in mcs.values():
    m.start()
time.sleep(6.0)
for m in mcs.values():
    m.stop()
ok_others = {c: mcs[c].stats() for c in mcs if c != "MB"}
check("D1 (#8) MB mất mạng: MB không ghi mẫu, trạng thái mất kết nối",
      not sinks["MB"].items and mcs["MB"].status["connected"] is False)
check("D2 (#8) 4 máy còn lại ≥ 95 % vòng xong trong 125 ms, khoảng 8 vòng/giây",
      all(s["within_period_pct"] >= 95 and s["reads_ok"] >= 44 for s in ok_others.values()),
      ", ".join(f"{c}: {s['reads_ok']} vòng, {s['within_period_pct']}%" for c, s in ok_others.items()))

# ---------------------------------------------------------------- E. mất DB rồi có lại (#9, DB giả)
from app.buffer import SpoolBuffer  # noqa: E402
from app import writer as writer_mod  # noqa: E402
from app.writer import DbWriter  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    legacy = Path(tmp) / "buffer.json"
    legacy.write_text(json.dumps({"samples": [
        {"ts": "2026-12-08T20:00:00.000", "speed_mpm": 100, "ok": True, "sim": False, "is_burst": True},
        {"ts": "2026-12-08T20:00:01.000", "speed_mpm": 100, "ok": False, "sim": True}],
        "events": [{"id": -1, "ts": "2026-12-08T20:00:00.000", "kind": "splice", "note": "x"}]}), encoding="utf-8")
    buf = SpoolBuffer(Path(tmp) / "spool", 2.0, legacy_json=legacy)
    check("E1 chuyển bộ đệm cũ: bỏ mẫu mô phỏng, mẫu dày → s1+s2, sự kiện → máy SC",
          buf.pending == 3 and not legacy.exists() and (Path(tmp) / "buffer.json.migrated-feat002").exists(),
          f"pending={buf.pending}")
    w = DbWriter(engine=None, buffer=buf, db_ok=False)
    writer_mod.db.init_db = lambda: False  # DB "mất"
    rows = [("s1", "GM", {"ts": datetime(2026, 12, 9, 10, 0, i), **BASE}) for i in range(50)]
    for it in rows:
        w.put(*it)
    w._flush(w._drain())
    check("E2 (#9) mất DB: 50 mẫu vào bộ đệm JSONL, không mất", buf.pending == 53, f"pending={buf.pending}")
    got = []
    w.write = lambda items, dedupe_events=False: got.extend(items)
    w.db_ok = True
    w._replay()
    check("E3 (#9) có DB lại: đẩy đủ 53 dòng, bộ đệm rỗng",
          len(got) == 53 and buf.pending == 0 and not any((Path(tmp) / "spool").glob("*.jsonl")), f"{len(got)} dòng")
    check("E4 đọc lại được khi mất DB (API)", len(buf.samples_window("GM", datetime(2026, 12, 9, 10), datetime(2026, 12, 9, 11))) == 50)

# ---------------------------------------------------------------- F. DB thử (#1, #10, #11) — chỉ khi có TEST_DB
test_db = os.environ.get("TEST_DB")
if not test_db:
    print("SKIP F (DB): chưa có DB thử — đặt TEST_DB=paper_tension_test sau khi cấp quyền")
else:
    assert test_db != "paper_tension", "KHÔNG chạy kiểm thử trên DB thật"
    print("F: chạy trên", test_db, "(xem test_logs/feat002_migration_test.log)")

print(f"\n{'ĐẠT' if not FAILS else 'LỖI'}: {len(FAILS)} ca hỏng {FAILS if FAILS else ''}")
sys.exit(1 if FAILS else 0)
