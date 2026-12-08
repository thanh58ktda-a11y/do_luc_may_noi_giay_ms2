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


def detect_anomalies(rows: list[dict], thr: dict[str, float], cooldown_s: float = 2.0) -> list[dict]:
    """Quét cửa sổ quanh một lần nối, đánh dấu các điểm bất thường kèm lý do.

    Mỗi luật chỉ báo lại 1 lần trong `cooldown_s` giây để bảng không loạn.
    """
    from datetime import datetime

    out: list[dict] = []
    last: dict[str, datetime] = {}
    prev: dict | None = None

    def add(ts: datetime, code: str, level: str, text: str, value=None) -> None:
        seen = last.get(code)
        if seen is not None and (ts - seen).total_seconds() < cooldown_s:
            return
        last[code] = ts
        out.append({"ts": ts.isoformat(timespec="milliseconds"), "rule": code, "level": level, "text": text, "value": value})

    for r in rows:
        ts = r["ts"]
        pos = r.get("dancer_pos")
        speed = r.get("speed_mpm")
        torque = r.get("torque_pct")
        pid = r.get("pid_out")
        ao = r.get("torque_ao")
        b_a, b_b = r.get("brake_a"), r.get("brake_b")

        if pos is not None and pos <= thr["dancer_min"] and not (
            prev and prev.get("dancer_pos") is not None and prev["dancer_pos"] <= thr["dancer_min"]
        ):
            add(ts, "dancer_min", "serious", f"Xe con chạm cữ cạn (R500 = {pos:.0f}) – kho giấy cạn, nguy cơ đứt", pos)

        if speed is not None and prev and prev.get("speed_mpm") is not None:
            pv = prev["speed_mpm"]
            if speed <= 5 and pv > 20:
                add(ts, "speed_zero", "serious", f"Tốc độ tụt {pv:.0f} → {speed:.0f} m/phút – máy sóng dừng (dấu hiệu đứt giấy)", speed)
            elif pv - speed > 80:
                add(ts, "speed_drop", "warning", f"Tốc độ tụt nhanh {pv:.0f} → {speed:.0f} m/phút", speed)

        if torque is not None and torque >= thr["torque_pct_warn"]:
            add(ts, "torque_high", "serious" if torque >= thr["torque_pct_hmi_max"] else "warning",
                f"Lực căng {torque:.0f}% – {'chạm trần HMI 50%, không thể tăng thêm' if torque >= thr['torque_pct_hmi_max'] else 'gần trần'}", torque)

        for name, val in (("A", b_a), ("B", b_b)):
            if val is not None and val >= thr["brake_full"]:
                add(ts, f"brake_sat_{name}", "serious",
                    f"Ngõ ra phanh {name} bão hoà ({val:.0f}/8191 = {val/8191*100:.0f}%) – chèn cứng khi nối/giữ cuộn", val)

        if b_a is not None and prev and prev.get("brake_a") is not None and abs(b_a - prev["brake_a"]) > 1500:
            add(ts, "brake_jump", "serious",
                f"Phanh A nhảy bậc {prev['brake_a']:.0f} → {b_a:.0f} (Δ{b_a - prev['brake_a']:+.0f}) – lệnh chèn 4096/8191 ghi đè PID", b_a)

        if pid is not None and prev and prev.get("pid_out") is not None:
            pv = prev["pid_out"]
            if pv > 400 and pid < 100:
                add(ts, "pid_reset", "serious", f"PID Output tụt {pv:.0f} → {pid:.0f} – RST R528 sau khi nối, phanh mất phần PID", pid)

        if ao is not None and prev and prev.get("torque_ao") is not None:
            pv = prev["torque_ao"]
            if abs(ao - pv) > 800:
                add(ts, "torque_jump", "warning", f"Lệnh mô-men (R3906→AI2) nhảy {pv:.0f} → {ao:.0f} count", ao)

        sa = r.get("speed_ao")
        if sa is not None and prev and prev.get("speed_ao") is not None:
            pv = prev["speed_ao"]
            if pv > 200 and sa <= 50:
                add(ts, "speed_limit_zero", "serious", "Giới hạn tốc độ servo về 0 – xe con không thể tự tích giấy", sa)

        if r.get("at_left") and not (prev and prev.get("at_left")):
            add(ts, "at_left", "serious", "Xe con đang ở cữ trái (X6 = 1)", None)

        prev = r

    return out
