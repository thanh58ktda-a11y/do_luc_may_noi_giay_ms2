"""FEAT-003 GĐ B — kiểm thử 2 API mới trên DB THỬ `paper_tension_test` (đã chạy feat003_up).

    cd D:/May_Noi_GIAY_MS2_feat003
    PYTHONPATH=backend D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe \
        D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-003-chan-doan-dut-giay-theo-plc/test_logs/feat003_api_test.py

(1) chép samples2/splice_samples/events từ DB thật sang DB thử (DB thật chỉ SELECT), (2) feat003_up,
(3) gọi thẳng các hàm endpoint /api/events/{id}/diagnosis, /api/m/{code}/scan, /window, /anomalies
(venv không có httpx cho TestClient; không chạy thu thập, không đọc PLC), (4) feat003_down — DB thử về lại trạng thái FEAT-002.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

TEST_DB, REAL = "paper_tension_test", "paper_tension"
for k, v in dotenv_values(Path("D:/May_Noi_GIAY_MS2/.env")).items():
    if k.upper().startswith("DB_") and v is not None:
        os.environ[k.upper()] = v
os.environ["DB_NAME"] = TEST_DB
MIG = Path.cwd() / "backend" / "migrations"

import pymysql  # noqa: E402
from datetime import datetime  # noqa: E402

from fastapi import HTTPException  # noqa: E402

from app import api, db  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.tags import parse_config  # noqa: E402

FAILS: list[str] = []
sys.stdout.reconfigure(encoding="utf-8")


def check(name: str, cond: bool, detail: str = "") -> None:
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
    if not cond:
        FAILS.append(name)


def run_sql(name: str) -> int:
    r = subprocess.run([sys.executable, str(MIG / "run.py"), str(MIG / name), "--db", TEST_DB],
                       capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode


s = get_settings()
assert s.db_name == TEST_DB and db.engine.url.database == TEST_DB, "engine KHÔNG trỏ vào DB thử — dừng"
conn = pymysql.connect(host=s.db_host, port=s.db_port, user=s.db_user, password=s.db_password, charset="utf8mb4", autocommit=True)
with conn.cursor() as cur:
    cur.execute(f"DROP DATABASE IF EXISTS `{TEST_DB}`")
    cur.execute(f"CREATE DATABASE `{TEST_DB}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    for t in ("samples2", "splice_samples", "events"):
        cur.execute(f"CREATE TABLE `{TEST_DB}`.`{t}` LIKE `{REAL}`.`{t}`")
        cur.execute(f"INSERT INTO `{TEST_DB}`.`{t}` SELECT * FROM `{REAL}`.`{t}`")
    cur.execute(f"SELECT id FROM `{TEST_DB}`.events WHERE kind <> 'splice' ORDER BY id LIMIT 1")
    other = cur.fetchone()
conn.close()
check("A0 feat003_up trên DB thử", run_sql("feat003_up.sql") == 0)


class _M:
    def __init__(self, code, spec):
        self.code, self.spec = code, spec


class _Hub:
    def __init__(self, cfg):
        self.cfg = cfg
        self.machines = {c: _M(c, m) for c, m in cfg.machines.items()}

    def get(self, code):
        return self.machines.get((code or "").upper())


api.collector = _Hub(parse_config(json.loads(Path("config/tags.json").read_text(encoding="utf-8"))))


class _R:
    def __init__(self, code, body):
        self.status_code, self._b = code, body
        self.text = json.dumps(body, default=str, ensure_ascii=False)

    def json(self):
        return json.loads(self.text)


def call(fn, *a, **kw) -> _R:
    try:
        return _R(200, fn(*a, **kw))
    except HTTPException as exc:
        return _R(exc.status_code, {"detail": exc.detail})


D = datetime.fromisoformat


class cl:  # noqa: N801 — giả lập vài URL dùng trong test
    @staticmethod
    def get(url, params=None):
        params = params or {}
        parts = url.strip("/").split("/")
        if parts[1] == "events":
            eid = int(parts[2])
            if parts[3] == "diagnosis":
                return call(api.event_diagnosis, eid)
            fn = api.event_window if parts[3] == "window" else api.event_anomalies
            return call(fn, eid, pre=params.get("pre", 10), post=params.get("post", 15))
        return call(api.machine_scan, parts[2], start=D(params["from"]), end=D(params["to"]))
try:
    r = cl.get("/api/events/49/diagnosis")
    d = r.json()
    m = d.get("metrics", {})
    check("A1 /diagnosis #49: 200, số khớp golden (pass 0→2, cap 4, neg 3, đáy 1409 @ 5 s), rules_ver F3",
          r.status_code == 200 and d["rules_ver"] == "F3" and m["pass_on"]["value"] == 0.0 and m["pass_off"]["value"] == 2.0
          and m["cap_s"]["value"] == 4.0 and m["neg_n"]["value"] == 3 and m["min_dancer"]["value"] == 1409
          and m["t_min_dancer"]["value"] == 5.0 and d["program_verified"] is True and d["event"]["id"] == 49,
          f"{r.status_code} {json.dumps({k: m[k]['value'] for k in ('pass_on', 'pass_off', 'cap_s', 'neg_n')} if m else d)[:200]}")
    check("A2 /diagnosis #49: brake_cap + neg_cmd, 0 serious",
          {a["rule"] for a in d["anomalies"]} >= {"brake_cap", "neg_cmd"} and not [a for a in d["anomalies"] if a["level"] == "serious"],
          str([(a["rule"], a["level"]) for a in d["anomalies"]]))
    if other:
        r = cl.get(f"/api/events/{other[0] if isinstance(other, tuple) else other['id']}/diagnosis")
        check("A3 /diagnosis sự kiện không phải nối → 400", r.status_code == 400, f"{r.status_code} {r.text[:120]}")
    r = cl.get("/api/events/99999999/diagnosis")
    check("A4 /diagnosis id không có → 404", r.status_code == 404, str(r.status_code))
    r = cl.get("/api/m/SC/scan", params={"from": "2026-12-08T20:56:20", "to": "2026-12-08T20:58:40"})
    sc = r.json()
    check("A5 /scan SC 20:56:20–20:58:40 (ca 12): 200, 0 serious, skipped no_err_ki",
          r.status_code == 200 and sc["count"] > 0 and not [a for a in sc["anomalies"] if a["level"] == "serious"]
          and sc["skipped"].get("pid_reset") == "no_err_ki", f"{r.status_code} count={sc.get('count')} {sc.get('anomalies')}")
    r = cl.get("/api/m/SC/scan", params={"from": "2026-12-08T18:00:00", "to": "2026-12-08T21:00:01"})
    check("A6 /scan quá 2 giờ → 400", r.status_code == 400, str(r.status_code))
    r = cl.get("/api/m/ZZ/scan", params={"from": "2026-12-08T20:00:00", "to": "2026-12-08T20:10:00"})
    check("A7 /scan máy không có → 404", r.status_code == 404, str(r.status_code))
    r = cl.get("/api/m/SC/scan", params={"from": "2026-12-08T19:00:00", "to": "2026-12-08T21:00:00"})
    sc = r.json()
    check("A8 /scan SC 19:00–21:00 nhận các lần nối (sự kiện + X10)", r.status_code == 200 and len(sc["splices"]) >= 5,
          f"{len(sc.get('splices', []))} lần nối, {sc.get('total')} điểm")
    r1, r2 = cl.get("/api/events/49/window", params={"pre": 10, "post": 40}), cl.get("/api/events/49/anomalies", params={"pre": 10, "post": 40})
    an = r2.json().get("anomalies", [])
    check("A9 /window và /anomalies cũ vẫn chạy trên DB FEAT-003; #49 không còn bão hoà/pid_reset cũ",
          r1.status_code == 200 and r2.status_code == 200
          and not [a for a in an if a["rule"].startswith("brake_sat") or a["rule"] == "pid_reset"],
          str([(a["rule"], a["level"]) for a in an]))
    pts = r1.json().get("points", [])
    check("A10 /window #49 điểm +5 s có brake_a = −205 (đã đổi dấu)", any(p.get("brake_a") == -205 for p in pts))
finally:
    check("A11 feat003_down trả DB thử về trạng thái FEAT-002", run_sql("feat003_down.sql") == 0)

print()
print("ĐẠT: 0 ca hỏng" if not FAILS else f"HỎNG {len(FAILS)} ca: {FAILS}")
sys.exit(1 if FAILS else 0)
