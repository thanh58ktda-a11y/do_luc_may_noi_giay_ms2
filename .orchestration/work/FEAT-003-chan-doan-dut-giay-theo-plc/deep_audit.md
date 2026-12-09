# Kiểm toán chuyên sâu L2 — FEAT-003 GĐ A (vòng 1)

- Người kiểm: subagent kiểm toán (ngữ cảnh mới, READ-ONLY). Ngày 09/12/2026.
- Code kiểm: worktree `D:\May_Noi_GIAY_MS2_feat003`, nhánh `feature/FEAT-003-chan-doan-dut-giay`, nền `c311f3f`, thay đổi chưa commit (8 file sửa + 3 file SQL mới).
- Căn cứ: `plan.md` bản 2, `task_spec.json`, `history.md`, `PROJECT.md` §7–§9, `evidence/ladder_mnemonic_annotated.txt`, log đọc thử PLC r1/r2, bản sao DB thử `paper_tension_test` (làm mới từ DB thật bằng SELECT khi chạy test migration).

**Kết luận: 1 HIGH, 3 MEDIUM, 8 LOW. Ca 16, 17, 18 khớp. Hai bộ test đạt hết (44/44, 21/21).** Lỗi HIGH: luật trực tiếp `base_zero` sẽ báo động giả liên tục trên MB và MC. Số liệu thật cho thấy khi X11 = 1, PLC vẫn tính Base từ R540, không dùng R640 (DA1-01).

---

## 1. Bảng chuẩn kiểm toán (PROJECT.md §7 + plan GĐ A)

| Hạng mục | PASS/FAIL | file:dòng |
|---|---|---|
| §7 Chỉ đọc PLC: không có `write_*` Modbus | PASS | `modbus_client.py:70-75,176-205` chỉ có `read_holding_registers`, `read_input_registers`, `read_coils`; grep `write_coil\|write_register` trên `backend/` không ra kết quả |
| §7 Dữ liệu mô phỏng không trộn vào dữ liệu thật | PASS | `machine.py:149` `sim: False`; không có đường mô phỏng |
| §7 Lỗi PLC/DB không làm chết vòng đọc; luồng đọc không chờ DB | PASS | `modbus_client.py:219-229` (lỗi khối luân phiên chỉ làm khối đó trống), `machine.py:112-115`; ghi sự kiện qua `sink.put` không chặn (`writer.py:44-50`) |
| §7 Frontend chạy offline | PASS (không đổi frontend) | — |
| §3.1 Khai báo `tags.json` đúng plan, đúng bản đồ (R = n, D = 6000+n, X = 1000+n, Y = n, M = 2000+n) | PASS | `config/tags.json`: R502/504/518/3800/3802, R3904–3907 int16, M0 2000, M5 2005, M50 2050, M100 2100, M1020–1022 3020–3022, xbits 1000×36, ybits 0×28, R900+104 = R1004, R640, R50, D1020 = 7020 |
| §3.1 Không tăng số lần hỏi mỗi vòng | PASS | 5 lần hỏi, bằng bản cũ: R100–115, R500–555, R3800–3907 (108 ≤ 120), M2000–3023, X1000–1035. Test A1/A2/A4 |
| §3.1 `tags.py`: bỏ `COIL_KEYS`, đọc `bit_blocks`/`rotate`, chặn trùng khóa và giới hạn cỡ | PASS | `tags.py:176-231` |
| §3.2 Khối luân phiên: ngân sách 95 ms, lỗi chỉ làm khối đó NULL, NULL khi quá 2 s | PASS, có 2 chỗ lệch plan (xem §6) | `modbus_client.py:207-243,290-295`, `machine.py:49-50` |
| §3.2 Tiêu chí ≥ 95 % vòng ≤ 125 ms, tuổi p95 ≤ 1,5 s (10 phút, một tiến trình đọc) | CHƯA ĐO | Đã ghi trong history là việc cần anh. Xem DA1-04 |
| §3.3 Đọc có dấu 4 ngõ ra analog | PASS | `tags.json` int16; `modbus_client.py:39-41` |
| §3.3 `to_db_row`: dòng spool bản cũ > 32767 thì đổi v − 65536; ngoài dải thì NULL + log; bit M của mẫu cũ để NULL | PASS | `models.py:80-115`; test C1–C3, W2 |
| §3.3 `from_db_row`: bảng chưa chuyển 65331 thành −205; mbits NULL thì bit M = None | PASS | `models.py:118-141`; test C5, C6 |
| §3.3 `schema_ready` kiểm cột FEAT-003 và kiểu có dấu; thiếu thì chỉ ghi spool | PASS | `partitions.py:64-78`; test M0, M7, D6 |
| §4.1 `feat003_up/check/down.sql`: không mất dòng, strict mode, tránh bẫy `run.py` | PASS | `feat003_up.sql:8-42`; không có `;` trong chú thích/chuỗi; mọi lệnh kết thúc `;` cuối dòng; CRC32 các cột khác không đổi |
| §4.1 Runbook (README: dừng backend, kiểm spool, mysqldump, up, check, chạy bản mới; down + bản cũ) | FAIL | README không đổi; hướng dẫn chỉ nằm trong chú thích SQL. Xem DA1-02, DA1-03 |
| §4.3(a) `estop` serious khi M0 = 0 | PASS | `analysis.py:138-139` |
| §4.3(a) `dancer_drift` theo sườn X6/X9, mẫu 8 Hz ngay trước | PASS | `machine.py:191-199` |
| §4.3(a) `base_zero` | **FAIL** | `analysis.py:140-147`: báo động giả trên MB/MC (DA1-01) |
| §4.3(a) `dancer_mode` (M1020/M1022, không M1021) | PASS | `analysis.py:148-151` |
| §4.4 Sự kiện `estop` chặn trùng 10 s; sự kiện `drift` có note đúng dạng | PASS | `machine.py:186-196` |
| Sự kiện nối X10 hiện có không bị ảnh hưởng | PASS | `machine.py:153-160`; test E9 |
| `/api/tags`, `/api/live` vẫn chạy; `diameter_mm` giữ khóa cũ | PASS | `api.py:98,275-283`; frontend chỉ lấy `thresholds` từ `/api/tags` (`app.js:749-750`) |
| Biên dịch / cú pháp | PASS | `compileall -q backend/app` OK; `node --check backend/frontend/app.js` OK |

