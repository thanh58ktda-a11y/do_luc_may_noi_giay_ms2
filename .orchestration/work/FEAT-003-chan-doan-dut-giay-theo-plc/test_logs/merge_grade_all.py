"""Chấm lại mọi sự kiện nối trên DB THẬT (CHỈ ĐỌC) bằng code ở PYTHONPATH; in JSON ra stdout.
Chỉ SELECT. Cột FEAT-003 chưa có trên DB thật → chọn đúng các cột đang có."""
import json, os, sys
from collections import Counter
from dotenv import dotenv_values
for k, v in dotenv_values("D:/May_Noi_GIAY_MS2/.env").items():
    if v is not None and k not in os.environ:
        os.environ[k] = v
from sqlalchemy import select, text
from app import api, checks, analysis
from app.db import Session
from app.models import Event, from_db_row
from app.tags import load_config

assert Session().bind.url.database == "paper_tension"
cfg = load_config()
THR = {c: m.thresholds for c, m in cfg.machines.items()}
api._thr = lambda code: THR.get(str(code).upper(), cfg.thresholds)

with Session() as s:
    have = {t: {r[0] for r in s.execute(text(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = :t"), {"t": t})}
        for t in ("samples2", "splice_samples")}

def _db_rows(session, table, machine, start, end):
    cols = [c for c in table.c if c.name in have[table.name]]
    q = (select(*cols).where(table.c.machine == machine, table.c.ts >= start, table.c.ts <= end).order_by(table.c.ts))
    return [from_db_row(r) for r in session.execute(q)]
api._db_rows = _db_rows

with Session() as s:
    evs = [(e.id, e.machine, e.kind, e.note) for e in s.execute(
        select(Event).where(Event.kind.in_(("splice", "break"))).order_by(Event.id)).scalars()]
out = {"rules_ver": analysis.RULES_VER, "events": {}}
for eid, mc, kind, note in evs:
    try:
        rep = api.event_report(eid, api.CHECK_PRE_S, api.CHECK_POST_S, db_only=True)
    except Exception as exc:  # noqa: BLE001
        out["events"][eid] = {"machine": mc, "error": str(exc)[:120]}
        continue
    g = checks.grade(rep, api.CHECK_PRE_S, api.CHECK_POST_S)
    auto = kind == "splice" and (note or "").startswith(analysis.AUTO_NOTE_PREFIX)
    out["events"][eid] = {"machine": mc, "ts": rep["event"]["ts"] if "ts" in rep["event"] else None,
                          "status": g["verdict"] if auto else "manual",
                          "rules": g["rules"], "an": sorted(f"{a['rule']}:{a['level']}" for a in rep["anomalies"])}
json.dump(out, sys.stdout, ensure_ascii=False, default=str)
