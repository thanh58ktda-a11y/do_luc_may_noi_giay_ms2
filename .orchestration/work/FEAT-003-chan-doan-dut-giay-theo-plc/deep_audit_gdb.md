# FEAT-003 GĐ B — Kiểm toán chuyên sâu L2, vòng 1

- Đề bài: `dispatch/deep_audit_gdb_r1.md`. Code kiểm: worktree `D:\May_Noi_GIAY_MS2_feat003`, nhánh `feature/FEAT-003-chan-doan-dut-giay`, thay đổi chưa commit trên nền `bdac54c` (`git diff`: `backend/app/analysis.py` +378/−9, `backend/app/api.py` +50).
- Kiểm toán READ-ONLY. DB thật `paper_tension` chỉ chạy SELECT. `paper_tension_test` do `feat003_api_test.py` dựng lại rồi chạy down. Không đọc hay ghi PLC. Không sửa mã nguồn.
- Bằng chứng nằm trong `test_logs/audit_gdb_gd_b_test_r1.log`, `audit_gdb_api_test_r1.log`, `audit_gdb_gd_a_test_r1.log`, `audit_gdb_independent_r1.log` và `audit_gdb_realdata_r1.log`. Script tạm đặt ở thư mục scratch, ngoài repo.

## 0. Kết luận

