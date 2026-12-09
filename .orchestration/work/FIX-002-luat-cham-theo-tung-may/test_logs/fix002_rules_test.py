"""FIX-002 · test luật chấm theo hằng số PLC từng máy (dữ liệu dựng, không cần DB/PLC).

Chạy:  PYTHONPATH=backend .venv/Scripts/python.exe .orchestration/work/FIX-002-luat-cham-theo-tung-may/test_logs/fix002_rules_test.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

from app import analysis, checks
from app.tags import DEFAULT_THRESHOLDS, parse_config

ROOT = Path(__file__).resolve().parents[4]
T0 = datetime(2026, 12, 9, 10, 0, 0)
FAILS: list[str] = []
PASSES = 0


def check(name: str, cond: bool, detail="") -> None:
    global PASSES
    if cond:
        PASSES += 1
        print(f"  OK   {name}")
    else:
        FAILS.append(name)
        print(f"  FAIL {name} {detail}")


CFG = parse_config(json.loads((ROOT / "config" / "tags.json").read_text(encoding="utf-8")))
THR = {code: m.thresholds for code, m in CFG.machines.items()}


def row(t: float, **kw) -> dict:
    base = {"ts": T0 + timedelta(seconds=t), "ok": True, "speed_mpm": 120.0, "dancer_pos": 2600.0,
            "pid_out": 300.0, "brake_a": 600.0, "brake_b": 2000.0, "torque_ao": 1500.0,
            "speed_ao": 1100.0, "torque_pct": 20.0, "splice_sig": False, "out_vl": 600.0}
    base.update(kw)
    return base


def splice_rows() -> list[dict]:
    """X10 tại t=0 (cửa sổ bước nối −1…+4,5 s), sau đó các mẫu riêng của từng ca."""
    return [row(-1.0), row(0.0, splice_sig=True), row(0.125, splice_sig=True)]


def rules(rows, code):
    out = analysis.detect_anomalies(rows, THR[code])
    return None, out


def has(out, rule):
    return [a for a in out if a["rule"] == rule]


print("== 0. Hằng số PLC theo máy (tags.json + mặc định = SC)")
exp = {"SC": (1500, 2000, 5, 20), "SB": (1500, 2000, 5, 20), "MC": (1500, 2000, 10, 15),
       "MB": (1800, 2000, 10, 15), "GM": (2000, 2500, 5, 20)}
for code, (lo, hi, ao, bb) in exp.items():
    t = THR[code]
    got = (t.get("pid_rst_lo"), t.get("pid_rst_hi"), t.get("ao_zero_speed"), t.get("brake_base_speed"))
    check(f"{code} hằng số = {(lo, hi, ao, bb)}", got == (lo, hi, ao, bb), f"got {got}")
check("DEFAULT_THRESHOLDS có 4 khoá = SC",
      all(DEFAULT_THRESHOLDS.get(k) == v for k, v in
          {"pid_rst_lo": 1500, "pid_rst_hi": 2000, "ao_zero_speed": 5, "brake_base_speed": 20}.items()))
check("RULES_VER = g5.0", analysis.RULES_VER == "g5.0", analysis.RULES_VER)


def pid_case(pos_before, pos_at, pid_before=500.0, t=12.0, dt=0.125, speed=120.0, pid_at=0.0):
    r = splice_rows()
    r += [row(t - 1.0, dancer_pos=pos_before, pid_out=pid_before, speed_mpm=speed),
          row(t - dt, dancer_pos=pos_before, pid_out=pid_before, speed_mpm=speed),
          row(t, dancer_pos=pos_at, pid_out=pid_at, speed_mpm=speed)]
    return r


print("== 1. pid_reset theo dải xoá R528 của từng máy")
_, out = rules(pid_case(1990, 2005), "GM")
check("GM: đi LÊN qua 2000 (vào dải 2000–2500), PID 500→0 → không báo", not has(out, "pid_reset"), out)
_, out = rules(pid_case(2510, 2499, pid_before=1100), "GM")
check("GM: đi XUỐNG qua 2500 (vào dải từ trên), PID 1100→0 → không báo", not has(out, "pid_reset"), out)
_, out = rules(pid_case(1990, 2005), "SC")
p = has(out, "pid_reset")
check("SC: cùng dữ liệu (2005 là RA khỏi dải 1500–2000) → có báo", bool(p), out)
check("pid_reset không giải thích được = warning (Q1)", bool(p) and all(a["level"] == "warning" for a in p), p)
_, out = rules(pid_case(1490, 1505), "SC")
check("SC: đi lên qua 1500 (vào dải) → không báo", not has(out, "pid_reset"), out)
_, out = rules(pid_case(2010, 1995), "SC")
check("SC: đi xuống qua 2000 (vào dải từ trên) → không báo", not has(out, "pid_reset"), out)
_, out = rules(pid_case(1490, 1505), "GM")
check("GM: vào 1500–2000 (không phải dải của GM) → có báo", bool(has(out, "pid_reset")), out)
_, out = rules(pid_case(1790, 1805), "MB")
check("MB: đi lên qua 1800 (dải 1800–2000) → không báo", not has(out, "pid_reset"), out)
_, out = rules(pid_case(1490, 1505), "MB")
check("MB: đi lên qua 1500 (không phải dải MB) → có báo", bool(has(out, "pid_reset")), out)

# Vào dải rồi 2 s sau mới tụt → quá 1,2 s miễn trừ → có báo
r = splice_rows() + [row(10.0, dancer_pos=1990, pid_out=500), row(10.5, dancer_pos=2005, pid_out=520),
                     row(11.0, dancer_pos=2020, pid_out=540), row(11.5, dancer_pos=2030, pid_out=560),
                     row(12.0, dancer_pos=2040, pid_out=580), row(12.5, dancer_pos=2050, pid_out=0)]
_, out = rules(r, "GM")
check("GM: vào dải lúc 10,5 s, PID tụt lúc 12,5 s (> 1,2 s) → có báo", bool(has(out, "pid_reset")), out)
r = splice_rows() + [row(10.0, dancer_pos=1990, pid_out=500), row(10.5, dancer_pos=2005, pid_out=520),
                     row(11.0, dancer_pos=2020, pid_out=540), row(11.5, dancer_pos=2030, pid_out=0)]
_, out = rules(r, "GM")
check("GM: vào dải lúc 10,5 s, PID tụt lúc 11,5 s (≤ 1,2 s) → không báo", not has(out, "pid_reset"), out)

_, out = rules(pid_case(2600, 2600, speed=10.0), "SC")
check("SC: tốc độ 10 < 20 (máy chạy chậm/dừng) → không báo", not has(out, "pid_reset"), out)
_, out = rules(pid_case(2600, 2600, speed=10.0), "MB")
check("MB: tốc độ 10 < 15 → không báo", not has(out, "pid_reset"), out)
_, out = rules(pid_case(2600, 2600, speed=16.0), "MB")
check("MB: tốc độ 16 ≥ 15, ngoài dải → có báo", bool(has(out, "pid_reset")), out)
r = splice_rows() + [row(1.0, pid_out=600), row(1.125, pid_out=0)]
_, out = rules(r, "SC")
check("trong bước nối (+1 s) → không báo", not has(out, "pid_reset"), out)

print("== 2. Cổng thời gian giữa 2 mẫu (≤ 1,2 s)")
_, out = rules(pid_case(2600, 2600, dt=3.0), "SC")
check("pid_reset: 2 mẫu cách 3 s → không so", not has(out, "pid_reset"), out)
_, out = rules(pid_case(2600, 2600, dt=1.16), "SC")
check("pid_reset: 2 mẫu cách 1,16 s → vẫn so (có báo)", bool(has(out, "pid_reset")), out)
r = splice_rows() + [row(1.5, brake_a=4096), row(4.7, brake_a=70)]
_, out = rules(r, "GM")
check("brake_jump GM 117: 4096 @1,5 s → 70 @4,7 s (cách 3,2 s) → không báo", not has(out, "brake_jump"), out)
r = splice_rows() + [row(9.0, brake_a=2000), row(9.125, brake_a=300)]
_, out = rules(r, "SC")
check("brake_jump: 2000→300 cách 0,125 s, tốc độ 120 → có báo", bool(has(out, "brake_jump")), out)
r = splice_rows() + [row(9.0, torque_ao=750), row(12.0, torque_ao=1600)]
_, out = rules(r, "SC")
check("torque_jump: cách 3 s → không so", not has(out, "torque_jump"), out)
r = splice_rows() + [row(9.0, speed_mpm=120), row(12.0, speed_mpm=0)]
_, out = rules(r, "SC")
check("speed_zero: cách 3 s → không so", not has(out, "speed_zero"), out)
r = splice_rows() + [row(9.0, speed_mpm=120), row(9.5, speed_mpm=0)]
_, out = rules(r, "SC")
check("speed_zero: cách 0,5 s → có báo", bool(has(out, "speed_zero")), out)

print("== 3. brake_jump / torque_jump chỉ khi tốc độ ≥ brake_base_speed (cả 2 mẫu)")
r = splice_rows() + [row(9.0, brake_a=2000, speed_mpm=18), row(9.125, brake_a=300, speed_mpm=18)]
_, out = rules(r, "SC")
check("SC tốc độ 18 < 20 → không báo brake_jump", not has(out, "brake_jump"), out)
r = splice_rows() + [row(9.0, brake_a=2000, speed_mpm=25), row(9.125, brake_a=300, speed_mpm=18)]
_, out = rules(r, "SC")
check("SC một mẫu 18 < 20 → không báo brake_jump", not has(out, "brake_jump"), out)
r = splice_rows() + [row(9.0, brake_a=2000, speed_mpm=16), row(9.125, brake_a=300, speed_mpm=16)]
_, out = rules(r, "MB")
check("MB tốc độ 16 ≥ 15 → có báo brake_jump", bool(has(out, "brake_jump")), out)
r = splice_rows() + [row(9.0, torque_ao=500, speed_mpm=8), row(9.125, torque_ao=1500, speed_mpm=8)]
_, out = rules(r, "MB")
check("MB torque_jump tốc độ 8 < 15 → không báo", not has(out, "torque_jump"), out)
r = splice_rows() + [row(9.0, torque_ao=500), row(9.125, torque_ao=1500)]
_, out = rules(r, "MB")
check("MB torque_jump tốc độ 120 → có báo", bool(has(out, "torque_jump")), out)

print("== 4. speed_limit_zero chỉ khi tốc độ ≥ ao_zero_speed")
r = splice_rows() + [row(13.0, speed_ao=1100, speed_mpm=18), row(13.125, speed_ao=0, speed_mpm=3)]
_, out = rules(r, "GM")
check("GM 104: tốc độ 3 < 5 → không báo", not has(out, "speed_limit_zero"), out)
r = splice_rows() + [row(13.0, speed_ao=1100, speed_mpm=60), row(13.125, speed_ao=0, speed_mpm=50)]
_, out = rules(r, "GM")
check("GM tốc độ 50 → có báo", bool(has(out, "speed_limit_zero")), out)
r = splice_rows() + [row(13.0, speed_ao=1100, speed_mpm=9), row(13.125, speed_ao=0, speed_mpm=8)]
_, out = rules(r, "MC")
check("MC tốc độ 8 < 10 → không báo", not has(out, "speed_limit_zero"), out)
r = splice_rows() + [row(13.0, speed_ao=1100, speed_mpm=60, at_left=True),
                     row(13.125, speed_ao=0, speed_mpm=50, at_left=True)]
_, out = rules(r, "SC")
check("cữ trái (X6) → không báo speed_limit_zero", not has(out, "speed_limit_zero"), out)

print("== 5. grade: idle (nối khi máy đứng) vs stopped")


def rep(speeds_pre: float, speeds_post, pc_verdict: str, anomalies=None):
    real = [row(t, speed_mpm=speeds_pre if t <= 0 else speeds_post(t)) for t in range(-10, 41)]
    return {"event": {"id": 1, "machine": "GM", "ts_dt": T0, "kind": "splice"}, "real": real,
            "anomalies": anomalies or [], "post_check": {"verdict": pc_verdict, "speed_at_30s": speeds_post(30)}}


g = checks.grade(rep(0.0, lambda t: 0.0, "ok_zero"), 10, 40)
check("tốc độ 0 trước X10 → idle", g["verdict"] == "idle", g)
g = checks.grade(rep(0.0, lambda t: 0.0, "ok_zero", [{"rule": "pid_reset", "level": "serious"}]), 10, 40)
check("idle thắng cả khi có điểm serious (vẫn giữ rules)", g["verdict"] == "idle" and "pid_reset" in g["rules"], g)
g = checks.grade(rep(120.0, lambda t: 0.0 if t >= 10 else 120.0, "ok_zero"), 10, 40)
check("đang chạy 120 → về 0 sau 10 s → stopped", g["verdict"] == "stopped", g)
g = checks.grade(rep(4.0, lambda t: 0.0, "ok_zero"), 10, 40)
check("tốc độ 4 ≤ 5 trước X10 → idle", g["verdict"] == "idle", g)
g = checks.grade(rep(6.0, lambda t: 0.0, "ok_zero"), 10, 40)
check("tốc độ 6 > 5 trước X10 → stopped", g["verdict"] == "stopped", g)
g = checks.grade(rep(0.0, lambda t: 0.0, "gap"), 10, 40)
check("no_data ưu tiên hơn idle", g["verdict"] == "no_data", g)
g = checks.grade(rep(120.0, lambda t: 120.0, "still_running", [{"rule": "pid_reset", "level": "warning"}]), 10, 40)
check("đang chạy + chỉ warning → warning", g["verdict"] == "warning", g)
check("VERDICTS có idle", "idle" in checks.VERDICTS)

print(f"\nKẾT QUẢ: {PASSES} đạt, {len(FAILS)} lỗi")
sys.exit(1 if FAILS else 0)
