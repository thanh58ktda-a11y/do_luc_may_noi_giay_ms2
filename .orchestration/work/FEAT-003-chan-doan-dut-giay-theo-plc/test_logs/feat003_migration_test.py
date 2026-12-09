"""FEAT-003 GĐ A — kiểm thử migration feat003 trên DB THỬ `paper_tension_test` (ca 18 plan §8).

Chạy từ thư mục worktree FEAT-003 (cấu hình DB lấy từ .env của thư mục chính, chỉ đổi DB_NAME):
    cd D:/May_Noi_GIAY_MS2_feat003
    PYTHONPATH=backend D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe \
        D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-003-chan-doan-dut-giay-theo-plc/test_logs/feat003_migration_test.py

Các bước: (1) chép samples2/splice_samples/events từ DB thật sang DB thử (DB thật chỉ SELECT) + 4 dòng ca 18,
(2) feat003_up.sql, (3) feat003_check.sql + đối chiếu giá trị, các cột khác không đổi, (4) ghi/đọc qua
DbWriter + from_db_row, phân vùng, (5) feat003_down.sql và đối chiếu ngược. DB thử để lại ở trạng thái FEAT-002.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

from dotenv import dotenv_values

TEST_DB = "paper_tension_test"
REAL = "paper_tension"
MAIN_ENV = Path("D:/May_Noi_GIAY_MS2/.env")
for k, v in dotenv_values(MAIN_ENV).items():  # không in ra giá trị
    if k.upper().startswith("DB_") and v is not None:
        os.environ[k.upper()] = v
os.environ["DB_NAME"] = TEST_DB  # trước khi import app: engine trỏ vào DB thử
ROOT = Path.cwd()
MIG = ROOT / "backend" / "migrations"
LOGS = Path(__file__).resolve().parent
PY = sys.executable

import pymysql  # noqa: E402
from sqlalchemy import select, text  # noqa: E402

from app import db  # noqa: E402
from app.buffer import SpoolBuffer  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.models import from_db_row, samples2, splice_samples  # noqa: E402
from app.partitions import maintain, schema_ready  # noqa: E402
from app.writer import DbWriter  # noqa: E402

FAILS: list[str] = []
sys.stdout.reconfigure(encoding="utf-8")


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
assert (MIG / "feat003_up.sql").exists(), "phải chạy từ worktree FEAT-003"

C4 = ("brake_a", "brake_b", "torque_ao", "speed_ao")
OTHER = ("machine", "ts", "speed_mpm", "speed_raw", "dancer_pos", "diameter_mm", "dia_scale", "torque_pct", "kp",
         "p_out", "p_ratio", "pid_out", "base_max", "base_out", "out_vl", "bits", "ts_est")
CK = "COUNT(*), COALESCE(SUM(CRC32(CONCAT_WS('|', " + ", ".join(f"COALESCE({c}, 'N')" for c in OTHER) + "))), 0)"
T1 = [("2026-12-09 05:00:00.000", 65331), ("2026-12-09 05:00:01.000", 65370), ("2026-12-09 05:00:02.000", 1500)]
TS_SP = "2026-12-09 05:00:00.500"

# (1) làm mới DB thử từ bản thật (bản thật chỉ SELECT)
conn = pymysql.connect(host=s.db_host, port=s.db_port, user=s.db_user, password=s.db_password,
                       charset="utf8mb4", autocommit=True)
with conn.cursor() as cur:
    cur.execute(f"DROP DATABASE IF EXISTS `{TEST_DB}`")
    cur.execute(f"CREATE DATABASE `{TEST_DB}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    for t in ("samples2", "splice_samples", "events"):
        cur.execute(f"CREATE TABLE `{TEST_DB}`.`{t}` LIKE `{REAL}`.`{t}`")
        cur.execute(f"INSERT INTO `{TEST_DB}`.`{t}` SELECT * FROM `{REAL}`.`{t}`")
    for ts, v in T1:  # ca 18: 3 dòng samples2 + 1 dòng splice_samples của máy giả T1
        cur.execute(f"INSERT INTO `{TEST_DB}`.samples2 (machine, ts, brake_a, bits, ts_est) VALUES ('T1', %s, %s, 0, 0)", (ts, v))
    cur.execute(f"INSERT INTO `{TEST_DB}`.splice_samples (machine, ts, brake_a, bits, ts_est) VALUES ('T1', %s, 65331, 0, 0)", (TS_SP,))
    pre = {}
    for t in ("samples2", "splice_samples"):
        cur.execute(f"SELECT {CK} FROM `{TEST_DB}`.{t}")
        pre[t] = tuple(int(x) for x in cur.fetchone())
        cur.execute("SELECT " + ", ".join(f"COALESCE(SUM({c} > 32767), 0)" for c in C4) + f" FROM `{TEST_DB}`.{t}")
        pre[t + "_big"] = tuple(int(x) for x in cur.fetchone())
    # Giá trị cũ của mọi dòng > 32767 (đối chiếu sau up và sau down)
    big_before = {}
    for t in ("samples2", "splice_samples"):
        cur.execute(f"SELECT machine, ts, {', '.join(C4)} FROM `{TEST_DB}`.{t} WHERE "
                    + " OR ".join(f"{c} > 32767" for c in C4))
        big_before[t] = {(r[0], r[1]): r[2:] for r in cur.fetchall()}
conn.close()
print(f"DB thử: samples2 {pre['samples2'][0]} dòng (>32767: {pre['samples2_big']}), "
      f"splice_samples {pre['splice_samples'][0]} dòng (>32767: {pre['splice_samples_big']})")

with db.engine.connect() as c:
    ok0, msg0 = schema_ready(c)
check("M0 schema_ready() trên DB FEAT-002 (chưa feat003) = False, báo chạy feat003_up", not ok0 and "feat003_up" in msg0, msg0)

# (2) migration lên
r = run_sql("feat003_up.sql")
(LOGS / "feat003_up_on_test.log").write_text(r.stdout + r.stderr, encoding="utf-8")
check("M1 feat003_up.sql chạy hết không lỗi", r.returncode == 0, (r.stdout.strip().splitlines() or [r.stderr[-300:]])[-1])

# (3) đối chiếu
r = run_sql("feat003_check.sql")
(LOGS / "feat003_check_on_test.log").write_text(r.stdout + r.stderr, encoding="utf-8")
lines = [ln for ln in r.stdout.splitlines() if ln.startswith("    ")]
check("M2 feat003_check.sql: 12 dòng, tất cả KHOP",
      r.returncode == 0 and len(lines) == 12 and all(ln.rstrip().endswith("KHOP") for ln in lines),
      f"{sum(ln.rstrip().endswith('KHOP') for ln in lines)}/{len(lines)}")
with db.engine.connect() as c:
    def q(sql, **kw):
        return c.execute(text(sql), kw).all()

    t1 = [r_[0] for r_ in q("SELECT brake_a FROM samples2 WHERE machine = 'T1' ORDER BY ts")]
    sp = q("SELECT brake_a FROM splice_samples WHERE machine = 'T1'")[0][0]
    check("M3 (ca 18) samples2 T1: −205, −166, 1500 · splice_samples T1: −205", t1 == [-205, -166, 1500] and sp == -205, f"{t1}, {sp}")
    ok_all = True
    for t in ("samples2", "splice_samples"):
        post = tuple(int(x) for x in q(f"SELECT {CK} FROM {t}")[0])
        check(f"M4 {t}: số dòng + mọi cột khác giữ nguyên (CRC32)", post == pre[t], f"{post} / {pre[t]}")
        for (m, ts), old in big_before[t].items():
            new = q(f"SELECT {', '.join(C4)} FROM {t} WHERE machine = :m AND ts = :ts", m=m, ts=ts)[0]
            want = tuple(None if v is None else (v - 65536 if v > 32767 else v) for v in old)
            ok_all &= tuple(new) == want
    check("M5 mọi dòng > 32767 (dữ liệu thật + ca 18) đổi đúng v − 65536", ok_all,
          f"{sum(len(v) for v in big_before.values())} dòng")
    neg = q("SELECT COUNT(*) FROM samples2 WHERE brake_a < 0")[0][0]
    check("M6 số dòng brake_a âm ở samples2 = số dòng > 32767 trước", neg == pre["samples2_big"][0], f"{neg}")
    ok1, msg1 = schema_ready(c)
check("M7 schema_ready() sau feat003_up = True", ok1, msg1)

# (4) ghi/đọc thật qua DbWriter
tmp = Path(tempfile.mkdtemp())
w = DbWriter(db.engine, SpoolBuffer(tmp / "spool"), True)
TS = datetime(2026, 12, 9, 5, 30, 0, 125000)
row = {"ts": TS, "speed_mpm": 150.0, "dancer_pos": 2500.0, "out_vl": -205.0, "brake_a": -205.0, "brake_b": 2617.0,
       "sv": 2000.0, "err": -300.0, "ki_off": -10.0, "torque_cmd": 1234.0, "torque_dir": 1.0, "pass_torque": 820.0,
       "base_max_b": 700.0, "rev_pulses": 321.0, "diameter_mm": 980.0, "xbits": (1 << 35) | (1 << 11) | (1 << 10),
       "ybits": (1 << 27) | (1 << 9), "m0_ok": True, "m5_stop": False, "m50_zero": False, "m100_side": True,
       "m1020": False, "m1021": True, "m1022": False, "splice_sig": True}
old = {"ts": datetime(2026, 12, 9, 5, 30, 1), "brake_a": 65331.0, "splice_sig": False}  # dòng bản cũ trong spool
w.write([("s1", "T2", row), ("s2", "T2", row), ("s1", "T2", old),
         ("ev", "T2", {"ts": TS, "kind": "estop", "note": "Tự động: E-stop (M0 1 → 0)"})])
with db.engine.connect() as c:
    got = [from_db_row(r_) for r_ in c.execute(select(samples2).where(samples2.c.machine == "T2").order_by(samples2.c.ts))]
    got2 = [from_db_row(r_) for r_ in c.execute(select(splice_samples).where(splice_samples.c.machine == "T2"))]
    ev = c.execute(text("SELECT kind, note FROM events WHERE machine = 'T2'")).all()
g = got[0] if got else {}
check("W1 ghi + đọc lại mẫu FEAT-003: số âm, xbits 36 bit, ybits, bit M",
      len(got) == 2 and g["brake_a"] == -205 and g["err"] == -300 and g["ki_off"] == -10 and g["xbits"] == row["xbits"]
      and g["ybits"] == row["ybits"] and g["m0_ok"] is True and g["m1021"] is True and g["m50_zero"] is False
      and g["rev_pulses"] == 321 and g["diameter_mm"] == 980 and g["ts"] == TS,
      str({k: g.get(k) for k in ("brake_a", "err", "xbits", "ybits", "m0_ok", "m1021")}))
check("W2 dòng bản cũ trong bộ đệm (65331) ghi thành −205, bit M = NULL",
      len(got) == 2 and got[1]["brake_a"] == -205 and got[1]["m0_ok"] is None and got[1]["xbits"] is None)
check("W3 splice_samples nhận cột mới", len(got2) == 1 and got2[0]["xbits"] == row["xbits"])
check("W4 sự kiện kind = estop ghi được", [tuple(e) for e in ev] == [("estop", "Tự động: E-stop (M0 1 → 0)")], str(ev))
summary = maintain(db.engine, {"samples2": 60, "splice_samples": 365}, today=date(2026, 12, 9))
check("W5 phân vùng vẫn bảo trì được sau ALTER", "samples2" in summary and "splice_samples" in summary, str(summary))

# (5) migration xuống
r = run_sql("feat003_down.sql")
(LOGS / "feat003_down_on_test.log").write_text(r.stdout + r.stderr, encoding="utf-8")
check("D1 feat003_down.sql chạy hết không lỗi", r.returncode == 0, (r.stdout.strip().splitlines() or [r.stderr[-300:]])[-1])
with db.engine.connect() as c:
    def q(sql, **kw):
        return c.execute(text(sql), kw).all()

    t1 = [r_[0] for r_ in q("SELECT brake_a FROM samples2 WHERE machine = 'T1' ORDER BY ts")]
    sp = q("SELECT brake_a FROM splice_samples WHERE machine = 'T1'")[0][0]
    check("D2 (ca 18) down trả về 65331, 65370, 1500 / 65331", t1 == [65331, 65370, 1500] and sp == 65331, f"{t1}, {sp}")
    ok_all = True
    for t in ("samples2", "splice_samples"):
        for (m, ts), old_v in big_before[t].items():
            ok_all &= tuple(q(f"SELECT {', '.join(C4)} FROM {t} WHERE machine = :m AND ts = :ts", m=m, ts=ts)[0]) == tuple(old_v)
        c.execute(text(f"DELETE FROM {t} WHERE machine = 'T2'"))
    c.execute(text("DELETE FROM events WHERE machine = 'T2'"))
    c.commit()
    check("D3 mọi dòng > 32767 trở về đúng giá trị cũ", ok_all)
    for t in ("samples2", "splice_samples"):
        post = tuple(int(x) for x in q(f"SELECT {CK} FROM {t}")[0])
        check(f"D4 {t}: số dòng + cột khác giữ nguyên sau down", post == pre[t], f"{post} / {pre[t]}")
    cols = q("SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() "
             "AND TABLE_NAME IN ('samples2', 'splice_samples') AND COLUMN_NAME IN ('sv', 'xbits', 'mbits')")[0][0]
    unsigned = q("SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'samples2' "
                 "AND COLUMN_NAME IN ('brake_a', 'brake_b', 'torque_ao', 'speed_ao') AND COLUMN_TYPE LIKE '%unsigned%'")[0][0]
    pre_tbl = q("SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = '_feat003_pre'")[0][0]
    check("D5 cột mới đã bỏ, 4 cột về không dấu, bỏ _feat003_pre", cols == 0 and unsigned == 4 and pre_tbl == 0,
          f"cols={cols}, unsigned={unsigned}, pre={pre_tbl}")
    ok2, msg2 = schema_ready(c)
check("D6 schema_ready() sau down = False (backend FEAT-003 sẽ không ghi DB)", not ok2, msg2)

print()
print("ĐẠT: 0 ca hỏng" if not FAILS else f"HỎNG {len(FAILS)} ca: {FAILS}")
sys.exit(1 if FAILS else 0)
