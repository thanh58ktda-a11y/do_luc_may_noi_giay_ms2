# Kiểm toán chuyên sâu L2 — FEAT-002 GĐ4 (vòng 2)

Người kiểm: subagent (ngữ cảnh mới, chỉ đọc) · 09/12/2026 · Đề bài: `dispatch/deep_audit_gd4_r2.md`
Đã đọc: `deep_audit_gd4.md` (vòng 1), `history.md`, `plan_gd4.md`, `git diff` + file mới (`checks.py`, `api.py`, `analysis.py`, `collector.py`, `main.py`, `models.py`, `migrations/feat002_gd4_up.sql`, `tools/suggest_thresholds.py`, `frontend/{app.js,index.html}`, `README.md`), `test_logs/{feat002_gd4_test.py, brake_range_test.py, feat002_gd4_real.log, brake_range_test.log, rules_src.sha}`.
DB: chỉ `SELECT` trên `paper_tension` (phiên `SET SESSION TRANSACTION READ ONLY`, `@@tx_read_only = 1`). Không ghi DB nào, không đụng `paper_tension_test`, không sửa code. `git status --porcelain` và md5 50 file trong phạm vi (code, frontend, tools, migration, README, test_logs) **trước = sau**.
File nháp (ngoài repo): `C:\Users\ADMINI~1\AppData\Local\Temp\claude\s\090176281215\scratchpad\audit2\{db_check.py, recalc2.py, recalc2.log, ver.py, gd4_real.log, brake.log, gd1.log}`.

