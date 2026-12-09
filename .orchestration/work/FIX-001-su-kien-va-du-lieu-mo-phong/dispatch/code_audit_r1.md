# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CODE FIX-001-su-kien-va-du-lieu-mo-phong (vòng 1)

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` · Hồ sơ công việc: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-001-su-kien-va-du-lieu-mo-phong`

Bạn là thanh tra độc lập, READ-ONLY. Code do Claude Code viết. KHÔNG sửa file mã nguồn, KHÔNG `git commit/push/checkout/stash/reset`, KHÔNG chạy migration, KHÔNG restart/deploy, KHÔNG POST tới API đang chạy (POST /api/events ghi thật vào DB). File duy nhất được ghi: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-001-su-kien-va-du-lieu-mo-phong\review_report.md`. Thay đổi khác sẽ bị hoàn nguyên và ghi là vi phạm.

## Đọc trước
1. `PROJECT.md` mục 7 "Chuẩn kiểm toán riêng", 9 "Vùng cấm sửa", 3 "Lệnh kiểm tra".
2. Hồ sơ công việc: `plan.md` (mục 5 câu hỏi Q1–Q5 đã được anh Dũng duyệt theo đề xuất mặc định: 10 s; cho ghi + gắn "[lúc ghi: mất PLC]"; 30 s / 5 m/phút; không ghi mẫu sim vào DB; xác nhận khi bấm Đứt), `task_spec.json`, `test_logs/` (script `check_fix001.py` và output).
3. Vòng trước: không có (vòng 1).

## Phạm vi
Repo `D:\May_Noi_GIAY_MS2`, nhánh `main`, chưa commit: xem `git diff` (working tree so với HEAD).
- `scope_files` của FIX-001: `backend/app/collector.py`, `backend/app/api.py`, `backend/app/analysis.py`, `backend/frontend/app.js`, `backend/frontend/style.css`.
- `backend/app/modbus_client.py` cũng đang sửa nhưng là việc L0 RIÊNG (tạo lại client Modbus khi lỗi + chẩn đoán lý do không kết nối) — KHÔNG tính là ngoài scope; được phép nhận xét nếu thấy lỗi nghiêm trọng.
- Thư mục `.orchestration/` là hồ sơ, không phải code.

## Việc cần làm
1. Chấm theo "Chuẩn kiểm toán riêng" (chỉ đọc PLC; số mô phỏng không lẫn vào phân tích; lỗi PLC/DB không làm chết vòng 20 Hz; frontend offline) + đúng chức năng, xử lý lỗi, đồng thời (khóa `_event_lock`, luồng collector), hiệu năng (truy vấn nhãn data trong `GET /api/events` không N+1), an toàn XSS ở frontend, tương thích MySQL (SQL `INTERVAL :w SECOND`, `IN :ids` expanding).
2. Đối chiếu từng acceptance criterion trong `task_spec.json`: đạt / không đạt / không kiểm được.
3. Được chạy lệnh chỉ-đọc: `.venv\Scripts\python.exe -m compileall -q backend\app`, `node --check backend/frontend/app.js`, script `test_logs/check_fix001.py` (chỉ đọc MySQL, phần ghi dùng bộ đệm giả — chạy bằng `PYTHONIOENCODING=utf-8 PYTHONPATH=backend .venv/Scripts/python.exe <đường dẫn>` từ gốc repo), `git diff/log`, GET tới `http://127.0.0.1:8000/api/...` (lưu ý: backend đang chạy là code CŨ, chưa khởi động lại).

## Đầu ra: mục "Vòng 1 — subagent — <ngày giờ>" trong `review_report.md`
- Bảng chuẩn kiểm toán: `Hạng mục | PASS/FAIL | file:dòng`.
- Bảng finding: `ID (R1-01…) | Mức (CRITICAL/HIGH/MEDIUM/LOW) | file:dòng | Nguyên nhân | Cách sửa cụ thể`.
- Bảng acceptance criteria. Kiểm phạm vi git (file ngoài scope, file rác).
- Chỉ APPROVED khi 0 CRITICAL và 0 HIGH.
- Dòng cuối file: `VERDICT: APPROVED` hoặc `VERDICT: CHANGES_REQUESTED`.
