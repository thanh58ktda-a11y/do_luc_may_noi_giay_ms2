"""Điểm vào: API + giao diện tĩnh + vòng thu thập nền."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .api import router, set_collector
from .buffer import SpoolBuffer
from .collector import Hub
from .config import ROOT, get_settings
from .db import init_db
from .tags import load_config

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
# Trạng thái thiết bị đã được lưu trong /api/health — bớt log lặp của pymodbus.
logging.getLogger("pymodbus").setLevel(logging.CRITICAL)
log = logging.getLogger("app")
settings = get_settings()
FRONTEND_DIR = ROOT / "backend" / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_ok = init_db()
    buffer = SpoolBuffer(settings.spool_path, settings.buffer_hours, legacy_json=settings.buffer_path)
    cfg = load_config()
    hub = Hub(cfg, buffer, db_ok)
    set_collector(hub)  # trước start(): luồng chấm (GĐ4) cần ngưỡng từng máy ngay vòng đầu
    hub.start()
    log.info(
        "Thu thập %.0f Hz · %d máy: %s · MySQL: %s",
        cfg.poll_hz,
        len(cfg.machines),
        ", ".join(f"{m.code} {m.name}@{m.host}" for m in cfg.machines.values()),
        "OK" if db_ok else f"CHƯA dùng được ({schema_error_text()}) → ghi bộ đệm {settings.spool_path}",
    )
    yield
    hub.stop()
    log.info("Đã dừng thu thập")


def schema_error_text() -> str:
    from . import db

    return db.schema_error or "không rõ"


app = FastAPI(
    title="Giám sát lực căng – 5 máy nối giấy",
    description="Đọc PLC Fatek của 5 máy nối giấy qua Modbus TCP (chỉ đọc), ghi MySQL.",
    version="2.0.0",
    lifespan=lifespan,
)
app.include_router(router)

if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="ui")
