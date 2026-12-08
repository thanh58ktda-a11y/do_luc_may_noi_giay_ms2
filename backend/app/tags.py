"""Bảng địa chỉ Modbus khai báo trong config/tags.json.

Địa chỉ PLC đã đối chiếu trực tiếp với chương trình PLC (file `comment` của
WinProladder) và HMI Weintek ngày 08/12/2026.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .config import get_settings

DEFAULT_THRESHOLDS: dict[str, float] = {
    "dancer_min": 1500.0,
    "dancer_max": 3300.0,
    "torque_pct_hmi_max": 50.0,
    "torque_pct_warn": 45.0,
    "brake_full": 8000.0,
    "speed_warn_mpm": 250.0,
}


@dataclass(frozen=True)
class Tag:
    key: str
    addr: int
    type: str = "uint16"
    scale: float = 1.0
    label: str = ""
    unit: str = ""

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

    @property
    def all_tags(self) -> dict[str, Tag]:
        return {**self.holding, **self.input, **self.coils}


@dataclass
class TagConfig:
    poll_hz: int
    burst_pre_s: float
    burst_post_s: float
    save_period_s: float  # chạy bình thường: lưu DB 1 mẫu / save_period_s giây
    burst_period_s: float  # sau X10: lưu 1 mẫu / burst_period_s giây trong burst_post_s giây
    thresholds: dict[str, float]
    devices: dict[str, DeviceSpec]


def _parse_tags(raw: dict) -> dict[str, Tag]:
    return {
        key: Tag(
            key=key,
            addr=int(spec["addr"]),
            type=spec.get("type", "uint16"),
            scale=float(spec.get("scale", 1)),
            label=spec.get("label", key),
            unit=spec.get("unit", ""),
        )
        for key, spec in raw.items()
    }


def load_config() -> TagConfig:
    settings = get_settings()
    raw = json.loads(settings.tags_path.read_text(encoding="utf-8"))

    devices: dict[str, DeviceSpec] = {}
    for name, spec in raw.get("devices", {}).items():
        if not spec.get("enabled", True):
            continue
        devices[name] = DeviceSpec(
            name=name,
            unit_id=int(spec.get("unit_id", 1)),
            host=spec.get("host") or settings.plc_ip,
            port=int(spec.get("port") or settings.plc_port),
            timeout=float(spec.get("timeout", 1.0)),
            holding=_parse_tags(spec.get("holding", {})),
            input=_parse_tags(spec.get("input", {})),
            coils=_parse_tags(spec.get("coils", {})),
        )

    thresholds = {**DEFAULT_THRESHOLDS, **raw.get("thresholds", {})}
    return TagConfig(
        poll_hz=max(1, int(raw.get("poll_hz", 20))),
        burst_pre_s=float(raw.get("burst_pre_s", 0)),
        burst_post_s=float(raw.get("burst_post_s", 30)),
        save_period_s=max(0.05, float(raw.get("save_period_s", 3))),
        burst_period_s=max(0.05, float(raw.get("burst_period_s", 0.5))),
        thresholds={k: float(v) for k, v in thresholds.items()},
        devices=devices,
    )
