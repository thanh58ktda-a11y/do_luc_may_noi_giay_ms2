"""Đề xuất ngưỡng xe con theo từng máy (FEAT-002 GĐ4b) — CHỈ ĐỌC DB, không sửa tags.json.

    .venv\\Scripts\\python.exe backend\\tools\\suggest_thresholds.py            (7 ngày gần nhất)
    .venv\\Scripts\\python.exe backend\\tools\\suggest_thresholds.py --days 14 --min-n 30

Cách tính (plan_gd4.md §7b, anh Dũng chốt C5):
- Chỉ lần nối X10 (sự kiện tự động). "Nối thành công" = 30 s sau X10 máy vẫn chạy (> 5 m/phút),
  không dựa vào ngưỡng cũ (tránh vòng luẩn quẩn).
- Đáy xe con khi nối = min R500 trong [t0, t0 + 30 s] từ mẫu dày 8 Hz (splice_samples).
- Xe con lúc chạy thường = samples2 có M4 = 1, tốc độ > 20 m/phút, ngoài [t0 − 1, t0 + 30] mọi lần nối.
- Đề xuất dancer_splice_min = 90 % đáy thấp nhất của các lần nối thành công;
  dancer_min = 90 % phân vị 0,5 % xe con lúc chạy thường.
  Máy có < --min-n lần nối thành công: KHÔNG đề xuất, chỉ in số liệu.
"""

from __future__ import annotations

import argparse
import json
import sys
from bisect import bisect_left
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import and_, select  # noqa: E402

from app.analysis import AUTO_NOTE_PREFIX  # noqa: E402
from app.db import engine  # noqa: E402
from app.models import Event, samples2, splice_samples  # noqa: E402
from app.tags import load_config  # noqa: E402

RUN_BIT = 1 << 3  # bits: b3 = M4 (máy chạy)
RUN_MIN_SPEED = 20
STOP_SPEED = 5
MARGIN = 0.9


def pct(vals: list[float], p: float):
    if not vals:
        return None
    s = sorted(vals)
    k = max(0, min(len(s) - 1, int(round(p / 100 * (len(s) - 1)))))
    return s[k]


