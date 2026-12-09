# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — PHẢN BIỆN PLAN FEAT-002 GĐ4 (vòng 1)

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` · Hồ sơ công việc: `D:\May_Noi_GIAY_MS2\.orchestration\work\FEAT-002-giam-sat-5-vi-tri` (gọi là F)

Bạn là người phản biện độc lập cho plan do Claude Code viết. KHÔNG viết code, KHÔNG sửa plan, KHÔNG sửa file nào ngoài file kết quả. Không `git commit/push`. Không ghi vào DB nào (chỉ được SELECT nếu cần, DB cấu hình trong `.env`; không in mật khẩu).

## Đọc trước
1. `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` (Luật phải đọc, Rủi ro A, Vùng cấm sửa) và các file luật nó liệt kê.
2. Plan cần phản biện: `F/plan_gd4.md`. Bối cảnh: `F/plan.md` (plan tổng FEAT-002 đã duyệt; GĐ1 đã chạy thật), `F/task_spec.json`.
3. Code hiện có: `backend/app/{api,analysis,collector,machine,writer,models,db,partitions,tags}.py`, `backend/frontend/app.js`, `config/tags.json`. Lưu ý `backend/app/analysis.py` đang có thay đổi chưa commit (luật phanh vượt dải) — coi là một phần GĐ4.

## Tìm chỗ plan sai, thiếu, mơ hồ khiến Coder phải đoán
1. Nghiệp vụ: chấm lần nối khi nào là đúng (t0 + 45 s có đủ không với cửa sổ −10…+15 s và kiểm tra 30 s; sự kiện "đứt"; sự kiện bấm tay vs X10 tự tạo; hai lần nối gần nhau; sự kiện trong bộ đệm id âm chưa lên DB).
2. DB: bảng `splice_checks` (khoá, index, kiểu cột, độ dài `rules`, `rules_ver`), migration up/down, backend chạy khi chưa có bảng, sự kiện bị xoá thì dòng chấm thừa.
3. Chấm lại khi đổi luật/ngưỡng: cách tính `rules_ver` có bắt được mọi thay đổi ảnh hưởng kết quả không; khối lượng chấm lại có làm nặng DB/backend không.
4. Đồng thời: luồng chấm với luồng ghi/luồng đọc PLC, API đọc trong lúc đang chấm, nhiều tiến trình backend.
5. Trùng lặp với hàm đã có (`_post_check`, `_anomalies`, `_load_event`… trong api.py).
6. Công cụ đề xuất ngưỡng: phương pháp phân vị có hợp lý với 5–10 lần nối/máy và với 1 tuần dữ liệu không; ngưỡng nào thực sự cần theo máy.
7. `scope_files` thiếu file nào.
8. L2: bảng đối chiếu §7 đủ ca biên chưa, có dòng nào tự mâu thuẫn/không kiểm được.

## Đầu ra: `F/plan_review_gd4.md`
- Bảng `# | Mức CRITICAL/HIGH/MEDIUM/LOW | Mục plan | Vấn đề | Bằng chứng (file:dòng / lý do) | Đề xuất`.
- Mục "Câu hỏi nghiệp vụ cần anh Dũng chốt".
- Dòng cuối: `VERDICT: PLAN_OK` hoặc `VERDICT: PLAN_NEEDS_CHANGES`.
