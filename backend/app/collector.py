"""Bộ điều phối thu thập 5 máy (FEAT-002).

    5 × MachineCollector (mỗi máy một luồng đọc PLC)
        └─► DbWriter (một luồng ghi, hàng đợi có giới hạn) ─► MySQL / bộ đệm JSONL
    PartitionKeeper: tạo trước / xoá phân vùng hết hạn (khởi động + mỗi ngày sau 02:00)
    SpliceChecker (GĐ4): chấm từng lần nối X10 → splice_checks

Không có chế độ mô phỏng: mất PLC thì máy đó để trống số, không lưu gì.
"""

from __future__ import annotations

import logging

from . import db
from .buffer import SpoolBuffer
from .checks import SpliceChecker
from .machine import MachineCollector
from .partitions import PartitionKeeper
from .tags import TagConfig
from .writer import DbWriter

log = logging.getLogger(__name__)
CHECK_QUEUE_MAX = 1000  # hàng đợi ghi còn ≥ ngần này dòng → luồng chấm chờ


class Hub:
    def __init__(self, cfg: TagConfig, buffer: SpoolBuffer, db_ok: bool):
        self.cfg = cfg
        self.buffer = buffer
        self.writer = DbWriter(db.engine, buffer, db_ok)
        self.machines: dict[str, MachineCollector] = {
            code: MachineCollector(spec, cfg, self.writer) for code, spec in cfg.machines.items()
        }
        self.keeper = PartitionKeeper(
            db.engine,
            {"samples2": cfg.samples_days, "splice_samples": cfg.splice_days},
            ready_fn=lambda: self.writer.db_ok,
        )
        # GĐ4: chấm từng lần nối — chỉ khi dữ liệu đã lên DB hết (bộ đệm rỗng, hàng đợi ghi nhẹ)
        self.checker = SpliceChecker(db.engine, ready_fn=self._data_settled, splice_days=cfg.splice_days)

    def _data_settled(self) -> bool:
        return self.writer.db_ok and self.buffer.count() == 0 and self.writer.queue_size < CHECK_QUEUE_MAX

    def start(self) -> None:
        self.writer.start()
        for m in self.machines.values():
            m.start()
        self.keeper.start()
        self.checker.start()

    def stop(self) -> None:
        self.checker.stop()
        for m in self.machines.values():
            m.stop()
        self.keeper.stop()
        self.writer.stop()  # sau cùng: ghi nốt lô cuối của các máy

    def get(self, code: str) -> MachineCollector | None:
        return self.machines.get((code or "").upper())