## 2. Bảng finding

| ID | Mức | file:dòng | Nguyên nhân | Cách sửa cụ thể |
|---|---|---|---|---|
| DA1-01 | **HIGH** | `backend/app/analysis.py:140-147` (luật `base_zero`); test `feat003_gd_a_test.py` D3/D4 đang khẳng định hành vi sai | Luật dựa vào giả thiết plan F3 "X11 = 1 thì PLC dùng R640". **Số liệu thật bác bỏ giả thiết này.** Lúc đọc thử r2 (khoảng 06:51), MB và MC có X11 = 1, M100 = 1 và R640 = 0. Thế nhưng trong `samples2` (bản sao `paper_tension_test`) từ 06:47:00 đến 06:52:00, **300/300 mẫu của MB và 300/300 mẫu của MC có `base_out` (R544) = R540 × R524 / 100**, không mẫu nào bằng 0. Ví dụ MB 06:51:30: R540 1160, R524 54, R544 626, out_vl 725, khớp `out_vl` 725 trong log r2. Như vậy PLC không lấy Base từ R640 (các nhánh `ORG X11 … LD OPEN` ở L745–752 thực tế không chạy), và R640 = 0 không ảnh hưởng tới phanh. Hệ quả: sau khi chạy thật, cảnh báo vàng "Phanh Max của bên đang chạy (B, R640) = 0" sẽ hiện liên tục trên 2/5 máy mỗi khi tốc độ ≥ 20 và X11 = 1. Đây chính là báo động giả mà đề bài hỏi ở mục 5. Script `audit_extra_checks_r1.log` X1 tái hiện với mẫu thật của MB | (1) Đổi `base_zero` sang dùng giá trị thật PLC đang xuất: `is_running and base_out == 0` (R544, đã đọc mỗi vòng), hoặc `base_max == 0` (R540). Bỏ nhánh R640 cho tới khi anh xác nhận tại máy. (2) Sửa test D3/D4 theo luật mới, thêm ca "X11 = 1, R640 = 0, R540 = 1160, base_out 626, không báo". (3) Ghi lại trong plan/history: F3 (chọn R540/R640 theo X11) sai so với số liệu. Kiểm lại F8 (X11 chọn cảm biến X2/X3 để đo ĐK) trước khi làm luật GĐ B `doi_ben_cham`, `side_change_s`, và trước khi đưa `base_zero` vào `/scan` |
| DA1-02 | MEDIUM | `README.md` (không đổi); `feat003_up.sql:1-6`; `feat003_down.sql:1-4` | Plan §4.1 yêu cầu runbook do anh chạy: dừng backend, **lệnh kiểm spool rỗng**, mysqldump, up, check, rồi chạy bản mới. Chưa có runbook. Chưa có hướng dẫn khi up dừng giữa chừng. Ở đây chạy lại thì an toàn vì `CREATE TABLE _feat003_pre` không có `IF NOT EXISTS` nên dừng ngay ở lệnh 2, và UPDATE chỉ đổi giá trị > 32767, không đổi 2 lần. Nhưng không có cách khôi phục được ghi lại | Thêm runbook vào README (trong phạm vi file): đủ 6 bước plan §4.1 kèm lệnh cụ thể. Có lệnh kiểm `data/spool/spool*.jsonl` rỗng hoặc `/api/health` `buffer = 0`. Có cách xử lý khi up lỗi giữa chừng: xem `[n] LỖI` của `run.py`, khôi phục từ mysqldump (đơn giản nhất), hoặc chạy tiếp các lệnh còn lại bằng tay. Ghi rõ `feat003_check.sql` phải chạy trước khi mở backend |
| DA1-03 | MEDIUM | Triển khai / runbook; `writer.py:128` (`INSERT IGNORE`) | Nếu backend **bản cũ** (FEAT-002, đang chạy thật từ thư mục chính `D:\May_Noi_GIAY_MS2`) chạy trên DB đã `feat003_up`: `schema_ready` cũ vẫn trả True, `to_db_row` cũ ghi `brake_a = 65331` vào cột SMALLINT có dấu bằng `INSERT IGNORE`. MySQL/MariaDB sẽ **kẹp âm thầm thành 32767**, nên dữ liệu sai mà không có lỗi nào báo. Rủi ro cao vì hai thư mục (worktree FEAT-003 và thư mục chính FEAT-002) cùng tồn tại và FEAT-002 GĐ2 còn đang làm | Runbook ghi rõ: sau `feat003_up` **chỉ** chạy backend có FEAT-003. Muốn chạy lại bản cũ thì **phải** `feat003_down` trước. Kiểm bằng `git log` có commit FEAT-003 trước khi `run.ps1`. Phối hợp với phiên FEAT-002: merge FEAT-003 vào nhánh mà backend thật chạy trước khi chạy migration |
| DA1-04 | MEDIUM | `modbus_client.py:32-35,212-217`; `machine.py:87-100` | Tiêu chí §3.2 chưa đo: cần ≥ 95 % vòng ≤ 125 ms và tuổi p95 ≤ 1,5 s, đo 10 phút khi chỉ một tiến trình đọc. Khi đọc thử r2 có backend thật chạy song song: chỉ 0–14,5 % vòng ≤ 125 ms, p50 135–171 ms, và đọc ép (lệch plan (1)) xảy ra ở 51–56 trên 90–110 vòng, tức thêm một lần hỏi vào chính những vòng đã chậm. Ngoài ra `rotate_stats()` không được đưa lên `/api/health`. Khi backend mới chạy thật thì không có cách đo tuổi khối luân phiên mà không phải dừng nó | (1) Thêm `"rotate": m.dev.rotate_stats()` (có `hasattr`) vào `per[code]` của `/api/health`. (2) Đo 10 phút theo §3.2 trước khi đánh dấu nghiệm thu. Nếu không đạt thì báo số đo, không tự hạ mục tiêu. Có thể cân nhắc tăng `ROTATE_FORCE_S` hoặc chỉ ép đọc khối `rev_dia` |
| DA1-05 | LOW | `machine.py:191-199` | Sự kiện `drift` không chặn trùng. X9 rung (lên/xuống/lên trong < 1 s, thấy thật ở MB 06:45:44/06:45:48) làm sinh 2 sự kiện và 2 cảnh báo giữ màn hình (`audit_extra_checks_r1.log` X3). Hiện số lần lệch > 200 rất ít (1/13 sườn X9 ở 8 Hz) nên ảnh hưởng nhỏ | Chặn trùng theo từng cữ, 10 s, giống `estop` (`_last_drift[name]`) |
| DA1-06 | LOW | `machine.py:172-174,184-185` | Một lần đọc lỗi xen giữa M0 = 1 và M0 = 0 (`_prev_row = None`) làm **mất sự kiện `estop`**, chỉ còn cảnh báo trực tiếp (`audit_extra_checks_r1.log` X2). Đúng câu chữ plan ("khi đang kết nối"), nhưng E-stop thật kèm gián đoạn mạng ngắn sẽ không được ghi | Giữ giá trị M0 biết gần nhất qua các lần lỗi ngắn (≤ 2 s, chưa vào chế độ offline) để so sườn. Riêng sườn X6/X9 vẫn bỏ như hiện tại |
| DA1-07 | LOW | `analysis.py:50-53` | `is_running` chỉ xét tốc độ ≥ 20. Plan §4.2 (PR#16) ghi "mẫu mới thêm điều kiện M4 = 1" | `and (row.get("run") is not False)` cho mẫu có M4 (mẫu mới luôn có `run`) |
| DA1-08 | LOW | `feat003_check.sql:29-34` | Kiểm kiểu có dấu bằng `COLUMN_TYPE = 'smallint(6)'`. Đúng trên MariaDB 10.4.32 (máy chủ hiện tại, đã chạy KHOP 12/12), nhưng MySQL 8.0.19+ trả `smallint`, nên sẽ ra LECH giả nếu đổi máy chủ | `DATA_TYPE = 'smallint' AND COLUMN_TYPE NOT LIKE '%unsigned%'` |
| DA1-09 | LOW | `api.py:140-151`; `buffer.py:175-181` | Backend FEAT-003 trên DB chưa `feat003_up`: ghi chỉ vào spool, không mất dữ liệu (đúng). Nhưng mọi truy vấn `select(samples2)` lỗi "unknown column", nên trang lịch sử/cửa sổ sự kiện chỉ thấy 2 giờ RAM của spool. Dòng spool bản cũ còn trong RAM vẫn hiện 65331 (chưa đổi dấu) khi xem qua bộ đệm | Chấp nhận nếu runbook bắt buộc migration trước khi chạy (DA1-02). Tùy chọn: áp `_signed16` cho 4 cột trong `samples_window` |
| DA1-10 | LOW | `modbus_client.py:230-243` | `_rot_fail` xoá `_rot_at`, nên khoảng mất dữ liệu do lỗi không vào `_rot_gaps`. Thống kê tuổi p95 sẽ lạc quan đúng lúc khối hay lỗi | Ghi lại thời điểm đọc được gần nhất riêng (`_rot_last_ok`), không xoá khi lỗi, và dùng nó để tính khoảng cách |
| DA1-11 | LOW (ghi cho GĐ B) | `modbus_client.py:290-295`; `models.py` | `ybits`, `diameter_mm`, `rev_pulses`, R640, R50 trong mỗi mẫu là "giá trị gần nhất", tuổi ≤ khoảng 1,2 s, và không lưu tuổi riêng. Sườn Y trong `ops` (§4.2) và `dia_conv_s` sẽ lệch tới khoảng 1,2 s | GĐ B: ghi rõ độ phân giải Y/ĐK khoảng 1,2 s trong `reason`/tài liệu. Không cần sửa GĐ A |
| DA1-12 | LOW (ghi cho GĐ B/C) | `api.py:530-572`; `app.js:540` | Sự kiện mới `estop`/`drift` hiện trong danh sách sự kiện. Khi mở cửa sổ của chúng, `_post_check` (kiểm quy trình 30 s sau nối) chạy như với lần nối, nên kết quả dễ gây hiểu nhầm | GĐ B/C: bỏ `post_check` hoặc chỉ hiện dữ liệu thô với `kind ∉ {splice, break}` |
| DA1-13 | LOW (thủ tục) | `config/tags.json` | Vùng cấm. History coi chữ "Duyệt…" là cho phép sửa đúng khối §3.1, trong khi `state.json` ghi Q4 (quyền sửa tags.json) chưa trả lời. Phần sửa có thêm 6 ngưỡng §4.3 và đổi `note` | Xin anh xác nhận rõ ở Cổng COMMIT |

## 3. Ca 16 / 17 / 18 (plan §8)

| Ca | Kỳ vọng (plan §8) | Kết quả thật | Khớp? |
|---|---|---|---|
| 16 E-stop | M0 1 → 0 khi đang kết nối; lặp lại sau 5 s: 1 serious trực tiếp; **1** sự kiện `estop` (chặn trùng 10 s) | E1: 1→0 lúc 00:01.000 rồi lặp lại sau 5 s, chỉ 1 sự kiện; lần thứ 3 lúc 00:14.000 (≥ 10 s) thì thêm 1, đúng ý chặn trùng. E3: cảnh báo trực tiếp `estop` serious. E2: note "Tự động: E-stop (M0 1 → 0)". E4: kết nối lại khi M0 đã = 0 thì không có sự kiện giả. W4: ghi được `kind='estop'` vào DB thử | Có |
| 17 dancer_drift | 8 Hz: X6 lên, R500 mẫu trước = 350 thì 1 warning + 1 sự kiện `drift` ("lệch 350"); = 120 thì 0 cảnh báo | E5: 1 sự kiện, note "Tự động: X6 lên, R500 trước = 350". E6: cảnh báo `dancer_drift` warning giữ 30 s. E7: R500 = 120 thì 0. E8: X9 với 2650 (lệch 350) thì 1. Chỉ thiếu: không chặn trùng khi cữ rung (DA1-05) | Có |
| 18 Migration (DB thử) | 3 dòng `brake_a` 65331, 65370, 1500 (samples2) + 1 dòng 65331 (splice_samples). Sau up: −205, −166, 1500 / −205. Check khớp `_feat003_pre`. Down trả về 65331, 65370, 1500 / 65331 | M3: [−205, −166, 1500], −205. M2: check 12/12 KHOP. M4/D4: số dòng + CRC32 các cột khác không đổi (30916 / 6581 dòng). M5/D3: 14 dòng thật > 32767 đổi đúng và trả về đúng. D2: [65331, 65370, 1500], 65331. Phần code (to_db_row): C1, W2 | Có |

## 4. Kết quả chạy 2 test (chạy lại thật, 09/12/2026)

- `feat003_gd_a_test.py`: **44/44 ĐẠT**, exit 0. Log: `test_logs/audit_gd_a_test_r1.log`.
- `feat003_migration_test.py` (chỉ `paper_tension_test`; DB thật chỉ SELECT): **21/21 ĐẠT**, exit 0, khoảng 15 s. DB thử khi chạy: samples2 30916 dòng, splice_samples 6581 dòng; > 32767: (8, 0, 0, 0) / (6, 0, 0, 0). Log: `test_logs/audit_migration_test_r1.log`, `audit_{up,check,down}_on_test_r1.log`.
  - Script này tự ghi đè `feat003_{up,check,down}_on_test.log`. Kiểm toán đã chép bản gốc trước khi chạy và trả lại nguyên trạng, kết quả lượt này lưu ở `audit_*_on_test_r1.log`.
- Không có dòng hỏng.
- Kiểm thêm (script tạm ở scratch, không ghi vào repo), log `test_logs/audit_extra_checks_r1.log`:
  - X1: mẫu thật MB (X11 = 1, R640 = 0, R540 = 1160) sinh `base_zero` warning, xác nhận DA1-01.
  - X2: đọc lỗi xen giữa sườn M0 thì không có sự kiện `estop` (DA1-06).
  - X3: X9 rung thì có 2 sự kiện `drift` (DA1-05).
- Truy vấn chỉ đọc trên `paper_tension_test`: 5 máy, 06:12–07:00. Khi máy chạy, `base_out` = R540 × R524 / 100 ở 100 % mẫu, không mẫu nào base_out = 0 (bằng chứng DA1-01). Sườn X6/X9 ở 8 Hz: 13 sườn X9, 1 sườn lệch > 200; X6 không bật lần nào. Tần suất sự kiện `drift` sẽ thấp.
- Đánh giá độ phủ test:
  - Ca 16, 17, 18 được kiểm đúng.
  - Thiếu ca chống báo động giả bằng số liệu thật (D3 đang khẳng định giả thiết sai).
  - Thiếu ca drift khi cữ rung; thiếu ca E-stop kèm lỗi đọc.
  - Thiếu ca chạy lại migration khi đã chạy một phần. Kiểm toán đã đọc SQL: chạy lại dừng an toàn ở `CREATE TABLE _feat003_pre`, không đổi dấu 2 lần.
  - Thiếu ca backend bản cũ ghi vào DB đã chuyển (DA1-03).
- Hồi quy: log của Claude `feat002_gd1_regress_on_feat003_r1.log` ghi 2 ca A4/A5 của FEAT-002 hỏng do kiểm cụm đọc cũ. Đã đối chiếu: cụm X6–X10 nay nằm trong khối `xbits`, đúng §3.1, số lần hỏi vẫn 5.

## 5. Kiểm phạm vi

- File đổi (`git status`): `backend/app/{analysis,api,machine,modbus_client,models,partitions,tags}.py`, `config/tags.json`, `backend/migrations/feat003_{up,check,down}.sql`. **Tất cả nằm trong `scope_files`.** Không có file đổi ngoài phạm vi.
- `config/tags.json` là vùng cấm; xem DA1-13. `docs/plc-map.md`, `.env`, `data/` không bị đụng.
- Trước/sau lượt kiểm toán: `git status --porcelain` và md5 các file nguồn của worktree không đổi. `git status` thư mục chính không đổi.

## 6. Đánh giá 2 chỗ lệch plan §3.2 (history.md)

1. **Ép đọc khi khối đến lượt đã quá `ROTATE_FORCE_S` = 1,0 s.** Chấp nhận có điều kiện. Lý do hợp lý: r1 không đọc được R1004 lần nào khi vòng > 95 ms. Cái giá là có thêm tối đa 1 lần hỏi vào chính những vòng đã chậm (r2: khoảng 55–60 % số vòng). Vì vậy kết luận cuối phụ thuộc lần đo 10 phút với một tiến trình đọc (DA1-04). Tuổi khối hiện đạt p95 1,09–1,20 s.
2. **Gọi `reset()` socket khi khối luân phiên lỗi socket/hết giờ.** Chấp nhận, và an toàn hơn plan: tránh nhận nhầm câu trả lời muộn. Mẫu nhanh của vòng đó vẫn giữ (`ok = True`, test B9), lỗi mã Modbus thì không reset (B8). Một lần hết giờ của khối luân phiên vẫn làm vòng đó dài thêm tới `timeout` 1 s, mất khoảng 8 nhịp, giống lỗi ở cụm chính.

## 7. Điều kiện cho GĐ B

- **F3 (X11 chọn R540/R640) không đúng theo số liệu thật** (DA1-01). Luật `base_zero` trong `/scan` (§4.3c) phải sửa theo. Cần kiểm lại F8 (X11 chọn cảm biến đo ĐK) trước khi dùng X11 cho `side_change_s` và `doi_ben_cham`.
- Dữ liệu cần cho GĐ B (`err`, `ki_off`, `kp`, `p_ratio`, `pid_out`, `xbits`, `ybits`, `mbits`, `rev_pulses`, `diameter_mm`) được ghi đủ và đọc lại đúng (W1, C5). Lưu ý độ phân giải khoảng 1,2 s của Y và ĐK (DA1-11).

VERDICT vòng 1: CHANGES_REQUESTED

---

## Vòng 2

- Người kiểm: subagent kiểm toán (ngữ cảnh mới, READ-ONLY). Ngày 09/12/2026.
- Code kiểm: worktree `D:\May_Noi_GIAY_MS2_feat003`, vẫn nền `c311f3f`, chưa commit. 9 file sửa (thêm `README.md` so với vòng 1) và 3 file SQL mới. md5 lúc bắt đầu khớp `dispatch/md5_before_deep_r2.txt`.
- Căn cứ thêm: các dòng 07:10–07:40 trong `history.md`; log `feat003_gd_a_test_r3.log`, `feat003_migration_test_r2.log`.

**Kết luận vòng 2: 0 CRITICAL, 0 HIGH. Ca 16, 17, 18 khớp. Hai bộ test đạt hết (48/48, 21/21).**
- DA1-01 (HIGH) đã sửa đúng. Trên `paper_tension_test` (5 máy, 06:12–07:27) không có mẫu nào vừa đang chạy vừa có R544 ≤ 0: 0/32.802 mẫu trong `samples2` và 0/9.646 mẫu trong `splice_samples`. Vậy luật mới không báo động giả trên MB/MC.
- Còn lại là các điều kiện trước khi nghiệm thu hoặc triển khai, không phải lỗi code: đo 10 phút theo §3.2 (DA1-04), anh xác nhận bỏ giả thiết F3 và vùng cấm `tags.json` (DA1-13), và merge `68f82b0` của FEAT-002 trước khi chạy thật (DA2-03).

### V2.1 Xét lại từng finding vòng 1

| ID | Vòng 1 | Trạng thái vòng 2 | Căn cứ (file:dòng, test) | Có lỗi mới do cách sửa? |
|---|---|---|---|---|
| DA1-01 | HIGH | **Đã sửa đúng** | `analysis.py:141-148`: chỉ xét `base_out` (R544) ≤ 0 khi `is_running`, không còn đọc R640 hay X11. Test D3/D4/D5, D7 (số thật MB: X11 = 1, R640 = 0, R544 = 1015 → không báo), D8. Truy vấn chỉ đọc `paper_tension_test`: 0 mẫu đang chạy có R544 ≤ 0 trên cả 5 máy (`audit_extra_checks_r2.log` X6) | Không. Luật mới **lệch câu chữ plan §4.3(a)**, nhưng có số liệu thật làm căn cứ và đã ghi trong history. Anh cần xác nhận ở Cổng COMMIT. Nhãn `M100 = X11 bên chạy` trong `tags.json` vẫn theo F3/F8, chỉ là nhãn |
| DA1-02 | MEDIUM | **Đã sửa** (còn 1 thiếu sót nhỏ, xem DA2-01) | README §11 dòng 172–199: dừng backend → xem spool → mysqldump → up → check → chạy bản mới. Có thứ tự bắt buộc, cách hoàn nguyên, và cách xử lý khi dừng giữa chừng. Đã đối chiếu số thứ tự lệnh với `run.py` (xem V2.3) | Bước 2 lệch plan §4.1(2): plan đòi "spool rỗng", README ghi "không cần làm rỗng". Kiểm toán **chấp nhận**: spool lưu mẫu thô, `writer.py:121-122` gọi `to_db_row` bản mới lúc đẩy lên, dòng 65331 thành −205 (test C1, W2). Xem DA2-02 |
| DA1-03 | MEDIUM | **Đã xử lý bằng runbook** | README dòng 187–189 ghi: sau `feat003_up` chỉ chạy backend FEAT-003; bản cũ sẽ bị kẹp âm thầm thành 32767; muốn chạy lại bản cũ thì phải `down` trước | Rủi ro vận hành vẫn còn, vì thư mục chính đang chạy FEAT-002 (nay ở `68f82b0`). Xem DA2-03 |
| DA1-04 | MEDIUM | **Phần code đã sửa. Phép đo §3.2 vẫn chưa làm** (chấp nhận có điều kiện) | `machine.py:103-104` đưa `rotate_stats()` vào `/api/health` → `machines.*.read.rotate`. Gọi `stats()` từ luồng khác 3.306 lần trong lúc luồng đọc chạy `tick()` liên tục: 0 lỗi (X1). `sorted(deque)` song song với `append`: 22.290 lần, 0 `RuntimeError` (X5; CPython 3.10 có GIL nên `list(deque)` chạy nguyên khối). `_rot_fails` và `_rot_gaps` không đổi khóa sau khi khởi tạo | Không có lỗi mới. Ghi chú: cửa sổ thống kê là 4.800 khoảng mỗi khối, tức khoảng 1–1,5 giờ chứ không phải 10 phút (DA2-04). Nếu sau này dùng Python free-threaded thì nên thêm khóa. **Tiêu chí ≥ 95 % vòng ≤ 125 ms và tuổi p95 ≤ 1,5 s phải đo thật trước khi nghiệm thu GĐ A** |
| DA1-05 | LOW | **Đã sửa đúng** | `machine.py:206-209`: chặn trùng 10 s theo từng cữ, chặn cả sự kiện lẫn cảnh báo giữ màn hình. Test E11. X4 (thêm): X6 rồi X9 trong 10 s vẫn ra 2 sự kiện, không chặn chéo giữa hai cữ | Không |
| DA1-06 | LOW | **Đã sửa đúng** | `machine.py:67,153,193-199`: `_m0_known` giữ qua lỗi đọc ngắn và bị xoá khi lỗi ≥ 3 lần (vào chế độ offline). Test E12, E4. X2 (thêm): M0 1 → 0 sau 2 lần đọc lỗi → 1 sự kiện. X3: sau ≥ 3 lần lỗi → 0 sự kiện, đúng thiết kế (không sinh sườn giả khi kết nối lại) | Không. `_m0_known` chỉ được luồng đọc ghi. Mốc giờ của sự kiện là lúc đọc lại được, trễ tối đa khoảng 2–3 s, chấp nhận được |
| DA1-07 | LOW | **Đã sửa** | `analysis.py:50-54`: thêm `row.get("run") is not False`. Test D8. Trên dữ liệu thật: 0 mẫu có tốc độ ≥ 20 mà M4 = 0, nên không đổi hành vi hiện tại | Không |
| DA1-08 | LOW | **Đã sửa** | `feat003_check.sql:29,33` dùng `DATA_TYPE = 'smallint' AND COLUMN_TYPE NOT LIKE '%unsigned%'`. M2 cho 12/12 KHOP | Không |
| DA1-09 | LOW | **Chấp nhận có lý do** | Runbook bắt buộc chạy migration trước khi chạy backend FEAT-003. `buffer.py` ngoài `scope_files` và thuộc FEAT-002 | — |
| DA1-10 | LOW | **Đã sửa đúng** | `modbus_client.py:131,232-236`: `_rot_last_ok` không bị xoá khi lỗi, nên khoảng cách đo được tính cả thời gian khối bị lỗi. `_rot_at` vẫn bị xoá khi lỗi, đúng để giá trị cũ bị để NULL | Không |
| DA1-11 | LOW | Chuyển sang GĐ B (chấp nhận) | Đã ghi trong history | — |
| DA1-12 | LOW | Chuyển sang GĐ B/C (chấp nhận) | Đã ghi trong history | — |
| DA1-13 | LOW (thủ tục) | **Còn mở**, chờ anh ở Cổng COMMIT | `tags.json` không đổi so với vòng 1 | — |

### V2.2 Finding mới (vòng 2)

| ID | Mức | file:dòng | Nguyên nhân | Cách sửa cụ thể |
|---|---|---|---|---|
| DA2-01 | LOW | `README.md:194-199` | Phần "dừng giữa chừng" thiếu 2 điểm. (1) Không có trường hợp **dừng ở lệnh 3–10** (INSERT ảnh chụp `_feat003_pre`). Khi đó chạy lại sẽ dừng ở lệnh 2, và README đang dẫn sang "migration đã chạy trước đó → chạy check". Thực ra chưa bảng nào bị đổi, check sẽ ra LECH hoặc thiếu dòng, dễ gây hiểu nhầm. (2) Hướng dẫn "chạy tay các lệnh còn lại" không nhắc chạy lại lệnh 1 `SET SESSION sql_mode = 'STRICT…'`. Phiên mới không ở chế độ strict thì `MODIFY … SMALLINT` có thể kẹp âm thầm (thực tế MariaDB 10.4 mặc định đã strict, nên rủi ro thấp) | Thêm: "Dừng ở lệnh 3–10: chưa đổi bảng nào → `DROP TABLE _feat003_pre` rồi chạy lại cả file". Thêm: "Chạy tay thì chạy lệnh 1 (SET SESSION sql_mode…) trước, trong cùng phiên" |
| DA2-02 | LOW (ghi nhận lệch plan) | `README.md:176-177` | Bước 2 runbook đổi từ "kiểm spool rỗng" (plan §4.1) thành "không cần làm rỗng". Kiểm toán thấy cách làm này đúng về kỹ thuật: dòng bản cũ được `to_db_row` bản mới đổi dấu (C1, W2), cột mới để NULL, `mbits` để NULL. Nhưng đây là lệch plan đã duyệt | Báo anh ở Cổng COMMIT như một chỗ lệch plan có lý do. Không cần sửa code |
| DA2-03 | LOW (triển khai) | Nhánh `feature/FEAT-003-chan-doan-dut-giay` (nền `c311f3f`) | Sau vòng 1, nhánh FEAT-002 có thêm commit `68f82b0`, sửa `buffer.py` và `writer.py` (đổi tên `buffer.json` trùng, lọc sự kiện trùng trong cùng lô khi đẩy lại). Nhánh FEAT-003 chưa có commit này. Hai bên không sửa chung file nào, nên merge dự kiến sạch. Nhưng nếu chạy thật từ worktree FEAT-003 mà chưa merge thì sẽ mất bản sửa FEAT-002. Cách lọc trùng mới (khóa `machine, ts, kind`) không ảnh hưởng `estop`/`drift` | Trước khi chạy migration thật: merge hoặc rebase FEAT-003 lên `68f82b0` (hoặc nhánh mà backend thật chạy), chạy lại 2 bộ test FEAT-003 và test FEAT-002 GĐ1, rồi mới theo runbook §11 |
| DA2-04 | LOW (thông tin) | `modbus_client.py:130`; `README.md:168-169` | `rotate_stats` lấy 4.800 khoảng gần nhất mỗi khối. Mỗi khối được đọc khoảng 1 lần/s, nên cửa sổ là khoảng 1,3 giờ chứ không phải "10 phút" như tiêu chí §3.2. Khoảng cách đầu tiên sau một lần mất PLC lâu cũng bị tính vào (một giá trị rất lớn, `max_s`) | Khi đo nghiệm thu §3.2: đọc `/api/health` khoảng 10 phút sau khi khởi động backend, hoặc ghi rõ cửa sổ trong README. Không bắt buộc sửa code |

### V2.3 README §11 (runbook) và số thứ tự lệnh của `run.py`

- Thứ tự lệnh đúng: dừng backend → xem spool → `mysqldump` 2 bảng → `feat003_up` → `feat003_check` (trước khi mở backend) → chạy backend FEAT-003 rồi kiểm `/api/health` (`db_ready`, `schema_error`). Đường dẫn `mysqldump.exe` có thật trên máy (`C:\laragon\bin\mysql\mysql-8.0.30-winx64\bin\`), cùng kiểu với runbook FEAT-002.
- Số thứ tự lệnh: `run.py` tách `feat003_up.sql` thành **16 lệnh**, theo log thật `audit_up_on_test_r2.log`:
  - [1] SET sql_mode
  - [2] CREATE `_feat003_pre`
  - [3]–[10] 8 lệnh INSERT ảnh chụp
  - [11] ALTER `samples2`, [12] UPDATE, [13] ALTER về SMALLINT
  - [14]–[16] cũng vậy cho `splice_samples`

  README ghi "lệnh 2" và "lệnh 11–16", **khớp**. Thiếu ca lệnh 3–10 (DA2-01).
- "Muốn bỏ hẳn: chạy `feat003_down.sql` (bỏ qua lỗi không có cột) rồi xoá `_feat003_pre`" vẫn dùng được, dù `run.py` dừng ở lỗi đầu tiên. Lý do: trong `down`, các lệnh của `samples2` (1–4) đứng trước các lệnh của `splice_samples` (5–7). Nếu `up` dừng ở 14–16 thì `down` chạy hết phần `samples2` rồi dừng ở lệnh 5 (với lỗi "không có cột"), sau đó xoá `_feat003_pre` bằng tay đúng như README ghi. Nếu `up` dừng ở 11, `down` lỗi ngay ở lệnh 2 và không đụng gì.

### V2.4 Ca 16 / 17 / 18 (chạy lại vòng 2)

| Ca | Kỳ vọng (plan §8) | Kết quả thật vòng 2 | Khớp? |
|---|---|---|---|
| 16 E-stop | M0 1 → 0 khi đang kết nối, lặp lại sau 5 s: 1 cảnh báo serious trực tiếp và **1** sự kiện `estop` (chặn trùng 10 s) | E1: sự kiện lúc `00:01.000` và `00:14.000` (lần lặp sau 5 s bị chặn). E2: note đúng. E3: serious trực tiếp. E4: không sinh sự kiện giả khi kết nối lại. E12 và X2: vẫn có sự kiện khi lỗi đọc ngắn xen giữa. W4: ghi được `kind='estop'` vào DB thử | Có |
| 17 dancer_drift | X6 lên, R500 mẫu trước = 350: 1 warning + 1 sự kiện `drift`. R500 trước = 120: 0 cảnh báo | E5: 1 sự kiện, note "X6 lên, R500 trước = 350". E6: warning giữ màn hình. E7: R500 = 120 → 0. E8: X9 với 2650 → 1. E11: cữ rung → chỉ 1. X4: X6 và X9 độc lập | Có |
| 18 Migration (DB thử) | Sau up: −205, −166, 1500 / −205. Check khớp. Down trả về 65331, 65370, 1500 / 65331 | M3: `[-205, -166, 1500], -205`. M2: 12/12 KHOP. D2: `[65331, 65370, 1500], 65331`. M4/D4: số dòng và CRC32 các cột khác giữ nguyên (38.718 / 9.728 dòng). M5/D3: 14 dòng thật > 32767 đổi đúng và trả về đúng | Có |

### V2.5 Kết quả chạy 2 test (chạy lại thật, 09/12/2026)

- `feat003_gd_a_test.py`: **48/48 ĐẠT**, exit 0. Log: `test_logs/audit_gd_a_test_r2.log`. Có 2 dòng log WARNING `speed_mpm = -5`, `rev_pulses = 70000` "ngoài dải cột – lưu NULL"; đó là đầu ra cố ý của ca C3.
- `feat003_migration_test.py` (chỉ dùng `paper_tension_test`, DB thật chỉ SELECT): **21/21 ĐẠT**, exit 0, khoảng 16 s. DB thử lúc chạy: `samples2` 38.718 dòng, `splice_samples` 9.728 dòng; số giá trị > 32767 là (8, 0, 0, 0) / (6, 0, 0, 0). Log: `test_logs/audit_migration_test_r2.log` và `audit_{up,check,down}_on_test_r2.log`.
  - Script này ghi đè 3 file `feat003_*_on_test.log`. Kiểm toán đã sao lưu trước khi chạy và trả lại bản gốc sau khi chạy (md5 khớp lúc bắt đầu).
- Không có ca hỏng.
- Kiểm thêm bằng script tạm ở scratch (không ghi vào repo). Log: `test_logs/audit_extra_checks_r2.log`, gồm X1 `stats()` song song, X2/X3 E-stop qua lỗi đọc, X4 drift hai cữ, X5 deque song song, X6 R544 ≤ 0 trên dữ liệu thật. Tất cả đạt.
- Độ phủ test: các thiếu sót vòng 1 đã được bổ sung (D7 số thật, E11 cữ rung, E12 lỗi đọc ngắn). Vẫn chưa có ca tự động cho "migration dừng giữa chừng" và "backend bản cũ ghi vào DB đã chuyển". Hai trường hợp này được xử lý bằng runbook, chấp nhận ở mức GĐ A.

### V2.6 Rà lại toàn bộ diff

- Không có hàm `write_*` Modbus nào trong `backend/`. Vẫn 5 lần hỏi mỗi vòng (A4). Địa chỉ đúng bản đồ (R = n, D = 6000+n, X = 1000+n, Y = n, M = 2000+n). `tags.json` không đổi so với vòng 1.
- `ast.parse` toàn bộ `backend/app/*.py`: đạt. `app.api` import được. `/api/tags` liệt kê được khối bit và khối luân phiên. `/api/live` có thêm `xbits`/`ybits`: tối đa 2^36, an toàn với số JS.
- Không thấy lỗi mới ngoài DA2-01…04. Ghi chú nhỏ, không xếp mức: một khối luân phiên bị PLC trả mã lỗi liên tục thì đến lượt nó sẽ luôn bị ép đọc (vì `_rot_at` trống), tức thêm 1 lần hỏi mỗi 4 vòng. Log đọc thử r1/r2 cho thấy cả 5 PLC đều đọc được mọi khối, nên hiện không xảy ra.

### V2.7 Kiểm phạm vi

- File đổi: `README.md`, `backend/app/{analysis,api,machine,modbus_client,models,partitions,tags}.py`, `config/tags.json`, `backend/migrations/feat003_{up,check,down}.sql`. **Tất cả nằm trong `scope_files`.** `config/tags.json` thuộc vùng cấm: xem DA1-13.
- Trước và sau lượt kiểm toán, `git status --porcelain` và md5 các file nguồn của worktree không đổi. `git status` của thư mục chính không đổi trong lượt này. HEAD thư mục chính đã là `68f82b0` từ trước khi kiểm toán chạy test; commit đó do anh tạo lúc 07:21, không phải kiểm toán.

### V2.8 Điều kiện kèm theo (không chặn VERDICT, phải xong trước nghiệm thu hoặc triển khai)

1. Đo §3.2 trong 10 phút khi chỉ một tiến trình đọc PLC: ≥ 95 % vòng ≤ 125 ms, `rotate.*.p95_s` ≤ 1,5 (DA1-04, DA2-04).
2. Anh xác nhận: luật `base_zero` chuyển sang dùng R544 (bỏ F3); quyền sửa `tags.json` (DA1-13); runbook bỏ bước "spool rỗng" (DA2-02).
3. Merge `68f82b0` vào nhánh FEAT-003 và chạy lại test trước khi chạy migration thật (DA2-03).
4. GĐ B: kiểm lại F8 (X11 chọn cảm biến đo ĐK) trên MB/MC trước khi làm `side_change_s` và `doi_ben_cham`. `/scan` dùng cùng luật `base_zero` theo R544.

VERDICT: APPROVED