## Kết luận ngắn
- Cả 4 finding chính của vòng 1 (1 HIGH + 3 MEDIUM) **đã sửa đúng**. Các LOW cần sửa cũng đã sửa. LOW 7 và 11 được chấp nhận, có ghi chú.
- Việc xoá dữ liệu trên DB thật **đúng phạm vi**: chỉ mất đúng 31 sự kiện mô phỏng (cộng #69 từ C6), 73 sự kiện còn lại (id ≤ 105) trùng baseline từng trường, id 106–135 không bị đụng.
- Đối chiếu **khớp 100 %**: tính lại độc lập từ SQL thô cho 89/89 lần nối X10 trên DB thật, 0 lệch. Bảng theo máy id ≤ 105 trùng từng ô với `feat002_gd4_real.log` (SC 26/1/2/1/1/14).
- `code_signature` **ổn định**: hai tiến trình chạy với hash seed khác nhau cho cùng kết quả, đổi CRLF cũng không đổi. Chi phí khoảng 20 ms một lần cho mỗi tiến trình, sau đó mỗi lần gọi `versions()` khoảng 0,46 ms. Hàm này phủ đủ các hàm quyết định kết quả chấm.
- Rà lại toàn bộ diff: **không có CRITICAL/HIGH mới**. Chỉ còn 4 LOW, không chặn duyệt.

## Bảng finding vòng 1

| # vòng 1 | Trạng thái | Bằng chứng |
|---|---|---|
| 1 HIGH: 31 X10 mô phỏng | **Đã sửa** (anh duyệt xoá) | DB thật: các id thiếu so với `baseline_brake` (105 file) đúng bằng {1–4, 6, 11–15, 17–19, 21–38, 69} (32 id = 31 + #69). Theo baseline, cả 31 sự kiện đều là SC, `splice`, ghi chú "Tự động: X10 = 1 (tín hiệu nối giấy)", thời gian 08/12 15:28:30 → 16:24:00. 73 sự kiện còn lại (id ≤ 105) trùng baseline từng trường (máy, ts, kind, note), 0 khác. Từ id 1 tới max id hiện tại không thiếu id nào khác. Số X10 id ≤ 131 = 85 = 116 (vòng 1) − 31. Không còn X10 nào trước 08/12 19:08. Mẫu `samples2` SC đầu tiên có X10 = 1 lúc 19:08:29, trùng với sự kiện X10 thật đầu tiên. Trong khung mô phỏng không có mẫu nào X10 = 1. Test R3b (#15 đã xoá) ĐẠT, R4 ĐẠT. |
| 2 MEDIUM: `pending` → normal | **Đã sửa** | `checks.py:40` `NODATA_POST` đã có `"pending"`, nên ra `no_data` và được chấm lại trong 2 giờ (điều kiện `checked_at ≤ now − 60 s`). Golden G9 "post pending → no_data" ĐẠT. Không gây lỗi mới: chấm lại ra `no_data` khi dòng cũ cũng là `no_data` thì vẫn ghi đè bình thường (C4 chỉ giữ khi dòng cũ khác `no_data`). |
| 3 MEDIUM: `rules_ver` không phủ `api.py` | **Đã sửa** | `checks.code_signature` băm mã nguồn của toàn bộ `analysis.py`, `grade`, `_max_hole_s`, `models.from_db_row` và `api._post_check/_split/_anomalies/event_report/_load_event/_window_rows/_merge/_db_rows/_fetch_post_s`. Phần còn lại cũng được phủ, theo giá trị: ngưỡng từng máy (`_thr`), nhịp lưu (`_save_period_s`), hằng số api (`POST_CHECK_S`, `ZERO_SPEED_MPM`, `GAP_GRACE_S`, `LEGACY_SAVE_S`, cửa sổ) và hằng số checks (`HOLE_MAX_S`, `NODATA_POST`, `STOP_POST`). **Ổn định:** chạy 2 tiến trình riêng với `PYTHONHASHSEED` = 1 và 2 đều ra `sig 8c3dd131…`, `rules_ver g4.2-66fffc5d52` cho cả 5 máy. Hằng số đưa vào băm không mang địa chỉ bộ nhớ. File chuyển sang CRLF vẫn cho cùng `getsource` (đã thử). **Chi phí:** khoảng 20 ms một lần cho mỗi tiến trình (có cache `_code_sig`), `versions()` khoảng 0,46 ms một lần gọi. G14 (đổi `_post_check` thì chữ ký đổi) ĐẠT. |
| 4 MEDIUM: khoảng ngày cố định | **Đã sửa** (còn 2 LOW nhỏ: N1, N2) | `app.js:628-633` có `defaultRange()` + `autoRange`. Mở tab thì tự tính lại tới hôm nay nếu người dùng chưa tự chọn ngày. `#mark-last` (`app.js:562-574`) đặt lại khoảng ngày tới hôm nay rồi lấy lần nối X10 mới nhất (danh sách sắp `ts desc`, bỏ dòng `manual`). Không còn mở nhầm lần nối của hôm qua. |
| 5 LOW: `set_collector` sau `start` | **Đã sửa** | `main.py`: `set_collector(hub)` đã nằm trước `hub.start()`. |
| 6 LOW: băm cả hằng điều phối | **Đã sửa** | `_SCHED` loại `SETTLE_S`, `MAX_WAIT_S`, `RECHECK_NODATA_S`, `NEW_PER_ROUND`, `RECHECK_PER_ROUND`, `ROUND_S`, `FAIL_SKIP_S`, `ISSUE_TYPES`, `VERDICTS`. Băm thực tế của checks chỉ còn `HOLE_MAX_S`, `NODATA_POST`, `STOP_POST`. G15 ĐẠT. |
| 7 LOW: khe 6 s thay 50 % mẫu | Chấp nhận | Đã ghi trong `history.md`. |
| 8 LOW: test tự khớp | **Đã sửa** | Golden G1–G15 dùng dữ liệu giả, phủ thứ tự ưu tiên, khe 6 s / 6,5 s, thiếu đầu cửa sổ, pending và chữ ký mã nguồn. R3a so với danh sách cố định #59/#92/#102/#104. R4 so với bộ số cố định 26/1/2/1/1/14. |
| 9 LOW: `suggest_thresholds` không có cận trên | **Đã sửa** | `suggest_thresholds.py:56-60` chỉ lấy tốc độ trong `[t0+30, t0+35]`, không có mẫu thì bỏ lần nối đó. Đã thêm `splices_flagged_now/suggest` (số lần nối bị báo theo ngưỡng hiện tại và theo ngưỡng đề xuất). |
| 10 LOW: thiếu `esc` | **Đã sửa** | `app.js:746` đã có `v-${esc(x.status)}` và `esc(VERDICT_LABEL[...] \|\| x.status)`. |
| 11 LOW: C4 với SC cũ | Chấp nhận | Đã ghi trong `history.md`. Xem thêm N3: chữ ký mã nguồn làm ca này xảy ra thường hơn. |

## Finding mới (vòng 2)

| # | Mức | file:dòng | Vấn đề | Cách sửa |
|---|---|---|---|---|
| N1 | LOW | `frontend/app.js:568-570` với handler `.tab` (`app.js:672-681`) | `#mark-last` gọi `tab.click()`. Handler của tab đã gọi `renderAbnList()` (không `await`), rồi `#mark-last` gọi `renderAbnList()` thêm lần nữa, tức là 4 request cùng lúc. Nếu lượt render của tab về **sau** khi form đánh dấu đã chèn vào, `innerHTML` bị thay và form biến mất. Người dùng chỉ cần bấm lại, không ghi sai dữ liệu. | Trong `#mark-last`, chuyển tab mà không render (tách hàm `showTab(name, {render:false})`), hoặc cho handler tab trả về promise rồi `await` đúng promise đó. |
| N2 | LOW | `frontend/app.js:660-667` (`apply`) | Nếu tab Bất thường mở liên tục qua nửa đêm, bấm "Xem" hoặc đổi máy/kết quả sẽ đọc lại ngày từ ô nhập (vẫn là ngày hôm qua), dù `autoRange` vẫn là `true`. Danh sách và thống kê thiếu lần nối hôm nay cho tới khi người dùng đổi tab. | Trong `apply`, nếu sự kiện không đến từ ô ngày và `autoRange` đang bật thì gọi `defaultRange(); syncAbnInputs();` trước khi đọc ô. |
| N3 | LOW | `checks.py:75` (`inspect.getsource(analysis)` cả module) | Chữ ký băm cả chú thích và docstring. Chỉ sửa câu chữ trong `analysis.py` hoặc các hàm api trong danh sách cũng làm **toàn bộ 365 ngày** bị chấm lại: khoảng 2 dòng/giây, 70 000 dòng/năm thì mất khoảng 10 giờ. Như vậy ca LOW 11 (sự kiện SC cũ đã hết `samples2`) xảy ra thường hơn. `models.SIGNAL_COLS/BIT_KEYS` không có trong băm (rủi ro rất thấp vì đổi chúng là đổi cấu trúc DB). Không sai kết quả, chỉ tốn tải nền. | Chấp nhận được. Nếu muốn gọn hơn: băm `ast.dump(ast.parse(src))`, cách này bỏ qua chú thích (docstring vẫn còn). Có thể ghi một dòng vào README: "sửa mã luật → tự chấm lại, mất vài giờ". |
| N4 | LOW | `test_logs/brake_range_test.py:64` | Dòng in "Sự kiện so sánh: 105" đếm số file baseline, trong khi thực tế chỉ so 73 sự kiện (32 sự kiện đã xoá bị bỏ qua). Chỉ sai nhãn, kết quả T5–T7 vẫn đúng. | In `105 − số đã xoá` hoặc đếm số sự kiện đã so thật. |

Đã rà lại, **không có vấn đề**: `rules_ver` dài 15 ký tự trong khi cột là VARCHAR(32). Luồng chấm chỉ đọc DB (`db_only`) và chỉ ghi `splice_checks`. API `splice_check_stats` chỉ cộng các verdict thuộc `VERDICTS`. PUT/DELETE đánh dấu có kiểm tra bảng, kiểm tra loại vấn đề và kiểm tra X10. Không có lệnh ghi Modbus nào trong diff. Migration chỉ có `CREATE TABLE IF NOT EXISTS` (bảng GĐ4 **chưa tạo** trên DB thật, đúng quy trình: chờ anh chạy).

## Bảng đối chiếu (DB thật, tính lại độc lập)

Cách tính độc lập (`audit2/recalc2.py`): nạp `splice_samples ∪ samples2` bằng SQL thô (bỏ trùng theo mốc lưu, mẫu cũ `ts_est` thì cắt về giây gốc). Cửa sổ [t0−10, t0+34] (nhịp lưu 1 s nên cần nạp 34 s). Luật bất thường của id ≤ 105 lấy từ `baseline_brake` (lưu trước khi gom code) cộng 2 sửa phanh #49/#52. Với id > 105 thì chạy `detect_anomalies` trên dữ liệu nạp độc lập. Kiểm tra 30 s và chấm verdict viết lại riêng, không gọi `api`/`checks`. So với `checks.grade(api.event_report(...))` trên các trường verdict, rules, n_samples, min_dancer, n_serious, n_warning.

### A. Bảng theo máy, id ≤ 105, so với `feat002_gd4_real.log`

| Máy | Kỳ vọng (độc lập) bt/cb/bth/dừng/thiếu/tay = tổng | Code (log) | Khớp? |
|---|---|---|---|
| GM | 4/0/1/1/0/0 = 6 | 4/0/1/1/0/0 = 6 | Khớp |
| SB | 8/0/0/0/0/0 = 8 | 8/0/0/0/0/0 = 8 | Khớp |
| MB | 3/0/0/1/0/0 = 4 | 3/0/0/1/0/0 = 4 | Khớp |
| **SC** | **26/1/2/1/1/14 = 45** | **26/1/2/1/1/14 = 45** | **Khớp** (đúng số vòng 1 đã tính tay sau khi bỏ 31 sự kiện mô phỏng) |
| MC | 9/0/0/1/0/0 = 10 | 9/0/0/1/0/0 = 10 | Khớp |

### B. Toàn bộ sự kiện hiện có trên DB thật (lúc kiểm, max id 135)

| Máy | X10 bt/cb/bth/dừng/thiếu | Bấm tay (cũ) | Tổng X10 |
|---|---|---|---|
| GM | 7/0/4/2/0 | 0 | 13 |
| SB | 16/0/0/0/0 | 0 | 16 |
| MB | 10/0/0/2/1 | 0 | 13 |
| SC | 30/1/2/1/1 | 14 (11 nối + 3 đứt) | 35 |
| MC | 11/0/0/1/0 | 0 | 12 |
| **Tổng** | **74/1/6/6/2** | **14** | **89 X10 — code so với độc lập: 89/89 khớp, 0 lệch** |

(Lúc bắt đầu kiểm có 87 X10 / 101 sự kiện, max id 133. Trong lúc kiểm, backend ghi thêm 2 lần nối X10 thật, #134 và #135. Hai lần này cũng nằm trong 89 sự kiện đã so.)

Các sự kiện X10 không "bình thường" (độc lập = code): #49, #52 bất thường (brake_range_A); #59, #92, #102, #106 máy dừng; #104 máy dừng (+speed_limit_zero); #117 máy dừng (+brake_jump, pid_reset, torque_jump); #60 cảnh báo (torque_high); #70 thiếu dữ liệu (post gap); #127 thiếu dữ liệu (post gap, vẫn ghi brake_jump, pid_reset); #96, #108, #121, #130 bất thường (pid_reset).

### C. Ca kiểm `rules_ver` / `code_signature`

| Ca | Kỳ vọng | Kết quả | Khớp? |
|---|---|---|---|
| 2 tiến trình, `PYTHONHASHSEED` 1 và 2 | cùng chữ ký, cùng `rules_ver` | `8c3dd131…`, `g4.2-66fffc5d52` × 5 máy ở cả 2 lần | Khớp |
| Cùng hàm, file LF và CRLF | `getsource` giống nhau | giống nhau | Khớp |
| Hằng số băm có địa chỉ bộ nhớ (`at 0x`) | không có | không có | Khớp |
| Đổi `api._post_check` (G14) | chữ ký đổi | đổi | Khớp |
| Đổi `ROUND_S` (G15) | không chấm lại | không đổi | Khớp |
| Chi phí | nhỏ | khoảng 20 ms lần đầu, 0,46 ms mỗi lần `versions()` | Khớp |

## Kết quả chạy test thật (09/12, người kiểm tự chạy lại)

| Lệnh | Kết quả |
|---|---|
| `feat002_gd4_test.py real` (DB thật, chỉ đọc, không đặt `UPDATE_RULES_SHA`/`TEST_DB`) | exit 0, **0 ca hỏng** (S1, G1–G15, R1–R4). Output trùng từng dòng với `test_logs/feat002_gd4_real.log` (`diff` rỗng). `rules_src.sha` không đổi |
| `brake_range_test.py` | exit 0, **0 ca hỏng** (T1–T7). Output trùng `brake_range_test.log` |
| `feat002_gd1_test.py` (không đặt TEST_DB) | exit 0, **0 ca hỏng**, phần F (DB) SKIP |
| `node --check backend/frontend/app.js` | exit 0 |
| `python -m compileall -q backend/app` | exit 0 (chỉ ghi `__pycache__`, thư mục này đã nằm trong gitignore) |
| Tính lại độc lập `audit2/recalc2.py` | 89/89 X10 khớp, 0 lệch. Bảng id ≤ 105 khớp 100 % |
| Kiểm dữ liệu sau xoá `audit2/db_check.py` | Chỉ thiếu đúng 32 id dự kiến. 73 sự kiện còn lại trùng baseline. Không còn X10 mô phỏng |
| `feat002_gd4_test.py testdb` | **Không chạy** (đề bài cấm) |

## Kết luận
0 CRITICAL, 0 HIGH, 0 MEDIUM. 4 LOW mới (N1–N4) không ảnh hưởng tới kết quả chấm hay dữ liệu, sửa lúc nào tiện. Đối chiếu khớp 100 %.

VERDICT: APPROVED
