"""Cấu hình 5 máy nối giấy: một bảng địa chỉ chung (profile) + danh sách máy.

Địa chỉ PLC đã đối chiếu trực tiếp với chương trình PLC (file `comment` của
WinProladder) và HMI Weintek ngày 08/12/2026, đọc thử cả 5 PLC cùng ngày.
`config/tags.json` là nguồn danh mục máy duy nhất.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .config import get_settings

DEFAULT_THRESHOLDS: dict[str, float] = {
    "dancer_min": 1500.0,
    "dancer_splice_min": 1000.0,
    "dancer_max": 3300.0,
    "torque_pct_hmi_max": 50.0,
    "torque_pct_warn": 45.0,
    "brake_full": 8000.0,
    "speed_warn_mpm": 250.0,
    # Hằng số trong chương trình PLC (FIX-002; mặc định = máy Sóng C, máy khác ghi đè trong
    # config/tags.json → machines[].thresholds). Nguồn: D:\May song_2\CTR PLC+HMI\MAY NOI n.
    "pid_rst_lo": 1500.0,       # xe con VÀO dải (lo, hi) → PLC xoá R528 (PID) trong 1 s (T15)
    "pid_rst_hi": 2000.0,
    "ao_zero_speed": 5.0,       # R114 < mức này (không X8) → PLC đặt R3907 (giới hạn tốc độ) = 0
    "brake_base_speed": 20.0,   # R114 < mức này → R3904 = R544 (Base), không theo vòng PID
    # FEAT-003 (plan §4.3). "Đang chạy" = tốc độ ≥ brake_base_speed của máy (F13).
    "floor_s": 3.0,
    "cap_s": 3.0,
    "drift_max": 200.0,  # lệch R500 khi chạm cữ X6 / X9
    "side_change_max_s": 15.0,
    "dia_conv_max_s": 20.0,
    # brake_cap chỉ báo khi xe con dưới mức này (kho chưa đầy). Mức cố định theo máy, KHÔNG dùng R502:
    # R502 là SV động (R500 − 500 trong Pass/M5 rồi tăng dần về 2900, ladder L422–438) — kiểm toán DB2-01.
    "cap_dancer_below": 2900.0,
    # Mức kẹp lệnh phanh A (R554) của PLC. Ladder SC (L770–800): R554 > 2000 → 1800; < 100 → 100 khi ĐK > 250.
    "brake_cap_level": 1800.0,
    "brake_floor_level": 100.0,
}

# Mặc định theo máy (đè DEFAULT_THRESHOLDS + "thresholds" chung; "thresholds" của máy trong tags.json đè lại).
# Số đo thật samples2 08–09/12/2026: SC/SB nằm ở 1800 (3363 / 1740 mẫu khi chạy), GM/MB/MC kẹp trần ở 2000
# (MC 2858 mẫu, liền tới 837 s), số mẫu đúng 1800 chỉ 0/0/3 — chương trình PLC các máy này khác file ladder SC
# (kiểm toán DB3-01, anh Dũng chọn "đặt mức riêng cho từng máy" 09/12/2026).
# Sàn (DB4-01, anh Dũng chọn "MB 20, GM 70" 09/12/2026): MB kẹp ở 20 (994 mẫu, 0 mẫu dưới 20, liền tới 93,7 s);
# GM chủ yếu ở 70 (1228 mẫu, 0 mẫu dưới 70) — GM còn các bậc 100/150 chưa giải thích, chờ ladder GM.
MACHINE_THRESHOLDS: dict[str, dict[str, float]] = {
    "GM": {"brake_cap_level": 2000.0, "brake_floor_level": 70.0},
    "MB": {"brake_cap_level": 2000.0, "brake_floor_level": 20.0},
    "MC": {"brake_cap_level": 2000.0},
}

# Kiểu được phép cho thanh ghi: DB lưu SMALLINT nên chỉ nhận số 16 bit, scale = 1.
REG_TYPES = ("int16", "uint16")
# Khối bit gói thành một số nguyên: xbits lưu BIGINT UNSIGNED (≤ 64 bit), ybits INT UNSIGNED (≤ 32 bit).
BIT_BLOCK_MAX = {"xbits": 64, "ybits": 32}
MAX_REGS = 120  # một lần đọc thanh ghi (PLC từ chối khối lớn)
MAX_BITS = 1900  # một lần đọc coil


@dataclass(frozen=True)
class Tag:
    key: str
    addr: int
    type: str = "uint16"
    scale: float = 1.0
    label: str = ""
    unit: str = ""
    slow: bool = False  # đọc mỗi slow_period_s thay vì mỗi vòng (giá trị thay đổi chậm)

    @property
    def width(self) -> int:
        return 2 if self.type in ("int32", "uint32") else 1


@dataclass(frozen=True)
class BitBlock:
    """Một dải coil đọc liền, gói thành số nguyên: bit i = coil (addr + i)."""

    key: str
    addr: int
    count: int
    label: str = ""


@dataclass(frozen=True)
class RotField:
    key: str
    offset: int
    type: str = "uint16"
    label: str = ""
    unit: str = ""


@dataclass(frozen=True)
class RotBlock:
    """Khối đọc luân phiên (FEAT-003 §3.2): mỗi vòng đọc tối đa 1 khối, chỉ khi vòng còn thời gian.

    area "coil": một khối bit (giá trị = số nguyên gói bit, khóa = key).
    area "holding": các trường `fields` (khóa riêng, offset trong khối).
    """

    key: str
    area: str
    addr: int
    count: int
    fields: tuple[RotField, ...] = ()
    label: str = ""

    @property
    def keys(self) -> tuple[str, ...]:
        return (self.key,) if self.area == "coil" else tuple(f.key for f in self.fields)


@dataclass
class DeviceSpec:
    name: str
    unit_id: int
    host: str
    port: int
    timeout: float
    holding: dict[str, Tag] = field(default_factory=dict)
    input: dict[str, Tag] = field(default_factory=dict)
    coils: dict[str, Tag] = field(default_factory=dict)
    reg_gap: int = 40
    coil_gap: int = 40
    coil_breaks: tuple[int, ...] = ()
    slow_period_s: float = 1.0
    bit_blocks: dict[str, BitBlock] = field(default_factory=dict)
    rotate: tuple[RotBlock, ...] = ()

    @property
    def all_tags(self) -> dict[str, Tag]:
        return {**self.holding, **self.input, **self.coils}

    @property
    def all_keys(self) -> list[str]:
        """Mọi khóa giá trị mà một lần đọc trả về (tag + khối bit + trường luân phiên)."""
        keys = list(self.all_tags) + list(self.bit_blocks)
        for blk in self.rotate:
            keys.extend(blk.keys)
        return keys


@dataclass
class MachineSpec:
    code: str
    name: str
    sort_no: int
    device: DeviceSpec
    thresholds: dict[str, float]
    provisional: bool  # ngưỡng tạm (chưa đối chiếu dữ liệu nối của chính máy này)

    @property
    def host(self) -> str:
        return self.device.host


@dataclass
class TagConfig:
    poll_hz: float
    save_period_s: float  # mẫu thường: 1 mẫu / save_period_s giây / máy
    splice_pre_s: float  # mẫu dày: từ X10 − splice_pre_s
    splice_post_s: float  # ... tới X10 + splice_post_s
    samples_days: int
    splice_days: int
    thresholds: dict[str, float]
    machines: dict[str, MachineSpec]  # theo thứ tự dây chuyền

    @property
    def codes(self) -> list[str]:
        return list(self.machines)



def _parse_tags(raw: dict, *, coils: bool = False) -> dict[str, Tag]:
    out: dict[str, Tag] = {}
    for key, spec in raw.items():
        tag = Tag(
            key=key,
            addr=int(spec["addr"]),
            type=spec.get("type", "bool" if coils else "uint16"),
            scale=float(spec.get("scale", 1)),
            label=spec.get("label", key),
            unit=spec.get("unit", ""),
            slow=bool(spec.get("slow", False)),
        )
        if not coils and (tag.type not in REG_TYPES or tag.scale != 1):
            raise ValueError(
                f"Tag {key}: chỉ nhận int16/uint16 với scale 1 (DB lưu SMALLINT), "
                f"đang khai {tag.type} × {tag.scale}"
            )
        out[key] = tag
    return out


def _parse_bit_blocks(raw: dict) -> dict[str, BitBlock]:
    out: dict[str, BitBlock] = {}
    for key, spec in raw.items():
        if spec.get("area", "coil") != "coil":
            raise ValueError(f"bit_blocks.{key}: chỉ hỗ trợ area 'coil'")
        blk = BitBlock(key=key, addr=int(spec["addr"]), count=int(spec["count"]), label=spec.get("label", key))
        limit = BIT_BLOCK_MAX.get(key)
        if limit is None:
            raise ValueError(f"bit_blocks.{key}: không có cột lưu trong DB (chỉ nhận {sorted(BIT_BLOCK_MAX)})")
        if not 1 <= blk.count <= limit:
            raise ValueError(f"bit_blocks.{key}: count phải 1…{limit}, đang {blk.count}")
        out[key] = blk
    return out


def _parse_rotate(raw: list) -> tuple[RotBlock, ...]:
    out: list[RotBlock] = []
    for spec in raw:
        key, area = spec["key"], spec.get("area", "holding")
        addr, count = int(spec["addr"]), int(spec["count"])
        if area == "coil":
            limit = BIT_BLOCK_MAX.get(key)
            if limit is None or not 1 <= count <= limit:
                raise ValueError(f"rotate.{key}: khối bit phải có cột lưu ({sorted(BIT_BLOCK_MAX)}) và count ≤ cỡ cột")
            out.append(RotBlock(key=key, area=area, addr=addr, count=count, label=spec.get("label", key)))
            continue
        if area != "holding":
            raise ValueError(f"rotate.{key}: area phải 'holding' hoặc 'coil'")
        if not 1 <= count <= MAX_REGS:
            raise ValueError(f"rotate.{key}: count phải 1…{MAX_REGS}")
        fields_raw = spec.get("fields") or {key: {"offset": 0, "type": spec.get("type", "uint16"),
                                                   "label": spec.get("label", key), "unit": spec.get("unit", "")}}
        fields = []
        for fk, fs in fields_raw.items():
            f = RotField(key=fk, offset=int(fs.get("offset", 0)), type=fs.get("type", "uint16"),
                         label=fs.get("label", fk), unit=fs.get("unit", ""))
            if f.type not in REG_TYPES or not 0 <= f.offset < count:
                raise ValueError(f"rotate.{key}.{fk}: kiểu int16/uint16 và offset trong khối")
            fields.append(f)
        out.append(RotBlock(key=key, area=area, addr=addr, count=count, fields=tuple(fields),
                            label=spec.get("label", key)))
    return tuple(out)


def parse_config(raw: dict) -> TagConfig:
    profile = raw.get("profile")
    if not profile or not raw.get("machines"):
        raise ValueError("config/tags.json thiếu khối 'profile' hoặc 'machines' (định dạng FEAT-002)")
    holding = _parse_tags(profile.get("holding", {}))
    coils = _parse_tags(profile.get("coils", {}), coils=True)
    bit_blocks = _parse_bit_blocks(profile.get("bit_blocks", {}))
    rotate = _parse_rotate(profile.get("rotate", []))
    keys = [*holding, *coils, *bit_blocks] + [k for b in rotate for k in b.keys]
    dup = sorted({k for k in keys if keys.count(k) > 1})
    if dup:
        raise ValueError(f"Trùng khóa tag: {dup}")
    base_thr = {**DEFAULT_THRESHOLDS, **{k: float(v) for k, v in raw.get("thresholds", {}).items()}}
    slow_s = max(0.2, float(raw.get("slow_period_s", 1.0)))

    machines: dict[str, MachineSpec] = {}
    for i, m in enumerate(raw["machines"], 1):
        if not m.get("enabled", True):
            continue
        code = str(m["code"]).upper()
        if len(code) != 2 or not code.isascii() or not code.isalnum():
            raise ValueError(f"Mã máy phải 2 ký tự ASCII: {code!r}")
        if code in machines:
            raise ValueError(f"Trùng mã máy {code}")
        dev = DeviceSpec(
            name=code,
            unit_id=int(m.get("unit_id", profile.get("unit_id", 1))),
            host=m["host"],
            port=int(m.get("port", profile.get("port", 502))),
            timeout=float(m.get("timeout", profile.get("timeout", 1.0))),
            holding=holding,
            coils=coils,
            reg_gap=int(profile.get("reg_gap", 40)),
            coil_gap=int(profile.get("coil_gap", 40)),
            coil_breaks=tuple(int(b) for b in profile.get("coil_breaks", ())),
            slow_period_s=slow_s,
            bit_blocks=bit_blocks,
            rotate=rotate,
        )
        thr = {**base_thr, **MACHINE_THRESHOLDS.get(code, {}),
               **{k: float(v) for k, v in m.get("thresholds", {}).items()}}
        machines[code] = MachineSpec(
            code=code, name=m.get("name", code), sort_no=i, device=dev, thresholds=thr,
            provisional=not bool(m.get("thresholds_verified", False)),
        )

    return TagConfig(
        poll_hz=max(1.0, float(raw.get("poll_hz", 8))),
        save_period_s=max(0.2, float(raw.get("save_period_s", 1))),
        splice_pre_s=max(0.0, float(raw.get("splice_pre_s", 10))),
        splice_post_s=max(1.0, float(raw.get("splice_post_s", 40))),
        samples_days=int(raw.get("retention", {}).get("samples_days", 60)),
        splice_days=int(raw.get("retention", {}).get("splice_days", 365)),
        thresholds=base_thr,
        machines=machines,
    )


def load_config() -> TagConfig:
    settings = get_settings()
    return parse_config(json.loads(settings.tags_path.read_text(encoding="utf-8")))
