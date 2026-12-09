# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CODE FIX-001-su-kien-va-du-lieu-mo-phong (vòng 3)

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` · Hồ sơ công việc: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-001-su-kien-va-du-lieu-mo-phong`

Bạn là thanh tra độc lập, READ-ONLY. Code do Claude Code viết. KHÔNG sửa file mã nguồn, KHÔNG `git commit/push/checkout/stash/reset`, KHÔNG chạy migration, KHÔNG restart/deploy, KHÔNG POST tới API đang chạy (POST /api/events ghi thật vào DB). File duy nhất được ghi: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-001-su-kien-va-du-lieu-mo-phong\review_report.md`. Thay đổi khác sẽ bị hoàn nguyên và ghi là vi phạm.

## Đọc trước
1. `PROJECT.md` mục 7 "Chuẩn kiểm toán riêng", 9 "Vùng cấm sửa", 3 "Lệnh kiểm tra".
2. Hồ sơ công việc: `plan_addendum.md` (phần bổ sung anh Dũng yêu cầu sau khi duyệt — trọng tâm vòng này), `plan.md` (mục 5 câu hỏi Q1–Q5 đã được anh Dũng duyệt theo đề xuất mặc định: 10 s; cho ghi + gắn "[lúc ghi: mất PLC]"; 30 s / 5 m/phút; không ghi mẫu sim vào DB; xác nhận khi bấm Đứt), `task_spec.json`, `test_logs/` (script `check_fix001.py` và output).
3. Vòng trước: các mục "Vòng 1", "Vòng 2" và "Phản hồi của Coder (Claude) — sau vòng 2" trong `review_report.md`. Xét từng phản hồi: chấp nhận hoặc giữ nguyên, có lý do. Giữ nguyên các mục cũ, chỉ THÊM mục Vòng 3 ở cuối file.

## Phạm vi
Repo `D:\May_Noi_GIAY_MS2`, nhánh `main`, chưa commit: xem `git diff` (working tree so với HEAD).
- `scope_files`: xem `task_spec.json` (đã mở rộng: thêm `modbus_client.py`, `tags.py`, `config.py`, `main.py`, `config/tags.json`, `README.md`, `.env.example`). `config/tags.json` thuộc vùng cấm nhưng anh Dũng đã yêu cầu đổi các khóa nhịp lưu — chỉ kiểm rằng địa chỉ thanh ghi/ngưỡng KHÔNG đổi.
- Thư mục `.orchestration/` là hồ sơ, không phải code.

## Việc cần làm
1. Chấm theo "Chuẩn kiểm toán riêng" (chỉ đọc PLC; số mô phỏng không lẫn vào phân tích; lỗi PLC/DB không làm chết vòng 20 Hz; khi mất PLC vòng không bị chặn liên tục; frontend offline) + đúng chức năng, xử lý lỗi, đồng thời (khóa `_event_lock`, luồng collector), hiệu năng (truy vấn nhãn data trong `GET /api/events` không N+1), an toàn XSS ở frontend, tương thích MySQL/MariaDB 10.4 (truy vấn `_events_data_query` dạng UNION ALL: kiểm EXPLAIN, giới hạn số phần tử UNION với limit=500).
2. Đối chiếu từng acceptance criterion trong `task_spec.json`: đạt / không đạt / không kiểm được.
3. Được chạy lệnh chỉ-đọc: `.venv\Scripts\python.exe -m compileall -q backend\app`, `node --check backend/frontend/app.js`, script `test_logs/check_fix001.py` (chỉ đọc MySQL, có EXPLAIN, phần ghi dùng bộ đệm giả — chạy bằng `PYTHONIOENCODING=utf-8 PYTHONPATH=backend .venv/Scripts/python.exe <đường dẫn>` từ gốc repo), `git diff/log`, GET tới `http://127.0.0.1:8000/api/...` (lưu ý: backend đang chạy PID 103120 là code trước khi bỏ mô phỏng).

## Đầu ra: thêm mục "Vòng 3 — subagent — <ngày giờ>" trong `review_report.md`
- Bảng chuẩn kiểm toán: `Hạng mục | PASS/FAIL | file:dòng`.
- Bảng finding: `ID (R3-01…) | Mức (CRITICAL/HIGH/MEDIUM/LOW) | file:dòng | Nguyên nhân | Cách sửa cụ thể`.
- Bảng acceptance criteria. Kiểm phạm vi git (file ngoài scope, file rác).
- Chỉ APPROVED khi 0 CRITICAL và 0 HIGH.
- Dòng cuối file: `VERDICT: APPROVED` hoặc `VERDICT: CHANGES_REQUESTED`.
