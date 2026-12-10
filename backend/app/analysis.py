"""Chẩn đoán theo bảng hiện tượng → nguyên nhân trong hồ sơ thiết bị."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from datetime import timedelta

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
    # FEAT-003
    "sv",
    "err",
    "ki_off",
    "torque_cmd",
    "torque_dir",
    "pass_torque",
    "base_max_b",
    "rev_pulses",
)

DIGITAL_KEYS = (
    "splice_sig", "at_left", "at_right", "run", "auto_mode",
    # FEAT-003: M0 (không E-stop), M5, M50, M100 (= X11), chế độ xe con M1020–M1022
    "m0_ok", "m5_stop", "m50_zero", "m100_side", "m1020", "m1021", "m1022",
)

# Khối bit gói thành số: xbits bit i = Xi (X0…X35), ybits bit i = Yi (Y0…Y27)
PACKED_KEYS = ("xbits", "ybits")


def xbit(row: dict, n: int) -> bool | None:
    """Ngõ vào Xn từ khối xbits (None nếu mẫu không có khối)."""
    v = row.get("xbits")
    return None if v is None else bool(int(v) >> n & 1)


def is_running(row: dict, thr: dict[str, float]) -> bool:
    """Đang chạy = tốc độ ≥ brake_base_speed của máy (dưới mức này PLC xuất phanh A = Base, plan F13;
    MB/MC là 15, FIX-002) và M4 không tắt (mẫu có M4 = 0 thì không coi là chạy, plan §4.2 PR#16)."""
    sp = row.get("speed_mpm")
    return sp is not None and sp >= thr.get("brake_base_speed", 20.0) and row.get("run") is not False

# Ghi chú của sự kiện do hệ thống tự tạo (X10) bắt đầu bằng chuỗi này;
# sự kiện bấm tay trên dashboard thì không.
AUTO_NOTE_PREFIX = "Tự động:"

# Phiên bản luật bất thường (nhãn đọc được). Phiên bản chấm thực tế (checks.rules_ver) còn gồm
# băm ngưỡng từng máy + hằng số luật + MÃ NGUỒN các hàm chấm, nên sửa luật mà quên tăng chuỗi này
# vẫn tự chấm lại. Nên tăng khi đổi luật để dễ nhận ra trong bảng splice_checks.
# g6.0 = gộp FIX-002 (g5.0) với FEAT-003 (F3): pid_reset theo chương trình PLC (chỉ máy đã đối chiếu),
# "đang chạy" theo brake_base_speed từng máy, bỏ phanh B khỏi luật bão hoà/nhảy bậc/kẹp.
RULES_VER = "g6.0"

# Dải hợp lệ của ngõ ra phanh (R3904/R3905). Dữ liệu thật 5 máy:
# phanh A luôn 20…4096 (4096 = lệnh kẹp khi nối); phanh B lên tới ~4800 ở Sóng C
# nên chỉ chặn ở 8191. Giá trị vượt dải xuất hiện khi VL Out (R554) âm và PLC chép thẳng
# ra phanh mà không chặn dưới: bản trước FEAT-003 lưu KHÔNG dấu (vd 65331), từ FEAT-003
# 4 ngõ ra analog đọc CÓ dấu (65331 → −205) → chặn cả hai phía.
BRAKE_RANGE_MAX = {"A": 4096.0, "B": 8191.0}


def brake_out_of_range(name: str, val) -> bool:
    return val is not None and (val < 0 or val > BRAKE_RANGE_MAX[name])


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
    # Bão hoà chỉ xét phanh A: phanh B = tốc độ × 17,45 (FEAT-003 plan F9), không theo xe con (PR#15)
    brakes = [v for v in (row.get("brake_a"),) if v is not None and not brake_out_of_range("A", v)]
    if brakes and max(brakes) >= thr["brake_full"]:
        out.append(
            {
                "level": "serious",
                "code": "brake_saturated",
                "text": f"Ngõ ra phanh gần bão hoà ({max(brakes):.0f}/8191) – "
                "phanh đang bị đẩy hết dải (giữ cuộn / nối giấy)",
            }
        )

    # FEAT-003 (plan §4.3a)
    if row.get("m0_ok") is False:
        out.append({"level": "serious", "code": "estop", "text": "E-STOP đang tác động (M0 = 0)"})
    if is_running(row, thr):
        # Xét thẳng Base Out R544 (giá trị PLC thực dùng), không suy từ X11: đo thật 09/12/2026 trên
        # MB, MC (X11 = 1, R640 = 0) PLC vẫn tính R544 = R540 × R524 / 100 → plan F3 không đúng
        # với chương trình đang nạp (kiểm toán DA1-01).
        base = row.get("base_out")
        if base is not None and base <= 0:
            out.append({"level": "warning", "code": "base_zero",
                        "text": f"Base Out (R544) = {base:.0f} khi máy chạy – phanh A chỉ còn phần PID"})
        mode = [n for n, k in (("Origin", "m1020"), ("→Right", "m1022")) if row.get(k)]
        if mode:
            out.append({"level": "info", "code": "dancer_mode",
                        "text": f"Xe con đang ở chế độ {', '.join(mode)} khi máy chạy"})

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
    rows: list[dict], thr: dict[str, float], cooldown_s: float = 2.0, splice_at=None, machine: str | None = None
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
    # FEAT-003 §4.3b: cửa sổ "bước nối theo thiết kế" = [pass_on − 0,5 s, pass_off + 1,5 s] của từng lần nối
    passes = [find_pass(rows, t0, thr)[:2] for t0 in starts]
    dancer_min = thr.get("dancer_min", 1500.0)
    dancer_splice_min = thr.get("dancer_splice_min", DANCER_SPLICE_MIN_DEFAULT)
    clamp_since: dict[str, datetime] = {}
    # Hằng số PLC của máy (FIX-002, tags.DEFAULT_THRESHOLDS = Sóng C, tags.json ghi đè theo máy).
    ao_zero_speed = thr.get("ao_zero_speed", 5.0)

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
        ao = r.get("torque_ao")
        b_a, b_b = r.get("brake_a"), r.get("brake_b")
        in_step = in_design_window(ts, passes)
        # Mẫu trước cho các luật so 2 mẫu: chỉ khi đủ gần (mất mẫu đọc → không so) (FIX-002).
        pp = prev if prev is not None and (ts - prev["ts"]).total_seconds() <= MAX_PAIR_GAP_S else None
        # Đang chạy theo vòng PID ở cả hai mẫu: tốc độ ≥ brake_base_speed của máy (dưới mức này PLC
        # chuyển phanh A về Base, F13) và M4 không tắt.
        running = pp is not None and running_w(r, thr) and running_w(pp, thr)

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
        # Phanh B (= tốc độ × 17,45, PR#15) không xét kẹp, chỉ xét vượt dải.
        if brake_out_of_range("B", b_b):
            add(ts, "brake_range_B", "serious", brake_range_text("B", b_b), b_b)
        for name, val, pv in (("A", b_a, pp and pp.get("brake_a")),):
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

        for name, val in (("A", b_a),):  # bỏ phanh B (PR#15)
            if val is not None and val >= thr["brake_full"] and not brake_out_of_range(name, val):
                add(ts, f"brake_sat_{name}", "serious",
                    f"Ngõ ra phanh {name} bão hoà ({val:.0f}/8191 = {val/8191*100:.0f}%) – chèn cứng khi nối/giữ cuộn", val)

        # Các luật dưới chỉ xét NGOÀI bước nối theo thiết kế (cửa sổ Pass, FEAT-003 §4.3b), và chỉ khi
        # máy đang chạy theo vòng PID (dưới brake_base_speed PLC chuyển phanh A về Base, F13).
        if (not in_step and running and b_a is not None and pp.get("brake_a") is not None
                and not brake_out_of_range("A", b_a) and not brake_out_of_range("A", pp["brake_a"])
                and abs(b_a - pp["brake_a"]) > 1500):
            add(ts, "brake_jump", "serious",
                f"Phanh A nhảy bậc {pp['brake_a']:.0f} → {b_a:.0f} (Δ{b_a - pp['brake_a']:+.0f}) "
                "ngoài lúc nối", b_a)

        # Luật pid_reset cũ (PID tụt > 400 → < 100; FIX-002 hạ xuống Cảnh báo "chờ FEAT-003") được thay
        # bằng luật theo chương trình PLC trong window_rules(): R528 đọc so với R528 tính lại từ R504/R518,
        # ngoài 1,2 s sau mỗi lần vào (Pass, M5, dải pid_rst_lo–pid_rst_hi của máy); chỉ máy PROGRAM_VERIFIED.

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

    out.extend(window_rules(rows, thr, starts, passes, pid_check=machine in PROGRAM_VERIFIED))
    return out


# ====================================================================== FEAT-003 GĐ B
# Chẩn đoán theo logic chương trình PLC (plan FEAT-003 §4.2–§4.3). Căn cứ ladder: file "MAY NOI 2"
# là chương trình của máy SC (anh Dũng xác nhận 09/12/2026). Đo thật MB/MC cho thấy chương trình
# khác file (X11 = 1 nhưng Base vẫn tính từ R540) → suy luận theo X11 chỉ coi là chắc cho SC.

PROGRAM_VERIFIED = ("SC",)  # máy có chương trình PLC đã đối chiếu với file ladder
PASS_S = 2.0  # S10 giữ đúng 2 s (T60, plan F1)
DENSE_GAP_S = 0.25  # sườn X10 chỉ coi là "bắt được" khi mẫu liền trước cách ≤ 0,25 s (8 Hz)
PASS_SEARCH = (-3.0, 6.0)  # tìm Pass quanh mốc nối
DESIGN_PRE_S, DESIGN_POST_S = 0.5, 1.5  # cửa sổ thiết kế = [pass_on − 0,5, pass_off + 1,5]
PID_ENTRY_S = 1.2  # R528 bị xoá 1 s đầu mỗi lần vào (S10 ∨ M5 ∨ dải xoá PID của máy) + 0,2 s sai số
FLOOR_LEVEL, CAP_LEVEL = 100.0, 1800.0  # kẹp R554 mặc định (ladder SC, plan F4); mức theo máy ở ngưỡng
AFTER_SPLICE_S = 40.0
NEG_GAP_S = 10.0  # lệnh âm: báo 1 lần cho các mẫu âm cách nhau < 10 s
GAP_CUT_S = 6.5  # đoạn liền bị cắt ở khe dữ liệu > 2 × nhịp lưu cũ 3 s (DB1-07)
DIA_RES_S = 1.2  # ĐK/Y đọc luân phiên: độ phân giải thời gian khoảng 1,2 s (DA1-11)
DIAG_PRE_S, DIAG_POST_S = 10.0, 40.0
OPS_X = (8, *range(10, 24), 34, 35)
OPS_Y = (3, 4, 5, 6, 9, 10, *range(14, 21))
OPS_M = (("m0_ok", "M0"), ("m50_zero", "M50"), ("m1020", "M1020"), ("m1021", "M1021"), ("m1022", "M1022"))


def _t(r: dict):
    """Mốc phân tích của mẫu. Dữ liệu cũ (ts_est = 1) dùng mốc giây gốc như FEAT-002 (from_db_row):
    mốc ms của chúng chỉ là ước lượng để hiển thị, phân tích theo đó sẽ lệch tới 0,5 s."""
    return r["ts"]


def clamp_levels(thr: dict[str, float]) -> tuple[float, float]:
    """(sàn, trần) kẹp R554 của máy = ngưỡng brake_floor_level / brake_cap_level (DB3-01: GM/MB/MC trần 2000)."""
    return thr.get("brake_floor_level", FLOOR_LEVEL), thr.get("brake_cap_level", CAP_LEVEL)


def running_w(r: dict, thr: dict[str, float]) -> bool:
    """'Đang chạy' cho luật cửa sổ: tốc độ ≥ brake_base_speed của máy; mẫu FEAT-003 (có bit M) còn cần M4 ≠ 0."""
    sp = r.get("speed_mpm")
    if sp is None or sp < thr.get("brake_base_speed", 20.0):
        return False
    return r.get("m0_ok") is None or r.get("run") is not False


def _div(a: float, b: float) -> int:
    """Chia nguyên cắt về 0 như lệnh chia của PLC Fatek."""
    q = abs(int(a)) // abs(int(b))
    return q if (a >= 0) == (b > 0) else -q


def pid_calc(r: dict) -> int | None:
    """R528 tính lại theo ladder (F5): ((R504·R510)/100 + R518)·R524/100, chia nguyên. None nếu thiếu số."""
    err, kp, ki, ratio = r.get("err"), r.get("kp"), r.get("ki_off"), r.get("p_ratio")
    if None in (err, kp, ki, ratio):
        return None
    r520 = _div(int(err) * int(kp), 100) + int(ki)
    return _div(r520 * int(ratio), 100)


def _slice(rows: list[dict], lo, hi) -> list[dict]:
    """Mẫu có mốc trong [lo, hi] kèm 1 mẫu ngay trước lo (để bắt sườn ở mép). rows đã sắp theo mốc;
    tìm nhị phân, không quét hết (DB1-06)."""
    i = bisect_left(rows, lo, key=_t)
    j = bisect_right(rows, hi, key=_t)
    return rows[max(0, i - 1):j]


def find_pass(rows: list[dict], t0, thr: dict[str, float]):
    """→ (pass_on, pass_off, nguồn) quanh mốc nối t0.

    1. Sườn lên X10 bắt được ở 8 Hz → [sườn, sườn + 2 s] ("x10").
    2. Mẫu thưa (dữ liệu cũ): mẫu đầu/cuối có phanh A = 4096 khi đang chạy ("brake_4096").
    3. Không có cả hai: mốc sự kiện + hằng số cũ ("fallback").
    """
    lo, hi = t0 + timedelta(seconds=PASS_SEARCH[0]), t0 + timedelta(seconds=PASS_SEARCH[1])
    rows = _slice(rows, lo, hi)  # kèm 1 mẫu ngay trước lo để bắt sườn ở mép
    edges, prev = [], None
    for r in rows:
        if (prev is not None and r.get("splice_sig") and not prev.get("splice_sig")
                and (_t(r) - _t(prev)).total_seconds() <= DENSE_GAP_S and lo <= _t(r) <= hi):
            edges.append(_t(r))
        prev = r
    if edges:
        on = min(edges, key=lambda e: abs((e - t0).total_seconds()))
        return on, on + timedelta(seconds=PASS_S), "x10"
    clamp = [_t(r) for r in rows if lo <= _t(r) <= hi and r.get("brake_a") == 4096 and running_w(r, thr)]
    if clamp:
        return min(clamp), max(clamp), "brake_4096"
    return (t0 - timedelta(seconds=SPLICE_STEP_PRE_S), t0 + timedelta(seconds=SPLICE_STEP_S), "fallback")


def in_design_window(ts, passes) -> bool:
    return any(on - timedelta(seconds=DESIGN_PRE_S) <= ts <= off + timedelta(seconds=DESIGN_POST_S)
               for on, off in passes)


def _segments(rows: list[dict], cond):
    """Các đoạn liền thoả cond → [(mẫu đầu, mẫu cuối)]. Khe dữ liệu > GAP_CUT_S cắt đoạn (DB1-07)."""
    out, start, last = [], None, None
    for r in rows:
        if start is not None and (_t(r) - _t(last)).total_seconds() > GAP_CUT_S:
            out.append((start, last))
            start = None
        if cond(r):
            start = start or r
            last = r
        elif start is not None:
            out.append((start, last))
            start = None
    if start is not None:
        out.append((start, last))
    return out


def pid_band(thr: dict[str, float]) -> tuple[float, float]:
    """Dải xe con làm PLC xoá R528 (T15) của máy: SC 1500–2000; máy khác ghi đè trong tags.json (FIX-002)."""
    return thr.get("pid_rst_lo", 1500.0), thr.get("pid_rst_hi", 2000.0)


def _entries(rows: list[dict], passes, thr: dict[str, float]) -> list:
    """Các mốc 'vào' làm PLC xoá R528 trong 1 s (F5): pass_on, sườn lên M5, xe con đi vào dải xoá PID."""
    lo, hi = pid_band(thr)
    out = [on for on, _ in passes]
    prev = None
    for r in rows:
        if prev is not None:
            if r.get("m5_stop") and prev.get("m5_stop") is False:
                out.append(_t(r))
            pos, ppos = r.get("dancer_pos"), prev.get("dancer_pos")
            if (pos is not None and ppos is not None and lo < pos < hi
                    and not lo < ppos < hi):
                out.append(_t(r))
        prev = r
    return out


def _rel(x: float) -> str:
    return f"{round(x) + 0:+d}"


def window_rules(rows: list[dict], thr: dict[str, float], starts: list, passes: list, scan: bool = False,
                 pid_check: bool = True) -> list[dict]:
    """Luật §4.3b (cửa sổ sự kiện) và §4.3c (quét lịch sử, scan=True thêm base_zero).

    Trả về danh sách bất thường như detect_anomalies. Mẫu thiếu err/ki_off (dữ liệu trước FEAT-003)
    thì không xét pid_reset.
    """
    out: list[dict] = []
    floor_s, cap_s = thr.get("floor_s", 3.0), thr.get("cap_s", 3.0)

    def item(ts, rule, level, text, value=None):
        out.append({"ts": ts.isoformat(timespec="milliseconds"), "rule": rule, "level": level,
                    "text": text, "value": value})

    def after_splice(ts) -> bool:
        return any(0 <= (ts - s).total_seconds() <= AFTER_SPLICE_S for s in starts)

    # pid_reset (viết lại, PR#2): R528 đọc lệch R528 tính lại theo ladder, ngoài 1,2 s sau mỗi lần "vào".
    # Chỉ cho máy có chương trình PLC đã đối chiếu (SC): GM xoá R528 khi xe con lên qua 2000, MB qua
    # khoảng 1800 — mốc không có trong file ladder → báo serious giả (kiểm toán DB1-01).
    entries = sorted(_entries(rows, passes, thr)) if pid_check else []
    last_pid = None
    for r in (rows if pid_check else ()):
        calc, pid = pid_calc(r), r.get("pid_out")
        if calc is None or pid is None or not running_w(r, thr):
            continue
        ts = _t(r)
        k = bisect_right(entries, ts)
        if k and (ts - entries[k - 1]).total_seconds() <= PID_ENTRY_S:
            continue
        if abs(pid - calc) > max(50.0, 0.1 * abs(calc)):
            if last_pid is None or (ts - last_pid).total_seconds() >= 2.0:
                item(ts, "pid_reset", "serious",
                     f"PID Output R528 = {pid:.0f} lệch giá trị tính lại theo chương trình PLC = {calc} "
                     f"(R504 {r['err']:.0f}, R518 {r['ki_off']:.0f}) – PID bị xoá/lệch ngoài lúc thiết kế", pid)
            last_pid = ts

    # neg_cmd: PLC ra lệnh phanh âm (khe kẹp ĐK 200–250 mm không kẹp, F4)
    # Chỉ brake_a âm mà out_vl không âm (R3904 và R554 ở 2 cụm đọc khác nhau) thì cần ≥ 2 mẫu liền (DB1-05).
    def neg(r):
        vl = r.get("out_vl")
        return vl is not None and vl < 0

    def neg_a(r):
        ba = r.get("brake_a")
        return ba is not None and ba < 0

    last_neg = None
    for i, r in enumerate(rows):
        if not (neg(r) or (neg_a(r) and ((i and neg_a(rows[i - 1])) or (i + 1 < len(rows) and neg_a(rows[i + 1]))))):
            continue
        ts = _t(r)
        if last_neg is None or (ts - last_neg).total_seconds() >= NEG_GAP_S:
            v = min(x for x in (r.get("out_vl"), r.get("brake_a")) if x is not None)
            dia = r.get("diameter_mm")
            why = ("khe ĐK 200–250 mm PLC không kẹp" if dia is not None and 200 < dia <= 250
                   else "ngõ ra phanh A âm")
            item(ts, "neg_cmd", "warning",
                 f"Lệnh phanh A âm ({v:.0f}{f', ĐK {dia:.0f} mm' if dia is not None else ''}) – {why}", v)
        last_neg = ts

    # brake_floor / brake_cap: đang chạy, R554 kẹp sàn (≤ floor) / trần (≥ cap) liền ≥ 3 s; mức theo máy (DB3-01)
    floor_lv, cap_lv = clamp_levels(thr)
    for rule, cond, need in (
        ("brake_floor", lambda r: running_w(r, thr) and r.get("out_vl") is not None and r["out_vl"] <= floor_lv, floor_s),
        # brake_cap chỉ khi xe con dưới cap_dancer_below (kho chưa đầy): kho đầy (xe con ~3090) thì phanh kẹp
        # trần là trạng thái chạy bình thường (24–40 % thời gian chạy ở SC/SB/MC, kiểm toán DB1-02; anh Dũng
        # đồng ý mức 2900 ngày 09/12/2026). Mức cố định theo máy, không dùng R502 (SV động, DB2-01).
        ("brake_cap", lambda r: running_w(r, thr) and r.get("out_vl") is not None and r["out_vl"] >= cap_lv
         and r.get("dancer_pos") is not None and r["dancer_pos"] < thr.get("cap_dancer_below", 2900.0), cap_s),
    ):
        for a, b in _segments(rows, cond):
            dur = (_t(b) - _t(a)).total_seconds()
            if dur < need:
                continue
            ref = min(starts, key=lambda s: abs((_t(a) - s).total_seconds())) if starts else None
            rel = (f" ({_rel((_t(a) - ref).total_seconds())}…{_rel((_t(b) - ref).total_seconds())} s)"
                   if ref is not None and abs((_t(a) - ref).total_seconds()) <= 60 else "")
            if rule == "brake_floor":
                lvl = "info" if after_splice(_t(a)) else "warning"
                txt = f"Lệnh phanh A kẹp sàn ≤ {floor_lv:.0f} liền {dur:.1f} s{rel} – vòng điều khiển không giảm thêm được"
            else:
                lvl = "warning"
                txt = f"Lệnh phanh A kẹp trần ≥ {cap_lv:.0f} liền {dur:.1f} s{rel} – vòng điều khiển không tăng thêm được"
            item(_t(a), rule, lvl, txt, a.get("out_vl"))

    if scan:  # base_zero (theo R544, xem DA1-01)
        for a, b in _segments(rows, lambda r: running_w(r, thr) and r.get("base_out") is not None and r["base_out"] <= 0):
            item(_t(a), "base_zero", "warning",
                 f"Base Out R544 = 0 khi máy chạy liền {(_t(b) - _t(a)).total_seconds():.1f} s – phanh A chỉ còn phần PID")
    return out


def scan_anomalies(rows: list[dict], thr: dict[str, float], splice_ts: list | None = None,
                   machine: str | None = None) -> dict:
    """§4.3c: quét lịch sử một khoảng (không phụ thuộc lần nối). splice_ts: mốc các sự kiện nối trong khoảng."""
    starts = splice_starts(rows)
    for s in splice_ts or []:
        if not any(abs((s - x).total_seconds()) <= 3.0 for x in starts):
            starts.append(s)
    starts.sort()
    passes = [find_pass(rows, t0, thr)[:2] for t0 in starts]
    verified = machine in PROGRAM_VERIFIED
    out = window_rules(rows, thr, starts, passes, scan=True, pid_check=verified)
    levels = {"serious": 0, "warning": 1, "info": 2}
    out.sort(key=lambda a: (a["ts"], levels.get(a["level"], 3)))
    skipped = {}
    if not verified:
        skipped["pid_reset"] = "plc_program_unverified"
    elif rows and not any(r.get("err") is not None and r.get("ki_off") is not None for r in rows):
        skipped["pid_reset"] = "no_err_ki"
    return {"anomalies": out, "skipped": skipped, "splices": [s.isoformat(timespec="milliseconds") for s in starts]}


def _xb(r: dict, n: int):
    v = r.get("xbits")
    return None if v is None else bool(int(v) >> n & 1)


def _yb(r: dict, n: int):
    v = r.get("ybits")
    return None if v is None else bool(int(v) >> n & 1)


def _ops(rows: list[dict], t0) -> list[dict]:
    """Sườn các nút / ngõ ra / bit M theo thời gian (Y đọc luân phiên: độ phân giải khoảng 1,2 s)."""
    sigs = ([(f"X{n}", lambda r, n=n: _xb(r, n), False) for n in OPS_X]
            + [(f"Y{n}", lambda r, n=n: _yb(r, n), True) for n in OPS_Y]
            + [(name, lambda r, k=k: r.get(k), False) for k, name in OPS_M])
    out = []
    for name, get, approx in sigs:
        prev = None
        for r in rows:
            v = get(r)
            if v is None:
                continue
            if prev is not None and v != prev:
                out.append({"t": round((_t(r) - t0).total_seconds(), 3), "sig": name, "to": int(v),
                            **({"approx": True} if approx else {})})
            prev = v
    out.sort(key=lambda o: (o["t"], o["sig"]))
    return out


def diagnose(rows: list[dict], t0, thr: dict[str, float], machine: str) -> dict:
    """Chỉ số chẩn đoán một lần nối (plan §4.2). rows: mẫu thật của máy trong [t0 − 10 s, t0 + 40 s].

    Mỗi chỉ số {"value", "reason"}; reason khác None khi không tính được. Thời gian tính bằng giây
    so với mốc sự kiện t0 (side_change_s tính từ pass_on, dia_conv_s tính từ pass_off).
    """
    M: dict[str, dict] = {}
    notes: list[str] = []
    anomalies: list[dict] = []

    def put(k, v, reason=None):
        M[k] = {"value": v, "reason": reason}

    def rel(ts) -> float:
        return round((ts - t0).total_seconds(), 3)

    P = [r for r in rows if t0 - timedelta(seconds=DIAG_PRE_S) <= _t(r) <= t0 + timedelta(seconds=DIAG_POST_S)]
    verified = machine in PROGRAM_VERIFIED
    if not verified:
        notes.append(f"Chương trình PLC máy {machine} chưa đối chiếu với file ladder (file là của SC): "
                     "các chỉ số theo X11 chỉ để tham khảo")
    if not P:
        return {"rules_ver": RULES_VER, "program_verified": verified, "count": 0, "metrics": {},
                "ops": [], "notes": notes + ["Không có mẫu trong cửa sổ"], "anomalies": [], "skipped": {}}

    on, off, src = find_pass(P, t0, thr)
    put("pass_on", rel(on), "fallback" if src == "fallback" else None)
    put("pass_off", rel(off), "fallback" if src == "fallback" else None)
    M["pass_on"]["source"] = src
    after = [r for r in P if _t(r) > off]

    def longest(cond, rs) -> float:
        best = 0.0
        for a, b in _segments(rs, cond):
            best = max(best, (_t(b) - _t(a)).total_seconds())
        return round(best, 3)

    floor_lv, cap_lv = clamp_levels(thr)
    put("floor_s", longest(lambda r: running_w(r, thr) and r.get("out_vl") is not None and r["out_vl"] <= floor_lv, after))
    put("cap_s", longest(lambda r: running_w(r, thr) and r.get("out_vl") is not None and r["out_vl"] >= cap_lv, P))
    M["cap_s"]["level"], M["floor_s"]["level"] = cap_lv, floor_lv
    band, inb = 0, False
    lo, hi = pid_band(thr)
    for r in after:
        pos = r.get("dancer_pos")
        if pos is None:
            continue
        b = lo < pos < hi
        band += b and not inb
        inb = b
    put("band_entries", band)
    put("neg_n", sum(1 for r in P if (r.get("out_vl") is not None and r["out_vl"] < 0)
                     or (r.get("brake_a") is not None and r["brake_a"] < 0)))
    dp = [r for r in P if r.get("dancer_pos") is not None]
    if dp:
        mn = min(dp, key=lambda r: r["dancer_pos"])
        put("min_dancer", mn["dancer_pos"])
        put("t_min_dancer", rel(_t(mn)))
    else:
        put("min_dancer", None, "no_dancer")
        put("t_min_dancer", None, "no_dancer")

    before = [r for r in P if _t(r) < on and r.get("diameter_mm") is not None]
    put("dia_at_pass", before[-1]["diameter_mm"] if before else None, None if before else "no_diameter")
    last = P[-1]
    d40 = last.get("diameter_mm")
    put("dia_40", d40, None if d40 is not None else "no_diameter")
    if d40 is None:
        put("dia_conv_s", None, "no_diameter")
    elif not running_w(last, thr):
        put("dia_conv_s", None, "not_running_at_40s")
    else:
        conv = next((round((_t(r) - off).total_seconds(), 3) for r in after
                     if r.get("diameter_mm") is not None and abs(r["diameter_mm"] - d40) <= 0.1 * d40), None)
        put("dia_conv_s", conv, None if conv is not None else "not_converged")

    if any(r.get("rev_pulses") is not None for r in P):  # ĐK đọc luân phiên (DA1-11)
        for k in ("dia_at_pass", "dia_40", "dia_conv_s"):
            M[k]["resolution_s"] = DIA_RES_S
    has_x = any(r.get("xbits") is not None for r in P)
    if not has_x:
        for k in ("start_button", "side_before", "side_after", "side_change_s"):
            put(k, None, "no_xbits")
        ops = []
        M["ops"] = {"value": None, "reason": "no_xbits"}
    else:
        xr = [r for r in P if r.get("xbits") is not None]
        btn = None
        for r_prev, r in zip(xr, xr[1:]):
            if abs((_t(r) - t0).total_seconds()) > 1.5:
                continue
            for n in (10, 16):
                if _xb(r, n) and not _xb(r_prev, n):
                    btn = btn or f"X{n}"
        put("start_button", btn or "khác")
        pre1 = [r for r in xr if _t(r) <= t0 - timedelta(seconds=1)] or xr[:1]
        side_b = int(_xb(pre1[-1], 11))
        unv = None if verified else "plc_program_unverified"  # X11 chỉ chắc nghĩa cho SC (DB1-09)
        put("side_before", side_b, unv)
        put("side_after", int(_xb(xr[-1], 11)), unv)
        chg = next((round((_t(r) - on).total_seconds(), 3) for r in xr if _t(r) > on and int(_xb(r, 11)) != side_b), None)
        put("side_change_s", chg, unv if chg is not None else "no_change_in_window")
        ops = _ops(P, t0)
        M["ops"] = {"value": len(ops), "reason": None}

    # doi_ben_cham (gộp dia_slow + side_no_change, PR#11) — info tuần đầu
    side_max, conv_max = thr.get("side_change_max_s", 15.0), thr.get("dia_conv_max_s", 20.0)
    if has_x:
        chg = M["side_change_s"]["value"]
        if chg is None or chg > side_max:
            txt = ("X11 không đổi bên trong 40 s sau nối" if chg is None
                   else f"X11 đổi bên chậm {chg:.1f} s sau Pass (> {side_max:.0f} s)")
            if not verified:
                txt += " – máy chưa đối chiếu chương trình PLC, chỉ tham khảo"
            anomalies.append({"ts": t0.isoformat(timespec="milliseconds"), "rule": "doi_ben_cham", "level": "info",
                              "text": txt, "value": chg})
    else:
        conv = M["dia_conv_s"]["value"]
        if conv is not None and conv > conv_max:
            anomalies.append({"ts": t0.isoformat(timespec="milliseconds"), "rule": "doi_ben_cham", "level": "info",
                              "text": f"Đường kính PLC hội tụ chậm {conv:.1f} s sau Pass (> {conv_max:.0f} s) – "
                                      "nghi đổi bên X11 chậm", "value": conv})
    anomalies.extend(window_rules(P, thr, [t0], [(on, off)], pid_check=verified))
    levels = {"serious": 0, "warning": 1, "info": 2}
    anomalies.sort(key=lambda a: (a["ts"], levels.get(a["level"], 3)))
    if not verified:
        skipped = {"pid_reset": "plc_program_unverified"}
    else:
        skipped = {} if any(r.get("err") is not None for r in P) else {"pid_reset": "no_err_ki"}
    return {"rules_ver": RULES_VER, "program_verified": verified, "count": len(P), "metrics": M, "ops": ops,
            "notes": notes, "anomalies": anomalies, "skipped": skipped}
