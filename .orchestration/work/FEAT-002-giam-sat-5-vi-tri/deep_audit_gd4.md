# Kiểm toán chuyên sâu L2 — FEAT-002 GĐ4 (vòng 1)

Người kiểm: subagent (ngữ cảnh mới, chỉ đọc) · 09/12/2026 · Đề bài: `dispatch/deep_audit_gd4_r1.md`
Đã đọc: `plan_gd4.md` (bản 3), `plan_review_gd4.md`, `git diff` + file mới (`checks.py`, `api.py`, `analysis.py`, `collector.py`, `models.py`, `machine.py`, `writer.py`, `buffer.py`, `main.py`, `migrations/feat002_gd4_{up,down}.sql`, `tools/suggest_thresholds.py`, `frontend/{app.js,index.html}`, `README.md` §10.1), các log trong `test_logs/`.
DB: chỉ `SELECT`/`EXPLAIN` trên `paper_tension` (phiên đặt `SET SESSION TRANSACTION READ ONLY`). Không ghi DB nào, không đụng `paper_tension_test`, không sửa code. `git status --porcelain` và md5 các file trong phạm vi **trước = sau** khi kiểm.

## Kết luận ngắn
- Code chấm điểm **khớp 100 %** với một bản tính lại độc lập từ SQL thô: 116/116 sự kiện X10, so cả verdict, rules, n_samples, min_dancer, n_serious, n_warning. Bảng theo máy trong `feat002_gd4_real.log` cũng khớp từng ô.
- Còn **1 HIGH về dữ liệu nghiệp vụ**: 31 sự kiện "Tự động: X10" của SC ngày 08/12 (#1–4, 6, 11–15, 17–19, 21–38) là sự kiện **do bộ mô phỏng sinh ra**, không phải lần nối thật. Code đang chấm và thống kê chúng như lần nối X10, nên dòng SC trong bảng đối chiếu L2 bị sai về nghiệp vụ.
- Có thêm 3 MEDIUM: một ca biên `pending` ra "bình thường" vĩnh viễn; bộ chặn quên tăng `RULES_VER` chưa phủ `api.py`; giao diện giữ khoảng ngày cố định từ lúc mở trang.

## Bảng finding

| # | Mức | file:dòng | Vấn đề | Bằng chứng | Cách sửa |
|---|---|---|---|---|---|
| 1 | **HIGH** | `checks.py:112-114` (`auto_splice`), `api.py` `_status_of`, bảng đối chiếu `feat002_gd4_real.log` dòng SC | **31 lần nối X10 giả do mô phỏng** bị coi là lần nối thật. Gồm #1–4, 6, 11–15, 17–19, 21–38 (SC, 08/12 15:28:30–16:24:00, cách nhau đúng 90 s). Code chấm chúng ra 5 "bình thường" (#14, 15, 17, 18, 19) và 26 "thiếu dữ liệu", rồi đếm vào thống kê. Thực tế SC chỉ có **34 lần nối X10 thật**, code đang đếm 65. Kéo theo: dòng SC của bảng đối chiếu L2 sai nghiệp vụ (`normal 31` có 5 giả, `no_data 27` có 26 giả); tab Bất thường và thống kê sẽ hiện các lần nối không có thật; test R3b và nhận định "#15 nối → #16 đứt" ở `plan_review_gd4` dựa trên một sự kiện giả. | (a) Nhịp đều 90 s, ghi chú giống hệt X10. (b) `samples_legacy_sc`: các dòng `splice_sig=1` lúc 15:40:30 đều `sim=1` (18 782 dòng sim 15:27:50–16:24:16). (c) `samples2` SC trước 16:00: `bits` chỉ có 24/16, **không có dòng nào X10=1**. Ngược lại #44/#45/#46 có X10=1 ngay tại t0. (d) `suggest_thresholds` không bị ảnh hưởng: các sự kiện giả không có `splice_samples` nên bị loại; 33 thành công + 1 dừng = 34 lần thật. | Việc này cần anh Dũng quyết (giống C6), hai cách: (a) xoá hoặc đổi `kind`/`note` 31 sự kiện này trước khi bật luồng chấm (có sao lưu, đưa câu lệnh để anh duyệt); hoặc (b) loại trong code (vd `id > 38`, hoặc chỉ coi là X10 khi mẫu quanh t0 có X10=1). Sau đó chạy lại bảng đối chiếu: SC sẽ còn 34 X10 = 29 bình thường, 1 cảnh báo, 2 bất thường, 1 máy dừng, 1 thiếu dữ liệu (#70); bấm tay vẫn 14. Sửa luôn R3b cho khỏi dựa vào #15. |
| 2 | MEDIUM | `checks.py:39` (`NODATA_POST`), `checks.py:82-92`; `api.py` `_post_check` nhánh `pending` | `post_check = "pending"` không được xử lý: nó lọt xuống abnormal/warning/**normal**, và dòng "normal" thì không bao giờ được chấm lại. Ca có thật: mất PLC khoảng giây 29→35 sau nối. DB có mẫu ở t0+35 nên luồng chấm cho qua, nhưng cửa sổ nạp chỉ tới t0+34 nên chưa "covered". Nếu vòng chấm rơi vào [t0+35, t0+40] (khoảng 50 % khả năng với vòng 10 s) thì `_post_check` trả `pending` và lần nối bị ghi **"bình thường"** vĩnh viễn. Chấm sau t0+40 thì ra `gap` → `no_data`. | Script trong bộ nhớ G13: mẫu −10…+29 s, chấm lúc t0+37 → `post_check = pending` → `verdict = normal` (HỎNG). | Thêm `"pending"` vào `NODATA_POST` (thành `no_data`, được chấm lại trong 2 giờ đầu), hoặc gặp `pending` thì bỏ qua sự kiện ở vòng này. Thêm ca G13 vào golden test. |
| 3 | MEDIUM | `test_logs/feat002_gd4_test.py` S1 (băm `analysis.py` + `checks.py`); `checks.py:58-65`, `151-157` | Bộ chặn "sửa luật mà quên tăng `RULES_VER`" không phủ `api.py`, trong khi `_post_check`, `_split`, `_anomalies`, `_window_rows`/`_merge`, `_fetch_post_s` **quyết định trực tiếp** verdict (`stopped` / `no_data`). Sửa logic ở đó (không đổi hằng số) thì `rules_ver` vẫn y nguyên, dòng cũ không được chấm lại và test S1 vẫn ĐẠT. Plan_review #7 yêu cầu phủ "mọi hằng số luật/kiểm tra 30 s". Hằng số đã được phủ, logic thì chưa. | `rules_src.sha` chỉ băm 2 file. `_consts` chỉ lấy biến viết hoa. | Gom các hàm chấm của `api.py` sang `checks.py` (API gọi lại), **hoặc** đưa `inspect.getsource()` của các hàm đó vào chuỗi băm của `rules_ver` lúc chạy (đổi code là tự chấm lại, không cần người nhớ), **hoặc** ít nhất đưa `api.py` vào băm S1. |
| 4 | MEDIUM | `frontend/app.js` `abnFilter` (khoảng ngày tính một lần lúc tải trang), handler `#mark-last` | Màn hình giám sát thường mở liên tục. Qua nửa đêm thì `to` vẫn là ngày hôm trước, nên danh sách và thống kê **thiếu các lần nối hôm nay**. Khi đó nút "Đánh dấu vấn đề lần nối vừa rồi" mở form cho **lần nối cuối của hôm qua**, người vận hành dễ đánh dấu nhầm lần nối. Form có hiện giờ của lần nối nên đỡ phần nào, nhưng vẫn dễ nhầm. | Đọc code: `abnFilter` chỉ tạo trong IIFE lúc tải trang; `#mark-last` chỉ đặt `machine` và `verdict`. | Trong `#mark-last` (và khi mở tab): nếu người dùng chưa tự đổi ngày thì đặt `to` = hôm nay. Hoặc để trống `to` (server mặc định `now`) và chỉ gửi khi người dùng chọn. Ngoài ra `#mark-last` nên tìm lần nối X10 mới nhất **không lọc ngày**. |
| 5 | LOW | `main.py:31-34` (`hub.start()` trước `set_collector`), `checks.py:181-182` | Có thể xảy ra tranh chấp lúc khởi động: luồng chấm chạy vòng đầu trước khi `api.collector` được gán. Khi đó `_thr()` trả `DEFAULT_THRESHOLDS` cho mọi máy và `rules_ver` lấy theo mặc định. Hiện ngưỡng 5 máy đang giống nhau nên không có hậu quả, và vòng sau tự chấm lại nếu phiên bản khác. Sau 4b (ngưỡng riêng từng máy) thì có thể ghi sai tạm thời tới 50 dòng. | Đọc code `main.lifespan`. | Gọi `set_collector(hub)` trước `hub.start()`, hoặc cho luồng chấm chờ 1 vòng (hoặc chờ `api.collector` khác None). |
| 6 | LOW | `checks.py:52-55` | `rules_ver` băm cả các hằng số điều phối (`ROUND_S`, `NEW_PER_ROUND`, `RECHECK_PER_ROUND`, `FAIL_SKIP_S`, `SETTLE_S`, `MAX_WAIT_S`, `RECHECK_NODATA_S`). Chỉnh nhịp chạy cũng làm toàn bộ 1 năm dữ liệu bị chấm lại (khoảng 10 giờ). | `synth.log`: danh sách hằng số trong băm. | Chỉ băm các hằng ảnh hưởng kết quả (`HOLE_MAX_S`, `STOP_POST`, `NODATA_POST`) hoặc đặt tên riêng để loại phần điều phối. |
| 7 | LOW | `checks.py:81-83` | Plan 7b #12 ghi "< 50 % số mẫu kỳ vọng → no_data, lưu thêm `data_quality`". Code dùng "khe hở > 6 s" và không có cột `data_quality`. Về tác dụng thì gần tương đương (khe ≤ 6 s trên 25 s vẫn có thể chỉ còn khoảng 4–5 mẫu, nhưng mỗi đoạn đều có dữ liệu). | G2, G3, G10, G11 ĐẠT. | Ghi rõ quyết định này vào plan/README, hoặc thêm điều kiện số mẫu. |
| 8 | LOW | `feat002_gd4_test.py` R3, T10h | R3 viết lại đúng luật của `grade()`, còn T10h (`splices == Σverdict + pending`) đúng theo cách cộng, nên hai ca này **tự khớp**, không chứng minh được gì. Golden test chưa có ca đơn vị cho thứ tự ưu tiên `no_data > stopped > abnormal > warning > normal` và khe 6 s. | Đọc test. Script G1–G12 của người kiểm bổ sung phần này và đều ĐẠT. | Thêm G1–G13 (dữ liệu giả trong bộ nhớ) vào golden test. R3 nên so với một danh sách kỳ vọng cố định (#59, #92, #102, #104 = stopped). |
| 9 | LOW | `tools/suggest_thresholds.py:57-62` | "Thành công" chỉ xét **một** mẫu `samples2` đầu tiên từ t0+30 trở đi, không có cận trên: mất PLC thì có thể lấy mẫu sau đó nhiều giờ. Plan 7b ghi "không đứt trong 60 s". Báo cáo cũng không có "số lần nối đổi kết quả" cho `dancer_min` (plan §5). | Đọc code. Mẫu báo cáo hợp lý, SC đủ n = 33 ≥ 30. | Thêm `ts <= t0 + 35 s` (không có thì bỏ lần nối đó). Thêm đếm ảnh hưởng của `dancer_min` đề xuất. |
| 10 | LOW | `frontend/app.js` `abnItemHtml` (`VERDICT_LABEL[x.status] \|\| x.status`, `class="tag v-${x.status}"`) | Hai chỗ này chèn chuỗi từ DB mà không `esc`. Giá trị do backend tự ghi (enum) nên hiện không khai thác được, chỉ là chặn thêm cho chắc. Các chuỗi khác (ghi chú đánh dấu, nhãn, luật, tên máy) đã `esc` đủ. | Đọc diff. `${x.text}` trong bảng chi tiết là code cũ, ngoài GĐ4. | Bọc `esc()`. |
| 11 | LOW | `checks.py:244-248` (C4) | C4 chỉ giữ dòng cũ khi lần chấm lại ra `no_data`. Với sự kiện SC cũ (trước GĐ1, mẫu dày thưa) thì sau 60 ngày `samples2` hết hạn. Nếu lúc đó đổi luật, chúng được chấm lại chỉ trên `splice_samples`, kết quả có thể khác do ít mẫu hơn (không phải do luật). | #44: 60 mẫu `samples2` và 56 mẫu `splice_samples` trong cửa sổ. | Chấp nhận được, chỉ cần ghi chú. Nếu muốn chặt hơn: giữ dòng cũ khi `n_samples` mới < 80 % `n_samples` cũ. |

Đã kiểm, **không có vấn đề**:
- `tables_ready` là hàm riêng, không đụng `schema_ready`/`writer.db_ok`. Thiếu bảng thì luồng ngủ 60 s, API trả 503 kèm lời rõ ràng.
- Chỉ chấm id > 0, chỉ đọc DB (`db_only`), lỗi DB thì bỏ vòng. Chờ bộ đệm rỗng, hàng đợi < 1000, và `samples2` của máy có mẫu ≥ t0+35 s. Writer ghi s1/s2/ev trong **một giao dịch** theo thứ tự FIFO, nên khi `samples2` đã có t0+35 thì mẫu dày tới t0+35 cũng đã vào DB.
- Ghi bằng upsert, mỗi sự kiện một giao dịch, lỗi một sự kiện chỉ bỏ qua 10 phút. Ưu tiên sự kiện mới trước, chấm lại tối đa 20 dòng/vòng.
- Truy vấn `latest` dùng *loose index scan* (`EXPLAIN`: `range … Using index for group-by`, 14 dòng), không quét bảng.
- `splice_marks` chỉ được ghi qua PUT/DELETE, luồng chấm không ghi bảng này. Dọn dòng thừa bằng `LEFT JOIN events … IS NULL`, chỉ xoá đúng dòng của sự kiện đã mất.
- Migration: chỉ có `CREATE TABLE IF NOT EXISTS` 2 bảng mới, không khoá bảng cũ. Không có dấu `;` trong chú thích (`run.py` tách lệnh theo dấu này). File down có cảnh báo sao lưu `splice_marks`.

## Bảng đối chiếu

### A. Chọn tay: tính lại độc lập từ SQL thô (`samples2 ∪ splice_samples`, luật lấy từ `baseline_brake` trước khi gom code + 2 sửa phanh; sự kiện > 105 thì chạy `detect_anomalies` trên dữ liệu nạp độc lập) so với `checks.grade(api.event_report())`

| Dòng | Kỳ vọng (tính độc lập) | Code tính ra | Khớp? |
|---|---|---|---|
| #1 SC (X10 cũ, `no_real_data`) | no_data, n=0, post no_real_data | no_data, n=0, no_real_data | Khớp số. **Nhưng là sự kiện mô phỏng (#1 finding)** |
| #15 SC | normal, n=18, min 3000, still_running | normal, n=18, min 3000, still_running | Khớp số. **Sự kiện mô phỏng** |
| #49 SC | abnormal, brake_range_A, nghiêm trọng 2, n=30, min 1409 | abnormal, brake_range_A, 2/0, n=30, min 1409 | Khớp |
| #52 SC | abnormal, brake_range_A + dancer_splice_low, nghiêm trọng 2, n=30, min 793 | giống hệt | Khớp |
| #59 SC | stopped (máy dừng ≤ 30 s), stop_after_splice, n=33, min 1304 | stopped, ok_zero, speed30=0, n=33 | Khớp |
| #60 SC | warning, torque_high × 12 | warning, 0/12 | Khớp |
| #70 SC | no_data (post gap), n=25, khe 3,03 s | no_data, gap | Khớp |
| #92 MC | stopped, n=200, min 2343 | stopped, ok_zero | Khớp |
| #96 GM | abnormal, pid_reset ×1, n=201, min 1280 | abnormal, pid_reset, 1/0 | Khớp |
| #102 MB | stopped, n=199, min 1875 | stopped, ok_zero, speed30=5 | Khớp |
| #104 GM | stopped (xếp trên abnormal), speed_limit_zero + stop_after_splice, nghiêm trọng 1 | giống hệt | Khớp |
| #112 SC (mới) | normal, n=184, min 1970 | normal | Khớp |
| #130 GM (mới) | abnormal, pid_reset, n=198, min 1172 | abnormal | Khớp |
| Toàn bộ X10 #1–#131 | — | 116/116 khớp mọi trường | Khớp 100 % |

Lần chạy đầu có #131 lệch vì sự kiện đang ghi dở, giữa hai lần đọc dữ liệu thay đổi. Lần chạy lại: 0 lệch.

### B. Bảng theo máy (sự kiện 1–105, trừ #69), so với `feat002_gd4_real.log`

| Máy | Kỳ vọng (độc lập) bt/cb/bth/dừng/thiếu/tay | Code (log) | Khớp? |
|---|---|---|---|
| GM | 4/0/1/1/0/0 = 6 | 4/0/1/1/0/0 = 6 | Khớp |
| SB | 8/0/0/0/0/0 = 8 | 8/0/0/0/0/0 = 8 | Khớp |
| MB | 3/0/0/1/0/0 = 4 | 3/0/0/1/0/0 = 4 | Khớp |
| SC | 31/1/2/1/27/14 = 76 | 31/1/2/1/27/14 = 76 | Khớp số, **sai nghiệp vụ**: 31 X10 giả. Bỏ các sự kiện giả thì SC còn **26/1/2/1/1/14 = 45** (tính tới #105) |
| MC | 9/0/0/1/0/0 = 10 | 9/0/0/1/0/0 = 10 | Khớp |

### C. Thứ tự ưu tiên `grade()` và các ca biên (dữ liệu giả trong bộ nhớ, `scratchpad/audit/synth.py`)

| Ca | Kỳ vọng | Code | Khớp? |
|---|---|---|---|
| G1 không có mẫu | no_data | no_data | Khớp |
| G2 khe 7 s + ok_zero + nghiêm trọng | no_data (no_data > stopped) | no_data | Khớp |
| G3 khe đúng 6 s | vẫn chấm (normal) | normal | Khớp |
| G4 zero_near_limit + nghiêm trọng | stopped, rules có cả pid_reset và stop_after_splice | đúng | Khớp |
| G5 late_zero | stopped | stopped | Khớp |
| G6 nghiêm trọng + cảnh báo | abnormal | abnormal | Khớp |
| G7 chỉ cảnh báo | warning | warning | Khớp |
| G8 không có luật | normal | normal | Khớp |
| G9 post gap + nghiêm trọng | no_data | no_data | Khớp |
| G10 khe đầu cửa sổ (mẫu đầu ở t0−3) | no_data | no_data | Khớp |
| G11 khe cuối cửa sổ (mẫu cuối t0+8) | no_data | no_data | Khớp |
| G12 luật mức info | không tính vào verdict | normal | Khớp |
| **G13** post `pending` (khe giây 29→35, chấm lúc t0+37) | không được ra normal vĩnh viễn | **normal** | **Không khớp (#2)** |

### D. Thống kê và API (gọi hàm trong tiến trình, DB thật chưa có bảng GĐ4, chỉ đọc)

| Ca | Kỳ vọng | Code | Khớp? |
|---|---|---|---|
| `/splice-checks` khi thiếu bảng | 503 kèm lời "chạy feat002_gd4_up.sql" | 503 đúng lời | Khớp |
| `/splice-checks/stats` khi thiếu bảng | 503 | 503 | Khớp |
| verdict sai | 422 | 422 | Khớp |
| Mã máy sai | 404 | 404 | Khớp |
| Ngày sai định dạng / từ > đến | 422 | 422 / 422 | Khớp |
| PUT issue sai | 422 | 422 | Khớp |
| PUT/DELETE khi thiếu bảng | 503 | 503 | Khớp |
| `to` = 'YYYY-MM-DD' | hết ngày đó | 23:59:59.999 | Khớp |
| stats: tổng = Σ kết quả + chờ chấm; bấm tay đếm riêng | đúng | Đúng theo cách cộng trong code; T10g (testdb) khớp với COUNT(events X10) | Khớp |
| PUT với sự kiện bấm tay → 422, sự kiện không có → 404, ghi đè, bỏ đánh dấu | — | T10–T10k trong `feat002_gd4_testdb.log` ĐẠT (không chạy lại vì bị cấm ghi DB thử) | Khớp theo log |

## Kết quả chạy test thật (09/12, người kiểm tự chạy lại)

| Lệnh | Kết quả |
|---|---|
| `feat002_gd4_test.py real` (DB thật, chỉ đọc; không đặt `UPDATE_RULES_SHA`, `rules_src.sha` không đổi) | **ĐẠT 0 ca hỏng**. Output trùng từng dòng với `test_logs/feat002_gd4_real.log` (`diff` = rỗng) |
| `brake_range_test.py` | **ĐẠT 0 ca hỏng** (T1–T7, chỉ #49/#52 đổi) |
| `feat002_gd1_test.py` (không đặt TEST_DB) | **ĐẠT 0 ca hỏng**, phần F (DB) SKIP |
| `node --check backend/frontend/app.js` | OK (exit 0) |
| Tính lại độc lập (`scratchpad/audit/recalc.py`) | 116/116 X10 khớp, 0 lệch |
| Ca giả `grade` (`scratchpad/audit/synth.py`) | 12/13 ĐẠT. G13 HỎNG (finding #2) |
| `feat002_gd4_test.py testdb` | **Không chạy** (đề bài cấm). Theo log: T1–T12 ĐẠT; T0 và T99 HỎNG do DB thử bị phiên khác chép đè. **Lưu ý cho điều phối:** T99 dừng ở `feat002_down` (thiếu `samples_legacy_sc`), nên `paper_tension_test` có thể đang không còn `samples2`/`splice_samples`. Phiên kia cần biết. |

File nháp của người kiểm (ngoài repo): `C:\Users\ADMINI~1\AppData\Local\Temp\claude\s\090176281215\scratchpad\audit\{recalc.py,recalc.log,synth.py,synth.log,apival.py,apival.log,q1-q4.py}`.

## Việc cần làm trước vòng 2
1. (#1, HIGH) Anh Dũng quyết cách xử lý 31 sự kiện X10 mô phỏng (xoá/đổi loại, hoặc loại trong code), rồi chạy lại bảng đối chiếu.
2. (#2) Xử lý `pending` và thêm ca G13 vào golden test.
3. (#3) Phủ logic chấm trong `api.py` vào `rules_ver` hoặc vào S1.
4. (#4) Sửa khoảng ngày cố định và nút "lần nối vừa rồi" trên giao diện.

VERDICT: CHANGES_REQUESTED
