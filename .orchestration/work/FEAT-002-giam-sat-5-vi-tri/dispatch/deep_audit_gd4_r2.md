# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CHUYÊN SÂU L2 · FEAT-002 GĐ4 (vòng 2)

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` · Hồ sơ công việc: `D:\May_Noi_GIAY_MS2\.orchestration\work\FEAT-002-giam-sat-5-vi-tri` (gọi là F)

Vòng 2 sau `F/deep_audit_gd4.md` (vòng 1: CHANGES_REQUESTED, 1 HIGH + 3 MEDIUM + 7 LOW). **READ-ONLY**: chỉ được ghi `F/deep_audit_gd4_r2.md` (file nháp để ngoài repo).

## RÀNG BUỘC AN TOÀN (bắt buộc, giống vòng 1)
- **KHÔNG ghi vào bất kỳ database nào** (kể cả `paper_tension_test` — đang bị một phiên Claude khác dùng chung). Chỉ SELECT. Không chạy migration, không chạy `feat002_gd4_test.py testdb`.
- Được chạy: `feat002_gd4_test.py real`, `brake_range_test.py`, `feat002_gd1_test.py` (không đặt TEST_DB), `node --check`, script tự viết chỉ đọc / hàm thuần.
- Không sửa code, không commit, không khởi động/dừng backend.

## Việc đã xảy ra sau vòng 1 (kiểm chứng, đừng tin lời)
- HIGH #1: anh Dũng duyệt "Em xoá luôn" → Claude đã xoá 31 sự kiện X10 mô phỏng (SC 08/12 15:28:30–16:24:00, id 1–4, 6, 11–15, 17–19, 21–38) trên DB thật. Kiểm: không còn sự kiện nào khác bị xoá nhầm (so với baseline `F/test_logs/baseline_brake/` và vòng 1), còn đúng các sự kiện thật.
- Claude ghi đã sửa: MEDIUM #2 (`pending` → no_data), #3 (`rules_ver` băm mã nguồn các hàm chấm: `checks.code_signature`), #4 (khoảng ngày tab tự về hôm nay, nút "Đánh dấu vấn đề lần nối vừa rồi"); LOW #5 (`main.py` set_collector trước start), #6 (bỏ hằng điều phối khỏi băm), #8 (golden G1–G15, R3a/R4 danh sách cố định), #9 (`suggest_thresholds.py` tốc độ trong [t0+30, t0+35]), #10 (esc). LOW #7, #11: chấp nhận, ghi chú.
- Log mới: `F/test_logs/feat002_gd4_real.log`, `brake_range_test.log`, `rules_src.sha`; lịch sử `F/history.md`.

## Tập trung
1. Từng finding vòng 1: đã sửa đúng chưa, có gây lỗi mới không (đặc biệt `code_signature`: có bắt đủ hàm quyết định kết quả không; có làm phiên bản đổi mỗi lần khởi động không — phải ổn định giữa các lần chạy; chi phí).
2. Bảng đối chiếu sau khi xoá: tự tính lại từ DB thật bảng theo máy (id ≤ 105) và đối chiếu `feat002_gd4_real.log` (SC phải 26/1/2/1/1/14). Đối chiếu thêm tổng toàn bộ sự kiện X10 hiện có trên DB thật.
3. Rà nhanh lại toàn bộ diff GĐ4 xem còn CRITICAL/HIGH nào chưa thấy ở vòng 1.

## Đầu ra: `F/deep_audit_gd4_r2.md`
Bảng `# vòng 1 | Trạng thái (đã sửa / chưa / sửa sai) | Bằng chứng`; finding mới `# | Mức | file:dòng | Vấn đề | Cách sửa`; bảng đối chiếu; kết quả chạy test thật.
Dòng cuối: `VERDICT: APPROVED` (0 CRITICAL/HIGH, đối chiếu khớp 100%) hoặc `VERDICT: CHANGES_REQUESTED`.
