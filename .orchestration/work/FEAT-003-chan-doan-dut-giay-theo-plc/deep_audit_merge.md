# Kiểm toán chuyên sâu L2: gộp `origin/main` vào FEAT-003 (vòng 1)

- Worktree `D:\May_Noi_GIAY_MS2_feat003`, nhánh `feature/FEAT-003-chan-doan-dut-giay`, HEAD `3d0a071`,
  MERGE_HEAD = origin/main `0302df2`, merge-base `c311f3f`. Đang ở giữa `git merge --no-commit`.
- Kiểm toán chỉ đọc. `git status --porcelain` và md5 của `backend/app/*.py`, `config/tags.json`, `README.md`,
  `backend/frontend/*` giống hệt trước và sau khi kiểm toán. Chỉ ghi file này và `test_logs/audit_merge_*_r1.log`
  (script tạm nằm trong scratchpad của subagent). DB `paper_tension`: chỉ chạy SELECT.

## Kết luận

Gộp đúng 4 hướng anh Dũng đã duyệt. Không thấy lỗi ngầm trong code: chữ ký hàm khớp, chỉ còn một `RULES_VER`,
`checks.code_signature`/`rules_ver` băm đúng, ngưỡng được áp đúng thứ tự. Chấm lại trên dữ liệu thật cho ra
**đúng kết quả** của Claude. 10 lần nối đổi kết luận đều do luật FEAT-003 (brake_floor/brake_cap) và việc bỏ
pid_reset cũ, không do lỗi gộp. Trên cùng mẫu thật, các luật cửa sổ của bản gộp và bản FEAT-003 cho kết quả
**giống hệt** nhau.
Có 1 MEDIUM (runbook sao lưu của README §11 chưa theo bản sửa của main), các mục còn lại là LOW hoặc INFO.
Không có CRITICAL/HIGH.

## Bảng từng chỗ gộp

