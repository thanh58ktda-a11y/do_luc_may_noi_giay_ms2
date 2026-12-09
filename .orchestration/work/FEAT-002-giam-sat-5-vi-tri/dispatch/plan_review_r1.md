# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — PHẢN BIỆN PLAN FEAT-002-giam-sat-5-vi-tri (vòng 1)

Dự án: `D:/May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:/May_Noi_GIAY_MS2/.orchestration/PROJECT.md` · Hồ sơ công việc: `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-002-giam-sat-5-vi-tri`

Bạn là người phản biện độc lập cho plan do Claude Code viết. KHÔNG viết code, KHÔNG sửa plan, KHÔNG sửa file nào ngoài file kết quả. Không `git commit/push`.

## Đọc trước
1. `D:/May_Noi_GIAY_MS2/.orchestration/PROJECT.md` (đặc biệt: Luật phải đọc, Chuẩn plan riêng, Rủi ro A, Vùng cấm sửa) và các file luật nó liệt kê.
2. `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-002-giam-sat-5-vi-tri/plan.md`, `api_spec.md` (nếu có), `task_spec.json`.
3. Code hiện có liên quan trong các repo của dự án.

## Tìm chỗ plan sai, thiếu, mơ hồ khiến Coder phải đoán
1. Nghiệp vụ thực tế: ai thao tác, khi nào, trường hợp biên.
2. Dữ liệu/DB: khóa ngoại, unique, index, xóa mềm, migration có mất dữ liệu không, seed chạy lại được không.
3. API/hợp đồng: trường bất biến, validate, mã lỗi.
4. Đồng thời, duyệt/hủy duyệt 2 chiều, bất biến sau khi chốt, xung đột với module khác.
5. Phân quyền và cách ly dữ liệu.
6. Trùng lặp với hàm/module đã có.
7. `scope_files` có thiếu file bắt buộc phải sửa không.
8. Nếu là L2: bảng số liệu đối chiếu đủ ca biên chưa, có dòng nào tự mâu thuẫn không.

## Đầu ra: `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-002-giam-sat-5-vi-tri/plan_review.md`
- Bảng `# | Mức CRITICAL/HIGH/MEDIUM/LOW | Mục plan | Vấn đề | Bằng chứng (file:dòng / lý do) | Đề xuất`.
- Mục "Câu hỏi nghiệp vụ cần anh Dũng chốt".
- Dòng cuối: `VERDICT: PLAN_OK` hoặc `VERDICT: PLAN_NEEDS_CHANGES`.

## Lưu ý riêng cho vòng này
- Hệ thống đang chạy thật: KHÔNG đọc/ghi Modbus, KHÔNG chạy lệnh ghi DB, KHÔNG khởi động/dừng backend. Được chạy SELECT chỉ đọc nếu cần.
- Xét kỹ: phân vùng MariaDB 10.4 (khoá phân vùng phải nằm trong mọi khoá unique/PK), PK (machine, ts) khi hai mẫu trùng mili-giây, tải luồng ghi DB, SSE với FastAPI/uvicorn trên Windows, tính khả thi 8 Hz × 5 PLC, rủi ro chuyển dữ liệu cũ.
