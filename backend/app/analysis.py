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

# Ghi chú của sự kiện do hệ thống tự tạo (X10) bắt đầu bằng chuỗi này;
# sự kiện bấm tay trên dashboard thì không.
AUTO_NOTE_PREFIX = "Tự động:"

# Phiên bản luật bất thường (nhãn đọc được). Phiên bản chấm thực tế (checks.rules_ver) còn gồm
# băm ngưỡng từng máy + hằng số luật + MÃ NGUỒN các hàm chấm, nên sửa luật mà quên tăng chuỗi này
# vẫn tự chấm lại. Nên tăng khi đổi luật để dễ nhận ra trong bảng splice_checks.
RULES_VER = "g5.0"  # FIX-002: hằng số PLC theo máy, cổng Δt giữa 2 mẫu, pid_reset → warning

# Dải hợp lệ của ngõ ra phanh (R3904/R3905, số KHÔNG dấu). Dữ liệu thật 5 máy:
# phanh A luôn 20…4096 (4096 = lệnh kẹp khi nối); phanh B lên tới ~4800 ở Sóng C
# nên chỉ chặn ở 8191. Giá trị vượt dải (vd 65331) xuất hiện khi VL Out (R554) âm
# và PLC chép thẳng ra phanh mà không chặn dưới.
BRAKE_RANGE_MAX = {"A": 4096.0, "B": 8191.0}


def brake_out_of_range(name: str, val) -> bool:
    return val is not None and val > BRAKE_RANGE_MAX[name]


def brake_range_text(name: str, val, out_vl=None) -> str:
    text = f"Ngõ ra phanh {name} = {val:.0f} vượt dải 0–{BRAKE_RANGE_MAX[name]:.0f}"
    if name == "A" and out_vl is not None and out_vl < 0:
        text += f" – VL Out (R554) = {out_vl:.0f} âm, PLC ghi thẳng ra phanh không chặn dưới"
    return text


def is_real(row: dict) -> bool:
    """Mẫu đọc thật từ PLC (không phải mô phỏng, không phải lần đọc lỗi)."""
    return bool(row.get("ok", True)) and not row.get("sim")


def data_quality(rows: list[dict]) -> dict:
    """Đếm mẫu thật / mô phỏng trong một cửa sổ và kết luận có dùng được không."""
    real = sum(1 for r in rows if is_real(r))
    sim = sum(1 for r in rows if r.get("sim"))
    total = len(rows)
    if real == 0:
        verdict = "sim_only" if sim else "no_data"
    elif real < total:
        verdict = "mixed"
    else:
        verdict = "real"
    return {"real": real, "sim": sim, "total": total, "verdict": verdict}