| # | Chỗ gộp | Kết quả | Ghi chú |
|---|---|---|---|
| 1 | `analysis.py`: `RULES_VER` | ĐÚNG | Chỉ còn 1 định nghĩa, `g6.0` (dòng 68), đặt trước chỗ dùng trong `diagnose`. Đã bỏ `"F3"`. |
| 2 | `brake_out_of_range` (hướng 4) | ĐÚNG | `val < 0 or val > MAX` (dòng 78–79): bắt cả số âm. Phanh A −205 → `brake_range_A` serious, kiểm cả `evaluate` lẫn `detect_anomalies`. |
| 3 | `evaluate` (live) | ĐÚNG | Giữ `brake_range_A/B` của main. Luật bão hoà chỉ xét phanh A và bỏ giá trị ngoài dải. Giữ estop/base_zero/dancer_mode của FEAT-003. `is_running` dùng `brake_base_speed`. |
| 4 | `detect_anomalies`: phanh B (hướng 1) | ĐÚNG | Phanh B chỉ còn luật vượt dải (dòng 310–311). Đã bỏ khỏi luật kẹp lâu, bão hoà và nhảy bậc. Test: phanh B 8100 kéo dài không báo `brake_sat_B`/`brake_clamp_long_B`. |
| 5 | `detect_anomalies`: "đang chạy" (hướng 2) | ĐÚNG | `running = pp and running_w(r) and running_w(pp)` kết hợp cổng Δt ≤ 1,2 s của FIX-002 với M4 của FEAT-003. `running_w` dùng `brake_base_speed` (MB/MC = 15). `torque_jump` vẫn giữ cổng `running` của FIX-002. `speed_limit_zero` vẫn theo `ao_zero_speed` và cữ trái. |
| 6 | `detect_anomalies`: pid_reset (hướng 3) | ĐÚNG | Đã bỏ luật cũ (PID > 400 → < 100). `window_rules(..., pid_check=machine in PROGRAM_VERIFIED)`. `_entries(rows, passes, thr)` lấy dải theo `pid_band(thr)` = `pid_rst_lo/hi`. Đã bỏ hằng `BAND_LO/HI` và `PID_RST_HOLD_S`, không nơi nào còn tham chiếu. |
| 7 | `diagnose.band_entries` | ĐÚNG | Dùng `pid_band(thr)`. Test: GM (2000–2500) = 2, SC (1500–2000) = 0 trên cùng chuỗi. |
| 8 | `api.py` | ĐÚNG | Giữ đủ GĐ4 của main (splice-checks, marks, `event_report`, `_window_rows(db_only)`, `_load_event(db_only)`, health `checks`). Giữ đủ FEAT-003 (`_thr` + `MACHINE_THRESHOLDS`, `PACKED_KEYS`, bit_blocks/rotate trong /tags, `/diagnosis`, `/scan`, `_anomalies(machine=)` lọc mức info). Phần của FEAT-003 bị thay chỉ là chữ ký cũ của `_window_rows`/`_load_event`, đã được bản main bao trọn (vẫn trả `(rows, source)`). |
| 9 | `tags.py` | ĐÚNG | `DEFAULT_THRESHOLDS` có đủ 4 khoá FIX-002 (= SC) và các khoá FEAT-003. Đã bỏ `run_speed_min`. Có `MACHINE_THRESHOLDS`. |
| 10 | Thứ tự đè ngưỡng | ĐÚNG | DEFAULT → tags.json chung → MACHINE_THRESHOLDS → tags.json theo máy (tags.py dòng 255, 282–283). Số thực tế: GM 2000/2500/5/20 (sàn 70, trần 2000), MB 1800/2000/10/15 (sàn 20, trần 2000), MC 1500/2000/10/15 (trần 2000), SB = SC mặc định. |
| 11 | `config/tags.json` (Git tự gộp) | ĐÚNG, có 1 LOW | Có profile FEAT-003 (int16, bit_blocks, rotate) và ngưỡng theo máy của FIX-002. Còn khoá thừa `run_speed_min` (DM1-02). |
| 12 | `checks.py` (từ main, không đổi) | ĐÚNG | `code_signature` gọi đủ 9 hàm api (đều có). `_consts(analysis)` không còn hằng thừa. `rules_ver` các máy: `g6.0-…`, SB = SC (cùng ngưỡng), GM/MB/MC/SC khác nhau. |
| 13 | `models.py`, `collector.py`, `writer.py`, `buffer.py`, `main.py` (Git tự gộp) | ĐÚNG | models: cột FEAT-003, `_signed16` và `splice_checks/marks` của main. collector: thêm `SpliceChecker`. writer/buffer/main giống main (FEAT-003 không sửa các file này). `machine.py`, `modbus_client.py`, `partitions.py` giống FEAT-003. |
| 14 | Frontend (bản main) | ĐÚNG, có 1 LOW | FEAT-003 chưa sửa frontend (GĐ C). Số âm được ghim ở mép và tô "ngoài dải". Thiếu nhãn cho luật mới (DM1-03). |
| 15 | `README.md` | Giữ đủ cả hai bên, có 1 MEDIUM | Có §10.1 GĐ4, §10 sao lưu bản XAMPP, dòng `Y → coil`, §11 FEAT-003. Lệnh sao lưu ở §11 chưa sửa theo main (DM1-01). |

## Kết quả test (chạy lại)

Lệnh: `PYTHONPATH=backend PYTHONIOENCODING=utf-8 D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe <test>`, chạy trong `D:/May_Noi_GIAY_MS2_feat003`.

| Test | Log | Kết quả |
|---|---|---|
| `feat003_gd_a_test.py` | `test_logs/audit_merge_gd_a_r1.log` | ĐẠT, 0 ca hỏng. Giống log của Claude, chỉ lệch jitter thời gian ở B13. |
| `feat003_gd_b_test.py` | `test_logs/audit_merge_gd_b_r1.log` | ĐẠT, 0 ca hỏng. Giống hệt log của Claude. |
| `fix002_rules_test.py` | `test_logs/audit_merge_fix002_r1.log` | 38 đạt, 8 lỗi. Giống hệt `fix002_rules_test_merge.log`. Cả 8 lỗi đều do thay đổi có chủ đích: (1) `RULES_VER = g5.0` (nay g6.0); (2–8) 7 ca chờ luật pid_reset **cũ** báo (SC 1990→2005 và mức warning, GM vào 1500–2000, MB qua 1500, GM tụt sau 2 s, MB tốc độ 16, cặp mẫu cách 1,16 s). Test gọi `detect_anomalies` không truyền `machine` và mẫu không có err/ki_off, nên luật mới không xét. Các ca về brake_base_speed (brake_jump/torque_jump MB 16 ≥ 15, SC 18 < 20), ao_zero_speed và idle đều ĐẠT. |
| Test bổ sung của kiểm toán (dữ liệu dựng) | `test_logs/audit_merge_extra_r1.log` | 0 lỗi, 20 ca: pid_reset mới theo dải `pid_rst_lo/hi`; MB/non-SC không xét pid_reset (`skipped = plc_program_unverified`); brake_floor theo brake_base_speed (MB 16 có báo, MB 14 và SC 16 không báo); số âm → `brake_range_A/B`; 1 mẫu âm với R554 dương → chỉ `brake_range_A`, không `neg_cmd` (DB1-05); brake_jump không lấy mẫu âm làm mốc; diagnose `band_entries` theo máy; `rules_ver`/`code_signature`. |
| Chấm lại trên DB thật | `test_logs/audit_merge_realdata_r1.log` | Xem mục dưới. |

