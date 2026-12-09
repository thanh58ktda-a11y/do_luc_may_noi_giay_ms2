# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CHUYÊN SÂU L2 FEAT-003 GĐ B (vòng 3, vòng cuối)

Hồ sơ: `F = D:\May_Noi_GIAY_MS2\.orchestration\work\FEAT-003-chan-doan-dut-giay-theo-plc`. Code: worktree `D:\May_Noi_GIAY_MS2_feat003` (nhánh `feature/FEAT-003-chan-doan-dut-giay`), thay đổi GĐ B chưa commit (`git -C D:/May_Noi_GIAY_MS2_feat003 diff`). Thư mục chính `D:\May_Noi_GIAY_MS2` là của phiên khác — KHÔNG đụng.

READ-ONLY như các vòng trước: không sửa mã nguồn, không git ghi, không migration lên DB thật (`paper_tension` chỉ SELECT), không PLC, không cài gói. File được ghi: `F/deep_audit_gdb.md` (thêm mục "## Vòng 3" ở CUỐI; đổi dòng VERDICT vòng 2 thành `VERDICT vòng 2: CHANGES_REQUESTED`) và log `F/test_logs/audit_gdb_*_r3.log`.

## Trọng tâm
1. Đọc mục Vòng 2 trong `F/deep_audit_gdb.md` và dòng cuối `F/history.md`. Xét DB2-01 đã sửa đúng chưa: `brake_cap` giờ so `dancer_pos` với `thr["cap_dancer_below"]` (mặc định 2900, `backend/app/tags.py` DEFAULT_THRESHOLDS). Chạy lại phép thử dữ liệu thật của vòng 2 cho `brake_cap` (ca #49 phải còn 1 warning "+16…+20 s"; mức báo trên 2 giờ dữ liệu thật mỗi máy — báo cáo số lượng để anh Dũng quyết mức, không chặn VERDICT vì lý do "chưa được anh duyệt").
2. Chạy lại 3 test: `cd D:/May_Noi_GIAY_MS2_feat003 && PYTHONPATH=backend PYTHONIOENCODING=utf-8 D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe F/test_logs/feat003_{gd_b,gd_a,api}_test.py` (api test làm mới `paper_tension_test`, up rồi down).
3. Rà diff so với vòng 2 (chỉ `analysis.py`, `tags.py`, test B9) tìm lỗi mới.

## Đầu ra
Mục "## Vòng 3" cuối `F/deep_audit_gdb.md`: trạng thái DB2-01, kết quả 3 test, finding mới (nếu có), số `brake_cap` trên dữ liệu thật. Dòng cuối file: `VERDICT: APPROVED` (0 CRITICAL/HIGH, bảng đối chiếu khớp) hoặc `VERDICT: CHANGES_REQUESTED`.
