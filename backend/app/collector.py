"""Bộ điều phối thu thập 5 máy (FEAT-002).

    5 × MachineCollector (mỗi máy một luồng đọc PLC)
        └─► DbWriter (một luồng ghi, hàng đợi có giới hạn) ─► MySQL / bộ đệm JSONL
    PartitionKeeper: tạo trước / xoá phân vùng hết hạn (khởi động + mỗi ngày sau 02:00)

Không có chế độ mô phỏng: mất PLC thì máy đó để trống số, không lưu gì.
"""

from __future__ import annotations

import logging

from . import db
from .buffer import SpoolBuffer
from .machine import MachineCollector
from .partitions import PartitionKeeper
from .tags import TagConfig
from .writer import DbWriter

log = logging.getLogger(__name__)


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

    def start(self) -> None:
        self.writer.start()
        for m in self.machines.values():
            m.start()
        self.keeper.start()

    def stop(self) -> None:
        for m in self.machines.values():
            m.stop()
        self.keeper.stop()
        self.writer.stop()  # sau cùng: ghi nốt lô cuối của các máy

    def get(self, code: str) -> MachineCollector | None:
        return self.machines.get((code or "").upper())
