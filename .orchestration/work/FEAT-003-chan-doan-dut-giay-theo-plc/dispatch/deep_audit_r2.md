# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CHUYÊN SÂU L2 FEAT-003 GĐ A (vòng 2)

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` · Hồ sơ công việc: `F = D:\May_Noi_GIAY_MS2\.orchestration\work\FEAT-003-chan-doan-dut-giay-theo-plc`

**Code cần kiểm nằm trong worktree riêng** `D:\May_Noi_GIAY_MS2_feat003`, nhánh `feature/FEAT-003-chan-doan-dut-giay`, nền commit `c311f3f`. Thay đổi CHƯA commit: xem `git -C D:/May_Noi_GIAY_MS2_feat003 diff` và 3 file mới `backend/migrations/feat003_{up,check,down}.sql`. (Thư mục chính `D:\May_Noi_GIAY_MS2` là của một phiên khác đang làm FEAT-002 và là thư mục backend thật đang chạy — KHÔNG đụng vào.)

Bạn là thanh tra độc lập, READ-ONLY. Code do Claude Code viết. KHÔNG sửa mã nguồn, KHÔNG `git commit/push/checkout/stash/reset/worktree`, KHÔNG chạy migration lên DB thật (`paper_tension`), KHÔNG restart/deploy, KHÔNG gửi lệnh ghi nào tới PLC (mọi hàm `write_*` của pymodbus đều cấm). File duy nhất được ghi: `F/deep_audit.md` (+ được ghi log chạy test vào `F/test_logs/audit_*.log`).

Phạm vi GĐ A: plan §3 (thu thập: tags.json, tags.py, modbus_client.py), §3.3 (models.py, partitions.schema_ready), §4.1 (migration feat003 + runbook), §4.3(a) + §4.4 (luật/sự kiện trực tiếp 8 Hz trong machine.py / analysis.evaluate), các ca 16, 17, 18 của bảng §8. GĐ B (§4.2 /diagnosis, §4.3 b/c, ca 1–15, 19–20) CHƯA làm — không chấm thiếu các mục đó, nhưng ghi nếu GĐ A làm hỏng điều kiện cho GĐ B.

## Đọc trước
1. `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md`: Vùng cấm, Lệnh kiểm tra, Chuẩn kiểm toán riêng (§7), Rủi ro A (§8).
2. `F/plan.md` (bản 2, anh đã duyệt), `F/task_spec.json`, `F/history.md` (có ghi 2 chỗ code lệch plan §3.2 và lý do — tự đánh giá lệch đó có chấp nhận được không), `F/test_logs/` (log test + script đọc thử PLC).
3. Căn cứ chương trình PLC: `F/evidence/ladder_mnemonic_annotated.txt` (viện dẫn L<dòng> trong plan §2).

## Vòng 2 — trọng tâm
Đọc `F/deep_audit.md` (vòng 1) và các dòng ngày 09/12 07:10–07:40 trong `F/history.md` (Claude đã sửa gì, có số đọc thật PLC kiểm DA1-01).
1. Xét từng finding DA1-01…DA1-13: đã sửa đúng / chưa / chấp nhận có lý do. Kiểm lại cách sửa có tạo lỗi mới không (đặc biệt DA1-06 giữ M0 qua lỗi đọc, DA1-05 chặn trùng drift, DA1-04 rotate_stats gọi từ luồng API trong khi luồng đọc đang ghi).
2. Chạy lại 2 test như vòng 1 (log mới đặt tên `audit_*_r2.log`; nhớ giữ nguyên 3 log `feat003_*_on_test.log` như vòng 1).
3. Xem README §11 (runbook) có đúng thứ tự lệnh, số thứ tự lệnh của `feat003_up.sql` khi dừng giữa chừng khớp `run.py` không.
4. Rà nhanh lại toàn bộ diff một lần nữa cho lỗi mới; không cần lặp lại toàn bộ bảng chuẩn vòng 1 nếu không đổi.
Ghi kết quả thành mục "## Vòng 2" ở CUỐI `F/deep_audit.md` (giữ nguyên nội dung vòng 1; dòng VERDICT cũ của vòng 1 đổi thành `VERDICT vòng 1: CHANGES_REQUESTED` để dòng cuối file là VERDICT vòng 2).

## Việc cần làm (như vòng 1, tham khảo)
1. **Đúng chức năng & plan**: từng mục §3.1–3.3, §4.1, §4.3(a), §4.4 — đạt / không đạt / lệch (file:dòng). Địa chỉ Modbus đúng bản đồ (R = holding n, D = 6000+n, X = coil 1000+n, Y = coil n, M = coil 2000+n). Không tăng số lần hỏi mỗi vòng. Đọc có dấu đúng.
2. **Toàn vẹn dữ liệu & migration** (rủi ro A): `feat003_up/check/down.sql` — có mất/sai dữ liệu đang có không; có bẫy của `backend/migrations/run.py` (tách lệnh theo `;` cuối dòng, bỏ dòng bắt đầu `--`) không; strict mode; bảng phân vùng; chạy lại khi đã chạy một phần; runbook. `to_db_row`/`from_db_row`: dòng cũ trong bộ đệm (spool) của bản trước, giá trị ngoài dải, NULL vs 0 cho bit M.
3. **Golden / test**: chạy lại (được phép, chỉ dùng DB THỬ `paper_tension_test`, không PLC thật):
   - `cd D:/May_Noi_GIAY_MS2_feat003 && PYTHONPATH=backend PYTHONIOENCODING=utf-8 D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe F/test_logs/feat003_gd_a_test.py`
   - `cd D:/May_Noi_GIAY_MS2_feat003 && PYTHONPATH=backend PYTHONIOENCODING=utf-8 D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe F/test_logs/feat003_migration_test.py` (làm mới `paper_tension_test` từ DB thật chỉ bằng SELECT; mất khoảng 1–2 phút)
   Ghi kết quả thật. Đánh giá test có thực sự kiểm đúng ca 16, 17, 18 không, có ca quan trọng bị bỏ sót không (tự thêm kiểm chứng bằng script tạm trong thư mục scratch của bạn nếu cần — không ghi vào repo).
   KHÔNG chạy `feat003_probe_blocks.py` (đọc PLC thật) — đã có log r1, r2; chỉ đọc log.
4. **Đồng thời & bền vững** của luồng đọc 8 Hz: khối luân phiên (ngân sách thời gian, ép đọc, lỗi, NULL khi quá 2 s, reset socket), sườn E-stop/drift sau mất kết nối, chặn trùng 10 s, ảnh hưởng tới sự kiện nối X10 hiện có, an toàn luồng (`live`, `_sticky`).
5. **Tương thích ngược / triển khai**: backend FEAT-003 chạy trên DB chưa chạy `feat003_up` (phải chỉ ghi bộ đệm, không mất dữ liệu); các API/trang hiện có còn chạy (khóa `diameter_mm` chuyển sang khối luân phiên, `/api/tags`, `/api/live`); cảnh báo trực tiếp mới có gây báo động giả trên 5 máy thật không (xem log đọc thử: MB/MC X11 = 1, R640 = 0).

## Đầu ra: `F/deep_audit.md`
- Bảng chuẩn kiểm toán (theo PROJECT.md §7): `Hạng mục | PASS/FAIL | file:dòng`.
- Bảng finding: `ID (DA1-01…) | Mức CRITICAL/HIGH/MEDIUM/LOW | file:dòng | Nguyên nhân | Cách sửa cụ thể`.
- Bảng ca 16/17/18: `Ca | Kỳ vọng (plan §8) | Kết quả thật | Khớp?`.
- Kết quả chạy 2 test (số ca đạt/hỏng, trích dòng hỏng).
- Kiểm phạm vi: file đổi ngoài `scope_files` của `F/task_spec.json`.
- Dòng cuối file: `VERDICT: APPROVED` (0 CRITICAL/HIGH, ca 16–18 khớp) hoặc `VERDICT: CHANGES_REQUESTED`.
