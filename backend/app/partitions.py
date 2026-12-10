"""Kiểm tra schema FEAT-002 và giữ phân vùng theo ngày/tháng.

- `samples2`: 1 phân vùng / ngày, giữ `samples_days` ngày (anh Dũng chốt 60).
- `splice_samples`: 1 phân vùng / tháng, giữ `splice_days` ngày (anh Dũng chốt 365).
- Luôn có phân vùng `pmax` (MAXVALUE): backend tắt lâu hay dọn dẹp bị lỡ thì INSERT
  vẫn vào được `pmax`, lần chạy sau tách ra thành các ngày/tháng.
- Thêm phân vùng bằng `REORGANIZE PARTITION pmax`, xoá dữ liệu hết hạn bằng
  `DROP PARTITION` (tức thì, không DELETE từng dòng).
"""

from __future__ import annotations

import logging
import threading
from datetime import date, datetime, timedelta

from sqlalchemy import text

log = logging.getLogger(__name__)

TABLES = {"samples2": "day", "splice_samples": "month"}
# FEAT-003: cột mới phải có, 4 ngõ ra analog phải có dấu (backend/migrations/feat003_up.sql)
FEAT003_COLS = ("sv", "err", "ki_off", "torque_cmd", "torque_dir", "pass_torque", "base_max_b",
                "rev_pulses", "xbits", "ybits", "mbits")
FEAT003_SIGNED = ("brake_a", "brake_b", "torque_ao", "speed_ao")
AHEAD_DAYS = 7  # luôn có sẵn phân vùng cho hôm nay + 7 ngày tới
LOCK_WAIT_S = 5


def _parse_bound(desc: str | None) -> datetime | None:
    if desc is None or desc.strip().upper() == "MAXVALUE":
        return None
    return datetime.fromisoformat(desc.strip().strip("'"))


def list_partitions(conn, table: str) -> list[tuple[str, datetime | None]]:
    rows = conn.execute(
        text(
            "SELECT PARTITION_NAME, PARTITION_DESCRIPTION FROM information_schema.PARTITIONS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :t ORDER BY PARTITION_ORDINAL_POSITION"
        ),
        {"t": table},
    ).all()
    return [(r[0], _parse_bound(r[1])) for r in rows if r[0] is not None]


def schema_ready(conn) -> tuple[bool, str]:
    """Đã chạy feat002_up.sql + feat003_up.sql chưa: 2 bảng có phân vùng pmax, events có cột machine,
    đủ cột FEAT-003 và 4 ngõ ra analog có dấu. Chưa đủ → backend chỉ ghi bộ đệm, không ghi DB."""
    for table in TABLES:
        parts = list_partitions(conn, table)
        if not parts:
            return False, f"Thiếu bảng phân vùng `{table}` — chưa chạy backend/migrations/feat002_up.sql"
        if parts[-1][1] is not None:
            return False, f"Bảng `{table}` thiếu phân vùng pmax (MAXVALUE)"
    has_machine = conn.execute(
        text(
            "SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() "
            "AND TABLE_NAME = 'events' AND COLUMN_NAME = 'machine'"
        )
    ).scalar()
    if not has_machine:
        return False, "Bảng events chưa có cột machine — chưa chạy feat002_up.sql"
    for table in TABLES:
        cols = dict(conn.execute(
            text(
                "SELECT COLUMN_NAME, COLUMN_TYPE FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :t"
            ),
            {"t": table},
        ).all())
        missing = [c for c in FEAT003_COLS if c not in cols]
        if missing:
            return False, f"Bảng `{table}` thiếu cột {', '.join(missing)} — chưa chạy backend/migrations/feat003_up.sql"
        unsigned = [c for c in FEAT003_SIGNED if "unsigned" in str(cols.get(c, "")).lower()]
        if unsigned:
            return False, (f"Bảng `{table}`: cột {', '.join(unsigned)} còn không dấu — "
                           "chưa chạy backend/migrations/feat003_up.sql")
    return True, ""


