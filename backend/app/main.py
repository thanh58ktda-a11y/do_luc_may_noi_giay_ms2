"""Điểm vào: API + giao diện tĩnh + vòng thu thập nền."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .api import router, set_collector
from .buffer import JsonBuffer
from .collector import Collector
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
    buffer = JsonBuffer(settings.buffer_path, settings.buffer_hours)
    cfg = load_config()
    collector = Collector(cfg, settings, db_ok, buffer)
    collector.start()
    buffer.start()
    set_collector(collector)
    log.info(
        "Thu thập %d Hz · thiết bị: %s · MySQL: %s (bộ đệm JSON giữ %.0f giờ: %s) · mô phỏng: %s",
        cfg.poll_hz,
        ", ".join(f"{d.name}@{d.host}:{d.port}/#{d.unit_id}" for d in cfg.devices.values()),
        "OK" if db_ok else "KHÔNG kết nối",
        settings.buffer_hours,
        settings.buffer_path,
        settings.simulate,
    )
    yield
    collector.stop()
    buffer.stop()
    log.info("Đã dừng thu thập")


app = FastAPI(
    title="Giám sát lực căng – Máy nối giấy sóng 2",
    description="Đọc PLC Fatek + biến tần Farwide ACS580 qua Modbus, ghi MySQL. Chỉ đọc.",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(router)

if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="ui")
