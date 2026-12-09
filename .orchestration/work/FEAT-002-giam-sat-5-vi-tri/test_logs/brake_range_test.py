"""Luật phanh vượt dải (R3904/R3905 không dấu).

1) Ca tổng hợp chép theo dữ liệu thật SC 08/12 20:53:52 (VL Out âm → R3904 = 65331).
2) So 105 sự kiện thật: luật mới (tính tại chỗ) với baseline lấy từ backend đang chạy
   (test_logs/baseline_brake/ev*.json). Chỉ được khác ở luật phanh của sự kiện có giá trị vượt dải.
Chạy:  PYTHONPATH=backend .venv/Scripts/python.exe <file>
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
from app import api  # noqa: E402
from app.analysis import detect_anomalies, evaluate  # noqa: E402
from app.tags import load_config  # noqa: E402

cfg = load_config()
THR = {code: m.thresholds for code, m in cfg.machines.items()}
api._thr = lambda code: THR.get(code, cfg.thresholds)
fails = []


def check(name, ok, info=""):
    print(("ĐẠT " if ok else "HỎNG"), name, info)
    if not ok:
        fails.append(name)


# 1) ca tổng hợp
t0 = datetime(2026, 12, 8, 20, 53, 47)
seq = [(20, 20), (20, 20), (65331, -205), (65341, -197), (65370, -168), (100, 100), (182, 182)]
rows = [{"ts": t0 + timedelta(seconds=4 + 0.5 * i), "brake_a": a, "out_vl": vl, "brake_b": 2500,
         "speed_mpm": 145, "dancer_pos": 1500} for i, (a, vl) in enumerate(seq)]
an = detect_anomalies(rows, THR["SC"], splice_at=t0)
rules = [a["rule"] for a in an]
check("T1 có brake_range_A", "brake_range_A" in rules, rules)
check("T1 không còn brake_sat_A", "brake_sat_A" not in rules)
check("T1 không còn brake_jump", "brake_jump" not in rules)
txt = next((a["text"] for a in an if a["rule"] == "brake_range_A"), "")
check("T1 lời báo nêu 65331 và VL Out -205", "65331" in txt and "-205" in txt, txt)
st = [x["code"] for x in evaluate(rows[2], THR["SC"])]
check("T2 trạng thái trực tiếp: brake_range_A, không brake_saturated",
      "brake_range_A" in st and "brake_saturated" not in st, st)
st = [x["code"] for x in evaluate({**rows[0], "brake_a": 4096}, THR["SC"])]
check("T3 phanh A = 4096 (kẹp khi nối) không bị coi là vượt dải", "brake_range_A" not in st, st)
st = [x["code"] for x in evaluate({**rows[0], "brake_b": 4781}, THR["SC"])]
check("T4 phanh B = 4781 (mức thật SC) không bị coi là vượt dải", "brake_range_B" not in st, st)

# 2) 105 sự kiện thật
base = Path(__file__).parent / "baseline_brake"
changed = {}
for f in sorted(base.glob("ev*.json")):
    old = json.loads(f.read_text(encoding="utf-8"))
    eid = old["event"]["id"]
    if eid in {69, 1, 2, 3, 4, 6, 11, 12, 13, 14, 15, 17, 18, 19, *range(21, 39)}:  # đã xoá (#69 C6, 31 mô phỏng)
        continue
    event, rows = api._load_event(eid, 10, 15)
    real, _, _ = api._split(event, rows, 15)
    new = api._anomalies(event, real)
    key = lambda a: (a["ts"][:19], a["rule"], a["level"])  # noqa: E731
    o = sorted(key(a) for a in old["anomalies"])
    n = sorted(key(a) for a in new)
    if o != n:
        changed[eid] = ([x for x in o if x not in n], [x for x in n if x not in o])
print(f"\nSự kiện so sánh: {len(list(base.glob('ev*.json')))} · khác baseline: {sorted(changed)}")
for eid, (gone, added) in changed.items():
    print(f"  #{eid} bỏ: {gone}\n       thêm: {added}")
only_brake = all(r.startswith("brake") for g, a in changed.values() for (_, r, _) in g + a)
check("T5 chỉ khác ở luật phanh", only_brake)
check("T6 chỉ sự kiện #49, #52 thay đổi", set(changed) == {49, 52}, sorted(changed))
check("T7 #49/#52 có brake_range_A, hết brake_sat_A/brake_jump",
      all(any(r == "brake_range_A" for (_, r, _) in changed[e][1])
          and not any(r in ("brake_sat_A", "brake_jump") for (_, r, _) in changed[e][1])
          for e in changed))

print("\nĐẠT:" if not fails else "\nHỎNG:", len(fails), "ca hỏng", fails)
sys.exit(1 if fails else 0)
