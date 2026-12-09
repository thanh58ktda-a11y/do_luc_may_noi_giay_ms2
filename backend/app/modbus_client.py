"""Đọc Modbus TCP từ PLC Fatek. Chỉ đọc.

Bản đồ đã kiểm chứng trên máy ngày 08/12/2026:
- R thanh ghi  → holding, địa chỉ 0-based = số R
- D thanh ghi  → holding, địa chỉ = 6000 + số D
- X ngõ vào    → coil, địa chỉ = 1000 + số X
- M rơ-le      → coil, địa chỉ = 2000 + số M
- Y ngõ ra     → coil, địa chỉ = số Y
- PLC trả lời mọi unit id (dùng unit_id=1).

FEAT-003: khối bit (X0–X35 gói thành 1 số, đọc mỗi vòng) và khối luân phiên (Y, R900–R1004,
R640, R50): mỗi vòng đọc tối đa 1 khối luân phiên, chỉ khi vòng còn thời gian; lỗi khối
luân phiên chỉ làm khối đó trống, không làm hỏng cả vòng.
"""

from __future__ import annotations

import logging
import socket
import struct
import time
from collections import deque

from pymodbus.client import ModbusTcpClient

from .tags import DeviceSpec, RotBlock, Tag

log = logging.getLogger(__name__)

ROTATE_BUDGET_S = 0.095  # chỉ đọc khối luân phiên nếu vòng mới dùng ≤ 95 ms (125 − 30, plan §3.2)
ROTATE_STALE_S = 2.0  # khối quá 2 s chưa đọc lại → để trống (NULL)
# Lưới an toàn: khối đến lượt đã quá 1 s chưa đọc được thì đọc luôn dù vòng đã hết thời gian
# (vòng thật có lúc > 95 ms liên tục, vd khi 2 tiến trình cùng đọc PLC: không có lưới này thì
# ĐK cuộn R1004 không bao giờ được đọc). Giữ tuổi mỗi khối ≈ ≤ 1,1–1,3 s (tiêu chí plan §3.2: p95 ≤ 1,5 s).
ROTATE_FORCE_S = 1.0
ROTATE_FAIL_LOG = 3  # lỗi liền 3 lần thì ghi log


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


def _decode16(value: int, typ: str) -> int:
    return struct.unpack(">h", struct.pack(">H", value))[0] if typ == "int16" else value


def _pack_bits(bits, count: int) -> int:
    """Danh sách bit (pymodbus đệm tới bội số 8) → số nguyên, bit i = phần tử i."""
    v = 0
    for i in range(count):
        if bits[i]:
            v |= 1 << i
    return v


