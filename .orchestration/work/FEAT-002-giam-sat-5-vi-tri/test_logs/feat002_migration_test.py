"""FEAT-002 GĐ1 — kiểm thử migration + ghi DB thật trên DB THỬ (ca #1, #10, #11 của plan §7).

Cần: song2_user có quyền trên paper_tension_test.* (anh Dũng cấp bằng root).
Chạy từ thư mục gốc dự án:
    PYTHONPATH=backend .venv/Scripts/python.exe .orchestration/work/FEAT-002-giam-sat-5-vi-tri/test_logs/feat002_migration_test.py

Các bước: (1) chép samples/events từ DB thật sang DB thử (DB thật chỉ SELECT),
(2) chạy feat002_up.sql, (3) đối chiếu số dòng, (4) cửa sổ sự kiện #44–#47 so với bản chụp
từ backend cũ, (5) ghi thật bằng DbWriter, (6) phân vùng với đồng hồ giả, (7) chạy feat002_down.sql.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

TEST_DB = "paper_tension_test"
os.environ["DB_NAME"] = TEST_DB  # trước khi import app: engine trỏ vào DB thử
ROOT = Path(__file__).resolve().parents[4]
LOGS = Path(__file__).resolve().parent
MIG = ROOT / "backend" / "migrations"
PY = sys.executable

import pymysql  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import api, db  # noqa: E402
from app.buffer import SpoolBuffer  # noqa: E402
from app.collector import Hub  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.models import from_db_row, samples2  # noqa: E402
from app.partitions import list_partitions, maintain, schema_ready  # noqa: E402
from app.tags import load_config  # noqa: E402
from app.writer import DbWriter  # noqa: E402

FAILS: list[str] = []
sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định cp1252


def check(name: str, cond: bool, detail: str = "") -> None:
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
    if not cond:
        FAILS.append(name)


def run_sql(name: str) -> subprocess.CompletedProcess:
    return subprocess.run([PY, str(MIG / "run.py"), str(MIG / name), "--db", TEST_DB],
                          capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})


s = get_settings()
assert s.db_name == TEST_DB and db.engine.url.database == TEST_DB, "engine KHÔNG trỏ vào DB thử — dừng"
REAL = "paper_tension"

# (1) làm mới DB thử từ bản thật (bản thật chỉ SELECT)
conn = pymysql.connect(host=s.db_host, port=s.db_port, user=s.db_user, password=s.db_password,
                       charset="utf8mb4", autocommit=True)
with conn.cursor() as cur:
    cur.execute(f"DROP DATABASE IF EXISTS `{TEST_DB}`")
    cur.execute(f"CREATE DATABASE `{TEST_DB}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    for t in ("samples", "events"):
        cur.execute(f"CREATE TABLE `{TEST_DB}`.`{t}` LIKE `{REAL}`.`{t}`")
        cur.execute(f"INSERT INTO `{TEST_DB}`.`{t}` SELECT * FROM `{REAL}`.`{t}`")
    cur.execute(f"SELECT COUNT(*), SUM(ok = 1 AND sim = 0), SUM(ok = 1 AND sim = 0 AND is_burst = 1) "
                f"FROM `{TEST_DB}`.samples")
    total, n_real, n_burst = (int(x) for x in cur.fetchone())
    cur.execute(f"SELECT COALESCE(SUM(n), 0) FROM (SELECT COUNT(*) n FROM `{TEST_DB}`.samples "
                "WHERE ok = 1 AND sim = 0 GROUP BY ts HAVING n > 1) d")
    n_dup = int(cur.fetchone()[0])
    cur.execute(f"SELECT COUNT(*) FROM `{TEST_DB}`.events")
    n_ev = int(cur.fetchone()[0])
conn.close()
print(f"DB thử: samples {total} (thật {n_real}, dày {n_burst}, trong giây trùng {n_dup}), events {n_ev}")

# (2) migration lên
r = run_sql("feat002_up.sql")
(LOGS / "feat002_up_on_test.log").write_text(r.stdout + r.stderr, encoding="utf-8")
check("M0 feat002_up.sql chạy hết không lỗi", r.returncode == 0,
      (r.stdout.strip().splitlines() or [r.stderr[-300:]])[-1])

# (3) đối chiếu (#1)
with db.engine.connect() as c:
    q = lambda sql: c.execute(text(sql)).scalar()  # noqa: E731
    n2 = q("SELECT COUNT(*) FROM samples2 WHERE machine = 'SC'")
    n_est = q("SELECT COUNT(*) FROM samples2 WHERE ts_est = 1")
    n_sp = q("SELECT COUNT(*) FROM splice_samples")
    n_leg = q("SELECT COUNT(*) FROM samples_legacy_sc")
    ev_sc = q("SELECT COUNT(*) FROM events WHERE machine = 'SC'")
    ev_fsp = q("SELECT DATETIME_PRECISION FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() "
               "AND TABLE_NAME = 'events' AND COLUMN_NAME = 'ts'")
    ready, msg = schema_ready(c)
check("M1 (#1) samples2 SC = N mẫu thật, bỏ 0 dòng", n2 == n_real, f"{n2} / {n_real}")
check("M2 (#1) ts_est = số dòng trong giây trùng", n_est == n_dup, f"{n_est} / {n_dup}")
check("M3 (#1) splice_samples = số mẫu dày thật cũ", n_sp == n_burst, f"{n_sp} / {n_burst}")
check("M4 (#1) samples_legacy_sc giữ nguyên", n_leg == total, f"{n_leg} / {total}")
check("M5 (#1) events giữ nguyên, tất cả là SC, ts có ms", ev_sc == n_ev and ev_fsp == 3, f"{ev_sc}/{n_ev}, fsp={ev_fsp}")
check("M6 schema_ready() nhận ra DB đã lên FEAT-002", ready, msg)

# (4) cửa sổ sự kiện cũ (#11): so TUYỆT ĐỐI với bản chụp từ backend cũ, đủ mọi sự kiện
hub = Hub(load_config(), SpoolBuffer(Path(tempfile.mkdtemp())), db_ok=True)  # không start(): không đọc PLC
api.set_collector(hub)
KEYS = ("speed_mpm", "dancer_pos", "torque_pct", "pid_out", "brake_a", "brake_b", "torque_ao", "speed_ao", "splice_sig")
base_dir = LOGS / "baseline_all"
diffs, n_cmp, skipped = [], 0, 0
for f in sorted(base_dir.glob("w_*.json"), key=lambda x: int(x.stem[2:])):
    old = json.loads(f.read_text(encoding="utf-8"))
    ev_ts = datetime.fromisoformat(old["event"]["ts"])
    if old["post_check"]["verdict"] == "pending" or (datetime.now() - ev_ts).total_seconds() < 600:
        skipped += 1  # sự kiện quá mới: dữ liệu sau nó còn đang được ghi thêm
        continue
    new = api.event_window(old["event"]["id"], pre=10, post=15)
    n_cmp += 1
    o_sum = {k: v for k, v in old["summary"].items() if k != "dancer_hit_min"}  # luật xe con đã đổi (có chủ ý)
    n_sum = {k: v for k, v in new["summary"].items() if k != "dancer_hit_min"}
    # splice_sig: dữ liệu cũ trước khi sửa ánh xạ X10 lưu NULL → cột bits lưu 0 (False). Coi None = False.
    o_pts = [tuple((bool(p[k]) if k == "splice_sig" else p[k]) for k in KEYS) for p in old["points"]]
    n_pts = [tuple(p[k] for k in KEYS) for p in new["points"]]
    if (old["count"], o_pts, old["post_check"], o_sum) != (new["count"], n_pts, new["post_check"], n_sum):
        diffs.append(f"#{old['event']['id']}: {old['count']}→{new['count']} {old['post_check']['verdict']}→{new['post_check']['verdict']}")
    if len({p["ts"] for p in new["points"]}) != len(new["points"]):
        diffs.append(f"#{old['event']['id']}: mốc hiển thị còn trùng")
check(f"M7 (#11) {n_cmp} sự kiện cũ: số mẫu, giá trị theo thứ tự, kiểm tra 30 s, tóm tắt giống hệt; mốc hiển thị không trùng",
      n_cmp >= 40 and not diffs, f"bỏ qua {skipped} sự kiện quá mới; lệch: {diffs[:5]}")
for ev in (44, 45, 46, 47):
    an = api.event_anomalies(ev, pre=10, post=15)
    check(f"M8 cửa sổ #{ev}: luật mới 0 bất thường (lần nối bình thường)", an["total"] == 0,
          str([a["rule"] for a in an["anomalies"]]))

# (5) ghi thật qua DbWriter: INSERT IGNORE + sự kiện
w = DbWriter(db.engine, hub.buffer, db_ok=True)
t = datetime(2026, 12, 9, 9, 0, 0, 125000)
row = {"ts": t, "speed_mpm": 150.0, "dancer_pos": -12.0, "pid_out": -2200.0, "brake_a": 4096.0,
       "splice_sig": True, "run": True}
w.write([("s1", "GM", row), ("s1", "GM", row), ("s2", "GM", row),
         ("ev", "GM", {"ts": t, "kind": "splice", "note": "test"})])
with db.engine.connect() as c:
    got = c.execute(samples2.select().where(samples2.c.machine == "GM", samples2.c.ts == t)).all()
    n_ev_gm = c.execute(text("SELECT COUNT(*) FROM events WHERE machine = 'GM' AND note = 'test'")).scalar()
back = from_db_row(got[0]) if got else {}
check("M9 ghi thật: trùng khoá bị bỏ đúng 1 dòng, ms giữ nguyên, số âm/bit đúng",
      len(got) == 1 and back.get("ts") == t and back.get("dancer_pos") == -12.0
      and back.get("pid_out") == -2200.0 and back.get("splice_sig") is True and back.get("run") is True
      and back.get("at_left") is False, str(back.get("ts")))
w.write([("ev", "GM", {"ts": t, "kind": "splice", "note": "test"})], dedupe_events=True)
with db.engine.connect() as c:
    n_ev_gm2 = c.execute(text("SELECT COUNT(*) FROM events WHERE machine = 'GM' AND note = 'test'")).scalar()
check("M10 đẩy lại bộ đệm không chèn trùng sự kiện", n_ev_gm == 1 and n_ev_gm2 == 1, f"{n_ev_gm}→{n_ev_gm2}")

# (6) phân vùng với đồng hồ giả (#10)
keep = {"samples2": 60, "splice_samples": 365}
far = datetime(2026, 12, 20, 12, 0, 0)  # sau mốc phân vùng cuối của migration (16/12) → vào pmax
w.write([("s1", "SB", {**row, "ts": far})])
summary = maintain(db.engine, keep, today=date(2026, 12, 25))
with db.engine.connect() as c:
    parts = list_partitions(c, "samples2")
    n_far = c.execute(text("SELECT COUNT(*) FROM samples2 WHERE machine = 'SB'")).scalar()
check("M11 (#10) backend tắt 10 ngày: tách pmax thành từng ngày tới 01/01/2027, mẫu giữa chừng vẫn còn",
      parts[-1][0] == "pmax" and parts[-2][1] == datetime(2027, 1, 2) and n_far == 1, str(summary["samples2"]))
summary2 = maintain(db.engine, keep, today=date(2027, 2, 10))
with db.engine.connect() as c:
    names = [n for n, _ in list_partitions(c, "samples2")]
    left_old = c.execute(text("SELECT COUNT(*) FROM samples2 WHERE ts < '2026-12-12'")).scalar()
check("M12 (#10) hạn 60 ngày: xoá phân vùng tới hết 11/12/2026, dữ liệu cũ hơn hạn không còn",
      "p20261208" not in names and "p20261212" in names and left_old == 0,
      f"dropped={summary2['samples2']['dropped']}")

# (7) migration xuống
r = run_sql("feat002_down.sql")
(LOGS / "feat002_down_on_test.log").write_text(r.stdout + r.stderr, encoding="utf-8")
with db.engine.connect() as c:
    tables = {x[0] for x in c.execute(text("SHOW TABLES"))}
    cnt = c.execute(text("SELECT COUNT(*) FROM samples")).scalar() if "samples" in tables else -1
check("M13 feat002_down.sql trả về đúng bảng cũ", r.returncode == 0 and tables == {"samples", "events"} and cnt == total,
      f"{sorted(tables)}, samples={cnt}")

print(f"\n{'ĐẠT' if not FAILS else 'LỖI'}: {len(FAILS)} ca hỏng {FAILS if FAILS else ''}")
sys.exit(1 if FAILS else 0)
