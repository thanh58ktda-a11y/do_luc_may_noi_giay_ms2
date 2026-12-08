"""Chạy một file SQL migration bằng cấu hình DB trong .env.

    .venv\\Scripts\\python.exe backend\\migrations\\run.py backend\\migrations\\feat002_up.sql
    .venv\\Scripts\\python.exe backend\\migrations\\run.py <file.sql> --db paper_tension_test

Tách lệnh theo dấu chấm phẩy ở cuối dòng. In kết quả của các câu SELECT.
Dừng ngay ở lệnh lỗi đầu tiên (các lệnh trước đó đã chạy, xem feat002_down.sql để hoàn nguyên).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pymysql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import get_settings  # noqa: E402


def statements(sql: str) -> list[str]:
    lines = [ln for ln in sql.splitlines() if not ln.strip().startswith("--")]
    out, cur = [], []
    for ln in lines:
        cur.append(ln)
        if ln.rstrip().endswith(";"):
            stmt = "\n".join(cur).strip().rstrip(";").strip()
            if stmt:
                out.append(stmt)
            cur = []
    rest = "\n".join(cur).strip()
    if rest:
        out.append(rest)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--db", help="tên database (mặc định DB_NAME trong .env)")
    args = ap.parse_args()
    s = get_settings()
    db = args.db or s.db_name
    sql = Path(args.file).read_text(encoding="utf-8")
    conn = pymysql.connect(host=s.db_host, port=s.db_port, user=s.db_user, password=s.db_password,
                           database=db, charset="utf8mb4", autocommit=True)
    print(f"== {args.file} trên database `{db}`")
    try:
        with conn.cursor() as cur:
            for i, stmt in enumerate(statements(sql), 1):
                head = " ".join(stmt.split())[:90]
                try:
                    n = cur.execute(stmt)
                except Exception as exc:
                    print(f"[{i}] LỖI: {head}\n    {exc}")
                    return 1
                if cur.description:
                    for row in cur.fetchall():
                        print("   ", " | ".join(str(v) for v in row))
                else:
                    print(f"[{i}] OK ({n} dòng): {head}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
