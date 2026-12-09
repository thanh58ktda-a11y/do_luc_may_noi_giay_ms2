# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — PHẢN BIỆN PLAN FEAT-003-chan-doan-dut-giay-theo-plc (vòng 1)

Dự án: `D:/May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:/May_Noi_GIAY_MS2/.orchestration/PROJECT.md` · Hồ sơ công việc: `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-003-chan-doan-dut-giay-theo-plc`

Bạn là người phản biện độc lập cho plan do Claude Code viết. KHÔNG viết code, KHÔNG sửa plan, KHÔNG sửa file nào ngoài file kết quả. Không `git commit/push`.

## Đọc trước
1. `D:/May_Noi_GIAY_MS2/.orchestration/PROJECT.md` (đặc biệt: Luật phải đọc, Chuẩn plan riêng, Rủi ro A, Vùng cấm sửa) và các file luật nó liệt kê.
2. `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-003-chan-doan-dut-giay-theo-plc/plan.md`, `task_spec.json`.
3. Bằng chứng: `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-003-chan-doan-dut-giay-theo-plc/evidence/` — `ladder_mnemonic_annotated.txt` (chương trình PLC dạng danh sách lệnh; plan viện dẫn `L<số dòng>` của file này; trong WinProladder `SHORT` = tiếp điểm luôn đóng, `OPEN` = luôn hở), `probe_5plc_20261208.log`, `golden_metrics_20261208.log` + `golden_metrics.py`. Nguồn gốc: `D:/May_Noi_GIAY_MS2/MAY NOI 2/` (`comment`, `CTR MAY NOI 2.pdf`).
4. Plan đang dở có liên quan: `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-002-giam-sat-5-vi-tri/plan.md` (schema samples2/splice_samples, luồng đọc 5 máy).
5. Code hiện có: `backend/app/{tags,modbus_client,machine,models,analysis,api}.py`, `backend/migrations/feat002_*.sql`, `config/tags.json`, `docs/plc-map.md`.

## Tìm chỗ plan sai, thiếu, mơ hồ khiến Coder phải đoán
1. Nghiệp vụ thực tế: ai thao tác, khi nào, trường hợp biên.
2. Dữ liệu/DB: khóa ngoại, unique, index, xóa mềm, migration có mất dữ liệu không, seed chạy lại được không.
3. API/hợp đồng: trường bất biến, validate, mã lỗi.
4. Đồng thời, duyệt/hủy duyệt 2 chiều, bất biến sau khi chốt, xung đột với module khác.
5. Phân quyền và cách ly dữ liệu.
6. Trùng lặp với hàm/module đã có.
7. `scope_files` có thiếu file bắt buộc phải sửa không.
8. Nếu là L2: bảng số liệu đối chiếu đủ ca biên chưa, có dòng nào tự mâu thuẫn không.

## Lưu ý riêng cho vòng này
- Hệ thống đang chạy thật: KHÔNG đọc/ghi Modbus, KHÔNG chạy lệnh ghi DB, KHÔNG khởi động/dừng backend. Được gọi API GET của backend đang chạy (`http://localhost:8000`) và chạy `golden_metrics.py` (chỉ đọc API) nếu cần đối chiếu số.
- Kiểm tra độc lập các khẳng định F1–F12 trong plan với `ladder_mnemonic_annotated.txt` (đúng dòng, đúng logic; lưu ý thứ tự gọi chương trình con quyết định giá trị cuối cùng của R3904/R3905 trong một vòng quét).
- Xét kỹ: tính khả thi của nhóm đọc luân phiên trong `modbus_client.py` hiện có (cụm, giới hạn 120 thanh ghi / 1900 bit, coil X và M không gộp chung); migration ALTER trên bảng phân vùng MariaDB 10.4 (đổi kiểu cột có dữ liệu, hai lần dựng lại); xung đột với FEAT-002 đang dở; định nghĩa chỉ số và ngưỡng luật có bị báo sai nhiều trên dữ liệu thật không.

## Đầu ra: `D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-003-chan-doan-dut-giay-theo-plc/plan_review.md`
- Bảng `# | Mức CRITICAL/HIGH/MEDIUM/LOW | Mục plan | Vấn đề | Bằng chứng (file:dòng / lý do) | Đề xuất`.
- Mục "Câu hỏi nghiệp vụ cần anh Dũng chốt".
- Dòng cuối: `VERDICT: PLAN_OK` hoặc `VERDICT: PLAN_NEEDS_CHANGES`.