def machine_report(conn, code: str, thr: dict, since: datetime, until: datetime, min_n: int) -> dict:
    evs = conn.execute(select(Event.id, Event.ts).where(
        Event.machine == code, Event.kind == "splice", Event.note.like(AUTO_NOTE_PREFIX + "%"),
        Event.ts >= since, Event.ts <= until).order_by(Event.ts)).all()
    troughs_ok, troughs_stop = [], []
    for _, t0 in evs:
        trough = conn.execute(select(splice_samples.c.dancer_pos).where(
            splice_samples.c.machine == code, splice_samples.c.ts.between(t0, t0 + timedelta(seconds=30)))
        ).scalars().all()
        trough = [v for v in trough if v is not None]
        sp30 = conn.execute(select(samples2.c.speed_mpm).where(  # mất PLC quanh 30 s → bỏ lần nối này
            samples2.c.machine == code,
            samples2.c.ts.between(t0 + timedelta(seconds=30), t0 + timedelta(seconds=35)))
            .order_by(samples2.c.ts).limit(1)).scalar()
        if not trough or sp30 is None:
            continue
        (troughs_ok if sp30 > STOP_SPEED else troughs_stop).append(min(trough))
    # Xe con lúc chạy thường, ngoài các cửa sổ nối
    starts = [t0 for _, t0 in evs]
    run = []
    for ts, pos, speed, bits in conn.execute(select(
            samples2.c.ts, samples2.c.dancer_pos, samples2.c.speed_mpm, samples2.c.bits).where(
            and_(samples2.c.machine == code, samples2.c.ts >= since, samples2.c.ts <= until))):
        if pos is None or speed is None or speed <= RUN_MIN_SPEED or not (bits & RUN_BIT):
            continue
        i = bisect_left(starts, ts - timedelta(seconds=30))
        if i < len(starts) and starts[i] - timedelta(seconds=1) <= ts:
            continue  # trong [t0 − 1, t0 + 30] của một lần nối
        run.append(pos)
    n_ok = len(troughs_ok)
    enough = n_ok >= min_n
    sug_splice = round(min(troughs_ok) * MARGIN) if enough else None
    p05 = pct(run, 0.5)
    sug_min = round(p05 * MARGIN) if enough and p05 is not None else None
    cur_splice, cur_min = thr.get("dancer_splice_min"), thr.get("dancer_min")

    def below(vals, lim):
        return sum(1 for v in vals if lim is not None and v <= lim)

    return {
        "machine": code, "splices": len(evs), "ok": n_ok, "stopped": len(troughs_stop),
        "trough_ok": {"min": min(troughs_ok) if troughs_ok else None, "p5": pct(troughs_ok, 5),
                      "p10": pct(troughs_ok, 10), "median": pct(troughs_ok, 50)},
        "trough_stopped": sorted(troughs_stop)[:10],
        "run": {"n": len(run), "p0_5": p05, "p1": pct(run, 1), "p5": pct(run, 5), "median": pct(run, 50)},
        "current": {"dancer_splice_min": cur_splice, "dancer_min": cur_min},
        "suggest": {"dancer_splice_min": sug_splice, "dancer_min": sug_min} if enough else None,
        "note": "" if enough else f"chưa đủ {min_n} lần nối thành công — chưa đề xuất",
        "splices_flagged_now": below(troughs_ok + troughs_stop, cur_splice),
        "splices_flagged_suggest": below(troughs_ok + troughs_stop, sug_splice) if enough else None,
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--min-n", type=int, default=30)
    ap.add_argument("--machine", default="ALL")
    ap.add_argument("--json", action="store_true", help="in JSON thay vì bảng")
    a = ap.parse_args()
    cfg = load_config()
    until = datetime.now()
    since = until - timedelta(days=a.days)
    codes = list(cfg.machines) if a.machine.upper() == "ALL" else [a.machine.upper()]
    with engine.connect() as conn:
        reps = [machine_report(conn, c, cfg.machines[c].thresholds, since, until, a.min_n) for c in codes]
    if a.json:
        print(json.dumps(reps, ensure_ascii=False, indent=1, default=str))
        return 0
    print(f"Đề xuất ngưỡng xe con · {since:%d/%m %H:%M} → {until:%d/%m %H:%M} · cần ≥ {a.min_n} lần nối thành công\n")
    for r in reps:
        name = cfg.machines[r["machine"]].name
        t, run = r["trough_ok"], r["run"]
        print(f"== {r['machine']} {name}: {r['splices']} lần nối X10 · {r['ok']} thành công · {r['stopped']} máy dừng sau nối")
        print(f"   Đáy xe con khi nối (thành công): min {t['min']} · P5 {t['p5']} · P10 {t['p10']} · trung vị {t['median']}")
        if r["trough_stopped"]:
            print(f"   Đáy xe con các lần máy dừng sau nối: {r['trough_stopped']}")
        print(f"   Xe con lúc chạy thường ({run['n']} mẫu): P0,5 {run['p0_5']} · P1 {run['p1']} · P5 {run['p5']} · trung vị {run['median']}")
        cur = r["current"]
        if r["suggest"]:
            s = r["suggest"]
            print(f"   dancer_splice_min: hiện {cur['dancer_splice_min']} → đề xuất {s['dancer_splice_min']} "
                  f"(lần nối bị báo: {r['splices_flagged_now']} → {r['splices_flagged_suggest']})")
            print(f"   dancer_min       : hiện {cur['dancer_min']} → đề xuất {s['dancer_min']}")
        else:
            print(f"   {r['note']} (hiện: dancer_splice_min {cur['dancer_splice_min']}, dancer_min {cur['dancer_min']})")
        print()
    print("Công cụ chỉ đề xuất. Ngưỡng chỉ đổi khi anh Dũng duyệt và ghi vào config/tags.json (khởi động lại backend).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