- **Bảng đối chiếu ca 1–7 khớp 100 %.** Tính độc lập từ SQL thô (không dùng `from_db_row`, `_merge` hay `diagnose`) cho 10 chỉ số × 7 lần nối, kết quả bằng đúng số golden r2 và đúng số code ra. Chạy thêm trên **64 lần nối mới** (id 52–115, đủ 5 máy, 8 Hz) cũng 0 lệch.
- Ca 5 (#49): code ra `brake_cap (+16…+20 s)`, plan §8 ghi `+15…+19`. **Số thật DB xác nhận code đúng, plan lệch 1 s** (xem §3).
- `pid_calc` (nửa sau) và cách chia nguyên âm được xác nhận trên số thật. Trên cả 5 máy, R528 = R520·R524/100 đúng ở 98,8–98,9 % mẫu đang chạy; các mẫu lệch đều rơi vào lúc PLC xoá R528. 13 964/13 964 mẫu âm có số dư khớp phép chia cắt về 0 (`_div`), 0 mẫu khớp phép làm tròn xuống.
- **1 HIGH (DB1-01).** Luật `pid_reset` (mức serious) chạy cho mọi máy, nhưng mốc xoá R528 của **GM và MB khác file ladder SC**. Mô phỏng trên 2 giờ dữ liệu thật: GM có **5 serious giả** (thêm 1 mẫu M4 = 0 của dữ liệu cũ, mẫu FEAT-003 sẽ bị loại), MB 1, còn SC, SB, MC 0. Luật `pid_reset` cũ từng báo đúng kiểu này ở #96, #108, #117 (GM). Báo giả sẽ quay lại ngay khi có cột `err`/`ki_off` sau migration.
- 2 MEDIUM: DB1-02 (`brake_cap` warning xuất hiện ở trạng thái bình thường khi kho giấy đầy trên SC, SB, MC) và DB1-03 (frontend hiện mọi mức `info` thành "CẢNH BÁO", không có mã luật mới).
- 3 test chạy lại đều đạt: gd_b 18/18, api 12/12, gd_a 48/48.

## 1. Bảng chuẩn kiểm toán

| Hạng mục | PASS/FAIL | file:dòng |
|---|---|---|
| Chỉ đọc PLC: không có `write_*`, GĐ B không có đường gọi Modbus | PASS | `grep write_ backend/app` → 0; diff không có |
| Không có đường ghi DB mới (chỉ SELECT `events` trong `/scan`) | PASS | `api.py:677-683` |
| Mẫu mô phỏng / lỗi không trộn vào phân tích (`is_real`) | PASS | `api.py:654`, `api.py:674` |
| Lỗi DB không làm chết API hay vòng thu thập (GĐ B không đụng luồng đọc) | PASS | `api.py:153-155`, `api.py:601-602`, `api.py:682` |
| Phạm vi file so với `scope_files` (chỉ `analysis.py`, `api.py`; test `feat003_*.py`) | PASS | `git diff --stat` |
| Frontend offline / không CDN | N/A (GĐ B không sửa frontend) | — |
| `compileall backend/app`, `node --check app.js` | PASS | chạy 09/12 |
| `/diagnosis`: 400 khi không phải nối, 404, sự kiện bộ đệm id âm, 503 khi DB mất | PASS | `api.py:648-656`, `api.py:581-605`; `audit_gdb_realdata_r1.log` §Biên API |
| `/scan`: tối đa 2 giờ, `from ≥ to` → 400, DB mất → bộ đệm | PASS | `api.py:659-686` |
| `/scan` nhận `from/to` có múi giờ → 500 | FAIL (LOW, DB1-08) | `api.py:669-670`, `api.py:152` |
| `rules_ver = "F3"`, mỗi chỉ số `{value, reason}` | PASS | `analysis.py:336`, `analysis.py:572-573` |
| `pid_calc` đúng ladder L681–720, chia nguyên cắt về 0 như FUN 14/14D | PASS | `analysis.py:367-379` |
| Mốc "vào" xoá R528 (S10 ∨ M5 ∨ 1500 < R500 < 2000, T15 = 1,00 s) — đúng cho SC | PASS (SC) / **FAIL (GM, MB)** | `analysis.py:425-438`, `analysis.py:457-472` → DB1-01 |
| Cửa sổ thiết kế theo Pass (F1/F13): [pass_on − 0,5; pass_off + 1,5] | PASS | `analysis.py:382-407`, `analysis.py:233`, `analysis.py:256` |
| "Đang chạy" = tốc độ ≥ 20 và (mẫu FEAT-003) M4 ≠ 0 | PASS | `analysis.py:359-364` |
| `neg_cmd`, `brake_floor/cap` (F4: 100/1800), bỏ phanh B (F9) | PASS (logic); MEDIUM/LOW về mức và câu báo | `analysis.py:474-506`, `analysis.py:130`, `analysis.py:270`, `analysis.py:295` |
| `doi_ben_cham` (X11 / dia_conv) mức info, ghi chú máy chưa đối chiếu | PASS (LOW DB1-09) | `analysis.py:660-676` |
| Báo động giả trên dữ liệu thật 5 máy | **FAIL** | DB1-01 (HIGH), DB1-02 (MEDIUM) |
| Tương thích `/window`, `/anomalies`, frontend hiện có | PASS về API / **FAIL** về hiển thị | DB1-03 |
| Hiệu năng `window_rules`/`_ops` | PASS cho dữ liệu thật; LOW khi 57 600 mẫu | DB1-06 |
| Bảng đối chiếu ca 1–7 khớp 100 % hoặc lệch được giải thích bằng số thật | PASS | §2, §3 |

## 2. Bảng đối chiếu ca 1–7 (dữ liệu thật SC, cửa sổ −10…+40 s)

"Tự tính" do script độc lập `indep.py` tính từ `SELECT *` thô: ghép `splice_samples ∪ samples2`, bỏ trùng theo mốc lưu, dòng `ts_est = 1` dùng giây gốc, đổi dấu 16 bit. Định nghĩa theo §4.2 / `golden_metrics.py`. Bộ số là `pass_on→pass_off | floor | cap | band | dia_40 | conv | neg | đáy @ t`.

| Ca | Kỳ vọng (plan §8 / golden r2) | Code ra (`diagnose`) | Tự tính | Khớp? |
|---|---|---|---|---|
| 1 #44 | 0→1 \| 3,0 \| 0 \| 1 \| 1100 \| 19 \| 0 \| 1626 @ 5; 0 serious; floor info | 0→1 \| 3,0 \| 0 \| 1 \| 1100 \| 19,0 \| 0 \| 1626 @ 5,0; chỉ `brake_floor` info | 0→1 \| 3,0 \| 0 \| 1 \| 1100 \| 19,0 \| 0 \| 1626 @ 5,0 | ✔ |
| 2 #45 | 0→2 \| 5,0 \| 0 \| 2 \| 1088 \| 10 \| 0 \| 1200 @ 6 | 0→2 \| 5,0 \| 0 \| 2 \| 1088 \| 10,0 \| 0 \| 1200 @ 6,0; floor info | như code | ✔ |
| 3 #46 | 1→2 \| 4,0 \| 0 \| 1 \| 1095 \| 1 \| 0 \| 1522 @ 6 | 1→2 \| 4,0 \| 0 \| 1 \| 1095 \| 1,0 \| 0 \| 1522 @ 6,0; floor info | như code | ✔ |
| 4 #47 | 0→2 \| 7,0 \| 0 \| 2 \| 986 \| 12 \| 0 \| 1126 @ 6 | 0→2 \| 7,0 \| 0 \| 2 \| 986 \| 12,0 \| 0 \| 1126 @ 6,0; floor info | như code | ✔ |
| 5 #49 | 0→2 \| 4,0 \| **4,0 → 1 warning brake_cap (+15…+19 s)** \| 2 \| 1077 \| 15 \| **3 → 1 warning neg_cmd +5 s "−205, ĐK 215"** \| 1409 @ 5; không còn bão hoà | 0→2 \| 4,0 \| 4,0 \| 2 \| 1077 \| 15,0 \| 3 \| 1409 @ 5,0; `brake_cap` warning "4.0 s (**+16…+20 s**)"; `neg_cmd` warning "-205, ĐK 215 mm" (ts +5 s); 0 `brake_sat_*` | như code; đoạn ≥ 1800 = 20:54:03 → 20:54:07 | ✔ (lệch +15/+16 là lỗi của plan, §3) |
| 6 #50 | −1→1 \| 6,0 \| 0 \| 2 \| 855 \| 11 \| 0 \| 1101 @ 5 | −1→1 \| 6,0 \| 0 \| 2 \| 855 \| 11,0 \| 0 \| 1101 @ 5,0; floor info | như code | ✔ |
| 7 #51 | 1→2 \| 3,0 \| 0 \| 2 \| 641 \| 2 \| 0 \| 1272 @ 5 | 1→2 \| 3,0 \| 0 \| 2 \| 641 \| 2,0 \| 0 \| 1272 @ 5,0; floor info | như code | ✔ |

Kiểm thêm:
- Nguồn Pass của 7 ca đều là `brake_4096` (mẫu cũ, không bắt được sườn X10 ở 8 Hz), đúng §4.2.
- `side_*` và `ops` = null với reason `no_xbits`; `skipped = {pid_reset: no_err_ki}`.
- **64 lần nối mới**: 0 lệch giữa code và tự tính trên cả 10 chỉ số và nguồn Pass. Nguồn Pass: x10 = 47 (GM 8, SB 11, MB 7, MC 11, SC 10), brake_4096 = 15, fallback = 2 (#61, #67).

Mốc thời gian, đơn vị, làm tròn:
- Phân tích dùng `ts` giây gốc cho dòng `ts_est = 1` (`models.py:124`, `analysis.py:353-356`), khớp golden.
- Dùng `ts_disp` thì #49 cap sẽ ra 4,5 s và lệch golden. Vì vậy chọn `ts` là đúng.
- Ngưỡng so bằng `≥`/`≤`, độ dài đoạn = mẫu cuối − mẫu đầu, đúng PR#16.
- `neg_n` đếm cả `brake_a` âm sau khi đổi dấu (65331 → −205).

## 3. Ca 5 — đối chiếu `brake_cap` với số thật

Lần nối #49 (SC, t0 = 20:53:47). Các dòng `out_vl ≥ 1800` khi tốc độ ≥ 20 (đầy đủ trong `audit_gdb_realdata_r1.log` và lệnh dump ở phiên kiểm toán):

| ts lưu | ts_est | giây gốc | rel | out_vl |
|---|---|---|---|---|
| 20:54:03.000 | 1 | 20:54:03 | +16 | 1882 |
| 20:54:03.500 | 1 | 20:54:03 | +16 | 1991 |
| 20:54:04.000 … 20:54:06.000 | 1/0 | … | +17…+19 | 1800 |
| 20:54:07.000 | 1 | 20:54:07 | +20 | 1927 |
| 20:54:07.500 | 1 | 20:54:07 | +20 | 1828 |
| 20:54:08.000 | 1 | 20:54:08 | +21 | 1751 (hết đoạn) |

Đoạn kéo dài +16,0 → +20,0 s, dài 4,0 s, bằng golden cap 4,0. Plan §8 ghi "+15…+19" là sai 1 s; code ra "+16…+20" đúng. Cần sửa lại câu chữ trong plan §8 (Cổng COMMIT).

## 4. Kết quả 3 test (chạy lại 09/12 08:48–08:49)

| Test | Kết quả | Log |
|---|---|---|
| `feat003_gd_b_test.py` | **18/18 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_gd_b_test_r1.log` |
| `feat003_api_test.py` (dựng `paper_tension_test`, up → gọi endpoint → down) | **12/12 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_api_test_r1.log` |
| `feat003_gd_a_test.py` (hồi quy GĐ A) | **48/48 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_gd_a_test_r1.log` |

Test có kiểm đúng không:
- Ca 1–7 kiểm chặt: 10 chỉ số so golden, mức luật, nguồn Pass, reason `no_xbits`, `skipped`. Riêng #49 kiểm thêm câu báo cap/neg và việc không còn `brake_sat`.
- Ca 12 kiểm `/scan` trên đoạn có cú tụt PID cũ. Ca 8–11, 14, 15, 19 kiểm đúng điều kiện bảng §8.
- Thiếu sót (DB1-10):
  - Ca 13 kiểm "không có `brake_jump`" nhưng tốc độ = 15 < 20 nên `run_now` = False. Câu kiểm này luôn đúng, kể cả khi bỏ cửa sổ thiết kế, nên không kiểm được cửa sổ thiết kế.
  - Không có ca `pid_reset` trên máy khác SC (chính là DB1-01).
  - Không có ca mốc vào M5.
  - Không có ca X11 đổi bên trong 15 s (không báo `doi_ben_cham`).
  - Không có ca nguồn `fallback` / `not_running_at_40s`.
  - Không có ca `/diagnosis` với sự kiện bộ đệm id âm, và không có ca DB mất cho `/scan`. Kiểm toán đã tự chạy hai ca này bằng script, kết quả đạt (§1).

## 5. Bảng ca 1–15, 19 (phạm vi GĐ B)

| # | Ca | Kết quả kiểm toán | Bằng chứng |
|---|---|---|---|
| 1–7 | 7 lần nối thật | ✔ khớp 100 % (tự tính độc lập); ca 5 lệch chữ plan đã giải thích | §2, §3 |
| 8 | Máy dừng, R554 1925 liền 200 s | ✔ 0 cap/floor (luật cổng `running_w`) | gd_b ca 8 |
| 9 | `pid_reset` hợp lệ \|err\| < 20 | ✔ 0 cảnh báo | gd_b ca 9 |
| 10 | `pid_reset` hợp lệ khi vào dải | ✔ 0 cảnh báo (miễn 1,2 s sau khi vào dải) | gd_b ca 10 |
| 11 | `pid_reset` thật (tính 750, đọc 0) | ✔ 1 serious | gd_b ca 11 |
| 12 | `/scan` #49 20:56:20–20:58:40 | ✔ 0 serious, `no_err_ki`. Mô phỏng thêm với R520 thật: vẫn 0 trên SC | gd_b ca 12, api A5, realdata |
| 13 | Nối ở tốc độ < 20 | ✔ Pass theo sườn X10 [0, 2] s. Câu kiểm `brake_jump` yếu (DB1-10) | gd_b ca 13 |
| 14 | Nối bằng X16 | ✔ `start_button` = X16, `/scan` không tạo mốc X10 | gd_b ca 14 |
| 15 | X8/M1021 quanh nối | ✔ có trong `ops`, 0 serious, 0 `dancer_mode` | gd_b ca 15 |
| 19 | Spool cũ 65331 | ✔ −205, không `brake_sat_A` | gd_b ca 19 |

## 6. Kiểm logic PLC và báo động giả trên dữ liệu thật

### 6.1 Tính lại R528 (`pid_calc`)

Ladder: L681–720. R512 = R504·R510 (FUN 13); R514 = R512/100 (FUN 14D); R518 được ±10 hoặc bị xoá **trước** khi tính R520 = R514 + R518; R526 = R520·R524; R528 = R526/100. Code tính theo đúng thứ tự này (`analysis.py:373-379`). Các thanh ghi err, kp, ki_off, p_ratio, pid_out nằm trong cùng một cụm R500–555, nên được đọc cùng một lần.

| Kiểm tra trên DB thật (chỉ SELECT) | Kết quả |
|---|---|
| R528 = R520·R524/100 khi đang chạy (2 giờ, 06:30–08:30) | GM 7744/7829, SB 8978/9088, MB 7089/7176, SC 6847/6929, MC 8507/8606 khớp. Mẫu lệch đều có R528 = 0, tức lúc PLC xoá |
| Chia nguyên âm | 13 964/13 964 mẫu âm có dư khớp chia cắt về 0 (`_div`). Ví dụ GM 06:32:37: R520 −535 · 90 = −481,5 → PLC ra −481 |
| Tràn 16 bit | kp = 500 (GM, SB, MB, SC) / 300 (MC); \|R520\| ≤ 12 020; R524 ≤ 103 → không tràn |
| Nửa đầu R520 = R504·R510/100 + R518 | **Chưa kiểm được trên số thật**: DB thật chưa có cột `err`/`ki_off` (chưa migration). Rủi ro còn lại (DB1-01 mục 3) |

### 6.2 Mô phỏng `pid_reset` trên 2 giờ thật mỗi máy

Cách mô phỏng: gán `err = R520`, `kp = 100`, `ki_off = 0`. Khi đó `pid_calc` ≡ R520·R524/100, đúng nửa sau ladder. Sau đó chạy `scan_anomalies` thật trên dữ liệu.

| Máy | serious `pid_reset` / 2 giờ | Vị trí |
|---|---|---|
| SC | **0** (thêm 0 trên 19:00–21:00 08/12 và 06:12–08:12 09/12) | — |
| SB | 0 | — |
| MC | 0 | — |
| **GM** | **6** (5 khi chạy thật; 1 mẫu M4 = 0 của dữ liệu cũ) | R500 = 2001–2005, ngay khi xe con **đi lên qua 2000**, sau nối +6,8…+22,7 s |
| **MB** | **1** | R500 = 1802 (đi lên qua 1800), +7,7 s sau nối |

Ví dụ thô GM 06:32:39: R500 1999 → 2003 thì R528 từ −437 về **0**, giữ khoảng 1 s rồi trở lại R520·R524/100. Ở 1947–1999 (trong dải 1500–2000 của file SC) PLC **không** xoá R528. Như vậy chương trình GM xoá R528 ở mốc khác file ladder SC; MB cũng vậy, ở mốc khoảng 1800.

### 6.3 Các luật khác trên dữ liệu thật

| Luật | Kết quả 2 giờ thật (`/scan`) | Đánh giá |
|---|---|---|
| `brake_cap` (warning) | SC 19, SB 10, MC 4; đoạn dài tới 1200 s (SC), 739 s (MC), 476 s (SB). Thời gian chạy có `out_vl ≥ 1800`: SC 39,9 %, MC 34,4 %, SB 24,3 %, GM 0,1 %, MB 0,0 %. Trong các đoạn này xe con trung bình 3086–3098 (kho đầy, trên SV 2900) | DB1-02 |
| `brake_floor` | Ngoài nối (warning): GM 5, MC 17, SB 1. Sau nối (info): có ở 46/117 cửa sổ `/anomalies` | Đúng định nghĩa. Báo nhiều ở MC |
| `neg_cmd` | MC 07:34:52: `brake_a` = −12 ở **1 mẫu**, trong khi `out_vl` = 100, ĐK 300. Câu báo vẫn ghi "khe ĐK 200–250" | DB1-05 |
| `base_zero` (scan) | 0 trên 5 máy | ✔ |
| `doi_ben_cham` (không có xbits → dia_conv > 20) | 4/64 lần nối, mức info | ✔ |
| `brake_jump`/`torque_jump` sau khi đổi sang cửa sổ thiết kế | So `detect_anomalies` cũ (bdac54c) với mới trên **mọi** lần nối: không có `brake_jump`/`torque_jump` mới. Mất 3 `pid_reset` cũ (GM #96, #108, #117 — báo giả, xem 6.2) | ✔ |

## 7. Finding

| ID | Mức | file:dòng | Nguyên nhân | Cách sửa |
|---|---|---|---|---|
| DB1-01 | **HIGH** | `analysis.py:457-472` (`pid_reset` trong `window_rules`); `analysis.py:336-337` (`PROGRAM_VERIFIED` chỉ dùng cho ghi chú); gọi từ `detect_anomalies` (`analysis.py:327`, tức tab Bất thường hiện có), `scan_anomalies`, `diagnose` | Luật serious dựa trên F5 của file ladder SC nhưng chạy cho cả 5 máy. Số thật cho thấy GM xoá R528 khi R500 đi lên qua 2000, MB khi qua khoảng 1800. Hai mốc này không nằm trong `_entries`, nên mỗi lần xe con nạp lại sau nối sẽ có 1 serious giả: GM 5/2 giờ, MB 1/2 giờ (mô phỏng §6.2). Luật cũ đã báo giả đúng kiểu này ở GM #96/#108/#117 và đã bị bỏ vì lý do đó (PR#2). Luật mới chỉ "im" vì chưa có `err`/`ki_off`; **sau migration báo giả sẽ quay lại** ở mức NGHIÊM TRỌNG, ngay trên tab Bất thường. Ngoài ra nửa đầu công thức (R520 = R504·R510/100 + R518) chưa được kiểm trên số thật cho máy nào, kể cả SC | (1) Truyền mã máy vào `window_rules`/`detect_anomalies`/`scan_anomalies`. Máy ∉ `PROGRAM_VERIFIED` thì không xét `pid_reset`: `skipped["pid_reset"] = "plc_program_unverified"` (hoặc tối đa mức info), theo đúng hướng anh đã chốt ngày 09/12. (2) Thêm ca test từ số thật GM 06:32:37–06:32:41 (R500 1947→2051): GM 0 serious; cùng chuỗi đó gắn mã SC (thiếu mốc vào) thì 1 serious. (3) Sau migration, kiểm 1 giờ số thật SC: R520 = R504·R510/100 + R518. Nếu không đạt thì dùng thẳng R520 (`p_out`, đã đọc cùng cụm) trong `pid_calc` |
| DB1-02 | MEDIUM | `analysis.py:489-506` (`brake_cap`); plan §4.3b | `brake_cap` warning gần như là **trạng thái chạy bình thường** của SC, SB, MC: 24–40 % thời gian chạy có `out_vl ≥ 1800`, khi xe con ở khoảng 3090 (kho đầy, trên SV). Lúc đó vòng điều khiển bão hoà theo chiều "giữ kho xuống", không phải nguy cơ đứt. Hệ quả: `/scan` 2 giờ SC ra 19 warning, `/anomalies` (post 15) thêm `brake_cap` ở 16/117 lần nối, `/diagnosis` ở 20/64 lần nối mới, nhiều đoạn nằm **trước** X10 (−10…0 s) | Cần anh quyết (Q-luật). Đề xuất: `brake_cap` chỉ báo khi `dancer_pos < sv` (hoặc < `dancer_max` − biên), tức vòng đòi thêm phanh trong khi kho không đầy; hoặc hạ xuống info tuần đầu. Ghi rõ trong plan §4.3 |
| DB1-03 | MEDIUM | `backend/frontend/app.js:675` (nhãn mức), `app.js:253-266` (`RULE_KEY`); API `/anomalies` (`api.py:619-640`) | GĐ B làm `/anomalies` trả thêm mức `info` (`brake_floor` sau nối ở 46/117 lần nối) và các mã mới `neg_cmd`, `brake_floor`, `brake_cap`. Frontend hiện có gán mọi mức khác serious thành "CẢNH BÁO" và cộng vào "N điểm bất thường". Mã mới không có trong `RULE_KEY` nên điểm đánh dấu rơi vào biểu đồ xe con, và vì `value` của floor/cap là số giây nên không khớp giá trị nào. Khởi động lại backend với GĐ B trước GĐ C thì hầu hết lần nối sẽ hiện "CẢNH BÁO" | Trước khi chạy GĐ B thật: sửa `app.js:675` (`info` → "THÔNG TIN"), thêm `RULE_KEY` cho `brake_floor`/`brake_cap`/`neg_cmd` → `brake_a`/`out_vl` (`app.js` nằm trong scope). Hoặc tạm lọc `info` khỏi `/anomalies` cho tới GĐ C |
| DB1-04 | LOW | `analysis.py:498-499` | Mốc tương đối định dạng `+{x:.0f}` nên với đoạn trước nối ra "(+-8…+0 s)", "(+-10…+-0 s)" (thấy ở #55, #60, #63, #70, #76…) | Dùng `{x:+.0f}` và làm tròn về 0 trước khi in |
| DB1-05 | LOW | `analysis.py:476-486` | Câu báo `neg_cmd` luôn ghi "khe ĐK 200–250 mm PLC không kẹp", kể cả khi ĐK = 300 (MC 07:34:52). Mẫu đó có `brake_a` = −12 trong khi `out_vl` = 100: R3904 và R554 nằm ở hai cụm đọc khác nhau, chỉ 1 mẫu | Chỉ ghi nguyên nhân "khe 200–250" khi 200 < ĐK ≤ 250. Còn lại ghi "ngõ ra âm 1 mẫu, out_vl = …". Cân nhắc cần ≥ 2 mẫu liền khi chỉ `brake_a` âm |
| DB1-06 | LOW | `analysis.py:464-466` (`any(... for e in entries)` O(n·E)); `analysis.py:389-395` + `522` (`find_pass` quét toàn bộ mẫu cho mỗi mốc nối, O(S·n)) | 57 600 mẫu 8 Hz: `scan_anomalies` mất 4,9–5,2 s (profile: genexpr 3,8 triệu lần ≈ 4,1 s; `find_pass` ≈ 1,9 s). Dữ liệu thật 2 giờ (9–10,5 nghìn mẫu): 50–91 ms. Không có truy vấn thừa (2 SELECT mẫu + 1 SELECT events) | Sắp `entries` rồi dùng `bisect`; `find_pass` chỉ duyệt lát [t0 − 3, t0 + 6] (bisect theo ts) |
| DB1-07 | LOW | `analysis.py:410-422` (`_segments`) | Đoạn liền không cắt ở khoảng hở dữ liệu. SC 06:45–07:06 có khe 11,8 s nằm trong đoạn cap 1200 s, nên khi backend dừng giữa đoạn, độ dài bị cộng cả lúc không có dữ liệu | Cắt đoạn khi hai mẫu cách nhau > 2 s (hoặc > 2 × nhịp lưu) |
| DB1-08 | LOW | `api.py:669-670`, `api.py:152` | `from/to` có múi giờ (ví dụ `…Z`) thì so sánh với ts naive ném `TypeError` → 500 (đã thử) | Từ chối (400) hoặc bỏ `tzinfo` sau khi đổi về giờ máy |
| DB1-09 | LOW | `analysis.py:579-582`, `650-658`, `667-668`; `_t`/`dia_conv_s` | Máy khác SC: `side_*` vẫn có reason null, chỉ có `notes` và hậu tố trong câu `doi_ben_cham`. History 09/12 ghi reason `"plc_program_unverified"`. DA1-11 (độ phân giải ĐK/Y khoảng 1,2 s) chưa ghi vào `dia_conv_s`/`dia_*` cho mẫu FEAT-003 | Gắn reason `plc_program_unverified` cho `side_*`/`doi_ben_cham` khi máy chưa đối chiếu; thêm `"resolution_s": 1.2` hoặc ghi chú cho `dia_*` khi mẫu có khối luân phiên |
| DB1-10 | LOW | `test_logs/feat003_gd_b_test.py` ca 13, 14 | Câu kiểm `brake_jump` ở ca 13 luôn đúng vì tốc độ 15 < 20; thiếu các ca nêu ở §4 | Ca 13: thêm biến thể tốc độ 150 với bước nhảy trong và ngoài cửa sổ. Thêm ca DB1-01 (GM), M5, X11 đổi ≤ 15 s, `fallback`, `/diagnosis` id âm |
| DB1-11 | LOW (chuyển từ DA1-12) | `api.py:576`, `api.py:638` | `post_check` 30 s vẫn chạy cho sự kiện `estop`/`drift` | GĐ C như đã ghi |
| DB1-12 | INFO | plan §8 ca 5 | Plan ghi "+15…+19 s"; số thật ra +16…+20 s (§3) | Sửa câu chữ plan / báo anh ở Cổng COMMIT (đã có trong history) |

## 8. API và tương thích

- `/api/events/{id}/diagnosis`:
  - Sự kiện không phải nối → 400. Id không có → 404 (cả DB lẫn bộ đệm id âm).
  - Id dương khi DB mất → 503. Id âm (sự kiện trong bộ đệm) khi DB mất → 200, mẫu lấy từ bộ đệm, Pass theo sườn X10 (`audit_gdb_realdata_r1.log`).
  - Cửa sổ nạp −10…+40 s (`_fetch_post_s(40)` = 40) đúng §4.2.
- `/api/m/{code}/scan`:
  - Quá 2 giờ, `from = to`, `from > to` → 400. Sai mã máy → 404. Sai định dạng → 422 (FastAPI).
  - DB mất → `source: "buffer"`, chỉ có mốc X10. Lỗi múi giờ: DB1-08.
- `/window`, `/anomalies`: chạy được trên DB đã migration (api A9, A10). Đổi luật: bỏ `pid_reset` cũ, bỏ phanh B, thêm luật cửa sổ. Không có `brake_jump`/`torque_jump` mới trên toàn bộ lần nối thật (§6.3). Phần hiển thị: DB1-03.

## 9. Phạm vi file

- `git -C D:/May_Noi_GIAY_MS2_feat003 status --porcelain`: chỉ ` M backend/app/analysis.py`, ` M backend/app/api.py`. Cả hai nằm trong `scope_files`.
- Test mới `test_logs/feat003_gd_b_test.py`, `feat003_api_test.py` khớp mẫu `feat003_*.py`.
- Không đụng vùng cấm.
- Thư mục chính `D:\May_Noi_GIAY_MS2` (phiên FEAT-002) đang có thêm `collector.py`, `index.html`, `checks.py` so với `dispatch/git_status_before_gdb_r1.txt`. Các file này là của phiên FEAT-002 song song; kiểm toán không ghi vào thư mục đó, ngoài file kết quả và log được phép.

## 10. Điều kiện để APPROVED

1. Sửa DB1-01: `pid_reset` chỉ xét cho máy đã đối chiếu chương trình (SC), máy khác ghi reason. Thêm test số thật GM.
2. DB1-02 và DB1-03: anh quyết mức `brake_cap`; sửa nhãn và `RULE_KEY` ở frontend (hoặc lọc `info`) **trước khi** khởi động lại backend bằng GĐ B.
3. Các mục LOW nên sửa cùng lúc nếu được (DB1-04, 05, 08 sửa rất nhanh).

VERDICT vòng 1: CHANGES_REQUESTED

---

## Vòng 2

- Đề bài: `dispatch/deep_audit_gdb_r2.md`. Code kiểm: worktree `D:\May_Noi_GIAY_MS2_feat003`, thay đổi chưa commit trên `bdac54c`. `git diff --stat`: `analysis.py` +429/−11 (cả hai file), `api.py` +57. md5 `backend/app/*.py` khớp `dispatch/md5_before_gdb_r2.txt` cả trước lẫn sau kiểm toán. `git status --porcelain` của worktree: chỉ 2 file trên.
- Kiểm toán READ-ONLY. DB thật `paper_tension` chỉ SELECT. `paper_tension_test` được dựng lại, chạy `feat003_up` rồi `feat003_down` hai lần (`feat003_api_test.py` và script biên API). Không đọc hay ghi PLC. Không sửa mã nguồn. Script tạm nằm ở thư mục scratch, ngoài repo.
- Log vòng 2: `test_logs/audit_gdb_gd_b_test_r2.log`, `audit_gdb_api_test_r2.log`, `audit_gdb_gd_a_test_r2.log`, `audit_gdb_independent_r2.log`, `audit_gdb_realdata_r2.log`, `audit_gdb_svcheck_r2.log`, `audit_gdb_apiedge_r2.log`.

### V2.0 Kết luận

- **Bảng đối chiếu ca 1–7 vẫn khớp 100 %.** Tính độc lập từ SQL thô cho **83 lần nối** (id ≥ 44, bỏ #48; gồm 7 ca golden và 76 lần nối mới, đủ 5 máy): 0 lệch trên cả 10 chỉ số và nguồn Pass. Cắt đoạn ở khe > 6,5 s không làm đổi `floor_s`/`cap_s` ở lần nối nào.
- DB1-01 và DB1-03 đến DB1-10 đã sửa đúng, không thấy lỗi mới ở `_slice`/bisect, cắt đoạn, `neg_cmd`, lọc `info`. Trên 2 giờ thật: GM/SB/MB/MC có 0 `pid_reset` (skipped `plc_program_unverified`). Cùng dữ liệu GM, MB nếu gắn mã SC thì ra 6 và 1, tức cổng chặn có tác dụng. `scan_anomalies` 57 600 mẫu giảm từ 4,9–5,2 s xuống **0,87 s**.
- **1 HIGH mới (DB2-01), do cách sửa DB1-02.** Điều kiện mới của `brake_cap` là `xe con < R502 (SV)`, và khi chưa có cột `sv` thì lấy 2900. Theo ladder, SV **không cố định**:
  - Trong S10 hoặc M5, SV = R500 − 500 (L422).
  - Sau đó SV tăng 20 mỗi 0,5 s cho tới 2900 (L428–433), và về 2900 khi R500 > 2900 liền 60 s (L434–438).
  - Số thật xác nhận: SV suy ra từ R520/R510 tăng đúng 20 mỗi 0,5 s, khoảng 2030–2250 trong cả 4 cảnh báo `brake_cap` hiện có (#49, #59, #62, #77).
  - Ở **130/130** mẫu "kẹp trần, xe con < 2900" trong 2 giờ thật của GM/SB/MB/SC, xe con **cao hơn** SV thật.
  - Hệ quả: sau migration, khi cột `sv` có số, luật sẽ **không báo lần nào** cho đúng kiểu ca 5 (#49), nghĩa là ca 5 của bảng §8 hỏng trên dữ liệu FEAT-003. Test B9 không bắt được lỗi này vì dùng SV cố định 2900.
- 3 test chạy lại đều đạt: gd_b **29/29**, api **12/12**, gd_a **48/48**. Biên API thêm 12/12 đạt trên DB thử đã migration.

### V2.1 Xét từng finding vòng 1

| ID | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| DB1-01 HIGH `pid_reset` GM/MB | **Đã sửa đúng** | `analysis.py:328`, `:563`, `:723`: `pid_check = machine ∈ PROGRAM_VERIFIED`; `machine` mặc định None → không xét. `api.py:535` truyền mã máy. Mô phỏng 2 giờ thật (realdata r2 §2): 5 máy với mã thật đều 0; GM gắn mã SC ra 6, MB ra 1. Test B3, B4. Còn mở (không chặn): kiểm nửa đầu R520 = R504·R510/100 + R518 trên số thật SC **sau migration** (chưa có cột `err`/`ki_off`) |
| DB1-02 MEDIUM `brake_cap` khi kho đầy | **Giảm nhiễu được, nhưng điều kiện sai → DB2-01 (HIGH)** | 2 giờ thật: SC 19 → 1, SB 10 → 0, MC 4 → 0. Nhưng `dancer_pos < sv` dùng R502 động (xem V2.0) |
| DB1-03 MEDIUM frontend hiện `info` thành CẢNH BÁO | **Đã sửa (tạm, theo phương án 2)** | `api.py:538` lọc `info` khỏi `/anomalies`. Trước GĐ B, `detect_anomalies` không trả mức `info` nào (`git show bdac54c`), nên bộ lọc không làm mất mục cũ. So cũ/mới trên 85 lần nối (realdata r2 §3): chỉ thêm `neg_cmd` warning ×2, `brake_floor` warning ×2; mất 5 `pid_reset` serious cũ (báo giả). Còn lại DB2-03 (LOW) |
| DB1-04 LOW "+-8" | **Đã sửa** | `analysis.py:457`. Log thật ra "(-10…+0 s)", "(+16…+20 s)". Test B11 |
| DB1-05 LOW `neg_cmd` | **Đã sửa** | `analysis.py:500-520`. Ca MC 07:34:52 (1 mẫu `brake_a` = −12) không còn báo. #49, #52 vẫn báo, ĐK 215/220 có ghi "khe 200–250". Test B10 |
| DB1-06 LOW hiệu năng | **Đã sửa** | `_slice` (`:386`) dùng `bisect` theo `_t`, `entries` sắp + `bisect_right` (`:488`). Đầu vào luôn đã sắp theo `ts` (`api._merge` sắp theo (ts, ts_disp); `buffer.samples_window` sắp theo ts), nên `bisect` hợp lệ (Python 3.10.6 có `key=`). `_slice` kèm 1 mẫu trước `lo`, giống hệt cách quét cũ khi bắt sườn ở mép. 57 600 mẫu: 0,87 s (SC, có err/ki_off), 0,27 s (GM). Số thật 2 giờ: 35–88 ms |
| DB1-07 LOW khe dữ liệu | **Đã sửa** | `_segments` (`:423-438`) cắt ở khe > 6,5 s. Logic `last` đúng: khi đang trong đoạn, `last` luôn là mẫu ngay trước. Test B12. Không đổi chỉ số nào trên 83 lần nối, `brake_floor` 2 giờ thật giữ nguyên số so với vòng 1 |
| DB1-08 LOW múi giờ | **Đã sửa** | `api.py:674`. Thử trên DB thử: `…+00:00` cho đúng kết quả như giờ máy (4184 mẫu); `+07:00` trộn với naive → 200; UTC đổi ra from > to → 400 (apiedge E1–E3) |
| DB1-09 LOW reason | **Đã sửa** | `:698` `side_*` = `plc_program_unverified` khi máy chưa đối chiếu; `:679` `resolution_s` 1,2 khi có khối luân phiên. Test B8 |
| DB1-10 LOW test | **Đã sửa phần lớn** | Thêm 13b (tốc độ 150, nhảy trong/ngoài cửa sổ), B3–B12 (GM/MB, M5, fallback, X11 5 s, reason, cap theo SV, neg 1 mẫu, mốc âm, khe). Ca `/diagnosis` id âm và `/scan` khi DB mất chưa có trong test của dự án; kiểm toán đã chạy lại bằng script (apiedge E8–E11), kết quả đạt |
| DB1-11 LOW `post_check` estop/drift | Chấp nhận, chuyển GĐ C | — |
| DB1-12 INFO plan ca 5 "+15…+19" | Còn: báo anh ở Cổng COMMIT | Số thật vẫn ra +16…+20 s (V2.3) |

### V2.2 Bảng chuẩn kiểm toán (vòng 2)

| Hạng mục | PASS/FAIL | file:dòng |
|---|---|---|
| Chỉ đọc PLC, không có đường ghi Modbus mới | PASS | diff chỉ có `analysis.py`, `api.py`; không có `write_*` |
| Không có đường ghi DB mới (`/scan` chỉ SELECT `events`) | PASS | `api.py:681-687` |
| `is_real` lọc mẫu mô phỏng / lỗi | PASS | `api.py:657`, `api.py:679` |
| Lỗi DB không làm chết API | PASS | apiedge E8 (503), E9/E11 (bộ đệm) |
| Phạm vi file so với `scope_files` | PASS | `git status --porcelain` |
| `/diagnosis` 400/404/503/id âm | PASS | api A3/A4, apiedge E8–E10 |
| `/scan` ≤ 2 giờ, from ≥ to, sai mã, múi giờ, DB mất | PASS | api A6/A7, apiedge E1–E5, E11 |
| `pid_reset` chỉ cho máy đã đối chiếu (DB1-01) | PASS | `analysis.py:328`, `:563`, `:723` |
| `find_pass` / `_slice` bisect tương đương quét cũ | PASS | `analysis.py:386-420`; 83/83 nguồn Pass khớp tính độc lập |
| `_segments` cắt khe, không đổi golden | PASS | `analysis.py:423-438` |
| `neg_cmd` (≥ 2 mẫu khi chỉ `brake_a` âm, câu báo theo ĐK) | PASS | `analysis.py:500-520` |
| Điều kiện `brake_cap` đúng logic PLC | **FAIL (HIGH, DB2-01)** | `analysis.py:527-529`, `:348` |
| Lọc `info` ở `/anomalies` không làm mất luật cũ | PASS | `api.py:538` |
| Tương thích frontend (nhãn mức) | PASS; vị trí điểm đánh dấu của mã mới: LOW (DB2-03) | `app.js:253-266`, `:675` |
| Hiệu năng 57 600 mẫu | PASS (0,87 s) | realdata r2 §4 |
| Báo động giả serious trên dữ liệu thật 5 máy | PASS (0 serious từ luật mới) | realdata r2 §1–§3 |
| Bảng đối chiếu ca 1–7 khớp 100 % | PASS | V2.3 |

### V2.3 Bảng đối chiếu ca 1–7 (vòng 2, code mới)

Tự tính bằng `indep.py` từ `SELECT` thô, không dùng `from_db_row`, `_merge` hay `diagnose`. Script ghép `splice_samples ∪ samples2`, bỏ trùng theo mốc lưu, dòng `ts_est = 1` dùng giây gốc, đổi dấu 16 bit, và cắt khe > 6,5 s giống code. Bộ số theo thứ tự: `pass_on→pass_off | floor | cap | band | dia_40 | conv | neg | đáy @ t`.

| Ca | Kỳ vọng (golden r2) | Code ra | Tự tính | Khớp? |
|---|---|---|---|---|
| 1 #44 | 0→1 \| 3 \| 0 \| 1 \| 1100 \| 19 \| 0 \| 1626 @ 5; floor info | như kỳ vọng; `brake_floor` info (+4…+7 s) | như code | ✔ |
| 2 #45 | 0→2 \| 5 \| 0 \| 2 \| 1088 \| 10 \| 0 \| 1200 @ 6 | như kỳ vọng; floor info | như code | ✔ |
| 3 #46 | 1→2 \| 4 \| 0 \| 1 \| 1095 \| 1 \| 0 \| 1522 @ 6 | như kỳ vọng; floor info | như code | ✔ |
| 4 #47 | 0→2 \| 7 \| 0 \| 2 \| 986 \| 12 \| 0 \| 1126 @ 6 | như kỳ vọng; floor info | như code | ✔ |
| 5 #49 | 0→2 \| 4 \| 4 \| 2 \| 1077 \| 15 \| 3 \| 1409 @ 5; `brake_cap` warning; `neg_cmd` warning "−205, ĐK 215" | như kỳ vọng; `brake_cap` warning "4.0 s (+16…+20 s)"; `neg_cmd` warning (+5 s); 0 serious | như code | ✔ trên dữ liệu cũ. Plan "+15…+19" lệch 1 s (DB1-12). **Trên dữ liệu FEAT-003 sẽ không ra `brake_cap` (DB2-01)** |
| 6 #50 | −1→1 \| 6 \| 0 \| 2 \| 855 \| 11 \| 0 \| 1101 @ 5 | như kỳ vọng; floor info | như code | ✔ |
| 7 #51 | 1→2 \| 3 \| 0 \| 2 \| 641 \| 2 \| 0 \| 1272 @ 5 | như kỳ vọng; floor info | như code | ✔ |

- 76 lần nối mới: 0 lệch.
  - Nguồn Pass: SC brake_4096 21 / x10 12 / fallback 2 (#61, #67); SB, MC, GM, MB đều x10.
  - Luật `/diagnosis` trên 83 lần nối: `brake_floor` info 73, warning 2 (MB #111, #128, đoạn −10…+0 s); `brake_cap` warning 4 (#49, #59, #62, #77, đều bắt đầu ở +16 s); `neg_cmd` 2 (#49, #52); `doi_ben_cham` info 5. Không có serious.
- Ca 5, số thật `brake_cap`: `out_vl ≥ 1800` từ +16,0 tới +20,0 s, dài 4,0 s (`audit_gdb_svcheck_r2.log` và vòng 1 §3). Code đúng, plan lệch 1 s.

### V2.4 DB2-01: SV thật trong các đoạn `brake_cap`

SV được suy ra theo công thức SV ≈ R500 − R520·100/R510, với R510 = 500 ở SC. R518 bị xoá ở S10 và chỉ đổi ±10 mỗi 2 s, nên sai số khoảng ±20 trong 20 s đầu (`audit_gdb_svcheck_r2.log`).

| Lần nối | Mốc | Xe con | SV suy ra | Xe con so với SV thật |
|---|---|---|---|---|
| #49 SC | +16,0 → +18,5 s | 2391 → 2520 | 2029 → 2145 (+20 mỗi 0,5 s) | cao hơn 360–375 |
| #59 SC | +16,5 → +19,0 s | 2474 → 2708 | 2116 → 2194 | cao hơn |
| #62 SC | +16,0 → +18,5 s | 2529 → 2827 | 2099 → 2197 | cao hơn |
| #77 SC (8 Hz) | +17,3 → +22,4 s | 2555 → 2863 | 2096 → 2252 | cao hơn |

Kiểm trên cả 2 giờ thật (06:30–08:30): xét các mẫu đang chạy, `out_vl ≥ 1800`, xe con < 2900. Với R518 ≤ 1000, cận dưới của err là (R520 − 1000)·100/R510. Cận này > 0 ở GM 29/29, SB 47/47, MB 5/5, SC 49/49 mẫu (MC 0 mẫu). Nghĩa là **100 % các mẫu luật đang báo nằm ở PV > SV thật**: PLC đang tăng phanh đúng hướng sau nối, khi SV còn đang tăng dần về 2900. Khi có cột `sv`, điều kiện `dancer_pos < sv` sẽ sai ở mọi mẫu này. Luật gần như không bao giờ báo được, vì để `out_vl ≥ 1800` thì cần R520 ≳ 970, và khi đó err ≥ −6.

### V2.5 Kết quả 3 test (chạy lại 09/12, code vòng 2)

| Test | Kết quả | Log |
|---|---|---|
| `feat003_gd_b_test.py` | **29/29 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_gd_b_test_r2.log` |
| `feat003_api_test.py` (dựng `paper_tension_test`, up → gọi endpoint → down) | **12/12 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_api_test_r2.log` |
| `feat003_gd_a_test.py` (hồi quy GĐ A) | **48/48 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_gd_a_test_r2.log` |
| Biên API của kiểm toán (DB thử đã up rồi down) | 12/12 ĐẠT | `test_logs/audit_gdb_apiedge_r2.log` |

Đánh giá test: các ca thêm từ vòng 1 kiểm đúng điều kiện. Chỉ còn B9 kiểm `brake_cap` với SV = 2900 cố định. Đây không phải tình huống thật sau nối (SV = R500 − 500, rồi tăng 40/s), nên B9 xác nhận một điều kiện sai (DB2-01).

### V2.6 Bảng ca 1–15, 19 (vòng 2)

| # | Ca | Kết quả | Bằng chứng |
|---|---|---|---|
| 1–7 | 7 lần nối thật | ✔ khớp 100 %. Ca 5 lệch chữ plan đã giải thích. Ca 5 chỉ đúng trên dữ liệu cũ (DB2-01) | V2.3, V2.4 |
| 8 | Máy dừng, R554 1925 liền 200 s | ✔ 0 cap/floor | gd_b ca 8 |
| 9 | `pid_reset` hợp lệ \|err\| < 20 | ✔ | gd_b ca 9 |
| 10 | `pid_reset` khi vào dải | ✔ | gd_b ca 10 |
| 11 | `pid_reset` thật (SC) | ✔ 1 serious | gd_b ca 11 |
| 12 | `/scan` #49 20:56:20–20:58:40 | ✔ 0 serious, `no_err_ki` | gd_b ca 12, api A5 |
| 13 | Nối < 20 m/phút | ✔. Biến thể 13b ở tốc độ 150 có kiểm cửa sổ thiết kế | gd_b ca 13, 13b |
| 14 | Nối bằng X16 | ✔ | gd_b ca 14 |
| 15 | X8/M1021 quanh nối | ✔ có trong `ops`, 0 serious | gd_b ca 15 |
| 19 | Spool cũ 65331 | ✔ −205, không `brake_sat_A` | gd_b ca 19 |

### V2.7 Rà lại toàn bộ diff GĐ B — finding vòng 2

| ID | Mức | file:dòng | Nguyên nhân | Cách sửa |
|---|---|---|---|---|
| DB2-01 | **HIGH** | `analysis.py:527-529` (điều kiện `brake_cap`), `analysis.py:348` (`SV_DEFAULT` ghi "plan F5"); test B9 (`feat003_gd_b_test.py:213-217`) | Dùng R502 làm mốc "kho đầy", nhưng R502 là SV **động**: = R500 − 500 trong S10/M5 (L422), sau đó +20 mỗi 0,5 s tới 2900 (L428–433). Dữ liệu cũ (chưa có `sv`) dùng 2900 nên mới ra 4 cảnh báo. Dữ liệu FEAT-003 có `sv` thật thì 100 % mẫu đó có xe con > SV (V2.4), nên luật câm sau migration và ca 5 của §8 (đã duyệt) không còn đạt trên dữ liệu mới. Hành vi luật đổi theo việc có hay không có cột `sv`; test không bắt được vì dùng SV cố định | So xe con với **mức cố định** (ví dụ ngưỡng `cap_dancer_max` = 2900 trong `thresholds`, đặt được theo máy) thay vì R502, cho cả dữ liệu cũ lẫn mới. Sửa chú thích `SV_DEFAULT`/F5. Sửa B9: (a) xe con 2500, `sv` 2100 (SV đang tăng sau nối), kẹp trần 4 s → **báo 1**; (b) xe con 3090, `sv` 2900 → không báo. Mức và ngưỡng vẫn do anh quyết (Q-luật DB1-02); số thật với mốc cố định 2900: SC 1, SB 0, MC 0 mỗi 2 giờ |
| DB2-02 | INFO | `analysis.py:642` (`cap_s` trong `/diagnosis`) | Chỉ số `cap_s` vẫn theo định nghĩa §4.2 (không xét xe con), nên có lần nối `cap_s` = 23–32 s (#60, #62, #63, #67) mà không có cảnh báo `brake_cap`. Không sai golden, nhưng dễ gây hiểu lầm | GĐ C: giao diện ghi rõ `cap_s` là số đo thô; hoặc thêm chỉ số phụ "cap khi kho chưa đầy" |
| DB2-03 | LOW | `backend/frontend/app.js:253-266` | Sau khi lọc `info`, `/anomalies` vẫn trả `neg_cmd`, `brake_floor` (warning), `brake_cap` (warning). Nhãn "CẢNH BÁO" đúng, nhưng mã mới không có trong `RULE_KEY` nên điểm đánh dấu rơi vào biểu đồ xe con (đúng thời điểm, sai đường) | GĐ C: `RULE_KEY` cho `neg_cmd`/`brake_floor`/`brake_cap` → `brake_a` |
| DB2-04 | INFO | `analysis.py:522-541` (`brake_floor` ngoài nối) | MC 17 warning / 2 giờ (đoạn dài tới 92 s), không đổi so với vòng 1. Luật đúng định nghĩa, chỉ chạy trong `/scan` (tra cứu theo yêu cầu), không vào `/anomalies` ngoài cửa sổ nối | Ghi cho anh khi duyệt mức luật tuần đầu |

Không thấy lỗi mới ở các điểm sau:
- `_slice`: biên `i − 1` khi `lo` trước mọi mẫu; mốc trùng giây của dữ liệu cũ.
- `bisect_right(entries, ts)`: mốc vào trùng đúng `ts` vẫn được miễn.
- `_rel`: `round` trả int, không còn "+-".
- `neg_cmd` xét mẫu kề ở mép danh sách.
- `astimezone()` với một đầu có múi giờ và một đầu không.
- `scan_anomalies`: `skipped` đúng ở cả 3 nhánh.

### V2.8 Phạm vi file

- Worktree: chỉ ` M backend/app/analysis.py`, ` M backend/app/api.py`, đều thuộc `scope_files`. Test nằm trong `test_logs/feat003_*.py`. md5 `backend/app/*.py` không đổi trước/sau kiểm toán.
- Thư mục chính `D:\May_Noi_GIAY_MS2` có thay đổi của phiên FEAT-002 (ví dụ `README.md`, `collector.py`). Kiểm toán không ghi vào đó, ngoài `F/deep_audit_gdb.md` và các log `F/test_logs/audit_gdb_*_r2.log`.

### V2.9 Điều kiện để APPROVED

1. Sửa DB2-01: `brake_cap` so với mức xe con cố định (ngưỡng theo máy), không so với R502. Sửa B9 theo mô tả. Chạy lại gd_b để ca 5 vẫn ra 1 warning.
2. DB1-12: báo anh lệch chữ "+15…+19" → "+16…+20" ở Cổng COMMIT. DB2-03 làm ở GĐ C.

VERDICT vòng 2: CHANGES_REQUESTED

---

## Vòng 3

- Đề bài: `dispatch/deep_audit_gdb_r3.md`. Code kiểm: worktree `D:\May_Noi_GIAY_MS2_feat003` (nhánh `feature/FEAT-003-chan-doan-dut-giay`, chưa commit trên `bdac54c`). `git status --porcelain`: ` M analysis.py`, ` M api.py`, ` M tags.py`, cả 3 thuộc `scope_files`. md5 `backend/app/*.py` khớp `dispatch/state_before_gdb_r3.txt` cả trước lẫn sau kiểm toán.
- Kiểm toán READ-ONLY. DB thật `paper_tension` chỉ SELECT. `paper_tension_test` do `feat003_api_test.py` dựng lại, chạy up rồi down (A11 đạt). Không đụng PLC, không sửa mã nguồn, không cài gói. Script tạm để ở thư mục scratch, ngoài repo. Không ghi vào thư mục chính `D:\May_Noi_GIAY_MS2`, trừ file này và các log `test_logs/audit_gdb_*_r3.log`.
- Log vòng 3: `audit_gdb_gd_b_test_r3.log`, `audit_gdb_gd_a_test_r3.log`, `audit_gdb_api_test_r3.log`, `audit_gdb_realdata_r3.log`, `audit_gdb_svindep_r3.log`.

### V3.0 Kết luận

- **DB2-01 đã sửa đúng.** `brake_cap` nay so `dancer_pos < thr["cap_dancer_below"]` (`analysis.py:527-528`), với mặc định 2900 trong `tags.DEFAULT_THRESHOLDS` (`tags.py:30-32`). Mức này gộp vào ngưỡng từng máy qua `parse_config` (`tags.py:235`, `:262`), nên đặt riêng được cho từng máy. Không còn `SV_DEFAULT` hay R502 trong điều kiện. Cả 3 đường gọi `window_rules` (`detect_anomalies` `:328`, `scan_anomalies` `:562`, `diagnose` `:722`) đều dùng `thr` của máy.
- **Luật không còn phụ thuộc cột `sv`.** Trên 5 lần nối thật có `brake_cap` (#49, #59, #62, #77, #130), đã thử 4 kiểu `sv`: không có `sv`, SV động (R500 − 500 rồi +40/s), SV = xe con − 370, SV = 2900. Cả 4 kiểu cho cùng kết quả, cả ở `/diagnosis` lẫn `detect_anomalies` (`audit_gdb_svindep_r3.log`). Ca 5 (#49) vẫn ra đúng 1 warning "4.0 s (+16…+20 s)".
- 3 test đều đạt: gd_b **29/29**, gd_a **48/48**, api **12/12**, cả 3 EXIT 0.
- Bảng đối chiếu ca 1–7 khớp golden (gd_b ca 1–7 PASS). Chỉ số không đổi so với vòng 2, vì phần sửa chỉ chạm điều kiện `brake_cap`.
- **0 CRITICAL, 0 HIGH.** Có 1 MEDIUM mới (DB3-01, không chặn): mức kẹp 1800/100 lấy từ ladder SC nhưng đang áp cho cả máy chưa đối chiếu chương trình. Chi tiết ở V3.4.

### V3.1 Trạng thái DB2-01

| ID | Trạng thái | Bằng chứng |
|---|---|---|
| DB2-01 HIGH `brake_cap` so R502 (SV động) | **Đã sửa đúng** | `analysis.py:527-528` so với `cap_dancer_below`. `tags.py:30-32` mặc định 2900. Cấu hình hiện tại: cả 5 máy đều 2900. B9 mới (`feat003_gd_b_test.py:213-219`) dùng SV động `2200 + 5·i`, luôn thấp hơn xe con 2700, và báo 1. Trường hợp kho đầy (3090, SV 2900) không báo. Test không phụ thuộc `sv` trên số thật (V3.0) |
| DB2-02 INFO `cap_s` thô | Giữ nguyên, làm ở GĐ C | — |
| DB2-03 LOW `RULE_KEY` frontend | Giữ nguyên, làm ở GĐ C | — |
| DB2-04 INFO `brake_floor` MC ngoài nối | Giữ nguyên. Nguyên nhân gốc một phần nằm ở DB3-01 | — |
| DB1-12 INFO plan "+15…+19" | Còn: báo anh ở Cổng COMMIT (số thật là +16…+20 s) | gd_b ca 5 |

### V3.2 Kết quả 3 test (chạy lại 09/12, code vòng 3)

| Test | Kết quả | Log |
|---|---|---|
| `feat003_gd_b_test.py` | **29/29 ĐẠT**, EXIT 0. Ca 5 #49: `brake_cap` = 1, "(+16…+20 s)". B9 đạt | `test_logs/audit_gdb_gd_b_test_r3.log` |
| `feat003_gd_a_test.py` | **48/48 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_gd_a_test_r3.log` |
| `feat003_api_test.py` (dựng `paper_tension_test`, up → endpoint → down) | **12/12 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_api_test_r3.log` |

### V3.3 Số `brake_cap` trên dữ liệu thật (để anh quyết mức)

Nguồn: `audit_gdb_realdata_r3.log`. Dữ liệu chạy qua `scan_anomalies` với ngưỡng từng máy, `cap_dancer_below` = 2900. DB thật chưa migration, nên không mẫu nào có `sv`.

| Máy | 06:30–08:30 (như r2) | 07:42–09:42 (2 giờ mới nhất) | Mẫu chạy kẹp trần ≥ 1800 (xe con < 2900) |
|---|---|---|---|
| GM | 0 | **1** (09:30:22, 3,4 s, +17…+20 s, lần nối #130) | 29 (29) / 41 (41) |
| SB | 0 | 0 | 1829 (47) / 1439 (44) |
| MB | 0 | 0 | 7 (5) / 6 (6) |
| SC | **1** (06:45:32, 7,0 s, +16…+23 s, #77) | 0 | 2356 (49) / 656 (3) |
| MC | 0 | 0 | 2070 (0) / 1144 (0) |

- Mức báo: khoảng 0–1 warning mỗi máy trong 2 giờ. Tất cả đều xảy ra ở +16…+20 s sau nối, đúng kiểu ca 5.
- Độ nhạy theo mức xe con (số `brake_cap` trong 2 giờ, cửa sổ 06:30–08:30):

| Mức xe con | SC | SB | MC |
|---|---|---|---|
| 2700 / 2800 | 1 | 0 | 0 |
| 3000 | 10 | 7 | 17 |
| 3100 | 19 | 10 | 4 |

  Vậy 2900 là mức cao nhất còn ít nhiễu. Nâng lên 3000 sẽ báo lại kiểu "kho đầy" như DB1-02.
- `/diagnosis` trên toàn bộ **87 lần nối** (id ≥ 44, kind = splice; SC 36, SB 14, MC 12, GM 12, MB 13):
  - `brake_cap` warning 5: #49, #59, #62, #77 (SC) và #130 (GM, mới).
  - `brake_floor`: info 78, warning 2.
  - `neg_cmd` warning 2.
  - `doi_ben_cham` info 5.
  - 0 serious.

### V3.4 Rà diff vòng 3 — finding mới

Phần đổi so với vòng 2: điều kiện `brake_cap` và chú thích (`analysis.py:521-528`), bỏ `SV_DEFAULT` (grep trong `backend/` và test: không còn), thêm `cap_dancer_below` (`tags.py:30-32`), sửa B9. Không thấy lỗi ở các điểm sau:
- `thr.get("cap_dancer_below", 2900.0)` vẫn an toàn khi `thr` lấy từ `hub.cfg.thresholds` (máy đã bỏ khỏi cấu hình) hoặc `DEFAULT_THRESHOLDS` (`api._thr`).
- Frontend chỉ đọc `dancer_min`/`dancer_max`/`torque_pct_hmi_max`, nên khoá mới không ảnh hưởng.

| ID | Mức | file:dòng | Nguyên nhân | Cách sửa |
|---|---|---|---|---|
| DB3-01 | MEDIUM (không chặn) | `analysis.py:345` (`FLOOR_LEVEL, CAP_LEVEL = 100.0, 1800.0`), `:521-528` | Mức kẹp R554 lấy từ ladder SC, nhưng `brake_cap`/`brake_floor` chạy cho **mọi máy**, kể cả máy chưa đối chiếu chương trình (khác với cổng `PROGRAM_VERIFIED` của `pid_reset`). Số thật khi chạy (samples2 09/12 06:30–09:43, `audit_gdb_realdata_r3.log` cuối file): SC có 1630 mẫu đúng 1800, SB 1719 mẫu đúng 1800, tức kẹp ở 1800. Còn **GM, MB, MC kẹp ở 2000**: số mẫu đúng 1800 là 0/0/3, đúng 2000 là 5/2/2008. Ví dụ #130 GM: R554 lên 1823 → 2000, chỉ nằm ở 2000 từ +17,7 tới +19,3 s, nhưng luật báo "kẹp trần ≥ 1800 liền 3,4 s – không tăng thêm được". Câu này sai về PLC, vì lúc đó vẫn tăng được tới 2000. Mức sàn 100 cũng chưa được xác nhận cho các máy này: MC có 404 mẫu đúng 100, GM có 201 mẫu < 100. Đây cũng là một phần nguyên nhân của DB2-04 (MC 17 `brake_floor` warning trong 2 giờ). Hiện chỉ ở mức warning: 1/51 lần nối máy khác SC, 0 serious | Nên làm trước khi bật cho GM/MB/MC, hoặc ở GĐ C: (a) đưa `cap_level`/`floor_level` vào ngưỡng từng máy (GM/MB/MC = 2000 theo số đo, SC/SB = 1800), hoặc (b) máy chưa ở `PROGRAM_VERIFIED` thì `skipped` `brake_cap`/`brake_floor` với reason `plc_program_unverified`, giống `pid_reset`. Anh quyết |
| DB3-02 | INFO | `api.py:622-627` (cửa sổ `/anomalies` mặc định post = 15 s) | Cả 5 `brake_cap` thật đều bắt đầu ở +16…+17 s, nên **không hiện** trên `/anomalies` với cửa sổ mặc định −10…+15 s. Chỉ thấy ở `/diagnosis` (−10…+40 s) và `/scan`. Đây là hành vi có từ trước, không phải lỗi của lần sửa | GĐ C: giao diện chẩn đoán dùng `/diagnosis`, hoặc ghi chú cho người xem |

### V3.5 Bảng chuẩn kiểm toán (vòng 3, chỉ các mục đổi)

| Hạng mục | PASS/FAIL | file:dòng |
|---|---|---|
| Điều kiện `brake_cap` đúng logic PLC (không dùng SV động) | PASS | `analysis.py:527-528`, `tags.py:30-32` |
| Luật không phụ thuộc có/không cột `sv` | PASS | `audit_gdb_svindep_r3.log` |
| Ca 5 (#49) vẫn 1 warning "+16…+20 s" | PASS | gd_b ca 5 |
| Test B9 kiểm SV động | PASS | `feat003_gd_b_test.py:213-219` |
| Phạm vi file (`analysis.py`, `api.py`, `tags.py` ∈ `scope_files`) | PASS | `git status --porcelain`, `task_spec.json` |
| md5 mã nguồn không đổi trong lúc kiểm toán | PASS | so `dispatch/state_before_gdb_r3.txt` |
| Không có đường ghi DB/PLC mới | PASS | diff vòng 3 chỉ đổi điều kiện luật và hằng số ngưỡng |
| Bảng đối chiếu ca 1–7 khớp 100 % | PASS | gd_b ca 1–7 |
| Mức kẹp đúng cho máy chưa đối chiếu | Lưu ý (MEDIUM, DB3-01) | `analysis.py:345` |

### V3.6 Việc cần báo anh ở Cổng COMMIT

1. Mức `cap_dancer_below` = 2900 (V3.3: 0–1 warning mỗi máy trong 2 giờ; 3000 trở lên báo lại kiểu kho đầy).
2. DB3-01: mức kẹp 1800/100 chỉ đúng với SC/SB. GM/MB/MC kẹp ở 2000. Anh chọn (a) ngưỡng theo máy hoặc (b) bỏ qua luật với máy chưa đối chiếu.
3. DB1-12: plan ghi "+15…+19", số thật là "+16…+20 s".
4. GĐ C: DB2-02, DB2-03, DB3-02.

VERDICT vòng 3: APPROVED

---

## Vòng 4

- Đề bài: `dispatch/deep_audit_gdb_r4.md` (chỉ phần sửa DB3-01). Code kiểm: worktree `D:\May_Noi_GIAY_MS2_feat003`, chưa commit trên `bdac54c`. `git status --porcelain`: ` M analysis.py`, ` M api.py`, ` M tags.py`, cả 3 thuộc `scope_files`. md5 `backend/app/*.py`, `config/tags.json` và 4 file test khớp `dispatch/state_before_gdb_r4.txt` cả trước lẫn sau kiểm toán. `git status` của thư mục chính khớp `dispatch/main_status_before_gdb_r4.txt`.
- Kiểm toán READ-ONLY. DB thật `paper_tension` chỉ chạy `SELECT *`; DB này chưa migration nên ORM của code mới không đọc được, script dùng `SELECT *` thô + `from_db_row` + `api._merge`, giống `feat003_gd_b_test.py`. `paper_tension_test` do `feat003_api_test.py` dựng lại, chạy up rồi down. Không đụng PLC, không sửa mã nguồn hay `tags.json`, không cài gói. Script tạm (`realdata.py`, `floor.py`, `thrpath.py`) để ở scratchpad của subagent, ngoài repo.
- Log vòng 4: `test_logs/audit_gdb_gd_b_test_r4.log`, `audit_gdb_gd_a_test_r4.log`, `audit_gdb_api_test_r4.log`, `audit_gdb_realdata_r4.log`.

### V4.0 Kết luận

- **DB3-01, phần mức TRẦN: đã sửa đúng.** Mức trần đo thật khớp mức code dùng cho cả 5 máy: SC/SB 1800, GM/MB/MC 2000. Riêng MB có ít số liệu (V4.1). Mọi nơi dùng mức kẹp đều lấy theo máy qua `clamp_levels(thr)`, gồm luật `brake_cap`/`brake_floor`, chỉ số `cap_s`/`floor_s` và câu chữ "≥ {cap_lv}"/"≤ {floor_lv}". Đường lấy ngưỡng cho máy không còn trong cấu hình và thứ tự đè ngưỡng đều đúng (V4.2).
- **DB3-01, phần mức SÀN: chưa xử lý cho GM/MB → DB4-01 (MEDIUM, không chặn).** Code vẫn dùng sàn 100 cho cả 5 máy. Số thật cho thấy MB kẹp sàn ở **20** và GM chủ yếu ở **70**. Với MB, luật đang gọi các giá trị 21–100 là "kẹp sàn ≤ 100 – không giảm thêm được", tức cùng loại sai câu chữ như DB3-01. Lỗi này chỉ sinh mức warning/info, 0 serious.
- Kết quả trước/sau phần sửa trên dữ liệu thật:
  - `brake_cap` chỉ mất đúng 1 cảnh báo: **#130 GM** (báo giả "≥ 1800 liền 3,4 s").
  - SC giữ nguyên: 4 cảnh báo trên `/diagnosis`, 6 trên `/scan` toàn bộ.
  - `brake_floor` không đổi.
  - **Ca #49 vẫn còn đúng 1 `brake_cap` warning "4.0 s (+16…+20 s)".**
- 3 test đều đạt: gd_b **33/33**, gd_a **48/48**, api **12/12**, cả 3 EXIT 0. Bảng đối chiếu ca 1–7 khớp golden. Ngưỡng SC không đổi, nên chỉ số SC giữ nguyên.
- **0 CRITICAL, 0 HIGH.**

### V4.1 Mức kẹp R554 đo thật theo máy so với code

Nguồn: `samples2 ∪ splice_samples`, toàn bộ dữ liệu có trong DB (SC 08/12 15:20 → 09/12 11:20; 4 máy còn lại 09/12 06:12 → 11:20). Chỉ xét mẫu đang chạy (`running_w`: tốc độ ≥ 20). "Bậc" là đoạn liền ở đúng một giá trị, tính bằng `_segments` của code. Ladder SC (plan F4, L770–800): R554 > 2000 → 1800; < 100 → 100 chỉ khi ĐK > 250; ĐK ≤ 200 → 50/20; ĐK 200–250 không kẹp. F13: luật vòng điều khiển chỉ xét khi tốc độ ≥ 20.

| Máy | Mẫu chạy | TRẦN đo thật | Code trần | SÀN đo thật (ĐK > 250) | Code sàn | Kết luận |
|---|---|---|---|---|---|---|
| SC | 29 904 | =1800: 4396 mẫu, bậc dài nhất 820 s (41 bậc ≥ 3 s); =2000: 1; > 2000: 0 | 1800 | =100: 2026 mẫu, **0 mẫu < 100**, bậc dài nhất 766 s | 100 | ✔ khớp ladder |
| SB | 20 723 | =1800: 2131, bậc dài nhất 404 s; =2000: 0; max 1999 | 1800 | =100: 423; < 100: 3 mẫu (giá trị 20, 0,1 s) | 100 | ✔ |
| GM | 18 961 | =2000: 69, bậc dài nhất 13 s (3 bậc ≥ 3 s); =1800: 1 | 2000 | **=70: 1228 mẫu, 0 mẫu < 70**, 102 bậc, dài nhất 34 s, ở mọi ĐK 150–1227. Ngoài ra có bậc ở 100 (79 bậc, dài nhất 8 s) và **150** (46 bậc, dài nhất 245 s, ĐK 217–1220) | 100 | Trần ✔. Sàn chưa khớp: sàn chính là 70, bậc 150 chưa giải thích được |
| MB | 16 724 | =2000: **11 mẫu**, bậc dài nhất 0,7 s; =1800: 0; max 2000 | 2000 | **=20: 994 mẫu, 0 mẫu < 20**, 163 bậc, dài nhất 93,7 s, ĐK 150–1105. Còn 234 mẫu nằm rải ở 21–100 (28, 38, 40…), không phải bậc | 100 | Trần: số liệu ít nhưng không mâu thuẫn (0 mẫu ở 1800, không mẫu nào > 2000), **chưa đủ để kết luận chắc**. Sàn: **20**, số liệu rõ |
| MC | 17 454 | =2000: 3156, bậc dài nhất 894 s (11 bậc ≥ 3 s); =1800: 26 | 2000 | =100: 726 (bậc dài nhất 83 s); =50: 216 (bậc dài nhất 6 s); 0 mẫu < 50 | 100 | Trần ✔. Sàn 100 dùng được (luật `≤ 100` gồm cả bậc 50) |

Chỗ số liệu chưa đủ để kết luận:
1. Mức trần của MB: chỉ có 11 mẫu ở 2000 trong khoảng 5 giờ.
2. Bậc 150 của GM: bậc dài tới 245 s nhưng không có trong file ladder SC. Có thể là một nhánh kẹp khác hoặc giới hạn khác.
3. Cả 4 máy ngoài SC chỉ có dữ liệu 09/12, chưa có `xbits`/`err`. Cần đối chiếu ladder thật của GM/MB/MC thì mới chắc chắn.

Thêm một điểm: SC có 1233 mẫu và SB 534 mẫu nằm trong khoảng (1800; 2000) và không bị kẹp. Theo F4, luật `≥ 1800` cũng tính các mẫu này. Đây là thiết kế đã duyệt từ plan F4, không phải phần sửa vòng này (DB4-04).

### V4.2 DB3-01 — dùng mức kẹp theo máy ở mọi nơi

| Điểm kiểm | Kết quả | file:dòng |
|---|---|---|
| Ngưỡng mới `brake_cap_level` 1800 / `brake_floor_level` 100 trong `DEFAULT_THRESHOLDS` | PASS | `tags.py:33-35` |
| Mặc định theo máy GM/MB/MC `brake_cap_level` 2000 | PASS (trần). Sàn chưa có (DB4-01) | `tags.py:42-46` |
| `parse_config`: mặc định chung → `thresholds` chung → `MACHINE_THRESHOLDS` → `thresholds` của máy | PASS. B13b (MC 1900 đè 2000). Thử thêm `thresholds` chung `brake_cap_level` 1700: SC 1700, GM 2000 (mặc định theo máy đè chung, đúng thứ tự đề bài) | `tags.py:248`, `:275-276` |
| `clamp_levels(thr)` là nguồn duy nhất của mức kẹp | PASS. `grep 1800\|CAP_LEVEL` chỉ còn hằng mặc định `analysis.py:345` dùng trong `clamp_levels` | `analysis.py:362-364` |
| Luật `brake_floor`/`brake_cap` trong `window_rules` (dùng cho `detect_anomalies`, `scan_anomalies`, `diagnose`) | PASS. So `≤ floor_lv` / `≥ cap_lv` | `analysis.py:527-534` |
| Câu chữ cảnh báo theo mức máy | PASS. "kẹp trần ≥ 2000" (B14), "≥ 1800" (#49) | `analysis.py:545`, `:548` |
| Chỉ số `cap_s`/`floor_s` theo mức máy, kèm `"level"` | PASS. #130 GM: `cap_s` 3,386 → 1,371, level 2000 (B15) | `analysis.py:646-649` |
| Mọi lời gọi đều truyền ngưỡng của máy | PASS. `api.py:536` (`/anomalies`), `:659` (`/diagnosis`), `:690` (`/scan`) đều qua `_thr(máy)` | — |
| `_thr` khi máy không còn trong cấu hình (có collector) | PASS. Thử collector giả với cấu hình đã bỏ MB: MB → (100, 2000), mã lạ XX → trần theo `thresholds` chung | `api.py:86-94`; `audit_gdb_realdata_r4.log` §4 |
| `_thr` khi chưa có collector | PASS. GM/MB/MC 2000, SC/SB 1800; mã chữ thường "gm" → 2000 (`.upper()`) | `api.py:90-91` |
| Kiểu dữ liệu | PASS. `tags.json` qua `float(v)`; `MACHINE_THRESHOLDS` là float; so sánh với `out_vl` (số có dấu) | — |
| Frontend | Không ảnh hưởng: không đọc `brake_*_level`; khoá `level` mới trong `metrics.cap_s` không được dùng | `grep` `backend/frontend` |

### V4.3 Kết quả 3 test (chạy lại 09/12 11:16–11:17, code vòng 4)

| Test | Kết quả | Log |
|---|---|---|
| `feat003_gd_b_test.py` | **33/33 ĐẠT**, EXIT 0. Ca 1–7 khớp golden. Ca 5 #49: `brake_cap` "4.0 s (+16…+20 s)". B13, B13b, B14, B15 đạt | `test_logs/audit_gdb_gd_b_test_r4.log` |
| `feat003_gd_a_test.py` | **48/48 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_gd_a_test_r4.log` |
| `feat003_api_test.py` (dựng `paper_tension_test`, up → endpoint → down) | **12/12 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_api_test_r4.log` |

Đánh giá test mới:
- B15 dùng số thật #130 GM và kiểm cả hai chiều (mức GM thì 0 cảnh báo, mức SC thì 1). Đủ chặt.
- B14 kiểm câu chữ theo mức. B13b kiểm việc đè ngưỡng.
- Còn thiếu sót (DB4-02):
  - B13 khoá cứng sàn 100 cho GM/MB/MC, tức là test đang xác nhận một giá trị chưa được kiểm chứng.
  - Chưa có test cho `_thr` khi máy không còn trong cấu hình. Kiểm toán đã chạy bằng script (V4.2), kết quả đạt.

Bảng đối chiếu ca 1–7 (vòng 4). Bộ số theo thứ tự `pass_on→pass_off | floor | cap | band | dia_40 | conv | neg | đáy @ t`:

| Ca | Kỳ vọng (golden r2) | Code ra (gd_b r4) | Khớp? |
|---|---|---|---|
| 1 #44 | 0→1 \| 3 \| 0 \| 1 \| 1100 \| 19 \| 0 \| 1626 @ 5 | như kỳ vọng; floor info; 0 serious | ✔ |
| 2 #45 | 0→2 \| 5 \| 0 \| 2 \| 1088 \| 10 \| 0 \| 1200 @ 6 | như kỳ vọng | ✔ |
| 3 #46 | 1→2 \| 4 \| 0 \| 1 \| 1095 \| 1 \| 0 \| 1522 @ 6 | như kỳ vọng | ✔ |
| 4 #47 | 0→2 \| 7 \| 0 \| 2 \| 986 \| 12 \| 0 \| 1126 @ 6 | như kỳ vọng | ✔ |
| 5 #49 | 0→2 \| 4 \| 4 \| 2 \| 1077 \| 15 \| 3 \| 1409 @ 5; `brake_cap` warning; `neg_cmd` "−205, ĐK 215" | như kỳ vọng; `brake_cap` "≥ 1800 liền 4.0 s (+16…+20 s)"; `neg_cmd` "-205, ĐK 215 mm" | ✔ (số thật +16…+20, theo quyết định 3 của anh) |
| 6 #50 | −1→1 \| 6 \| 0 \| 2 \| 855 \| 11 \| 0 \| 1101 @ 5 | như kỳ vọng | ✔ |
| 7 #51 | 1→2 \| 3 \| 0 \| 2 \| 641 \| 2 \| 0 \| 1272 @ 5 | như kỳ vọng | ✔ |

### V4.4 Số `brake_cap` / `brake_floor` trước/sau phần sửa (dữ liệu thật)

"Trước" là code vòng 4 với trần 1800 cho mọi máy (tức hành vi vòng 3). "Sau" là ngưỡng theo cấu hình. Nguồn: `audit_gdb_realdata_r4.log` §2–§3.

`/diagnosis` (cửa sổ −10…+40 s) trên **106 lần nối** (id ≥ 44, kind = splice; SC 41, SB 18, MC 17, GM 17, MB 13):

| Luật | Trước | Sau |
|---|---|---|
| `brake_cap` warning | SC 4 (#49, #59, #62, #77), **GM 1 (#130)** | SC 4, GM 0 |
| `brake_floor` | info: SC 28, SB 10, GM 22, MB 24, MC 6; warning: MB 2 | không đổi |

- 12 lần nối GM/MC/MB có `cap_s` thay đổi, ví dụ #92 MC 9,869 → 0, #100 MC 9,753 → 0,246, #130 GM 3,386 → 1,371. Chỉ #130 đổi kết quả luật.
- #49 sau sửa vẫn ra đúng 1 `brake_cap` warning "4.0 s (+16…+20 s)", `cap_s` = 4,0.

`/scan` (`scan_anomalies`, ngưỡng theo máy):

| Cửa sổ | SC | SB | GM | MB | MC |
|---|---|---|---|---|---|
| 09/12 06:30–08:30 (như V3.3) | cap 1 → 1 (06:45:32, #77); floor 4i | floor 4i + 1w | floor 9i + 5w; cap 0 → 0 | floor 9i | floor 4i + 17w |
| 09/12 07:42–09:42 (như V3.3) | floor 2i | floor 3i + 1w | **cap 1 → 0** (09:30:22, #130); floor 11i + 11w | floor 17i + 1w | floor 1i + 4w |
| 09/12 09:17–11:17 (mới nhất) | cap 1 → 1 (10:28:16, 5,1 s); floor 3i + 6w | floor 3i | **cap 1 → 0** (#130); floor 7i + 12w | floor 5i + 6w | floor 1i + 1w |
| Toàn bộ, các khối 2 giờ | cap 6 → 6; floor 29i + 9w | floor 10i + 1w | **cap 1 → 0**; floor 23i + 25w | floor 24i + 4w | floor 6i + 18w |

`brake_floor` giống hệt trước và sau ở mọi cửa sổ (i = info, w = warning), vì sàn chưa đổi theo máy.

### V4.5 Finding vòng 4

| ID | Mức | file:dòng | Nguyên nhân | Cách sửa |
|---|---|---|---|---|
| DB4-01 | MEDIUM (không chặn; phần còn lại của DB3-01) | `tags.py:42-46` (`MACHINE_THRESHOLDS` chỉ có `brake_cap_level`); test B13 `feat003_gd_b_test.py:256-260` | Sàn 100 lấy từ ladder SC, nhưng đang áp cho GM/MB. Số thật (V4.1): **MB kẹp sàn ở 20** (994 mẫu, 0 mẫu dưới 20, bậc dài tới 93,7 s, ở mọi ĐK). **GM chủ yếu ở 70** (1228 mẫu, 0 mẫu dưới 70), ngoài ra có bậc 100 và 150. Hệ quả với MB: 234 mẫu ở 21–100 không bị kẹp vẫn bị luật gọi là "kẹp sàn ≤ 100 – vòng điều khiển không giảm thêm được", câu này sai về PLC giống #130 ở DB3-01. Nếu đặt sàn theo số đo (MB 20, GM 70): `/diagnosis` MB warning 2 → **0** (trong đó có #111), info 24 → 14; GM info 22 → 20; `/scan` toàn bộ GM warning 25 → **14**, info 23 → 21; MB info 24 → 14 (`audit_gdb_realdata_r4.log` §5). Chỉ có warning/info, 0 serious | Anh quyết theo đúng hướng đã chọn "đặt mức riêng cho từng máy": (1) MB `brake_floor_level` = 20, vì số liệu rõ. (2) GM: đặt 70 (sàn chính), hoặc giữ 100 kèm ghi chú cho tới khi có ladder GM, vì bậc 150 dài tới 245 s chưa giải thích được. (3) Sửa B13 theo mức mới; thêm 1 ca số thật MB (ví dụ đoạn 20 liền 13,8 s lúc 09:33:43, ĐK 855) |
| DB4-02 | LOW | `test_logs/feat003_gd_b_test.py:256-260` (B13); `api.py:86-94` (`_thr`) | B13 khoá sàn 100 cho GM/MB/MC dù chưa kiểm chứng. Đường `_thr` cho máy không còn trong cấu hình (dùng cho sự kiện cũ) chưa có test của dự án | Sửa B13 cùng DB4-01. Thêm ca `_thr` với collector giả (bỏ MB khỏi cấu hình → trần 2000) và với `collector = None` |
| DB4-03 | INFO | `tags.py:39-46`, `:275-276` | `MACHINE_THRESHOLDS` đè lên `thresholds` chung của `tags.json`. Nếu sau này đặt `brake_cap_level` ở `thresholds` chung, GM/MB/MC sẽ không nhận giá trị đó. Đúng thứ tự đề bài nêu, nhưng dễ gây nhầm khi chỉnh tay. Ngoài ra `_thr` khi `collector = None` bỏ qua `thresholds` chung của `tags.json` (có từ trước; hiện giá trị chung trùng mặc định nên chưa sai) | Ghi một dòng trong README/§ngưỡng: mức kẹp đổi theo máy thì đặt trong `thresholds` của máy |
| DB4-04 | INFO | `analysis.py:533` | SC/SB có 1233/534 mẫu ở (1800; 2000) không bị kẹp nhưng vẫn tính vào `≥ 1800` (plan F4: > 2000 → 1800). Trần của MB chỉ dựa trên 11 mẫu | Không sửa ở GĐ B. Theo dõi khi có thêm số liệu MB / ladder GM–MB–MC |

Không thấy hồi quy:
- SC giữ nguyên toàn bộ chỉ số và luật (ca 1–7, ca 12, `/scan`).
- `pid_reset`, `neg_cmd`, `doi_ben_cham` không bị đụng.
- Không có đường ghi DB hay PLC mới.
- `M["cap_s"]["level"]` là khoá thêm vào, không đổi `value`/`reason`.

### V4.6 Điều kiện / việc báo anh ở Cổng COMMIT

1. DB3-01: phần trần đã xong, đúng số đo (MB còn ít số liệu). Phần sàn chuyển thành DB4-01: anh quyết MB = 20 và GM = 70 hay giữ 100. Không chặn commit GĐ B, vì luật sàn chỉ có mức warning/info.
2. Ca #49: 1 `brake_cap` warning "+16…+20 s" theo số thật.
3. GĐ C: DB2-02, DB2-03, DB3-02, DB4-02.

VERDICT vòng 4: APPROVED

---

## Vòng 5

- Đề bài: `dispatch/deep_audit_gdb_r5.md` (chỉ phần sửa DB4-01/DB4-02 theo quyết định của anh Dũng 09/12/2026: "MB 20, GM 70"). Code kiểm: worktree `D:\May_Noi_GIAY_MS2_feat003`, nhánh `feature/FEAT-003-chan-doan-dut-giay`, phần sửa chưa commit trên `b47a1a5`. `git status --porcelain`: chỉ ` M backend/app/tags.py`. md5 `backend/app/*.py`, `config/tags.json` và 4 file test khớp `dispatch/state_before_gdb_r5.txt` cả trước lẫn sau kiểm toán. `git status` thư mục chính khớp `dispatch/main_status_before_gdb_r5.txt` trước và sau.
- Kiểm toán READ-ONLY. DB thật `paper_tension` chỉ SELECT; `paper_tension_test` do `feat003_api_test.py` dựng lại (up → endpoint → down, A11 đạt). Không đụng PLC, không sửa mã nguồn / `tags.json`, không cài gói. Script tạm `realdata_r5.py`, `floor_r5.py` ở scratchpad của subagent, ngoài repo.
- Log vòng 5: `test_logs/audit_gdb_gd_b_test_r5.log`, `audit_gdb_gd_a_test_r5.log`, `audit_gdb_api_test_r5.log`, `audit_gdb_realdata_r5.log`.

### V5.0 Kết luận

- **DB4-01 đã sửa đúng quyết định của anh.** Diff duy nhất là `tags.py:42-48`: thêm `"brake_floor_level": 70.0` cho GM và `20.0` cho MB, kèm chú thích nguồn số đo và lời anh. Mức trần GM/MB/MC giữ 2000. SC/SB/MC không đổi gì: sàn 100; trần SC/SB 1800, MC 2000. Đã kiểm bằng `parse_config` và `api._thr` (V5.1).
- **DB4-02: đã xử lý phần chính.** B13 nay khoá đúng mức mới. B13c thêm test `_thr` khi `collector = None`. Còn thiếu ca "có collector nhưng máy đã bỏ khỏi cấu hình" (DB5-01, LOW, không chặn).
- Số cảnh báo trên dữ liệu thật (tính đến mốc 11:20:04 của vòng 4) **khớp đúng dự báo ở §5 vòng 4**:
  - `/diagnosis`: MB warning 2 → **0**, MB info 24 → 14, GM info 22 → 20.
  - `/scan` toàn bộ: GM warning 25 → **14**, GM info 23 → 21, MB info 24 → 14.
  - `brake_cap` không đổi ở bất kỳ lần nối hay khối quét nào.
  - **Ca #49 vẫn ra đúng 1 `brake_cap` warning "≥ 1800 liền 4.0 s (+16…+20 s)".**
- 3 test đều đạt: gd_b **35/35**, gd_a **48/48**, api **12/12**, cả 3 EXIT 0. Ca 1–7 khớp golden.
- **0 CRITICAL, 0 HIGH.** Không có hồi quy.

### V5.1 Phần sửa so với quyết định

| Điểm kiểm | Kết quả | Bằng chứng |
|---|---|---|
| GM sàn 70, MB sàn 20 | PASS | `tags.py:45-46`. `parse_config` → GM (70, 2000), MB (20, 2000) |
| Không đổi mức của máy khác | PASS | SC (100, 1800), SB (100, 1800), MC (100, 2000), giống vòng 4. `git diff` chỉ chạm 2 dòng dict + 2 dòng chú thích |
| `api._thr` khi `collector = None` | PASS | GM (70, 2000), MB (20, 2000), mã thường "gm"/"mb" ra cùng mức, mã lạ XX → (100, 1800) (`audit_gdb_realdata_r5.log` đầu file) |
| `tags.json` không có `thresholds` riêng cho máy nào nên không có gì đè lên | PASS | `config/tags.json` (md5 không đổi) |
| Luật và câu chữ theo mức máy | PASS | "kẹp sàn ≤ 20" (MB), "≤ 70" (GM) trong `/diagnosis` và `/scan`. `floor_s` của `/diagnosis` mang `level` 20/70 |
| Frontend | Không ảnh hưởng | `grep floor_level\|brake_floor backend/frontend`: 0 kết quả |
| Số đo vẫn đúng trên dữ liệu mới (11:20 → 20:11) | PASS | GM: 1054 mẫu đúng 70, **0 mẫu < 70**. MB: 2124 mẫu đúng 20, **0 mẫu < 20** (chạy, ĐK > 250; `audit_gdb_realdata_r5.log` §6) |

### V5.2 Kết quả 3 test (chạy lại 09/12 ~20:08–20:10, code vòng 5)

| Test | Kết quả | Log |
|---|---|---|
| `feat003_gd_b_test.py` | **35/35 ĐẠT**, EXIT 0. Ca 1–7 khớp golden. Ca 5 #49: `brake_cap` "≥ 1800 liền 4.0 s (+16…+20 s)", `neg_cmd` "-205, ĐK 215 mm". B13, B13b, B13c, B14, B15, B16 đạt | `test_logs/audit_gdb_gd_b_test_r5.log` |
| `feat003_gd_a_test.py` | **48/48 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_gd_a_test_r5.log` |
| `feat003_api_test.py` (dựng `paper_tension_test`, up → endpoint → down) | **12/12 ĐẠT**, EXIT 0 | `test_logs/audit_gdb_api_test_r5.log` |

Bảng đối chiếu ca 1–7: bộ số `got` trong log gd_b r5 trùng từng số với golden r2, giống bảng V4.3 (ca 1 #44 … ca 7 #51). Cả 7 ca đều 0 serious và floor ở mức info. SC không đổi ngưỡng, nên kết quả này là điều phải có.

Đánh giá test mới:
- **B13** (`feat003_gd_b_test.py:269-273`) kiểm đúng cả 5 máy bằng phép so sánh `==` trên toàn dict, đủ chặt.
- **B16** (`:132-145`) dùng số thật MB 09:25–09:45 và kiểm 2 chiều:
  - Sàn 20: đúng 2 cảnh báo ở 09:33:22 và 09:33:43, câu chữ "≤ 20".
  - Sàn 100: 3 cảnh báo, trong đó đoạn 09:33:28 gồm các giá trị 21–100.
  - Test chứng minh khác biệt đến từ mức sàn của máy, đủ chặt.
  - Một khác biệt nhỏ: B16 chỉ đọc `samples2`, không ghép `splice_samples` như API (INFO, DB5-02).
- **B13c** (`:274-282`) kiểm `_thr` khi `collector = None`. Tuy vậy:
  - Thiếu nhánh "có collector nhưng máy không còn trong cấu hình" (`api.py:93`), xem DB5-01.
  - Khôi phục `api_mod.collector` không nằm trong `try/finally`. Hiện vô hại, vì lời gọi `_thr` không ném lỗi.
- Chưa có test số thật cho sàn GM 70, kiểu B16. Đường code dùng chung `clamp_levels`, vốn đã có B13/B14/B15/B16 phủ, nên không bắt buộc.

### V5.3 Số cảnh báo trước/sau phần sửa (dữ liệu thật)

"Trước" là sàn 100 cho mọi máy, tức hành vi vòng 4. "Sau" là ngưỡng theo cấu hình hiện tại. Nguồn: `audit_gdb_realdata_r5.log`.

**(a) Cùng phạm vi vòng 4** (dữ liệu tới 09/12 11:20:04, 106 lần nối id ≥ 44: SC 41, SB 18, MC 17, GM 17, MB 13). Số "trước" ở đây khớp số "sau" của V4.4.

| | Trước | Sau | Dự báo V4.5 / §5 r4 |
|---|---|---|---|
| `/diagnosis` `brake_floor` MB | info 24, warning 2 | info **14**, warning **0** (mất warning #111, #128) | info 14, warning 0 ✔ |
| `/diagnosis` `brake_floor` GM | info 22 | info **20** | 20 ✔ |
| `/diagnosis` SC/SB/MC | SC cap warning 4, floor info 28; SB info 10; MC info 6 | không đổi | ✔ |
| `/scan` toàn bộ GM | floor info 23, warning 25 | info **21**, warning **14** | 21 / 14 ✔ |
| `/scan` toàn bộ MB | floor info 24, warning 4 | info **14**, warning 4 | 14 / 4 ✔ |
| `/scan` toàn bộ SC / SB / MC | SC cap 6, floor 29i + 9w; SB 10i + 1w; MC 6i + 18w | không đổi | ✔ |

- Có 30 lần nối GM/MB đổi `floor_s` hoặc `brake_floor`. Với GM, phần lớn chỉ đổi câu chữ "≤ 100" thành "≤ 70", số đoạn và thời lượng giữ nguyên, vì GM ít khi nằm ở 71–100. Ví dụ #130 GM: 2 info "≤ 70" (8,3 s và 3,6 s), giống vòng 4.
- `brake_cap` và mọi luật khác `brake_floor` (cả `cap_s`) giống hệt trước/sau ở mọi lần nối và mọi khối quét: script so từng phần tử, không có dòng "!!".
- **#49 sau sửa:** `brake_floor` info "≤ 100 liền 4.0 s (+3…+7 s)", `neg_cmd` warning, **1 `brake_cap` warning "≥ 1800 liền 4.0 s (+16…+20 s)"**.

**(b) Toàn bộ dữ liệu hiện có** (tới 20:11, 241 lần nối: SC 67, SB 51, MC 45, GM 44, MB 34):

| Máy | `/diagnosis` floor trước → sau | `/scan` toàn bộ floor trước → sau | `brake_cap` (`/scan`) trước = sau |
|---|---|---|---|
| GM | info 44 → 41 | 44i + 38w → 41i + **18w** | 0 |
| MB | info 60 + warning 2 → info 38 + **warning 0** | 60i + 10w → 38i + 8w | 0 |
| SC | 39i + 4w (không đổi) | 40i + 13w (không đổi) | 7 |
| SB | 19i (không đổi) | 18i + 2w (không đổi) | 1 |
| MC | 7i (không đổi) | 7i + 22w (không đổi) | 8 |

Phần sửa giảm nhiễu `brake_floor` của GM/MB đúng hướng và không làm phát sinh cảnh báo mới.

### V5.4 Finding vòng 5

| ID | Mức | file:dòng | Nguyên nhân | Cách sửa |
|---|---|---|---|---|
| DB4-01 | **Đã xử lý** | `tags.py:42-48` | GM sàn 70, MB sàn 20 theo lời anh. Số đo mới (11:20–20:11) vẫn 0 mẫu dưới mức sàn | — |
| DB4-02 | **Đã xử lý phần chính** | `feat003_gd_b_test.py:269-282` | B13 sửa đúng mức mới; B13c kiểm `_thr` khi `collector = None` | Phần còn lại chuyển thành DB5-01 |
| DB5-01 | LOW (không chặn) | `api.py:93` (`{**hub.cfg.thresholds, **per}`); test `feat003_gd_b_test.py:274-282` | Chưa có test cho nhánh "collector có, máy đã bỏ khỏi cấu hình", tức sự kiện cũ của máy đã tắt. Kiểm toán vòng 4 đã chạy tay nhánh này và đạt | GĐ C: thêm ca dùng collector giả có `cfg.thresholds` và `get()` trả `None` cho MB, rồi kiểm (20, 2000). Bọc phần đổi `api_mod.collector` trong `try/finally` |
| DB5-02 | INFO | `feat003_gd_b_test.py:134-136` (B16) | B16 chỉ đọc `samples2`, không ghép `splice_samples` như `_window_rows`. Kết quả hiện đúng, nhưng không khớp hoàn toàn với đường API | Tuỳ chọn: ghép `_merge(splice_samples, samples2)` như hàm `load()` |
| DB5-03 | INFO (theo dõi, không do phần sửa) | `tags.py:45` (GM sàn 70) | GM còn 320 mẫu đúng 100 và 417 mẫu đúng 150 sau 11:20. Các bậc này không được luật sàn tính, vì chỉ ≤ 70 mới tính, đúng lựa chọn của anh. Nếu ladder GM xác nhận đó là các bậc kẹp thật thì sẽ bỏ sót | Khi có ladder GM thì đối chiếu lại. Chú thích trong `tags.py` đã ghi "chờ ladder GM" |
| DB5-04 | INFO (dữ liệu mới, không do phần sửa) | `analysis.py` luật `brake_cap` | Dữ liệu sau 11:20 có **MC 8 `brake_cap` warning** (≥ 2000, xe con < 2900), có đoạn dài 87 s (17:39:04) và 33 s (11:36:23). Ngoài ra có SB 1 (13:58:24) và SC thêm 1 (19:48:37, +2…+6 s). Số này giống nhau trước và sau phần sửa | Báo anh để theo dõi. Nếu MC thường kẹp trần ở xe con < 2900 khi chạy bình thường thì có thể cần `cap_dancer_below` riêng cho MC (GĐ C) |

Không thấy hồi quy:
- SC giữ nguyên toàn bộ chỉ số và luật (ca 1–7, ca 12, `/scan`).
- `brake_cap`, `pid_reset`, `neg_cmd`, `doi_ben_cham` không bị đụng.
- Không có đường ghi DB hay PLC mới.

### V5.5 Việc báo anh ở Cổng COMMIT

1. DB4-01 xong: GM sàn 70, MB sàn 20. Cảnh báo sàn giả giảm: MB `/diagnosis` warning 2 → 0; GM `/scan` warning 25 → 14 (tới 11:20) và 38 → 18 (toàn bộ).
2. Ca #49 vẫn có 1 `brake_cap` warning "+16…+20 s".
3. GĐ C: DB2-02, DB2-03, DB3-02, DB5-01, DB5-02. Theo dõi thêm DB5-03 (bậc 100/150 của GM) và DB5-04 (MC `brake_cap` trên dữ liệu mới).

VERDICT: APPROVED