`feat003_api_test.py` không chạy, đúng như đề bài yêu cầu.

## Phép so trên dữ liệu thật (focus 3 và 5)

1. Chạy lại `merge_grade_all.py` (chỉ SELECT) với code main (`git archive origin/main`) và code gộp. Lúc chạy
   DB có 413 sự kiện (thêm #442–445 sau lúc Claude chạy). Trên 409 sự kiện chung, kết quả **trùng 100 %** với
   `merge_grade_main.json` / `merge_grade_merged.json` (0 khác biệt ở cả hai bên). 4 sự kiện mới đều `normal` ở
   cả hai bản.
2. 10 lần nối đổi kết luận:
   - #191, #197, #215, #246 (SC), #361, #382, #411 (GM): normal → warning do `brake_floor`.
   - #270 (SC): normal → warning do `brake_cap`.
   - #108 (GM), #435 (MC): warning → normal do bỏ `pid_reset` cũ (luật mới chỉ xét SC).

   Không lần nào đổi sang `abnormal`. Số `brake_range_A:serious` vẫn là 6 ở cả hai bản.
3. Đối chiếu riêng với bản FEAT-003 (HEAD) trên cùng mẫu thật và cùng ngưỡng gộp (`cmp_head`, 413 sự kiện nối):
   brake_floor/brake_cap/neg_cmd/pid_reset **khác 0**. Vậy 8 lần đổi sang warning đúng là luật FEAT-003 nguyên
   bản, không phải do gộp. Khác biệt duy nhất so với HEAD đều là hướng đã duyệt hoặc luật của main:
   - thêm `brake_range_A` (7, gồm cả #446 mới);
   - bớt `brake_jump` ×2, `speed_limit_zero` ×1, `torque_jump` ×1, do các cổng Δt/ao_zero_speed/running của FIX-002.
4. Giá trị âm sau `feat003_up`: `models.from_db_row` (FEAT-003) đã đổi `v > 32767 → v − 65536` ngay khi đọc, kể
   cả với bảng chưa migration. Vì vậy lần chấm bằng code gộp ở trên **chính là** ước lượng sau migration (các cột
   đã có dấu thì `_signed16` không đổi gì). Kết quả:
   - Có 6 sự kiện có phanh A âm (#49, 52, 323, 327, 350, mới thêm #446), 42 mẫu. Main đã xếp tất cả `abnormal`
     qua `brake_range_A` (65331 > 4096). Bản gộp cũng xếp `abnormal` (−205 < 0) và thêm `neg_cmd:warning`.
     **Không lần nối nào chuyển sang bất thường vì đổi dấu.**
   - Không có mẫu phanh A âm đơn lẻ nào kèm R554 dương. Trường hợp DB1-05 hiện chưa xảy ra trên dữ liệu thật.

## Finding

| ID | Mức | Vị trí | Mô tả | Cách sửa |
|---|---|---|---|---|
| DM1-01 | MEDIUM | `README.md` §11, runbook bước 3 (khoảng dòng 205) | Lệnh sao lưu trước `feat003_up` vẫn dùng `C:\laragon\...\mysqldump.exe -u <user> --column-statistics=0`. Main đã sửa §10 thành MariaDB XAMPP (`C:\xampp\mysql\bin\mysqldump.exe -u song2_user --no-tablespaces`, kèm kiểm file khác 0 byte). Trong main còn file `backup_feat002.sql` 0 byte, đúng là hậu quả của lệnh cũ. Làm theo §11 dễ ra bản sao lưu rỗng trước một migration có UPDATE dữ liệu (rủi ro A). | Sửa bước 3 của §11 theo mẫu §10: `& "C:\xampp\mysql\bin\mysqldump.exe" -u song2_user -p --no-tablespaces --result-file=backup_feat003.sql paper_tension samples2 splice_samples`, thêm `Get-Item backup_feat003.sql \| Select-Object Name, Length` và ghi rõ "file > 0 byte mới chạy bước 4". |
| DM1-02 | LOW | `config/tags.json` dòng 16 | `"run_speed_min": 20` trong ngưỡng chung đã thành khoá thừa vì code chỉ đọc `brake_base_speed`. Người sửa cấu hình dễ tưởng khoá này còn tác dụng, và nó vẫn bị băm vào `rules_ver`. | Xoá khoá này khỏi tags.json (rules_ver đổi một lần, kiểu gì cũng chấm lại vì g6.0). |
| DM1-03 | LOW | `backend/frontend/app.js` dòng 253–267 (`RULE_KEY`), 709–727 (`RULE_LABEL`) | Tab Bất thường và tab chấm GĐ4 (main) chưa có nhãn cho `brake_floor`, `brake_cap`, `neg_cmd`, nên hiện mã thô. Điểm đánh dấu của các luật này rơi vào đường `dancer_pos` (mặc định). Nhãn `pid_reset` "PID tụt ngoài lúc nối" không còn đúng nghĩa luật mới (R528 lệch giá trị tính theo ladder). Hiện có 8 lần nối chuyển sang warning vì brake_floor/brake_cap. | Thêm nhãn và `RULE_KEY` (`brake_floor`/`brake_cap`/`neg_cmd` → `out_vl` hoặc `brake_a`), sửa nhãn `pid_reset`. Có thể để sang GĐ C nhưng nên ghi vào plan. |
| DM1-04 | LOW | `.orchestration/work/FIX-002-luat-cham-theo-tung-may/test_logs/fix002_rules_test.py` dòng 67, 83–123 | Test FIX-002 đỏ 8 ca, đều vì luật đã thay có chủ đích. Để nguyên thì lần chạy hồi quy sau không còn phân biệt được đỏ thật với đỏ cũ. | Cập nhật kỳ vọng: RULES_VER g6.0; pid_reset cũ không còn báo. Hoặc chuyển các ca đó sang luật mới (truyền `machine="SC"` + err/ki_off), hoặc ghi chú "đã thay bởi FEAT-003" và bỏ khỏi bộ đỏ. |
| DM1-05 | LOW | `test_logs/merge_compare_main_vs_merged.log` | Cột lost/gained in ra tập **ký tự** (vd `['_', 'd', 'e', 'i', 'p', …]`) do script so lấy `set()` của chuỗi. Script so cũng không được lưu trong `test_logs/`. Danh sách lần nối đổi kết luận vẫn đúng, nhưng không đọc được luật nào thêm hay bớt. | Lưu script so vào `test_logs/` và sửa (so theo `an`, như `audit_merge_realdata_r1.log`). |
| DM1-06 | INFO | `analysis.py` dòng 155–159, 310–316 và 556–578 | Cùng một mẫu phanh A âm sinh **hai** điểm: `brake_range_A` serious (main, hướng 1 và 4) và `neg_cmd` warning (FEAT-003, coi là khe kẹp ĐK 200–250 mm của ladder). Hướng này đã được duyệt và kết luận chấm không đổi (5 lần nối đã `abnormal` sẵn trong main), nhưng `n_warning` tăng và hai luật có hai cách hiểu khác nhau về cùng một hiện tượng. | Chờ anh Dũng quyết sau: hoặc bỏ `neg_cmd` khi đã có `brake_range_A`, hoặc hạ `brake_range_A` khi ĐK nằm trong khe 200–250. Không chặn gộp. |
| DM1-07 | INFO | index git | 4 file xung đột (`README.md`, `analysis.py`, `api.py`, `tags.py`) vẫn ở trạng thái `UU`. File làm việc đã hết dấu xung đột (`<<<<<<<`/`=======`/`>>>>>>>`: 0). | Anh Dũng `git add` 4 file trước khi commit merge. |
| DM1-08 | INFO | `analysis.PROGRAM_VERIFIED = ("SC",)` | Dải `pid_rst_lo/hi` theo máy (GM 2000–2500, MB 1800–2000) hiện chỉ dùng cho `diagnose.band_entries`. Luật pid_reset chỉ chạy ở SC, nơi dải bằng mặc định 1500–2000. Đúng hướng đã duyệt, chỉ ghi lại để rõ. | Không cần sửa. |

VERDICT: APPROVED
