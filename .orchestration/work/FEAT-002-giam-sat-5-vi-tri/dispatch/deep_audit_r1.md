# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CHUYÊN SÂU L2 FEAT-002-giam-sat-5-vi-tri (GĐ1)

Dự án: `D:/May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:/May_Noi_GIAY_MS2/.orchestration/PROJECT.md` · Hồ sơ công việc: `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-002-giam-sat-5-vi-tri`

Chạy SAU khi kiểm toán thường đã APPROVED. Đây là cổng cuối trước khi anh Dũng commit. READ-ONLY: chỉ ghi `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-002-giam-sat-5-vi-tri/deep_audit.md`.

## Đọc trước
`D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-002-giam-sat-5-vi-tri/plan.md` (đặc biệt **bảng số liệu đối chiếu** anh Dũng đã xác nhận), `task_spec.json`, `review_report.md`, `test_logs/`, `D:/May_Noi_GIAY_MS2/.orchestration/PROJECT.md` mục Rủi ro A.

## Chỉ tập trung 5 việc
1. **Số liệu**: tự tính tay từng dòng bảng đối chiếu theo công thức trong code (mọi nơi tính: backend, frontend preview, báo cáo). Bảng `Dòng | Kỳ vọng | Code tính ra | Khớp?`. Kiểm làm tròn, đơn vị, chia 0, số âm, ranh giới ngày/tháng/kỳ.
2. **Golden test**: có test chạy đúng các dòng của bảng chưa; chạy và ghi kết quả thật.
3. **Dữ liệu cũ & migration**: có làm mất/sai dữ liệu đang có; migration đã chạy có bị sửa; seed chạy lại được.
4. **Phân quyền & cách ly dữ liệu**: ai xem/sửa/duyệt được; dữ liệu đơn vị này có lộ sang đơn vị khác không.
5. **Đồng thời & bất biến**: 2 người thao tác cùng lúc; sửa sau khi đã duyệt/chốt; hủy duyệt hoàn nguyên đúng không.

## Đầu ra
Mỗi finding có mức, `file:dòng`, cách sửa. Dòng cuối: `VERDICT: APPROVED` (0 CRITICAL/HIGH, bảng đối chiếu khớp 100%) hoặc `VERDICT: CHANGES_REQUESTED`.

## Phạm vi vòng này: GĐ1 của plan (§6 dòng 1)
- Diff so với commit `4508cd3` trên nhánh `feature/FEAT-002-giam-sat-5-vi-tri`: `git diff 4508cd3 -- backend config .env.example README.md` + các file mới chưa track `backend/app/{machine,writer,partitions}.py`, `backend/migrations/*`.
- Chưa có `review_report.md` (L2 này chạy kiểm toán chuyên sâu trực tiếp) — bỏ qua yêu cầu đó.
- Bảng đối chiếu: plan.md §7. GĐ1 gồm các ca #1, #5, #6, #7, #8, #9, #10, #11. Ca #2, #3, #4 (tổng hợp 1 phút, rút gọn) thuộc GĐ3, không chấm ở vòng này.
- Bằng chứng test: `test_logs/feat002_gd1_test.py` (đã chạy, log `feat002_gd1_test_r1.log`). `test_logs/feat002_migration_test.py` CHƯA chạy được vì user DB chưa có quyền trên `paper_tension_test` — hãy đọc kỹ SQL `backend/migrations/feat002_up.sql` / `feat002_down.sql` và script test đó bằng mắt (MariaDB 10.4.32): cú pháp, ROW_NUMBER, INTERVAL MICROSECOND trên DATETIME, `CREATE TABLE ... LIKE` bảng phân vùng rồi `REMOVE PARTITIONING`, strict mode với ROUND(float) vào SMALLINT UNSIGNED, thứ tự lệnh DDL không giao dịch.
- Được chạy: `PYTHONPATH=backend .venv/Scripts/python.exe .orchestration/work/FEAT-002-giam-sat-5-vi-tri/test_logs/feat002_gd1_test.py` (không đụng DB/PLC thật), và SELECT chỉ đọc trên DB `paper_tension` nếu cần số liệu.
- CẤM: đọc/ghi Modbus PLC thật, ghi DB thật, chạy migration, khởi động/dừng backend đang chạy ở cổng 8000, sửa file mã nguồn.
- "Phân quyền & cách ly dữ liệu" ở dự án này = cách ly giữa 5 máy: dữ liệu/sự kiện/ngưỡng máy này có lẫn sang máy khác không (API, luồng ghi, bộ đệm, phân tích).
- "Đồng thời" = 5 luồng đọc + 1 luồng ghi + luồng phân vùng + request API đồng thời; tắt backend giữa chừng; DB mất giữa lô; đồng hồ lùi.
