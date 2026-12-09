# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CHUYÊN SÂU L2 FEAT-002-giam-sat-5-vi-tri (GĐ1) — vòng 2

Dự án: `D:/May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:/May_Noi_GIAY_MS2/.orchestration/PROJECT.md` · Hồ sơ công việc: `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-002-giam-sat-5-vi-tri`

Chạy SAU khi kiểm toán thường đã APPROVED. Đây là cổng cuối trước khi anh Dũng commit. READ-ONLY: chỉ ghi `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-002-giam-sat-5-vi-tri/deep_audit_r2.md` (file mới; KHÔNG sửa deep_audit.md của vòng 1).

## Đọc trước
`D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-002-giam-sat-5-vi-tri/plan.md` (đặc biệt **bảng số liệu đối chiếu** anh Dũng đã xác nhận), `task_spec.json`, `review_report.md`, `test_logs/`, `D:/May_Noi_GIAY_MS2/.orchestration/PROJECT.md` mục Rủi ro A.

## Chỉ tập trung 5 việc
1. **Số liệu**: tự tính tay từng dòng bảng đối chiếu theo công thức trong code (mọi nơi tính: backend, frontend preview, báo cáo). Bảng `Dòng | Kỳ vọng | Code tính ra | Khớp?`. Kiểm làm tròn, đơn vị, chia 0, số âm, ranh giới ngày/tháng/kỳ.
2. **Golden test**: có test chạy đúng các dòng của bảng chưa; chạy và ghi kết quả thật.
3. **Dữ liệu cũ & migration**: có làm mất/sai dữ liệu đang có; migration đã chạy có bị sửa; seed chạy lại được.
4. **Phân quyền & cách ly dữ liệu**: ai xem/sửa/duyệt được; dữ liệu đơn vị này có lộ sang đơn vị khác không.
5. **Đồng thời & bất biến**: 2 người thao tác cùng lúc; sửa sau khi đã duyệt/chốt; hủy duyệt hoàn nguyên đúng không.

## Đầu ra: `deep_audit_r2.md`
Mỗi finding có mức, `file:dòng`, cách sửa. Dòng cuối: `VERDICT: APPROVED` (0 CRITICAL/HIGH, bảng đối chiếu khớp 100%) hoặc `VERDICT: CHANGES_REQUESTED`.

## Phạm vi vòng 2: GĐ1 của plan (§6 dòng 1)
- Diff so với commit `4508cd3`: `git diff 4508cd3 -- backend config .env.example README.md` + file mới chưa track `backend/app/{machine,writer,partitions}.py`, `backend/migrations/*`.
- Vòng 1 ở `deep_audit.md` (chỉ đọc, KHÔNG sửa file đó). Xác minh từng finding vòng 1 đã xử lý đúng hay chưa (bảng `Finding | Trạng thái | Bằng chứng`), rồi tìm lỗi mới do phần sửa gây ra. L9 (kiểu brake_a) và L10 (chữ trên giao diện) được để lại có chủ ý cho anh Dũng/GĐ2 — chỉ xác nhận chúng được ghi nhận, không tính là lỗi chặn.
- Bảng đối chiếu plan.md §7: GĐ1 gồm #1, #5–#11 (#2–#4 thuộc GĐ3).
- Test đã chạy (log trong `test_logs/`): `feat002_gd1_test_r3.log` (23/23), `feat002_migration_test_r4.log` (17/17, chạy THẬT trên DB thử `paper_tension_test`, M7 so tuyệt đối 51 sự kiện với bản chụp `test_logs/baseline_all/` từ backend cũ).
- Được chạy lại: `PYTHONPATH=backend .venv/Scripts/python.exe <test_logs>/feat002_gd1_test.py` và `.../feat002_migration_test.py` (script tự xoá/tạo lại `paper_tension_test`, chỉ SELECT trên `paper_tension`). Mỗi lượt chạy migration test mất khoảng 1–2 phút.
- CẤM: đọc/ghi Modbus PLC thật, ghi DB thật `paper_tension`, khởi động/dừng backend cổng 8000, sửa file mã nguồn/test/plan.
- "Cách ly dữ liệu" = giữa 5 máy. "Đồng thời" = 5 luồng đọc + 1 luồng ghi + luồng phân vùng + request API; tắt backend giữa chừng; DB mất giữa lô; đồng hồ lùi.
