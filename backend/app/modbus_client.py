"""Đọc Modbus TCP từ PLC Fatek. Chỉ đọc.

Bản đồ đã kiểm chứng trên máy ngày 08/12/2026:
- R thanh ghi  → holding, địa chỉ 0-based = số R
- D thanh ghi  → holding, địa chỉ = 6000 + số D
- X ngõ vào    → coil, địa chỉ = 1000 + số X
- M rơ-le      → coil, địa chỉ = 2000 + số M
- PLC trả lời mọi unit id (dùng unit_id=1).
"""

from __future__ import annotations

import socket
import struct
import time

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


def _clusters(tags: list[Tag], gap: int = 40, limit: int = 120, breaks: tuple[int, ...] = ()):
    """Gom tag thành các khối đọc liền nhau (Modbus đọc tối đa ~125 thanh ghi/lần).

    Dải lớn (vd R100 → D1020) bị PLC từ chối nếu đọc một khối, nên chia thành
    các cụm cách nhau ≤ `gap` thanh ghi và dài tối đa `limit` thanh ghi.
    `breaks`: ranh giới vùng nhớ không được vắt qua (vd coil X 1000+ và M 2000+:
    PLC Fatek từ chối khối 1006–2004, mã lỗi 2, đã thử 08/12/2026).
    """
    ordered = sorted(tags, key=lambda t: t.addr)
    out: list[tuple[int, int, list[Tag]]] = []
    cur: list[Tag] = []
    cur_lo = cur_hi = 0
    for tag in ordered:
        nlo = tag.addr if not cur else min(cur_lo, tag.addr)
        nhi = tag.addr + tag.width if not cur else max(cur_hi, tag.addr + tag.width)
        crosses = any(cur_lo < b <= tag.addr for b in breaks)
        if cur and (tag.addr - cur_hi > gap or nhi - nlo > limit or crosses):
            out.append((cur_lo, cur_hi, cur))
            cur, nlo, nhi = [], tag.addr, tag.addr + tag.width
        cur.append(tag)
        cur_lo, cur_hi = nlo, nhi
    if cur:
        out.append((cur_lo, cur_hi, cur))
    return out


class ModbusDevice:
    def __init__(self, spec: DeviceSpec):
        self.spec = spec
        self.last_error = ""
        self.client = self._new_client()
        # Cụm đọc tính một lần. Tag "slow" (ĐK cuộn...) đọc mỗi slow_period_s, còn lại mỗi vòng.
        regs = list(spec.holding.values())
        self._fast = _clusters([t for t in regs if not t.slow], gap=spec.reg_gap)
        self._slow = _clusters([t for t in regs if t.slow], gap=spec.reg_gap)
        self._inputs = _clusters(list(spec.input.values()), gap=spec.reg_gap)
        self._coils = _clusters(list(spec.coils.values()), gap=spec.coil_gap, limit=1900,
                                 breaks=spec.coil_breaks)
        self._slow_vals: dict[str, float] = {}
        self._slow_at = float("-inf")
        self.requests = sum(map(len, (self._fast, self._inputs, self._coils)))

    def _new_client(self) -> ModbusTcpClient:
        return ModbusTcpClient(
            self.spec.host, port=self.spec.port, timeout=self.spec.timeout, retries=0
        )

    def close(self) -> None:
        try:
            self.client.close()
        except Exception:
            pass

    def reset(self) -> None:
        """Bỏ hẳn client cũ, tạo client mới.

        Chỉ close() rồi connect() lại trên cùng đối tượng pymodbus thì có lúc
        kẹt mãi ở "No response received" dù PLC vẫn trả lời bình thường
        (gặp ngày 08/12/2026: kẹt từ 15:27, client mới thì đọc được ngay).
        """
        self.close()
        self.client = self._new_client()

    def _connect(self) -> None:
        """Tự mở socket TCP cho client pymodbus, thử tối đa 2 lần.

        Không dùng ModbusTcpClient.connect(): hàm đó nuốt lỗi (chỉ trả False), và
        ngày 08/12/2026 backend chạy lâu có lúc lần mở đầu tiên thất bại mãi trong
        khi một socket mở ngay sau đó lại được. pymodbus chỉ cần `client.socket`
        là socket đã kết nối (giống hệt cách connect() của nó làm).
        """
        last: OSError | None = None
        for _ in range(2):
            try:
                self.client.socket = socket.create_connection(
                    (self.spec.host, self.spec.port), timeout=self.spec.timeout
                )
                return
            except OSError as exc:
                last = exc
        raise ConnectionError(
            f"không mở được {self.spec.host}:{self.spec.port} ({type(last).__name__}: {last})"
        )

    def _regs(self, read_fn, clusters, values) -> None:
        for lo, hi, group in clusters:
            resp = _read(read_fn, lo, hi - lo, self.spec.unit_id)
            if resp is None or resp.isError():
                raise IOError(f"Modbus trả lỗi: {resp}")
            regs = list(resp.registers)
            for tag in group:
                off = tag.addr - lo
                if off + tag.width <= len(regs):
                    values[tag.key] = _decode(regs, off, tag)

    def read(self) -> tuple[dict[str, float | bool | None], bool]:
        values: dict[str, float | bool | None] = {k: None for k in self.spec.all_tags}
        try:
            if not self.client.connected:
                self._connect()

            self._regs(self.client.read_holding_registers, self._fast, values)
            self._regs(self.client.read_input_registers, self._inputs, values)
            now = time.monotonic()
            if self._slow and now - self._slow_at >= self.spec.slow_period_s:
                slow: dict[str, float | bool | None] = {}
                self._regs(self.client.read_holding_registers, self._slow, slow)
                self._slow_vals, self._slow_at = slow, now
            values.update(self._slow_vals)

            for lo, hi, group in self._coils:
                resp = _read(self.client.read_coils, lo, hi - lo, self.spec.unit_id)
                if resp is None or resp.isError():
                    raise IOError(f"Modbus coil trả lỗi: {resp}")
                bits = list(resp.bits)
                for tag in group:
                    off = tag.addr - lo
                    if off < len(bits):
                        values[tag.key] = bool(bits[off])

            self.last_error = ""
            return values, True
        except Exception as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            self._slow_at = float("-inf")  # kết nối lại thì đọc lại ngay giá trị chậm
            self.reset()
            return values, False
