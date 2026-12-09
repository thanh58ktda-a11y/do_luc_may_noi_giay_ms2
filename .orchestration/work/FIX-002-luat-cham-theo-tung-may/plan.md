# FIX-002 · Luật chấm bất thường theo chương trình PLC của từng máy

- **Mức L1**, Mode A. Nhánh: làm trên cây hiện tại `feature/FEAT-002-giam-sat-5-vi-tri` (bản đang chạy thật, GĐ4 chưa commit).
- **DB:** không đổi schema, không đụng `samples2` / `splice_samples` / `events`. Chỉ bảng kết quả `splice_checks` được **tự chấm lại** (cơ chế sẵn có theo `rules_ver`), `splice_marks` (đánh dấu của người vận hành) giữ nguyên.
- **Khởi động lại backend: CÓ** (sửa `backend/app/*`). Giao diện: tải lại trang (đổi `?v=`).
- Nguồn: chương trình PLC gốc `D:\May song_2\CTR PLC+HMI\MAY NOI 1..5` (bản 22/09), trích tại
  `.orchestration/work/FEAT-003-chan-doan-dut-giay-theo-plc/evidence/plc_5may/` (mnemonic + diff so với SC).

## 1. Vấn đề (đã kiểm trên dữ liệu thật 09/12)

Luật chấm (`analysis.detect_anomalies`, `checks.grade`) đang dùng hằng số của **Sóng C** cho cả 5 máy, trong khi 5 chương trình PLC khác nhau. Kết quả: GM có 6/47 lần "Bất thường", **cả 6 là báo nhầm**.

| # | Báo nhầm | Nguyên nhân (theo ladder) | Bằng chứng |
|---|---|---|---|
| A | `pid_reset` 10–15 s sau X10 (GM 202, 194, 130, 121, 96) | PLC **xoá R528 trong 1 s** mỗi khi xe con **vào dải** (lo, hi) — dải **khác theo máy**: SC/SB/MC 1500–2000, MB 1800–2000, **GM 2000–2500**. Luật chỉ miễn trong [X10−1 s, X10+4,5 s] | GM: 25/37 lần PID về 0 ở R500 = 2001–2012 (đi lên qua 2000) và 2499 (đi xuống qua 2500); MB ở 1802–1808 / ~1990; SC/SB/MC ở ~1500 / ~2000 — khớp đúng ladder từng máy |
| B | `pid_reset`, `brake_jump`, `torque_jump` so 2 mẫu **cách nhau 1,1–3,2 s** (mất mẫu đọc) (GM 117, 108; MB 127, 151) | Luật so "mẫu trước" bất kể khoảng cách thời gian | GM 117: phanh 4096 ở +1,5 s → mẫu kế ở +4,7 s = 70 ⇒ báo "nhảy bậc ngoài lúc nối"; thực tế kẹp đã thả lúc ~+1,5 s |
| C | `speed_limit_zero` khi máy đang dừng (GM 104, tốc độ 3 m/phút) | PLC đặt **R3907 = 0 khi R114 < 5** (MB/MC: < 10) — đúng thiết kế | ladder `ORGF < R114 5 / AND NOT X8 → MOV 0 R3907` |
| D | "Máy dừng sau nối" khi **máy đã đứng trước X10** (GM 10:09, 16:09, 16:13, 17:44) | `_post_check` chỉ xét tốc độ SAU X10 | tốc độ trong 5 s trước X10 = 0 |

Ghi chú không thuộc phạm vi sửa: một số lần "Máy dừng sau nối" xảy ra **cùng lúc trên nhiều máy** (14:22–14:23 MB/SB/GM; 18:51 SB/MB) — có thể cả dây chuyền dừng. Xem câu hỏi Q4.

## 2. Hằng số PLC theo máy (từ ladder, đã đối chiếu dữ liệu)

