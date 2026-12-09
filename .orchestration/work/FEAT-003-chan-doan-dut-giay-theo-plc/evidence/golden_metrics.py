"""Bản 2 (sau plan_review r1). Tính chỉ số chẩn đoán (định nghĩa theo plan FEAT-003 §4.2) trên dữ liệu thật đã ghi. Chỉ đọc API."""
import json, sys, urllib.request
from datetime import datetime
base = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
s16 = lambda v: v - 65536 if v is not None and v > 32767 else v
for eid in (44, 45, 46, 47, 49, 50, 51):
    w = json.load(urllib.request.urlopen(f"{base}/api/events/{eid}/window?pre=10&post=40"))
    t0 = datetime.fromisoformat(w["event"]["ts"]); P = w["points"]
    for p in P: p["t"] = (datetime.fromisoformat(p["ts"]) - t0).total_seconds(); p["brake_a"] = s16(p["brake_a"])
    on = [p["t"] for p in P if p["brake_a"] == 4096 and p["speed_mpm"] >= 20]
    s_on, s_off = (min(on), max(on)) if on else (None, None)
    after = [p for p in P if s_off is not None and p["t"] > s_off]
    def longest(cond, rows):
        best = 0.0; start = None
        for p in rows:
            if cond(p):
                start = p["t"] if start is None else start; best = max(best, p["t"] - start)
            else: start = None
        return best
    run = lambda p: p["speed_mpm"] >= 20
    floor = longest(lambda p: run(p) and p["out_vl"] <= 100, after)
    cap = longest(lambda p: run(p) and p["out_vl"] >= 1800, P)
    band = 0; inb = False
    for p in after:
        b = 1500 < p["dancer_pos"] < 2000; band += b and not inb; inb = b
    d40 = P[-1]["diameter_mm"]
    conv = next((p["t"] - s_off for p in after if abs(p["diameter_mm"] - d40) <= 0.1 * d40), None) if P[-1]["speed_mpm"] >= 20 else None
    neg = sum(1 for p in P if p["out_vl"] < 0 or p["brake_a"] < 0)
    mn = min(P, key=lambda p: p["dancer_pos"])
    print(f"#{eid} n={len(P)} S10=[{s_on},{s_off}] floor_s={floor:.1f} cap_s={cap:.1f} band={band} "
          f"dia40={d40:.0f} dia_conv_s={conv} neg_n={neg} min_dancer={mn['dancer_pos']:.0f}@{mn['t']:.1f}s")
