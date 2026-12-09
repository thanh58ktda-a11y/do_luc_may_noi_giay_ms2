"""Kết nối MySQL (database tạo sẵn; bảng FEAT-002 tạo bằng backend/migrations/feat002_up.sql)."""

from __future__ import annotations

import logging

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


class Base(DeclarativeBase):
    pass


engine = create_engine(
    settings.db_url,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=settings.db_echo,
)
Session = sessionmaker(bind=engine, expire_on_commit=False)


schema_error = ""  # lý do DB chưa dùng được (hiện trên /api/health)


def init_db() -> bool:
    """Kiểm tra DB đã sẵn sàng cho FEAT-002. Trả về False nếu chưa (ứng dụng ghi bộ đệm).

    KHÔNG tạo bảng: các bảng phân vùng chỉ tạo bằng backend/migrations/feat002_up.sql.
    """
    global schema_error
    from .partitions import schema_ready

    try:
        with engine.connect() as conn:
            ok, msg = schema_ready(conn)
    except Exception as exc:
        schema_error = f"Không kết nối được MySQL: {exc}"
        log.error("%s. Kiểm tra DB_* trong .env. Dữ liệu tạm ghi bộ đệm.", schema_error)
        return False
    schema_error = msg
    if not ok:
        log.error("DB chưa sẵn sàng: %s. Dữ liệu tạm ghi bộ đệm.", msg)
    return ok


def db_alive() -> bool:
    from sqlalchemy import text

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