| Khoá (thêm vào `thresholds` từng máy) | Ý nghĩa ladder | SC | SB | MC | MB | GM |
|---|---|---|---|---|---|---|
| `pid_rst_lo` / `pid_rst_hi` | vào dải (lo, hi) → `RST R528` trong 1 s (T15) | 1500/2000 | 1500/2000 | 1500/2000 | 1800/2000 | 2000/2500 |
| `ao_zero_speed` | `R114 <` mức này (và không X8) → `R3907 = 0` | 5 | 5 | 10 | 10 | 5 |
| `brake_base_speed` | `R114 <` mức này → `R3904 = R544` (Base), không theo vòng PID | 20 | 20 | 15 | 15 | 20 |

Giá trị mặc định trong `tags.py` = cột SC (máy đã kiểm chứng). Các khoá này vào `thr` ⇒ `rules_ver` của từng máy đổi ⇒ tự chấm lại.

## 3. Thay đổi luật (`analysis.py`, RULES_VER `g4.2` → `g5.0`)

1. **Cổng thời gian giữa 2 mẫu** cho mọi luật so "mẫu trước" (`pid_reset`, `brake_jump`, `torque_jump`, `speed_zero`, `speed_drop`, `speed_limit_zero`, mốc kẹp phanh): chỉ so khi `Δt ≤ MAX_PAIR_GAP_S = 1,2 s` (nhịp lưu thường 1 s, mẫu dày 0,125 s). Hở lớn hơn → bỏ cặp đó (khe hở đã có luật `no_data`/`gap` riêng).
2. **`pid_reset`** — miễn khi PID về 0 là bước xoá theo thiết kế:
   - trong 1,2 s sau khi R500 **đi vào** dải (`pid_rst_lo`, `pid_rst_hi`) của máy (từ trên hoặc từ dưới), hoặc
   - trong bước nối (cửa sổ hiện có), hoặc
   - tốc độ < `brake_base_speed` (máy dừng/chạy chậm: M5 xoá PID, ngõ ra phanh = Base).
   Phần còn lại (PID tụt mà không giải thích được) — **mức theo Q1** (đề xuất hạ `serious` → `warning` cho tới khi FEAT-003 đọc thêm SV/sai lệch R502/R504/R518 để kiểm tra chính xác).
3. **`brake_jump`, `torque_jump`**: chỉ xét khi tốc độ ≥ `brake_base_speed` ở **cả hai** mẫu (dưới mức này PLC chuyển phanh về Base — bước nhảy là thiết kế).
4. **`speed_limit_zero`**: chỉ báo khi tốc độ ≥ `ao_zero_speed` và không ở cữ trái (cữ trái đã có luật `at_left`).
5. Không đổi các luật khác (`dancer_*`, `brake_range_*`, `brake_sat_*`, `brake_clamp_long_*`, `torque_high`, `speed_*` ngoài cổng thời gian).

## 4. Kết quả "Nối khi máy đứng" (`checks.py`, `api.py`, giao diện)

- Thêm verdict **`idle`** (≤ 16 ký tự, vừa cột `VARCHAR(16)`): tốc độ **lớn nhất** trong [X10 − 3 s, X10] ≤ `ZERO_SPEED_MPM` (5 m/phút) và có ≥ 1 mẫu thật trong khoảng đó.
- Thứ tự quyết định: `no_data` → **`idle`** → `stopped` → `abnormal` → `warning` → `normal`. Lần `idle` vẫn lưu `rules` / số điểm bất thường để tra cứu, nhưng **không** tính vào "Máy dừng sau nối" / "Bất thường".
- `checks.VERDICTS` thêm `idle` ⇒ bộ lọc `/api/splice-checks?verdict=idle` và bảng thống kê `/stats` tự có cột mới.
- Giao diện tab Bất thường: nhãn "Nối khi máy đứng" (màu xám), thêm vào bộ lọc Kết quả và cột thống kê; đổi `?v=` trong `index.html`.

## 5. Phạm vi file

| File | Sửa |
|---|---|
| `config/tags.json` ⚠ **vùng cấm — xin phép (Q3)** | thêm `thresholds` cho MB, MC, GM (SB/SC dùng mặc định) |
| `backend/app/tags.py` | `DEFAULT_THRESHOLDS` thêm 4 khoá (giá trị SC) |
| `backend/app/analysis.py` | §3, RULES_VER `g5.0` |
| `backend/app/checks.py` | `VERDICTS` + `idle` trong `grade` |
| `backend/app/api.py` | chỉ mô tả tham số `verdict` (nếu cần) |
| `backend/frontend/app.js`, `index.html`, `style.css` | nhãn/bộ lọc/cột `idle`, `?v=` |
| `.orchestration/work/FIX-002-.../test_logs/*` | test + đối chiếu |

