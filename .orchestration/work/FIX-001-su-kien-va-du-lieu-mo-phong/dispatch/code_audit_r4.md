# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CODE FIX-001-su-kien-va-du-lieu-mo-phong (vòng 4)

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` · Hồ sơ công việc: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-001-su-kien-va-du-lieu-mo-phong`

Bạn là thanh tra độc lập, READ-ONLY. Code do Claude Code viết. KHÔNG sửa file mã nguồn, KHÔNG `git commit/push/checkout/stash/reset`, KHÔNG chạy migration, KHÔNG restart/deploy, KHÔNG POST tới API đang chạy (POST /api/events ghi thật vào DB), KHÔNG ghi Modbus. File duy nhất được ghi: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-001-su-kien-va-du-lieu-mo-phong\review_report.md`. Thay đổi khác sẽ bị hoàn nguyên và ghi là vi phạm.

Vòng 4 do anh Dũng cho phép thêm (đã quá giới hạn 3 vòng).

## Đọc trước
1. `PROJECT.md` mục 7 "Chuẩn kiểm toán riêng", 9 "Vùng cấm sửa", 3 "Lệnh kiểm tra".
2. Hồ sơ công việc: `plan.md`, `plan_addendum.md`, `task_spec.json` (2 tiêu chí cuối mới thêm), `test_logs/check_fix001.py` và `test_logs/check_fix001.r3fix.out.txt`.
3. Bản đồ PLC để đối chiếu công thức quy đổi: `docs/plc-map.md` mục 3 "Ngõ ra analog".
4. Vòng trước: toàn bộ `review_report.md`, đặc biệt "Vòng 3" và "Phản hồi của Coder (Claude) — sau vòng 3". Xét từng phản hồi: chấp nhận hoặc giữ nguyên, có lý do. Giữ nguyên các mục cũ, chỉ THÊM mục Vòng 4 ở cuối file.

## Phạm vi
Repo `D:\May_Noi_GIAY_MS2`, nhánh `main`, chưa commit: xem `git diff` (working tree so với HEAD). `scope_files` = `files_in_scope` trong `task_spec.json`. `config/tags.json` thuộc vùng cấm nhưng anh Dũng đã yêu cầu đổi các khóa nhịp lưu — chỉ kiểm rằng địa chỉ thanh ghi/ngưỡng KHÔNG đổi. Thư mục `.orchestration/`, `.gstack/` là hồ sơ, không phải code.

## Việc cần làm
1. Kiểm lại các sửa R3-01…R3-04 (đúng, không gây lỗi mới; biên: mẫu đúng mốc 30 s, sự kiện vừa xảy ra, chỉ 1 mẫu, nhịp burst 1 s, `collector = None`).
2. Kiểm phần hiển thị analog mới: công thức V = count/8191×10, %, Nm động cơ = count/8191×40, Nm tại xe con ×9,73×0,95, rpm = count/8191×1500 khớp `docs/plc-map.md`; xử lý null khi mất PLC; tô đỏ ngoài dải; không XSS (chỉ chèn số đã định dạng); biểu đồ đánh dấu bất thường vẫn đúng trục V.
3. Chấm lại toàn bộ "Chuẩn kiểm toán riêng" + đối chiếu từng tiêu chí nghiệm thu: đạt / không đạt / không kiểm được.
4. Được chạy lệnh chỉ-đọc: `.venv\Scripts\python.exe -m compileall -q backend\app`, `node --check backend/frontend/app.js`, script `test_logs/check_fix001.py` (chạy từ gốc repo: `PYTHONIOENCODING=utf-8 PYTHONPATH=backend .venv/Scripts/python.exe <đường dẫn>`), `git diff/log`, GET tới `http://127.0.0.1:8000/` và `/api/...` (backend đang chạy là bản code TRƯỚC các sửa Python của vòng này; frontend tĩnh đọc từ đĩa nên là bản mới).

## Đầu ra: thêm mục "Vòng 4 — subagent — <ngày giờ>" trong `review_report.md`
- Bảng chuẩn kiểm toán: `Hạng mục | PASS/FAIL | file:dòng`.
- Bảng finding: `ID (R4-01…) | Mức (CRITICAL/HIGH/MEDIUM/LOW) | file:dòng | Nguyên nhân | Cách sửa cụ thể`.
- Bảng acceptance criteria. Kiểm phạm vi git (file ngoài scope, file rác).
- Chỉ APPROVED khi 0 CRITICAL và 0 HIGH.
- Dòng cuối file: `VERDICT: APPROVED` hoặc `VERDICT: CHANGES_REQUESTED`.