def evaluate(row: dict, thr: dict[str, float]) -> list[dict]:
    """Trả về danh sách cảnh báo cho một mẫu dữ liệu."""
    out: list[dict] = []

    if not row.get("ok"):
        out.append(
            {
                "level": "serious",
                "code": "offline",
                "text": "MẤT KẾT NỐI PLC – không có dữ liệu (kiểm tra mạng / PLC)",
            }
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

    for name in ("A", "B"):
        val = row.get(f"brake_{name.lower()}")
        if brake_out_of_range(name, val):
            out.append({"level": "serious", "code": f"brake_range_{name}",
                        "text": brake_range_text(name, val, row.get("out_vl"))})
    brakes = [v for n, v in (("A", row.get("brake_a")), ("B", row.get("brake_b")))
              if v is not None and not brake_out_of_range(n, v)]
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


# Chuỗi nối theo thiết kế PLC (đo trên 4 lần nối thật #44–#47 ngày 08/12/2026):
#   X10 lên → phanh của cuộn đang chạy bị kẹp đúng 4096/8191 trong khoảng 2 s,
#   mô-men AI2 giảm 2000 → 850 cùng lúc, rồi khoảng +3 s PLC xoá PID (RST R528).
#   Sau đó phanh nhả về khoảng 100 và xe con tụt rồi tự nạp lại trong khoảng 15–20 s.
# Các bước trên KHÔNG phải bất thường. Mốc thời gian lưu trong DB chỉ chính xác
# tới giây, nên các cửa sổ dưới đây có chừa sai số khoảng 1 s.
SPLICE_STEP_PRE_S = 1.0     # tính từ X10 lên: bắt đầu cửa sổ "bước nối theo thiết kế"
SPLICE_STEP_S = 4.5         # hết cửa sổ: kẹp phanh, giảm mô-men, RST PID
SPLICE_RECOVER_S = 30.0     # xe con tụt/nạp lại sau nối: xét theo mức cạn khi nối
SPLICE_CLAMP_LEVEL = 4000.0  # lệnh kẹp phanh = 4096
SPLICE_CLAMP_JUMP = 1500.0   # bước nhảy nhỏ nhất để coi là lệnh kẹp
SPLICE_CLAMP_MAX_S = 4.0     # kẹp lâu hơn mức này là bất thường (thực tế khoảng 2 s)
DANCER_SPLICE_MIN_DEFAULT = 1000.0  # mức cạn cứng khi nối (tạm đặt, chưa có vị trí X6)
# FIX-002: luật so "mẫu trước" chỉ so khi 2 mẫu cách nhau ≤ mức này (nhịp lưu thường 1 s,
# mẫu dày 0,125 s). Cách xa hơn là mất mẫu đọc → không biết giữa hai mẫu đã xảy ra gì.
MAX_PAIR_GAP_S = 1.2
# PLC xoá R528 (PID) trong 1 s (T15) kể từ lúc xe con vào dải (pid_rst_lo, pid_rst_hi) của máy.
PID_RST_HOLD_S = 1.2


def splice_starts(rows: list[dict], splice_at=None) -> list:
    """Các mốc bắt đầu nối: sườn lên X10, cộng mốc sự kiện bấm tay nếu không trùng X10."""
    starts = []
    prev_sig = False
    for r in rows:
        sig = bool(r.get("splice_sig"))
        if sig and not prev_sig:
            starts.append(r["ts"])
        prev_sig = sig
    if splice_at is not None and not any(
        abs((t - splice_at).total_seconds()) <= 3.0 for t in starts
    ):
        starts.append(splice_at)
    return sorted(starts)


def _since(ts, starts: list, lo: float, hi: float) -> bool:
    """ts có nằm trong [t0 + lo, t0 + hi] của một mốc nối t0 nào không."""
    return any(lo <= (ts - t0).total_seconds() <= hi for t0 in starts)


def detect_anomalies(
    rows: list[dict], thr: dict[str, float], cooldown_s: float = 2.0, splice_at=None
) -> list[dict]:
    """Quét cửa sổ quanh một lần nối, đánh dấu các điểm bất thường kèm lý do.

    Các bước nối theo thiết kế (kẹp phanh 4096, giảm mô-men AI2, RST PID, xe con
    tụt rồi nạp lại) không bị coi là bất thường. Chỉ báo khi chúng lệch khỏi chuẩn.
    `splice_at`: mốc của sự kiện nối (dùng khi không bắt được X10).
    Mỗi luật chỉ báo lại 1 lần trong `cooldown_s` giây để bảng không loạn.
    """
    from datetime import datetime

    out: list[dict] = []
    last: dict[str, datetime] = {}
    prev: dict | None = None
    starts = splice_starts(rows, splice_at)
    dancer_min = thr.get("dancer_min", 1500.0)
    dancer_splice_min = thr.get("dancer_splice_min", DANCER_SPLICE_MIN_DEFAULT)
    clamp_since: dict[str, datetime] = {}
    # Hằng số PLC của máy (FIX-002, tags.DEFAULT_THRESHOLDS = Sóng C, tags.json ghi đè theo máy).
    rst_lo, rst_hi = thr.get("pid_rst_lo", 1500.0), thr.get("pid_rst_hi", 2000.0)
    ao_zero_speed = thr.get("ao_zero_speed", 5.0)
    base_speed = thr.get("brake_base_speed", 20.0)
    band_enter: datetime | None = None  # lúc xe con vào dải xoá PID (None: ngoài dải / không rõ)

    def dancer_limit(ts) -> float:
        return dancer_splice_min if _since(ts, starts, -SPLICE_STEP_PRE_S, SPLICE_RECOVER_S) else dancer_min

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
        in_step = _since(ts, starts, -SPLICE_STEP_PRE_S, SPLICE_STEP_S)
        # Mẫu trước cho các luật so 2 mẫu: chỉ khi đủ gần (mất mẫu đọc → không so).
        pp = prev if prev is not None and (ts - prev["ts"]).total_seconds() <= MAX_PAIR_GAP_S else None
        # Vào dải xoá PID (từ dưới hoặc từ trên) → PLC xoá R528 trong 1 s: ghi mốc vào dải.
        in_band = pos is not None and rst_lo < pos < rst_hi
        if not in_band:
            band_enter = None
        elif (band_enter is None and prev is not None and prev.get("dancer_pos") is not None
              and not rst_lo < prev["dancer_pos"] < rst_hi):
            band_enter = ts
        # Đang chạy theo vòng PID: tốc độ ≥ mức PLC chuyển phanh về Base, ở cả hai mẫu.
        running = (speed is not None and speed >= base_speed and pp is not None
                   and pp.get("speed_mpm") is not None and pp["speed_mpm"] >= base_speed)

        limit = dancer_limit(ts)
        if pos is not None and pos <= limit and not (
            prev and prev.get("dancer_pos") is not None and prev["dancer_pos"] <= limit
        ):
            if limit == dancer_min:
                add(ts, "dancer_min", "serious", f"Xe con chạm cữ cạn (R500 = {pos:.0f}) – kho giấy cạn, nguy cơ đứt", pos)
            else:
                add(ts, "dancer_splice_low", "serious",
                    f"Xe con tụt quá sâu khi nối (R500 = {pos:.0f} ≤ {limit:.0f}) – kho giấy gần cạn, nguy cơ đứt", pos)

        # Kẹp phanh khi nối: chỉ bất thường nếu kẹp quá lâu.
        for name, val, pv in (("A", b_a, pp and pp.get("brake_a")), ("B", b_b, pp and pp.get("brake_b"))):
            if val is None:
                continue
            if brake_out_of_range(name, val):
                add(ts, f"brake_range_{name}", "serious", brake_range_text(name, val, r.get("out_vl")), val)
                continue  # không phải lệnh kẹp: không đụng tới đồng hồ kẹp
            if pv is not None and brake_out_of_range(name, pv):
                pv = None  # mẫu trước vượt dải: không lấy làm mốc nhảy bậc kẹp
            if val >= SPLICE_CLAMP_LEVEL:
                if name not in clamp_since and pv is not None and val - pv >= SPLICE_CLAMP_JUMP:
                    clamp_since[name] = ts
                t_on = clamp_since.get(name)
                if t_on is not None and (ts - t_on).total_seconds() > SPLICE_CLAMP_MAX_S:
                    add(ts, f"brake_clamp_long_{name}", "warning",
                        f"Phanh {name} kẹp {val:.0f} quá {SPLICE_CLAMP_MAX_S:.0f} s "
                        f"(bình thường khoảng 2 s) – kẹp không nhả", val)
            else:
                clamp_since.pop(name, None)

        if speed is not None and pp and pp.get("speed_mpm") is not None:
            pv = pp["speed_mpm"]
            if speed <= 5 and pv > 20:
                add(ts, "speed_zero", "serious", f"Tốc độ tụt {pv:.0f} → {speed:.0f} m/phút – máy sóng dừng (dấu hiệu đứt giấy)", speed)
            elif pv - speed > 80:
                add(ts, "speed_drop", "warning", f"Tốc độ tụt nhanh {pv:.0f} → {speed:.0f} m/phút", speed)

        if torque is not None and torque >= thr["torque_pct_warn"]:
            add(ts, "torque_high", "serious" if torque >= thr["torque_pct_hmi_max"] else "warning",
                f"Lực căng {torque:.0f}% – {'chạm trần HMI 50%, không thể tăng thêm' if torque >= thr['torque_pct_hmi_max'] else 'gần trần'}", torque)

        for name, val in (("A", b_a), ("B", b_b)):
            if val is not None and val >= thr["brake_full"] and not brake_out_of_range(name, val):
                add(ts, f"brake_sat_{name}", "serious",
                    f"Ngõ ra phanh {name} bão hoà ({val:.0f}/8191 = {val/8191*100:.0f}%) – chèn cứng khi nối/giữ cuộn", val)

        # Ba luật dưới chỉ xét NGOÀI bước nối theo thiết kế (kẹp 4096, AI2 850, RST PID), và chỉ khi
        # máy đang chạy theo vòng PID (dưới brake_base_speed PLC chuyển phanh về Base, M5 xoá PID).
        if (not in_step and running and b_a is not None and pp.get("brake_a") is not None
                and not brake_out_of_range("A", b_a) and not brake_out_of_range("A", pp["brake_a"])
                and abs(b_a - pp["brake_a"]) > 1500):
            add(ts, "brake_jump", "serious",
                f"Phanh A nhảy bậc {pp['brake_a']:.0f} → {b_a:.0f} (Δ{b_a - pp['brake_a']:+.0f}) "
                "ngoài lúc nối", b_a)

        if not in_step and running and pid is not None and pp.get("pid_out") is not None:
            pv = pp["pid_out"]
            # PLC xoá R528 trong 1 s khi xe con vào dải (pid_rst_lo, pid_rst_hi) của máy: đúng thiết kế.
            rst_by_design = band_enter is not None and (ts - band_enter).total_seconds() <= PID_RST_HOLD_S
            if pv > 400 and pid < 100 and not rst_by_design:
                # Q1 (FIX-002): chưa đọc SV/sai lệch (R502/R504/R518) nên chưa kiểm được chính xác
                # → chỉ Cảnh báo, chờ FEAT-003.
                add(ts, "pid_reset", "warning",
                    f"PID Output tụt {pv:.0f} → {pid:.0f} ngoài lúc nối, không trùng bước xoá PID của PLC "
                    f"(xe con vào dải {rst_lo:.0f}–{rst_hi:.0f}) – cần kiểm tra", pid)

        if not in_step and running and ao is not None and pp.get("torque_ao") is not None:
            pv = pp["torque_ao"]
            if abs(ao - pv) > 800:
                add(ts, "torque_jump", "warning", f"Lệnh mô-men (R3906→AI2) nhảy {pv:.0f} → {ao:.0f} count ngoài lúc nối", ao)

        # PLC đặt R3907 = 0 khi tốc độ < ao_zero_speed (máy dừng) hoặc ở cữ trái (luật at_left): thiết kế.
        sa = r.get("speed_ao")
        if (sa is not None and pp and pp.get("speed_ao") is not None and speed is not None
                and speed >= ao_zero_speed and not r.get("at_left")):
            pv = pp["speed_ao"]
            if pv > 200 and sa <= 50:
                add(ts, "speed_limit_zero", "serious", "Giới hạn tốc độ servo về 0 – xe con không thể tự tích giấy", sa)

        if r.get("at_left") and not (prev and prev.get("at_left")):
            add(ts, "at_left", "serious", "Xe con đang ở cữ trái (X6 = 1)", None)

        prev = r

    return out
