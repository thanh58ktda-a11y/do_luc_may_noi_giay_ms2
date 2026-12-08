"""Đọc Modbus TCP từ PLC Fatek. Chỉ đọc.

Bản đồ đã kiểm chứng trên máy ngày 08/12/2026:
- R thanh ghi  → holding, địa chỉ 0-based = số R
- D thanh ghi  → holding, địa chỉ = 6000 + số D
- X ngõ vào    → coil, địa chỉ = 1000 + số X
- M rơ-le      → coil, địa chỉ = 2000 + số M
- PLC trả lời mọi unit id (dùng unit_id=1).
"""

from __future__ import annotations

import struct

from pymodbus.client import ModbusTcpClient

from .tags import DeviceSpec, Tag


def _decode(regs: list[int], offset: int, tag: Tag) -> float:
    if tag.type == "int16":
        raw = struct.unpack(">h", struct.pack(">H", regs[offset]))[0]
    elif tag.type == "uint16":
        raw = regs[offset]
    elif tag.type == "int32":
        raw = struct.unpack(">i", struct.pack(">HH", regs[offset], regs[offset + 1]))[0]
    elif tag.type == "uint32":
        raw = struct.unpack(">I", struct.pack(">HH", regs[offset], regs[offset + 1]))[0]
    else:
        raise ValueError(f"Kiểu tag không hỗ trợ: {tag.type}")
    return round(raw * tag.scale, 4)


def _read(read_fn, address: int, count: int, unit_id: int):
    """Tương thích pymodbus 3.6 (slave=) và 3.7+ (device_id=)."""
    try:
        return read_fn(address, count=count, slave=unit_id)
    except TypeError:
        return read_fn(address, count=count, device_id=unit_id)


class ModbusDevice:
    def __init__(self, spec: DeviceSpec):
        self.spec = spec
        self.last_error = ""
        self.client = ModbusTcpClient(
            spec.host, port=spec.port, timeout=spec.timeout, retries=0
        )

    def close(self) -> None:
        try:
            self.client.close()
        except Exception:
            pass

    def read(self) -> tuple[dict[str, float | bool | None], bool]:
        values: dict[str, float | bool | None] = {k: None for k in self.spec.all_tags}
        try:
            if not self.client.connected and not self.client.connect():
                raise ConnectionError(f"không mở được {self.spec.host}:{self.spec.port}")

            for tags, read_fn in (
                (self.spec.holding, self.client.read_holding_registers),
                (self.spec.input, self.client.read_input_registers),
            ):
                if not tags:
                    continue
                lo = min(t.addr for t in tags.values())
                hi = max(t.addr + t.width for t in tags.values())
                resp = _read(read_fn, lo, hi - lo, self.spec.unit_id)
                if resp is None or resp.isError():
                    raise IOError(f"Modbus trả lỗi: {resp}")
                regs = list(resp.registers)
                for tag in tags.values():
                    off = tag.addr - lo
                    if off + tag.width <= len(regs):
                        values[tag.key] = _decode(regs, off, tag)

            if self.spec.coils:
                lo = min(t.addr for t in self.spec.coils.values())
                hi = max(t.addr + 1 for t in self.spec.coils.values())
                resp = _read(self.client.read_coils, lo, hi - lo, self.spec.unit_id)
                if resp is None or resp.isError():
                    raise IOError(f"Modbus coil trả lỗi: {resp}")
                bits = list(resp.bits)
                for tag in self.spec.coils.values():
                    off = tag.addr - lo
                    if off < len(bits):
                        values[tag.key] = bool(bits[off])

            self.last_error = ""
            return values, True
        except Exception as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            self.close()
            return values, False