class _BlockError(Exception):
    """PLC trả mã lỗi Modbus cho một khối (kết nối vẫn dùng được)."""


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
        # Coil nằm trong một khối bit (vd X10 trong X0–X35) lấy từ khối đó, không đọc riêng.
        blocks = list(spec.bit_blocks.values())
        self._block_tags = {b.key: [t for t in spec.coils.values() if b.addr <= t.addr < b.addr + b.count]
                            for b in blocks}
        in_block = {t.key for ts in self._block_tags.values() for t in ts}
        self._coils = _clusters([t for t in spec.coils.values() if t.key not in in_block],
                                gap=spec.coil_gap, limit=1900, breaks=spec.coil_breaks)
        self._slow_vals: dict[str, float] = {}
        self._slow_at = float("-inf")
        self.requests = sum(map(len, (self._fast, self._inputs, self._coils))) + len(blocks)
        # Khối luân phiên: giá trị gần nhất + lúc đọc được, theo từng khối.
        self.rotate_budget_s = ROTATE_BUDGET_S
        self._rot_i = 0
        self._rot_vals: dict[str, dict] = {}
        self._rot_at: dict[str, float] = {}
        self._rot_fails: dict[str, int] = {b.key: 0 for b in spec.rotate}
        self._rot_gaps: dict[str, deque] = {b.key: deque(maxlen=4800) for b in spec.rotate}
        self._rot_last_ok: dict[str, float] = {}  # lần đọc được gần nhất, không xoá khi lỗi (thống kê tuổi)
        self.rot_skipped = 0  # số vòng không đủ thời gian đọc khối luân phiên
        self.rot_forced = 0  # số lần đọc ép vì khối đến lượt đã quá ROTATE_FORCE_S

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

    def _read_bits(self, addr: int, count: int) -> list:
        resp = _read(self.client.read_coils, addr, count, self.spec.unit_id)
        if resp is None or resp.isError():
            raise _BlockError(f"Modbus coil trả lỗi: {resp}")
        bits = list(resp.bits)
        if len(bits) < count:
            raise _BlockError(f"Modbus coil trả thiếu bit ({len(bits)} < {count})")
        return bits

    def _read_rotate(self, blk: RotBlock) -> dict:
        if blk.area == "coil":
            return {blk.key: _pack_bits(self._read_bits(blk.addr, blk.count), blk.count)}
        resp = _read(self.client.read_holding_registers, blk.addr, blk.count, self.spec.unit_id)
        if resp is None or resp.isError():
            raise _BlockError(f"Modbus trả lỗi: {resp}")
        regs = list(resp.registers)
        if len(regs) < blk.count:
            raise _BlockError(f"Modbus trả thiếu thanh ghi ({len(regs)} < {blk.count})")
        return {f.key: _decode16(regs[f.offset], f.type) for f in blk.fields}

    def _rotate_step(self, t0: float) -> None:
        """Đọc khối luân phiên kế tiếp nếu vòng còn thời gian; không đủ thì để vòng sau (đúng khối đó)."""
        if not self.spec.rotate:
            return
        blk = self.spec.rotate[self._rot_i]
        if time.perf_counter() - t0 > self.rotate_budget_s:
            at = self._rot_at.get(blk.key)
            if at is not None and time.monotonic() - at < ROTATE_FORCE_S:
                self.rot_skipped += 1
                return
            self.rot_forced += 1  # quá hạn: đọc luôn (vòng này dài thêm 1 lần hỏi)
        self._rot_i = (self._rot_i + 1) % len(self.spec.rotate)
        try:
            vals = self._read_rotate(blk)
        except _BlockError as exc:  # PLC trả mã lỗi: kết nối vẫn tốt, chỉ khối này trống
            self._rot_fail(blk, exc)
            return
        except Exception as exc:
            # Hết giờ / lỗi socket giữa chừng: khối này trống, các giá trị đã đọc của vòng vẫn dùng.
            # Bỏ socket để vòng sau mở lại (tránh nhận nhầm câu trả lời muộn của lần hỏi này).
            self._rot_fail(blk, exc)
            self.reset()
            return
        now = time.monotonic()
        prev = self._rot_last_ok.get(blk.key)
        if prev is not None:  # khoảng cách tính cả thời gian khối bị lỗi (DA1-10)
            self._rot_gaps[blk.key].append(now - prev)
        self._rot_vals[blk.key], self._rot_at[blk.key] = vals, now
        self._rot_last_ok[blk.key] = now
        self._rot_fails[blk.key] = 0

    def _rot_fail(self, blk: RotBlock, exc: Exception) -> None:
        self._rot_fails[blk.key] += 1
        self._rot_vals.pop(blk.key, None)
        self._rot_at.pop(blk.key, None)
        if self._rot_fails[blk.key] == ROTATE_FAIL_LOG:
            log.warning("%s: khối luân phiên %s lỗi %d lần liền (%s: %s) – để trống tới khi đọc lại được",
                        self.spec.name, blk.key, ROTATE_FAIL_LOG, type(exc).__name__, exc)

    def rotate_stats(self) -> dict:
        """Tuổi khối luân phiên: khoảng cách giữa 2 lần đọc được liên tiếp (p50/p95/max, giây)."""
        out = {"skipped": self.rot_skipped, "forced": self.rot_forced}
        for key, gaps in self._rot_gaps.items():
            d = sorted(gaps)
            if not d:
                out[key] = {"n": 0, "fails": self._rot_fails[key]}
                continue
            out[key] = {"n": len(d), "p50_s": round(d[len(d) // 2], 3),
                        "p95_s": round(d[min(len(d) - 1, int(0.95 * len(d)))], 3),
                        "max_s": round(d[-1], 3), "fails": self._rot_fails[key]}
        return out

    def read(self) -> tuple[dict[str, float | bool | int | None], bool]:
        values: dict[str, float | bool | int | None] = {k: None for k in self.spec.all_keys}
        t0 = time.perf_counter()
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
                bits = self._read_bits(lo, hi - lo)
                for tag in group:
                    values[tag.key] = bool(bits[tag.addr - lo])

            for blk in self.spec.bit_blocks.values():
                bits = self._read_bits(blk.addr, blk.count)
                values[blk.key] = _pack_bits(bits, blk.count)
                for tag in self._block_tags[blk.key]:
                    values[tag.key] = bool(bits[tag.addr - blk.addr])
        except Exception as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            self._slow_at = float("-inf")  # kết nối lại thì đọc lại ngay giá trị chậm
            self.reset()
            return values, False

        self._rotate_step(t0)
        now = time.monotonic()
        for blk in self.spec.rotate:
            at = self._rot_at.get(blk.key)
            if at is not None and now - at <= ROTATE_STALE_S:
                values.update(self._rot_vals[blk.key])
        self.last_error = ""
        return values, True
