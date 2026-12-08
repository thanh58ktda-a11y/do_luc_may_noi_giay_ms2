"""Kết nối MySQL: tự tạo database nếu chưa có."""

from __future__ import annotations

import logging
import re

import pymysql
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


def _ensure_database() -> None:
    if not re.fullmatch(r"[A-Za-z0-9_]+", settings.db_name):
        raise ValueError(f"DB_NAME không hợp lệ: {settings.db_name!r}")
    conn = pymysql.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password,
        charset="utf8mb4",
        autocommit=True,
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{settings.db_name}` "
                "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        conn.close()


def init_db() -> bool:
    """Tạo database + bảng. Trả về False nếu MySQL không sẵn sàng."""
    from . import models  # noqa: F401  (đăng ký bảng trước create_all)

    try:
        _ensure_database()
        Base.metadata.create_all(engine)
        return True
    except Exception as exc:
        log.error(
            "Không kết nối được MySQL (%s). Kiểm tra DB_* trong .env. "
            "Ứng dụng vẫn chạy nhưng không ghi dữ liệu.",
            exc,
        )
        return False


def db_alive() -> bool:
    from sqlalchemy import text

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
