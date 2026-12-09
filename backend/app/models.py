"""Bảng dữ liệu (FEAT-002, 5 máy).

Các bảng có phân vùng (`samples2`, `splice_samples`) CHỈ được tạo bằng SQL migration
(`backend/migrations/feat002_up.sql`), không bao giờ bằng `create_all`: tạo bằng
SQLAlchemy sẽ ra bảng không phân vùng và việc dọn dữ liệu cũ sẽ hỏng. Vì vậy hai bảng
này nằm trong MetaData riêng (`partitioned`), không thuộc `Base.metadata`.
"""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import BigInteger, Column, MetaData, SmallInteger, String, Table, Text
from sqlalchemy.dialects.mysql import BIGINT, CHAR, DATETIME, INTEGER, SMALLINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

log = logging.getLogger(__name__)

# Cột tín hiệu → có dấu hay không (khớp kiểu int16/uint16 trong config/tags.json).
# FEAT-003: 4 ngõ ra analog đọc có dấu (65331 thực ra là lệnh −205, plan F4).
SIGNED = {"dancer_pos", "p_out", "pid_out", "base_out", "out_vl",
          "brake_a", "brake_b", "torque_ao", "speed_ao",
          "sv", "err", "ki_off", "torque_cmd", "torque_dir"}
SIGNAL_COLS = (
    "speed_mpm", "speed_raw", "dancer_pos", "diameter_mm", "dia_scale", "torque_pct", "kp",
    "p_out", "p_ratio", "pid_out", "base_max", "base_out", "out_vl", "brake_a", "brake_b",
    "torque_ao", "speed_ao",
    # FEAT-003
    "sv", "err", "ki_off", "torque_cmd", "torque_dir", "pass_torque", "base_max_b", "rev_pulses",
)
# bits: b0 X10, b1 X6, b2 X9, b3 M4, b4 M1023
BIT_KEYS = ("splice_sig", "at_left", "at_right", "run", "auto_mode")
# mbits (FEAT-003): b0 M0, b1 M5, b2 M50, b3 M100, b4 M1020, b5 M1021, b6 M1022
MBIT_KEYS = ("m0_ok", "m5_stop", "m50_zero", "m100_side", "m1020", "m1021", "m1022")
# Khối bit gói sẵn: xbits bit i = Xi (X0…X35), ybits bit i = Yi (Y0…Y27)
PACKED_COLS = {"xbits": 64, "ybits": 32}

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
        Column("xbits", BIGINT(unsigned=True)),
        Column("ybits", INTEGER(unsigned=True)),
        Column("mbits", SMALLINT(unsigned=True)),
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


def _signed16(v: int) -> int:
    """Số 16 bit đọc kiểu không dấu (bản cũ, dòng còn trong bộ đệm) → có dấu: 65331 → −205."""
    return v - 65536 if v > 32767 else v


def to_db_row(machine: str, row: dict) -> dict:
    """Mẫu đọc PLC (dict, số float) → dòng DB (số nguyên + bits).

    Không để INSERT IGNORE kẹp âm thầm giá trị ra ngoài kiểu cột: cột có dấu nhận v > 32767
    (dòng do bản cũ ghi vào bộ đệm) thì đổi thành v − 65536; còn ngoài dải thì để NULL + log.
    """
    out = {"machine": machine, "ts": row["ts"], "ts_est": 0}
    for c in SIGNAL_COLS:
        v = row.get(c)
        if v is None:
            out[c] = None
            continue
        v = int(round(v))
        if c in SIGNED:
            v = _signed16(v) if v <= 65535 else v
            ok = -32768 <= v <= 32767
        else:
            ok = 0 <= v <= 65535
        if not ok:
            log.warning("Máy %s %s: %s = %s ngoài dải cột – lưu NULL", machine, row["ts"], c, v)
            v = None
        out[c] = v
    bits = 0
    for i, k in enumerate(BIT_KEYS):
        if row.get(k):
            bits |= 1 << i
    out["bits"] = bits
    for c, width in PACKED_COLS.items():
        v = row.get(c)
        out[c] = int(v) if v is not None and 0 <= int(v) < (1 << width) else None
    # Mẫu của bản cũ (trong bộ đệm) không có bit M mới → NULL, không giả là 0.
    if any(row.get(k) is not None for k in MBIT_KEYS):
        out["mbits"] = sum(1 << i for i, k in enumerate(MBIT_KEYS) if row.get(k))
    else:
        out["mbits"] = None
    return out


def from_db_row(r) -> dict:
    """Dòng DB (Row/mapping/dict) → dict phân tích (ts datetime, bit tách ra)."""
    m = r._mapping if hasattr(r, "_mapping") else r
    est = bool(m["ts_est"])
    # Dữ liệu cũ mất ms (ts_est = 1): mốc ms chỉ để HIỂN THỊ (ts_disp, không trùng nhau);
    # phân tích dùng mốc giây gốc (ts) để kết quả giống hệt trước migration.
    out = {"ts": m["ts"].replace(microsecond=0) if est else m["ts"], "ts_disp": m["ts"], "machine": m["machine"]}
    for c in SIGNAL_COLS:
        v = m.get(c)
        if v is not None and c in SIGNED:
            v = _signed16(int(v))  # bảng chưa chuyển (trước feat003_up) còn dạng không dấu
        out[c] = None if v is None else float(v)
    bits = int(m["bits"] or 0)
    for i, k in enumerate(BIT_KEYS):
        out[k] = bool(bits >> i & 1)
    for c in PACKED_COLS:
        v = m.get(c)
        out[c] = None if v is None else int(v)
    mbits = m.get("mbits")
    for i, k in enumerate(MBIT_KEYS):
        out[k] = None if mbits is None else bool(int(mbits) >> i & 1)
    out["ts_est"] = est
    out["ok"], out["sim"] = True, False  # bảng mới chỉ chứa mẫu PLC thật
    return out
