import json, urllib.request
from datetime import datetime
s16=lambda v: v-65536 if v is not None and v>32767 else v
for eid in (44,45,46,47,48,49,50):
    try: w=json.load(urllib.request.urlopen(f"http://localhost:8000/api/events/{eid}/window?pre=10&post=40"))
    except Exception as e: print(eid,"ERR",e); continue
    t0=datetime.fromisoformat(w["event"]["ts"]); P=w["points"]
    rel=lambda p:(datetime.fromisoformat(p["ts"])-t0).total_seconds()
    clamp=[rel(p) for p in P if s16(p["brake_a"])==4096]
    neg=[(rel(p),p["out_vl"],p["diameter_mm"]) for p in P if p["out_vl"] is not None and p["out_vl"]<0]
    # floor/cap saturation durations (out_vl<=100 or >=1800), contiguous
    def runs(cond):
        best=0;start=None;prev=None
        for p in P:
            t=rel(p)
            if cond(p):
                if start is None: start=t
                best=max(best,t-start)
            else: start=None
        return best
    floor=runs(lambda p: p["out_vl"] is not None and p["out_vl"]<=100 and rel(p)>0)
    cap=runs(lambda p: p["out_vl"] is not None and p["out_vl"]>=1800)
    band=0; inb=False
    for p in P:
        b = 1500<p["dancer_pos"]<2000 and rel(p)>0
        if b and not inb: band+=1
        inb=b
    pre_dia=[p["diameter_mm"] for p in P if rel(p)<-1]; post=[(round(rel(p)),p["diameter_mm"]) for p in P if rel(p)>=2]
    print(f"#{eid} {t0} n={len(P)} S10(brake=4096) t=[{min(clamp) if clamp else None}..{max(clamp) if clamp else None}] "
          f"neg={neg[:3]} floor_s={floor:.1f} cap_s={cap:.1f} band_entries={band} "
          f"dia_pre={pre_dia[-1] if pre_dia else None} dia_post_first={post[:1]} dia_+15={[d for t,d in post if t>=15][:1]} dia_+40={post[-1:]} "
          f"min_dancer={min(p['dancer_pos'] for p in P)} spd_end={P[-1]['speed_mpm']}")
