"""FEAT-003 GĐ B — golden test theo bảng đối chiếu plan.md §8 (ca 1–15, 19).

Chạy từ worktree FEAT-003 (DB lấy từ .env thư mục chính; DB thật CHỈ SELECT):
    cd D:/May_Noi_GIAY_MS2_feat003
    PYTHONPATH=backend D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe \
        D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-003-chan-doan-dut-giay-theo-plc/test_logs/feat003_gd_b_test.py

Ca 1–7: 7 lần nối thật (#44–#51, bỏ #48 bấm tay) đọc thẳng từ DB thật bằng SELECT (cùng cách ghép
splice_samples ∪ samples2 như API), so với số golden r2. Ca 8–15, 19: mẫu tổng hợp.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import dotenv_values

for k, v in dotenv_values(Path("D:/May_Noi_GIAY_MS2/.env")).items():
    if k.upper().startswith("DB_") and v is not None:
        os.environ[k.upper()] = v

import pymysql  # noqa: E402

from app.analysis import detect_anomalies, diagnose, is_real, scan_anomalies  # noqa: E402
from app.api import _merge  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.models import from_db_row, to_db_row  # noqa: E402
from app.tags import parse_config  # noqa: E402

FAILS: list[str] = []
sys.stdout.reconfigure(encoding="utf-8")


def check(name: str, cond: bool, detail: str = "") -> None:
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
    if not cond:
        FAILS.append(name)


cfg = parse_config(json.loads(Path("config/tags.json").read_text(encoding="utf-8")))
THR = cfg.machines["SC"].thresholds
s = get_settings()
conn = pymysql.connect(host=s.db_host, port=s.db_port, user=s.db_user, password=s.db_password,
                       database="paper_tension", charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor)


def load(event_id: int):
    with conn.cursor() as cur:  # CHỈ SELECT
        cur.execute("SELECT id, machine, ts, kind FROM events WHERE id = %s", (event_id,))
        ev = cur.fetchone()
        t0 = ev["ts"]
        a, b = t0 - timedelta(seconds=10), t0 + timedelta(seconds=41)
        rows = []
        for t in ("splice_samples", "samples2"):
            cur.execute(f"SELECT * FROM {t} WHERE machine = %s AND ts >= %s AND ts <= %s ORDER BY ts", (ev["machine"], a, b))
            rows.append([from_db_row(r) for r in cur.fetchall()])
    merged = [r for r in _merge(*rows) if a <= r["ts"] <= t0 + timedelta(seconds=40) and is_real(r)]
    return ev, merged


def v(d, k):
    return d["metrics"][k]["value"]


# ---------------------------------------------------------------- ca 1–7 (số thật, golden r2)
GOLD = {  # id: (pass_on, pass_off, floor, cap, band, dia40, conv, neg, min_dancer, t_min)
    44: (0.0, 1.0, 3.0, 0.0, 1, 1100, 19.0, 0, 1626, 5.0),
    45: (0.0, 2.0, 5.0, 0.0, 2, 1088, 10.0, 0, 1200, 6.0),
    46: (1.0, 2.0, 4.0, 0.0, 1, 1095, 1.0, 0, 1522, 6.0),
    47: (0.0, 2.0, 7.0, 0.0, 2, 986, 12.0, 0, 1126, 6.0),
    49: (0.0, 2.0, 4.0, 4.0, 2, 1077, 15.0, 3, 1409, 5.0),
    50: (-1.0, 1.0, 6.0, 0.0, 2, 855, 11.0, 0, 1101, 5.0),
    51: (1.0, 2.0, 3.0, 0.0, 2, 641, 2.0, 0, 1272, 5.0),
}
for i, (eid, g) in enumerate(GOLD.items(), 1):
    ev, rows = load(eid)
    d = diagnose(rows, ev["ts"], THR, ev["machine"])
    got = (v(d, "pass_on"), v(d, "pass_off"), v(d, "floor_s"), v(d, "cap_s"), v(d, "band_entries"), v(d, "dia_40"),
           v(d, "dia_conv_s"), v(d, "neg_n"), v(d, "min_dancer"), v(d, "t_min_dancer"))
    ok = all(abs(float(a) - float(b)) < 1e-6 for a, b in zip(got, g))
    an = d["anomalies"]
    serious = [a for a in an if a["level"] == "serious"]
    floor_info = [a for a in an if a["rule"] == "brake_floor"]
    cond = ok and not serious and len(floor_info) == 1 and floor_info[0]["level"] == "info"
    cond = cond and d["metrics"]["side_before"]["reason"] == "no_xbits" and d["metrics"]["pass_on"]["source"] == "brake_4096"
    cond = cond and d["skipped"] == {"pid_reset": "no_err_ki"}
    if eid == 49:
        cap = [a for a in an if a["rule"] == "brake_cap"]
        neg = [a for a in an if a["rule"] == "neg_cmd"]
        cond = cond and len(cap) == 1 and cap[0]["level"] == "warning" and "+16…+20" in cap[0]["text"]  # số thật: R554 ≥ 1800 từ +16,0 tới +20,0 s (plan §8 ghi +15…+19 là lệch 1 s)
        cond = cond and len(neg) == 1 and "−" not in neg[0]["text"] and "-205" in neg[0]["text"] and "ĐK 215" in neg[0]["text"]
        old = detect_anomalies(rows, THR, splice_at=ev["ts"])
        cond = cond and not any(a["rule"].startswith("brake_sat") for a in old)
        extra = f" cap={[a['text'] for a in cap]} neg={[a['text'] for a in neg]}"
    else:
        cond = cond and not [a for a in an if a["rule"] in ("brake_cap", "neg_cmd")]
        extra = ""
    check(f"ca {i} (#{eid}) chỉ số + luật đúng golden", cond,
          f"got={got} gold={g} serious={len(serious)} floor={[a['level'] for a in floor_info]}{extra}")

# ca 12: /scan #49 20:56:20–20:58:40 (mẫu cũ, thiếu err/ki_off) → 0 serious, reason no_err_ki
with conn.cursor() as cur:
    cur.execute("SELECT machine, ts FROM events WHERE id = 49")
    e49 = cur.fetchone()
    a, b = e49["ts"].replace(hour=20, minute=56, second=20), e49["ts"].replace(hour=20, minute=58, second=40)
    rows = []
    for t in ("splice_samples", "samples2"):
        cur.execute(f"SELECT * FROM {t} WHERE machine = %s AND ts >= %s AND ts <= %s ORDER BY ts", (e49["machine"], a, b))
        rows.append([from_db_row(r) for r in cur.fetchall()])
sc = scan_anomalies([r for r in _merge(*rows) if is_real(r)], THR, [], machine="SC")
pid_old = [r for r in _merge(*rows) if r.get("pid_out") is not None]
dropped = any(p1["pid_out"] > 400 and p2["pid_out"] < 100 for p1, p2 in zip(pid_old, pid_old[1:]))
check("ca 12 /scan #49 20:56:20–20:58:40: 0 serious, pid_reset bỏ qua (no_err_ki)",
      not [x for x in sc["anomalies"] if x["level"] == "serious"] and sc["skipped"].get("pid_reset") == "no_err_ki"
      and dropped, f"{len(pid_old)} mẫu, có cú tụt PID cũ = {dropped}, {[(x['rule'], x['level']) for x in sc['anomalies']]}")
# B15 (DB3-01, số thật): #130 GM — R554 lên 1823 → 2000, chỉ nằm ở 2000 khoảng 1,6 s. Với mức trần của GM (2000)
# thì không còn brake_cap; với mức SC (1800) thì vẫn báo như trước (chứng minh khác biệt đến từ mức theo máy).
ev, rows = load(130)
thr_gm = cfg.machines[ev["machine"]].thresholds
d_gm = diagnose(rows, ev["ts"], thr_gm, ev["machine"])
d_sc = diagnose(rows, ev["ts"], THR, ev["machine"])
cap_gm = [a for a in d_gm["anomalies"] if a["rule"] == "brake_cap"]
cap_sc = [a for a in d_sc["anomalies"] if a["rule"] == "brake_cap"]
check("B15 (DB3-01) #130 GM: mức trần 2000 → 0 brake_cap, cap_s < 3 s; mức 1800 → 1 brake_cap",
      ev["machine"] == "GM" and not cap_gm and v(d_gm, "cap_s") < 3.0 and d_gm["metrics"]["cap_s"]["level"] == 2000.0
      and len(cap_sc) == 1, f"máy={ev['machine']} cap_s GM={v(d_gm, 'cap_s')} SC={v(d_sc, 'cap_s')} "
      f"{[a['text'] for a in cap_sc]}")
# B16 (DB4-01, số thật): MB 09:25–09:45 09/12 — sàn MB 20: còn 2 brake_floor "≤ 20" (09:33:22, 09:33:43);
# đoạn 09:33:28 (giá trị 21–100, PLC MB không kẹp) không còn bị báo như với sàn 100 (3 cảnh báo).
with conn.cursor() as cur:
    cur.execute("SELECT * FROM samples2 WHERE machine = 'MB' AND ts >= %s AND ts <= %s ORDER BY ts",
                (datetime(2026, 12, 9, 9, 25), datetime(2026, 12, 9, 9, 45)))
    rows = [r for r in (from_db_row(x) for x in cur.fetchall()) if is_real(r)]
thr_mb = cfg.machines["MB"].thresholds
fl_new = [x for x in scan_anomalies(rows, thr_mb, [], machine="MB")["anomalies"] if x["rule"] == "brake_floor"]
fl_old = [x for x in scan_anomalies(rows, {**thr_mb, "brake_floor_level": 100.0}, [], machine="MB")["anomalies"]
          if x["rule"] == "brake_floor"]
check("B16 (DB4-01) MB 09:25–09:45: sàn 20 → 2 brake_floor '≤ 20' (09:33:22, 09:33:43); sàn 100 → 3",
      [x["ts"][11:19] for x in fl_new] == ["09:33:22", "09:33:43"] and all("≤ 20 " in x["text"] for x in fl_new)
      and len(fl_old) == 3, str([(x["ts"], x["text"]) for x in fl_new + fl_old]))
conn.close()

# ---------------------------------------------------------------- ca 8–11, 13–15, 19 (mẫu tổng hợp)
T0 = datetime(2026, 12, 9, 10, 0, 0)


def mk(n, hz=8.0, **base):
    """n mẫu liên tiếp nhịp hz, mỗi mẫu là dict base (giá trị có thể là hàm của chỉ số i)."""
    out = []
    for i in range(n):
        ts = T0 + timedelta(seconds=i / hz)
        r = {"ts": ts, "ok": True, "sim": False}
        for k, val in base.items():
            r[k] = val(i) if callable(val) else val
        out.append(r)
    return out


NEW = dict(m0_ok=True, m5_stop=False, m50_zero=False, m100_side=False, m1020=False, m1021=False, m1022=False,
           run=True, xbits=0, ybits=0)
# ca 8: máy dừng, R554 cao 200 s
rows = mk(200, hz=1, speed_mpm=0.0, out_vl=1925.0, brake_a=550.0, dancer_pos=2900.0, **{**NEW, "run": False})
sc = scan_anomalies(rows, THR)
check("ca 8 máy dừng, R554 1925 liền 200 s: 0 brake_cap, 0 brake_floor",
      not [x for x in sc["anomalies"] if x["rule"] in ("brake_cap", "brake_floor")], str(sc["anomalies"][:2]))
# ca 9: |err| < 20 → R518 = 0, R528 600 → 1: hợp lệ (R528 khớp R528 tính)
rows = mk(80, speed_mpm=150.0, dancer_pos=2910.0, err=10.0, kp=500.0, ki_off=0.0, p_ratio=50.0, out_vl=600.0,
          pid_out=lambda i: 600.0 if i < 40 else 25.0, **NEW)
for r in rows[:40]:
    r.update(err=240.0)  # 240·500/100 = 1200 → ·50/100 = 600
sc = scan_anomalies(rows, THR, machine="SC")
check("ca 9 pid_reset hợp lệ (|err| < 20): 0 cảnh báo", not [x for x in sc["anomalies"] if x["rule"] == "pid_reset"],
      str([x["text"] for x in sc["anomalies"]]))
# ca 10: xe con đi vào dải 2100 → 1900, R528 600 → 0 trong 1 s
rows = mk(80, speed_mpm=150.0, dancer_pos=lambda i: 2100.0 if i < 40 else 1900.0, err=240.0, kp=500.0,
          ki_off=0.0, p_ratio=50.0, pid_out=lambda i: 600.0 if i < 40 or i >= 48 else 0.0, out_vl=600.0, **NEW)
for r in rows[40:]:
    r.update(err=40.0)
for r in rows[48:]:
    r.update(pid_out=100.0)  # 40·500/100 = 200 → ·50/100 = 100
sc = scan_anomalies(rows, THR, machine="SC")
check("ca 10 pid_reset hợp lệ khi vào dải 1500–2000: 0 cảnh báo",
      not [x for x in sc["anomalies"] if x["rule"] == "pid_reset"], str([x["text"] for x in sc["anomalies"]]))
# ca 11: pid_reset thật — xe con 2500, err 300, kp 500, ki 0, p_ratio 50 → tính 750; đọc 0
rows = mk(40, speed_mpm=150.0, dancer_pos=2500.0, err=300.0, kp=500.0, ki_off=0.0, p_ratio=50.0,
          pid_out=lambda i: 750.0 if i < 20 else 0.0, out_vl=900.0, **NEW)
sc = scan_anomalies(rows, THR, machine="SC")
pr = [x for x in sc["anomalies"] if x["rule"] == "pid_reset"]
check("ca 11 pid_reset thật (tính 750, đọc 0): 1 serious", len(pr) == 1 and pr[0]["level"] == "serious",
      str([x["text"] for x in pr]))
sc = scan_anomalies(rows, THR, machine="GM")
check("B3 (DB1-01) cùng số liệu ở GM (chương trình chưa đối chiếu): 0 pid_reset, skipped plc_program_unverified",
      not [x for x in sc["anomalies"] if x["rule"] == "pid_reset"] and sc["skipped"].get("pid_reset") == "plc_program_unverified")
an = detect_anomalies(rows, THR, machine="MB")
check("B4 (DB1-01) tab Bất thường (detect_anomalies) máy MB: 0 pid_reset", not [x for x in an if x["rule"] == "pid_reset"])
# M5 lên → PLC xoá R528 1 s: không báo trong 1,2 s; sau đó R528 vẫn 0 → báo
rows = mk(60, speed_mpm=150.0, dancer_pos=2500.0, err=300.0, kp=500.0, ki_off=0.0, p_ratio=50.0,
          pid_out=lambda i: 750.0 if i < 20 or i >= 28 else 0.0, out_vl=900.0, **NEW)
for i, r in enumerate(rows):
    r["m5_stop"] = 20 <= i < 24
sc = scan_anomalies(rows, THR, machine="SC")
check("B5 sườn M5 → R528 = 0 trong 1 s: không báo pid_reset", not [x for x in sc["anomalies"] if x["rule"] == "pid_reset"],
      str([x["text"] for x in sc["anomalies"]]))
# ca 13: nối ở tốc độ < 20 (8 Hz): pass_on = sườn X10, pass_off = +2 s; không brake_jump
rows = mk(400, speed_mpm=15.0, dancer_pos=2900.0, out_vl=600.0, brake_a=lambda i: 400.0 if i < 80 else 2500.0,
          splice_sig=lambda i: 80 <= i < 84, **NEW)
d = diagnose(rows, T0 + timedelta(seconds=10), THR, "SC")
an = detect_anomalies(rows, THR, splice_at=T0 + timedelta(seconds=10))
check("ca 13 nối < 20 m/phút: Pass theo sườn X10 [0, 2] s, không brake_jump",
      v(d, "pass_on") == 0.0 and v(d, "pass_off") == 2.0 and d["metrics"]["pass_on"]["source"] == "x10"
      and not [x for x in an if x["rule"] == "brake_jump"], f"{v(d, 'pass_on')}, {v(d, 'pass_off')}, {[x['rule'] for x in an]}")
# ca 13b: tốc độ 150, bước nhảy phanh A trong cửa sổ thiết kế → không báo; ngoài cửa sổ → brake_jump
rows = mk(400, speed_mpm=150.0, dancer_pos=2900.0, out_vl=600.0,
          brake_a=lambda i: 2500.0 if 90 <= i < 300 else 400.0, splice_sig=lambda i: 80 <= i < 84, **NEW)
an = detect_anomalies(rows, THR, splice_at=T0 + timedelta(seconds=10), machine="SC")
bj = [x for x in an if x["rule"] == "brake_jump"]
check("ca 13b tốc độ 150: nhảy trong cửa sổ Pass không báo, nhảy ngoài cửa sổ (+27,5 s) báo 1 brake_jump",
      len(bj) == 1 and bj[0]["ts"].startswith("2026-12-09T10:00:37.5"), str([(x["ts"], x["text"]) for x in bj]))
# fallback: không sườn X10, không 4096
rows = mk(400, speed_mpm=150.0, dancer_pos=2900.0, out_vl=600.0, brake_a=600.0, **NEW)
d = diagnose(rows, T0 + timedelta(seconds=10), THR, "SC")
check("B6 không có sườn X10 và 4096: Pass = fallback [−1, +4,5] s", d["metrics"]["pass_on"]["source"] == "fallback"
      and v(d, "pass_on") == -1.0 and v(d, "pass_off") == 4.5 and d["metrics"]["pass_on"]["reason"] == "fallback")
# X11 đổi 5 s sau Pass → không doi_ben_cham
rows = mk(400, speed_mpm=150.0, dancer_pos=2900.0, out_vl=600.0, brake_a=600.0, splice_sig=lambda i: 80 <= i < 84, **NEW)
for i, r in enumerate(rows):
    r["xbits"] = ((1 << 11) if i >= 120 else 0) | ((1 << 10) if 80 <= i < 84 else 0)
d = diagnose(rows, T0 + timedelta(seconds=10), THR, "SC")
check("B7 X11 đổi 5 s sau Pass: side_change_s = 5, không doi_ben_cham",
      v(d, "side_change_s") == 5.0 and not [x for x in d["anomalies"] if x["rule"] == "doi_ben_cham"], str(v(d, "side_change_s")))
d = diagnose(rows, T0 + timedelta(seconds=10), THR, "MB")
check("B8 máy MB: side_* có reason plc_program_unverified", d["metrics"]["side_before"]["reason"] == "plc_program_unverified")
# brake_cap (DB1-02): kho đầy (xe con 3090 > SV 2900) không báo; xe con 2500 (< SV) báo
rows = mk(80, speed_mpm=150.0, dancer_pos=3090.0, sv=2900.0, out_vl=1850.0, brake_a=1850.0, **NEW)
sc1 = scan_anomalies(rows, THR, machine="SC")
# SV động (DB2-01): sau Pass R502 = R500 − 500 rồi tăng dần → xe con luôn > R502; luật vẫn phải báo theo mức cố định
rows = mk(80, speed_mpm=150.0, dancer_pos=2700.0, sv=lambda i: 2200.0 + 5 * i, out_vl=1850.0, brake_a=1850.0, **NEW)
sc2 = scan_anomalies(rows, THR, machine="SC")
check("B9 brake_cap: kho đầy (xe con 3090) không báo; xe con 2700 < 2900 báo 1 dù R502 (SV động) thấp hơn xe con",
      not [x for x in sc1["anomalies"] if x["rule"] == "brake_cap"] and len([x for x in sc2["anomalies"] if x["rule"] == "brake_cap"]) == 1)
# neg_cmd (DB1-05): brake_a âm 1 mẫu đơn lẻ không báo; out_vl âm báo; ĐK 300 không ghi "khe 200–250"
rows = mk(40, speed_mpm=150.0, dancer_pos=2500.0, out_vl=100.0, brake_a=lambda i: -12.0 if i == 10 else 100.0,
          diameter_mm=300.0, **NEW)
sc1 = scan_anomalies(rows, THR, machine="SC")
rows = mk(40, speed_mpm=150.0, dancer_pos=2500.0, out_vl=lambda i: -50.0 if 10 <= i < 13 else 100.0, brake_a=100.0,
          diameter_mm=300.0, **NEW)
sc2 = scan_anomalies(rows, THR, machine="SC")
n2 = [x for x in sc2["anomalies"] if x["rule"] == "neg_cmd"]
check("B10 neg_cmd: brake_a âm 1 mẫu không báo; out_vl âm báo 1, ĐK 300 không ghi khe 200–250",
      not [x for x in sc1["anomalies"] if x["rule"] == "neg_cmd"] and len(n2) == 1 and "200–250" not in n2[0]["text"],
      str([x["text"] for x in n2]))
# định dạng mốc trước nối (DB1-04) + cắt đoạn ở khe dữ liệu (DB1-07)
rows = mk(400, speed_mpm=150.0, dancer_pos=2500.0, out_vl=lambda i: 1850.0 if i < 72 else 600.0, brake_a=600.0,
          splice_sig=lambda i: 80 <= i < 84, **NEW)
an = scan_anomalies(rows, THR, machine="SC")["anomalies"]
cap = [x for x in an if x["rule"] == "brake_cap"]
check("B11 đoạn trước nối ghi (−10…−1 s), không có '+-'", len(cap) == 1 and "+-" not in cap[0]["text"]
      and "(-10…-1 s)" in cap[0]["text"], str([x["text"] for x in cap]))
rows = mk(20, hz=1, speed_mpm=150.0, dancer_pos=2500.0, out_vl=1850.0, brake_a=1850.0, **NEW)
for r in rows[10:]:
    r["ts"] += timedelta(seconds=60)
cap = [x for x in scan_anomalies(rows, THR, machine="SC")["anomalies"] if x["rule"] == "brake_cap"]
check("B12 khe dữ liệu 60 s cắt đoạn kẹp trần (2 đoạn 9 s, không phải 79 s)",
      len(cap) == 2 and all("9.0 s" in x["text"] for x in cap), str([x["text"] for x in cap]))
# B13 (DB3-01): mức kẹp theo máy trong cấu hình
lv = {c: (m.thresholds["brake_floor_level"], m.thresholds["brake_cap_level"]) for c, m in cfg.machines.items()}
check("B13 mức kẹp theo máy: SC/SB (100, 1800); GM (70, 2000); MB (20, 2000); MC (100, 2000)",
      lv == {"SC": (100.0, 1800.0), "SB": (100.0, 1800.0), "GM": (70.0, 2000.0), "MB": (20.0, 2000.0),
             "MC": (100.0, 2000.0)}, str(lv))
# B13c (DB4-02): máy không còn trong cấu hình / chưa có collector → _thr vẫn lấy mặc định theo máy
import app.api as api_mod  # noqa: E402
_saved = api_mod.collector
api_mod.collector = None
t_mb, t_sc = api_mod._thr("MB"), api_mod._thr("SC")
api_mod.collector = _saved
check("B13c _thr khi không có collector: MB (20, 2000), SC (100, 1800)",
      (t_mb["brake_floor_level"], t_mb["brake_cap_level"]) == (20.0, 2000.0)
      and (t_sc["brake_floor_level"], t_sc["brake_cap_level"]) == (100.0, 1800.0))
thr_ovr = parse_config({**json.loads(Path("config/tags.json").read_text(encoding="utf-8")),
                        "machines": [{**m, "thresholds": {"brake_cap_level": 1900}} if m["code"] == "MC" else m
                                     for m in json.loads(Path("config/tags.json").read_text(encoding="utf-8"))["machines"]]})
check("B13b ngưỡng của máy trong tags.json đè mặc định theo máy (MC 1900)",
      thr_ovr.machines["MC"].thresholds["brake_cap_level"] == 1900.0)
# B14 (DB3-01): R554 1850 liền 10 s (xe con 2700): SC báo kẹp trần ≥ 1800; GM không báo; R554 2000 → GM báo "≥ 2000"
THR_GM = cfg.machines["GM"].thresholds
rows = mk(80, speed_mpm=150.0, dancer_pos=2700.0, out_vl=1850.0, brake_a=1850.0, **NEW)
c_sc = [x for x in scan_anomalies(rows, THR, machine="SC")["anomalies"] if x["rule"] == "brake_cap"]
c_gm = [x for x in scan_anomalies(rows, THR_GM, machine="GM")["anomalies"] if x["rule"] == "brake_cap"]
rows = mk(80, speed_mpm=150.0, dancer_pos=2700.0, out_vl=2000.0, brake_a=2000.0, **NEW)
c_gm2 = [x for x in scan_anomalies(rows, THR_GM, machine="GM")["anomalies"] if x["rule"] == "brake_cap"]
check("B14 R554 1850: SC báo '≥ 1800', GM không báo; R554 2000: GM báo '≥ 2000'",
      len(c_sc) == 1 and "≥ 1800" in c_sc[0]["text"] and not c_gm and len(c_gm2) == 1 and "≥ 2000" in c_gm2[0]["text"],
      str([x["text"] for x in c_sc + c_gm + c_gm2]))
# ca 14: nối bằng X16, X11 = 1, không có X10 → diagnose qua sự kiện bấm tay: start_button = X16
rows = mk(400, speed_mpm=150.0, dancer_pos=2900.0, out_vl=600.0, brake_a=600.0, **NEW)
for i, r in enumerate(rows):
    r["xbits"] = (1 << 11) | ((1 << 16) if 80 <= i < 84 else 0)
d = diagnose(rows, T0 + timedelta(seconds=10), THR, "SC")
sc = scan_anomalies(rows, THR)
check("ca 14 nối bằng X16: start_button = X16, X11 trước = 1, /scan vẫn chạy, không tạo mốc nối X10",
      v(d, "start_button") == "X16" and v(d, "side_before") == 1 and sc["splices"] == [], f"{v(d, 'start_button')}")
# ca 15: X8 / M1021 bật 3 s quanh X10 → có trong ops; 0 serious; 0 dancer_mode
rows = mk(400, speed_mpm=150.0, dancer_pos=2900.0, out_vl=600.0, brake_a=lambda i: 4096.0 if 80 <= i < 96 else 600.0,
          splice_sig=lambda i: 80 <= i < 84, **NEW)
for i, r in enumerate(rows):
    on = 68 <= i < 92
    r["xbits"] = ((1 << 8) if on else 0) | ((1 << 10) if 80 <= i < 84 else 0)
    r["m1021"] = on
d = diagnose(rows, T0 + timedelta(seconds=10), THR, "SC")
an = d["anomalies"] + detect_anomalies(rows, THR, splice_at=T0 + timedelta(seconds=10))
sigs = {o["sig"] for o in d["ops"]}
check("ca 15 X8/M1021 quanh nối: có trong ops, 0 serious, 0 dancer_mode",
      {"X8", "M1021", "X10"} <= sigs and not [x for x in an if x["level"] == "serious" or x["rule"] == "dancer_mode"],
      f"ops={sorted(sigs)}, {[x['rule'] for x in an]}")
# ca 19: dòng spool bản cũ brake_a = 65331 → −205, không có brake_sat_A
r = from_db_row({**to_db_row("SC", {"ts": T0, "brake_a": 65331.0, "speed_mpm": 150.0}), "ts_est": 0})
an = detect_anomalies([r], THR)
check("ca 19 spool cũ 65331 → −205, không brake_sat_A", r["brake_a"] == -205 and not [x for x in an if x["rule"].startswith("brake_sat")])
# máy chưa đối chiếu chương trình PLC → có ghi chú
d = diagnose(rows, T0 + timedelta(seconds=10), THR, "MB")
check("B1 máy khác SC: program_verified = False + ghi chú", d["program_verified"] is False and d["notes"])
# phanh B không còn trong luật bão hoà
an = detect_anomalies(mk(5, speed_mpm=470.0, brake_b=8200.0, brake_a=600.0, dancer_pos=2900.0, **NEW), THR)
check("B2 phanh B 8200 (tốc độ cao) không báo bão hoà", not [x for x in an if x["rule"].startswith("brake_sat")])

print()
print("ĐẠT: 0 ca hỏng" if not FAILS else f"HỎNG {len(FAILS)} ca: {FAILS}")
sys.exit(1 if FAILS else 0)
