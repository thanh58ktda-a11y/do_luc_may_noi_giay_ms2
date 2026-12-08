"""Chẩn đoán theo bảng hiện tượng → nguyên nhân trong hồ sơ thiết bị."""

from __future__ import annotations

SIGNAL_KEYS = (
    "speed_mpm",
    "speed_raw",
    "dancer_pos",
    "diameter_mm",
    "dia_scale",
    "torque_pct",
    "kp",
    "p_out",
    "p_ratio",
    "pid_out",
    "base_max",
    "base_out",
    "out_vl",
    "brake_a",
    "brake_b",
    "torque_ao",
    "speed_ao",
)

DIGITAL_KEYS = ("splice_sig", "at_left", "at_right", "run", "auto_mode")


def evaluate(row: dict, thr: dict[str, float]) -> list[dict]:
    """Trả về danh sách cảnh báo cho một mẫu dữ liệu."""
    out: list[dict] = []

    if not row.get("ok") and not row.get("sim"):
        out.append(
            {
                "level": "warning",
                "code": "offline",
                "text": "Chưa đọc được PLC – kiểm tra mạng và địa chỉ trong config/tags.json",
            }
        )

    if row.get("sim"):
        out.append(
            {"level": "info", "code": "sim", "text": "Dữ liệu mô phỏng – chưa kết nối PLC"}
        )

    pos = row.get("dancer_pos")
    if pos is not None:
        if pos <= thr["dancer_min"]:
            out.append(
                {
                    "level": "serious",
                    "code": "dancer_empty",
                    "text": f"Xe con về phía cạn (R500 = {pos:.0f}) – nguy cơ đứt khi nối",
                }
            )
        elif pos >= thr["dancer_max"]:
            out.append(
                {"level": "info", "code": "dancer_full", "text": "Kho giấy trên xe con đầy"}
            )

    torque = row.get("torque_pct")
    if torque is not None:
        if torque >= thr["torque_pct_hmi_max"]:
            out.append(
                {
                    "level": "warning",
                    "code": "torque_max",
                    "text": f"Lực căng chạm trần HMI ({torque:.0f}%) – không thể tăng thêm",
                }
            )
        elif torque >= thr["torque_pct_warn"]:
            out.append(
                {
                    "level": "info",
                    "code": "torque_high",
                    "text": f"Lực căng cao ({torque:.0f}%)",
                }
            )

    brakes = [v for v in (row.get("brake_a"), row.get("brake_b")) if v is not None]
    if brakes and max(brakes) >= thr["brake_full"]:
        out.append(
            {
                "level": "serious",
                "code": "brake_saturated",
                "text": f"Ngõ ra phanh gần bão hoà ({max(brakes):.0f}/8191) – "
                "phanh đang bị đẩy hết dải (giữ cuộn / nối giấy)",
            }
        )

    if row.get("auto_mode") is False:
        out.append(
            {"level": "warning", "code": "manual", "text": "Phanh đang ở chế độ TAY"}
        )

    if row.get("splice_sig"):
        out.append(
            {"level": "info", "code": "splice", "text": "Đang có tín hiệu nối giấy (X10 = 1)"}
        )

    speed = row.get("speed_mpm")
    if speed is not None and speed > thr["speed_warn_mpm"]:
        out.append(
            {
                "level": "info",
                "code": "speed",
                "text": f"Tốc độ {speed:.0f} m/phút – kiểm tra giới hạn tốc độ nối",
            }
        )

    return out