Không sửa: `docs/plc-map.md` (vùng cấm — chỉ ghi chú trong hồ sơ: X11 = ON bên trái / OFF bên phải, theo anh Dũng 09/12), `.env`, migrations.

## 6. Kiểm tra

1. `compileall` + `node --check app.js`.
2. `test_logs/fix002_rules_test.py` (dữ liệu dựng, không cần DB): mỗi luật ở §3 một ca **báo** và một ca **không báo**; dải theo từng máy (GM vào 2000 đi lên / 2500 đi xuống không báo; SC vào 2000 không báo; GM vào 1500–2000 thì **có** báo); cổng Δt 1,2 s; `idle` vs `stopped`.
3. `test_logs/fix002_recon.py` (**chỉ đọc** DB thật): chấm lại toàn bộ lần nối X10 bằng code mới **trong bộ nhớ**, so với `splice_checks` hiện tại → bảng đối chiếu theo máy × verdict (trước/sau) + danh sách từng lần đổi verdict kèm lý do. Kỳ vọng tối thiểu:

| Lần nối | Hiện tại | Sau sửa (dự kiến) |
|---|---|---|
| GM 202, 194, 130, 121, 96 | Bất thường (pid_reset) | Bình thường |
| GM 108 (PID 415 → 25 trong dải, hở 1,16 s) | Bất thường | Cảnh báo (nếu Q1 = hạ mức) |
| GM 117 | Máy dừng (pid_reset, brake_jump, torque_jump) | Máy dừng (chỉ còn `stop_after_splice`) |
| GM 104 | Máy dừng (+ speed_limit_zero) | Máy dừng (bỏ speed_limit_zero) |
| GM 10:09, 16:09, 16:13, 17:44 | Máy dừng sau nối | Nối khi máy đứng |
| MB 127, 151 | Thiếu dữ liệu | Thiếu dữ liệu (bỏ brake_jump/pid_reset) |
| SC/SB/MC | — | không đổi (trừ khi bảng đối chiếu cho thấy khác → báo anh) |

4. Subagent kiểm toán code (đề bài file, ngữ cảnh mới) + kiểm thử trực quan tab Bất thường sau khi anh khởi động lại.

## 7. Câu hỏi nghiệp vụ

- **Q1.** PID tụt mà **không** giải thích được bằng các bước thiết kế ở §3.2: giữ "Bất thường" hay **hạ xuống "Cảnh báo"** cho tới khi FEAT-003 đọc thêm SV/sai lệch để kiểm chính xác? *Đề xuất: hạ xuống Cảnh báo.*
- **Q2.** "Nối khi máy đứng": tách thành kết quả riêng, **không** tính vào tỷ lệ dừng/bất thường? *Đề xuất: có.*
- **Q3.** Cho phép sửa `config/tags.json` (vùng cấm) để thêm hằng số theo máy? *Đề xuất: có. Phương án khác: để bảng hằng số trong `tags.py`.*
- **Q4.** Nhiều máy dừng cùng lúc (dừng cả dây chuyền): xử lý trong FIX-002 hay để việc sau? *Đề xuất: để sau — cần biết dây chuyền có tín hiệu dừng chung (PLC ghép lớp/stacker…) hoặc đọc thêm X4/X5 (đếm giấy vào/ra) để phân biệt đứt giấy với dừng máy.*

## 8. Liên quan FEAT-003

FEAT-003 (worktree riêng) viết lại `pid_reset` bằng tính lại R528 từ R504/R518, nhưng còn **gán cứng dải 1500–2000**. Khi gộp FEAT-003 phải dùng `pid_rst_lo/hi`, `brake_base_speed`, `ao_zero_speed` của FIX-002. Ghi vào `history.md` của FEAT-003.
