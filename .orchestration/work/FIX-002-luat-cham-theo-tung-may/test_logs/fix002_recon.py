"""FIX-002 · bảng đối chiếu trước/sau — CHỈ ĐỌC DB thật, không ghi gì.

Chấm lại (trong bộ nhớ) mọi lần nối X10 đã có dòng `splice_checks` bằng CODE MỚI
(`api.event_report` + `checks.grade`, đúng đường đi của luồng chấm), so với verdict/rules
đang lưu (chấm bằng luật cũ g4.2 của backend đang chạy).

Chạy:  PYTHONPATH=backend .venv/Scripts/python.exe .orchestration/work/FIX-002-luat-cham-theo-tung-may/test_logs/fix002_recon.py
"""
from __future__ import annotations

import collections
import json
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import select

from app import api, checks
from app.db import Session
from app.models import Event, splice_checks
from app.tags import parse_config

ROOT = Path(__file__).resolve().parents[4]
CFG = parse_config(json.loads((ROOT / "config" / "tags.json").read_text(encoding="utf-8")))


class FakeHub:
    """Đủ cho api._thr / api._save_period_s: ngưỡng theo máy lấy từ tags.json mới."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.machines = {c: SimpleNamespace(code=c, spec=s) for c, s in cfg.machines.items()}

    def get(self, code):
        return self.machines.get(code)


api.collector = FakeHub(CFG)  # chỉ trong tiến trình này; KHÔNG đụng backend đang chạy

with Session() as s:
    rows = s.execute(
        select(Event.id, Event.machine, Event.ts, splice_checks.c.verdict, splice_checks.c.rules,
               splice_checks.c.rules_ver)
        .join(splice_checks, splice_checks.c.event_id == Event.id)
        .where(checks.auto_splice())
        .order_by(Event.ts)).all()

before = collections.Counter()
after = collections.Counter()
changed = []
errors = []
for r in rows:
    try:
        rep = api.event_report(r.id, api.CHECK_PRE_S, api.CHECK_POST_S, db_only=True)
        g = checks.grade(rep, api.CHECK_PRE_S, api.CHECK_POST_S)
    except Exception as exc:  # noqa: BLE001 — chỉ báo, không dừng
        errors.append((r.id, r.machine, repr(exc)[:120]))
        continue
    before[(r.machine, r.verdict)] += 1
    after[(r.machine, g["verdict"])] += 1
    old_rules = set(x for x in (r.rules or "").split(",") if x)
    new_rules = set(x for x in g["rules"].split(",") if x)
    if r.verdict != g["verdict"] or old_rules != new_rules:
        lv = {a["rule"]: a["level"] for a in rep["anomalies"]}
        changed.append((r.machine, r.id, r.ts, r.verdict, g["verdict"], sorted(old_rules - new_rules),
                        sorted(new_rules - old_rules), {k: lv[k] for k in new_rules if k in lv}))

VS = ["normal", "warning", "abnormal", "stopped", "idle", "no_data"]
print(f"Số lần nối X10 có dòng chấm: {len(rows)} · lỗi chấm lại: {len(errors)}")
print("\nBẢNG ĐỐI CHIẾU (trước g4.2 → sau g5.0)")
print("máy | " + " | ".join(f"{v:>14}" for v in VS))
for m in ["GM", "SB", "MB", "SC", "MC"]:
    cells = [f"{before[(m, v)]:>5} → {after[(m, v)]:<5}" for v in VS]
    print(f"{m}  | " + " | ".join(f"{c:>14}" for c in cells))
print(f"\nCÁC LẦN NỐI ĐỔI KẾT QUẢ / ĐỔI LUẬT: {len(changed)}")
for m, i, ts, ov, nv, rm, add, lv in changed:
    flag = "" if ov == nv else "  ← ĐỔI VERDICT"
    print(f"  {m} #{i:<4} {ts:%d/%m %H:%M:%S}  {ov:>9} → {nv:<9} bỏ {rm} thêm {add} mức {lv}{flag}")
for e in errors:
    print("  LỖI", e)
