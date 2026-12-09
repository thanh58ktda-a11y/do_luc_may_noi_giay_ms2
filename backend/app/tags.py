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
}

# Kiểu được phép cho thanh ghi: DB lưu SMALLINT nên chỉ nhận số 16 bit, scale = 1.
REG_TYPES = ("int16", "uint16")
COIL_KEYS = ("x10_splice", "x6_left", "x9_right", "run", "auto_mode")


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

    @property
    def all_tags(self) -> dict[str, Tag]:
        return {**self.holding, **self.input, **self.coils}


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


def parse_config(raw: dict) -> TagConfig:
    profile = raw.get("profile")
    if not profile or not raw.get("machines"):
        raise ValueError("config/tags.json thiếu khối 'profile' hoặc 'machines' (định dạng FEAT-002)")
    holding = _parse_tags(profile.get("holding", {}))
    coils = _parse_tags(profile.get("coils", {}), coils=True)
    unknown = set(coils) - set(COIL_KEYS)
    if unknown:
        raise ValueError(f"Coil không có cột lưu trong DB: {sorted(unknown)}")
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
        )
        thr = {**base_thr, **{k: float(v) for k, v in m.get("thresholds", {}).items()}}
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
