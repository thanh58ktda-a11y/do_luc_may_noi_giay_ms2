"""Bảng dữ liệu (FEAT-002, 5 máy).

Các bảng có phân vùng (`samples2`, `splice_samples`) CHỈ được tạo bằng SQL migration
(`backend/migrations/feat002_up.sql`), không bao giờ bằng `create_all`: tạo bằng
SQLAlchemy sẽ ra bảng không phân vùng và việc dọn dữ liệu cũ sẽ hỏng. Vì vậy hai bảng
này nằm trong MetaData riêng (`partitioned`), không thuộc `Base.metadata`.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Column, MetaData, SmallInteger, String, Table, Text
from sqlalchemy.dialects.mysql import CHAR, DATETIME, SMALLINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

# Cột tín hiệu → có dấu hay không (khớp kiểu int16/uint16 trong config/tags.json)
SIGNED = {"dancer_pos", "p_out", "pid_out", "base_out", "out_vl"}
SIGNAL_COLS = (
    "speed_mpm", "speed_raw", "dancer_pos", "diameter_mm", "dia_scale", "torque_pct", "kp",
    "p_out", "p_ratio", "pid_out", "base_max", "base_out", "out_vl", "brake_a", "brake_b",
    "torque_ao", "speed_ao",
)
# bits: b0 X10, b1 X6, b2 X9, b3 M4, b4 M1023
BIT_KEYS = ("splice_sig", "at_left", "at_right", "run", "auto_mode")

partitioned = MetaData()


def _sample_table(name: str) -> Table:
    return Table(
        name,
        partitioned,
        Column("machine", CHAR(2, charset="ascii"), primary_key=True),
        Column("ts", DATETIME(fsp=3), primary_key=True),
        *[Column(c, SmallInteger if c in SIGNED else SMALLINT(unsigned=True)) for c in SIGNAL_COLS],
        Column("bits", TINYINT(unsigned=True), nullable=False),
        Column("ts_est", TINYINT(1), nullable=False, default=0),
    )


samples2 = _sample_table("samples2")
splice_samples = _sample_table("splice_samples")

# GĐ4: kết quả chấm từng lần nối/đứt — tạo bằng backend/migrations/feat002_gd4_up.sql.
splice_checks = Table(
    "splice_checks",
    partitioned,  # cũng không để create_all tạo (bảng thiếu thì luồng chấm tự tắt)
    Column("event_id", BigInteger, primary_key=True, autoincrement=False),
    Column("machine", CHAR(2, charset="ascii"), nullable=False),
    Column("ts", DATETIME(fsp=3), nullable=False),
    Column("kind", String(16), nullable=False),
    Column("verdict", String(16), nullable=False),
    Column("n_serious", SMALLINT(unsigned=True), nullable=False),
    Column("n_warning", SMALLINT(unsigned=True), nullable=False),
    Column("rules", String(512), nullable=False, default=""),
    Column("post_check", String(24)),
    Column("min_dancer", SmallInteger),
    Column("speed_at_30s", SMALLINT(unsigned=True)),
    Column("n_samples", SMALLINT(unsigned=True), nullable=False),
    Column("rules_ver", String(32), nullable=False),
    Column("checked_at", DATETIME, nullable=False),
)

# GĐ4: vấn đề người vận hành đánh dấu cho một lần nối (luồng chấm không ghi bảng này).
splice_marks = Table(
    "splice_marks",
    partitioned,
    Column("event_id", BigInteger, primary_key=True, autoincrement=False),
    Column("issue", String(32), nullable=False),
    Column("note", String(255), nullable=False, default=""),
    Column("marked_at", DATETIME(fsp=3), nullable=False),
)


class Event(Base):
    """Sự kiện: nối giấy (tự động từ X10), đứt giấy, ghi chú — theo máy."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    machine: Mapped[str] = mapped_column(CHAR(2, charset="ascii"))
    ts: Mapped[datetime] = mapped_column(DATETIME(fsp=3), index=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    note: Mapped[str] = mapped_column(Text, default="")


def to_db_row(machine: str, row: dict) -> dict:
    """Mẫu đọc PLC (dict, số float) → dòng DB (số nguyên + bits)."""
    out = {"machine": machine, "ts": row["ts"], "ts_est": 0}
    for c in SIGNAL_COLS:
        v = row.get(c)
        out[c] = None if v is None else int(round(v))
    bits = 0
    for i, k in enumerate(BIT_KEYS):
        if row.get(k):
            bits |= 1 << i
    out["bits"] = bits
    return out


def from_db_row(r) -> dict:
    """Dòng DB (Row/mapping/dict) → dict phân tích (ts datetime, bit tách ra)."""
    m = r._mapping if hasattr(r, "_mapping") else r
    est = bool(m["ts_est"])
    # Dữ liệu cũ mất ms (ts_est = 1): mốc ms chỉ để HIỂN THỊ (ts_disp, không trùng nhau);
    # phân tích dùng mốc giây gốc (ts) để kết quả giống hệt trước migration.
    out = {"ts": m["ts"].replace(microsecond=0) if est else m["ts"], "ts_disp": m["ts"], "machine": m["machine"]}
    for c in SIGNAL_COLS:
        v = m[c]
        out[c] = None if v is None else float(v)
    bits = int(m["bits"] or 0)
    for i, k in enumerate(BIT_KEYS):
        out[k] = bool(bits >> i & 1)
    out["ts_est"] = est
    out["ok"], out["sim"] = True, False  # bảng mới chỉ chứa mẫu PLC thật
    return out
