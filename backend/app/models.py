"""Bảng dữ liệu."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class Sample(Base):
    """Một mẫu đọc từ PLC Fatek (máy nối 2)."""

    __tablename__ = "samples"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(6), index=True)

    # --- Giá trị analog (thanh ghi R/D) ---
    speed_mpm: Mapped[float | None] = mapped_column(Float)
    speed_raw: Mapped[float | None] = mapped_column(Float)
    dancer_pos: Mapped[float | None] = mapped_column(Float)  # R500, đơn vị xung
    diameter_mm: Mapped[float | None] = mapped_column(Float)  # R1004
    dia_scale: Mapped[float | None] = mapped_column(Float)  # D1020
    torque_pct: Mapped[float | None] = mapped_column(Float)  # R3820 "Lực căng %"
    kp: Mapped[float | None] = mapped_column(Float)  # R510
    p_out: Mapped[float | None] = mapped_column(Float)  # R520
    p_ratio: Mapped[float | None] = mapped_column(Float)  # R524 R/Rmax
    pid_out: Mapped[float | None] = mapped_column(Float)  # R528
    base_max: Mapped[float | None] = mapped_column(Float)  # R540
    base_out: Mapped[float | None] = mapped_column(Float)  # R544
    out_vl: Mapped[float | None] = mapped_column(Float)  # R554
    brake_a: Mapped[float | None] = mapped_column(Float)  # R3904 ngõ ra phanh A
    brake_b: Mapped[float | None] = mapped_column(Float)  # R3905 ngõ ra phanh B
    torque_ao: Mapped[float | None] = mapped_column(Float)  # R3906 → VFD AI2
    speed_ao: Mapped[float | None] = mapped_column(Float)  # R3907 → VFD AI1

    # --- Tín hiệu số ---
    splice_sig: Mapped[bool | None] = mapped_column(Boolean)  # X10
    at_left: Mapped[bool | None] = mapped_column(Boolean)  # X6
    at_right: Mapped[bool | None] = mapped_column(Boolean)  # X9
    run: Mapped[bool | None] = mapped_column(Boolean)  # M4
    auto_mode: Mapped[bool | None] = mapped_column(Boolean)  # M1023

    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    sim: Mapped[bool] = mapped_column(Boolean, default=False)
    is_burst: Mapped[bool] = mapped_column(Boolean, default=False, index=True)


class Event(Base):
    """Sự kiện: nối giấy (tự động từ X10), đứt giấy, ghi chú."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(6), index=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    note: Mapped[str] = mapped_column(Text, default="")
