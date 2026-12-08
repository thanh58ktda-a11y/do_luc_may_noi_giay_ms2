"""Cấu hình đọc từ file .env ở thư mục gốc dự án."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_host: str = "0.0.0.0"
    app_port: int = 8000

    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "paper_tension"
    db_echo: bool = False

    tags_file: str = "config/tags.json"

    # Bộ đệm khi MySQL lỗi: ghi nối tiếp JSONL trong spool_dir (không giới hạn, đẩy lên khi
    # có DB lại); API xem được buffer_hours giờ gần nhất khi mất DB.
    buffer_hours: float = 2.0
    spool_dir: str = "data/spool"
    buffer_file: str = "data/buffer.json"  # định dạng cũ (1 máy): chỉ đọc để chuyển đổi 1 lần

    @property
    def buffer_path(self) -> Path:
        path = Path(self.buffer_file)
        return path if path.is_absolute() else ROOT / path

    @property
    def spool_path(self) -> Path:
        path = Path(self.spool_dir)
        return path if path.is_absolute() else ROOT / path

    @property
    def db_url(self) -> str:
        return (
            f"mysql+pymysql://{self.db_user}:{quote_plus(self.db_password)}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )

    @property
    def tags_path(self) -> Path:
        path = Path(self.tags_file)
        return path if path.is_absolute() else ROOT / path


@lru_cache
def get_settings() -> Settings:
    return Settings()