def _step(b: datetime, unit: str, n: int = 1) -> datetime:
    """Lùi/tiến n ngày hoặc n tháng (mốc tháng luôn là ngày 1)."""
    if unit == "day":
        return b + timedelta(days=n)
    m = b.year * 12 + (b.month - 1) + n
    return datetime(m // 12, m % 12 + 1, 1)


def _name(lo: datetime, unit: str) -> str:
    return f"p{lo:%Y%m%d}" if unit == "day" else f"p{lo:%Y%m}"


def plan_changes(parts, unit: str, today: date, keep_days: int):
    """→ (danh sách (tên, mốc trên) cần thêm, tên phân vùng cần xoá).

    Hàm thuần để test với đồng hồ giả. Phân vùng có mốc trên ≤ (hôm nay − keep_days)
    chỉ chứa dữ liệu cũ hơn hạn → xoá.
    """
    midnight = datetime(today.year, today.month, today.day)
    ranges = [(n, b) for n, b in parts if b is not None]
    if unit == "day":
        target = midnight + timedelta(days=AHEAD_DAYS + 1)
        first_lo = midnight
    else:
        ahead = midnight + timedelta(days=AHEAD_DAYS)
        target = _step(datetime(ahead.year, ahead.month, 1), "month")
        first_lo = datetime(today.year, today.month, 1)
    lo = ranges[-1][1] if ranges else first_lo
    add = []
    while lo < target:
        hi = _step(lo, unit)
        add.append((_name(lo, unit), hi))
        lo = hi
    cutoff = midnight - timedelta(days=keep_days)
    drop = [n for n, b in ranges if b <= cutoff]
    if drop and len(drop) == len(ranges) and not add:
        drop = drop[:-1]  # bảng RANGE luôn giữ ít nhất 1 phân vùng có giới hạn
    return add, drop


def maintain(engine, keep: dict[str, int], today: date | None = None) -> dict:
    """Tạo trước phân vùng, xoá phân vùng hết hạn. Trả về tóm tắt; lỗi thì ném ra."""
    today = today or date.today()
    summary = {}
    with engine.connect() as conn:
        conn.execute(text(f"SET SESSION lock_wait_timeout = {LOCK_WAIT_S}"))
        try:
            _maintain(conn, keep, today, summary)
        finally:  # kết nối quay về pool: trả giá trị mặc định cho luồng ghi / API
            conn.execute(text("SET SESSION lock_wait_timeout = @@GLOBAL.lock_wait_timeout"))
    return summary


def _maintain(conn, keep: dict[str, int], today: date, summary: dict) -> None:
    for table, unit in TABLES.items():
        add, drop = plan_changes(list_partitions(conn, table), unit, today, keep[table])
        if add:
            defs = [f"PARTITION {n} VALUES LESS THAN ('{b:%Y-%m-%d %H:%M:%S}')" for n, b in add]
            defs.append("PARTITION pmax VALUES LESS THAN (MAXVALUE)")
            conn.execute(text(f"ALTER TABLE `{table}` REORGANIZE PARTITION pmax INTO ({', '.join(defs)})"))
        if drop:
            conn.execute(text(f"ALTER TABLE `{table}` DROP PARTITION {', '.join(drop)}"))
        conn.commit()
        summary[table] = {"added": [n for n, _ in add], "dropped": drop}


class PartitionKeeper:
    """Chạy maintain() lúc khởi động và mỗi ngày sau 02:00; lỗi thì thử lại sau 10 phút."""

    def __init__(self, engine, keep: dict[str, int], ready_fn):
        self.engine = engine
        self.keep = keep
        self.ready_fn = ready_fn  # chỉ chạy khi schema đã sẵn sàng
        self.last_ok: date | None = None
        self.last_error = ""
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="partitions", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _due(self) -> bool:
        now = datetime.now()
        if self.last_ok is None:
            return True
        return self.last_ok < now.date() and now.hour >= 2

    def _run(self) -> None:
        while not self._stop.is_set():
            if self._due() and self.ready_fn():
                try:
                    summary = maintain(self.engine, self.keep)
                    self.last_ok, self.last_error = date.today(), ""
                    log.info("Phân vùng: %s", summary)
                except Exception as exc:
                    self.last_error = f"{type(exc).__name__}: {exc}"
                    log.warning("Bảo trì phân vùng lỗi (thử lại sau 10 phút): %s", exc)
            self._stop.wait(600 if self.last_error else 60)
