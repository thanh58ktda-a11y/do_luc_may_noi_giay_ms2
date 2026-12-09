# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CHUYÊN SÂU L2 FEAT-003 GĐ B (vòng 5, chỉ phần sửa DB4-01)

Hồ sơ: `F = D:\May_Noi_GIAY_MS2\.orchestration\work\FEAT-003-chan-doan-dut-giay-theo-plc`. Code: worktree `D:\May_Noi_GIAY_MS2_feat003` (nhánh `feature/FEAT-003-chan-doan-dut-giay`). GĐ B đã commit ở `b47a1a5`; phần sửa vòng này chưa commit (`git -C D:/May_Noi_GIAY_MS2_feat003 diff`). Thư mục chính `D:\May_Noi_GIAY_MS2` là của phiên khác — KHÔNG đụng mã nguồn ở đó.

READ-ONLY: không sửa mã nguồn, không sửa `config/tags.json`, không git ghi, không migration lên DB thật (`paper_tension` chỉ SELECT), không PLC, không cài gói. File được ghi: `F/deep_audit_gdb.md` (thêm mục "## Vòng 5" ở CUỐI; đổi dòng `VERDICT: APPROVED` của vòng 4 thành `VERDICT vòng 4: APPROVED`) và log `F/test_logs/audit_gdb_*_r5.log`. Script tạm để trong scratchpad của chính subagent.

## Bối cảnh
Vòng 4 APPROVED, finding DB4-01 (sàn GM/MB) và DB4-02 (test) ở mục "## Vòng 4" của `F/deep_audit_gdb.md`. Anh Dũng quyết ngày 09/12/2026, nguyên văn: "MB 20, GM 70".

Phần sửa (tự rà diff, không tin mô tả này): `backend/app/tags.py` (`MACHINE_THRESHOLDS`), test `F/test_logs/feat003_gd_b_test.py` (B13, B13c, B16).

## Trọng tâm
1. Phần sửa đúng quyết định của anh, không đổi mức của máy khác; DB4-01, DB4-02 đã xử lý chưa.
2. Chạy lại phép đếm `brake_floor`/`brake_cap` trên dữ liệu thật như vòng 4 (mọi lần nối + quét toàn bộ), so với vòng 4; ca #49 vẫn 1 `brake_cap` "+16…+20 s".
3. Chạy lại 3 test: `cd D:/May_Noi_GIAY_MS2_feat003 && PYTHONPATH=backend PYTHONIOENCODING=utf-8 D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe F/test_logs/feat003_{gd_b,gd_a,api}_test.py` (api test làm mới `paper_tension_test`, up rồi down).
4. Rà test mới có kiểm đủ chặt không; tìm hồi quy.

## Đầu ra
Mục "## Vòng 5" cuối `F/deep_audit_gdb.md`: trạng thái DB4-01/DB4-02, kết quả 3 test, số cảnh báo trước/sau, finding mới (nếu có, kèm file:dòng, mức, cách sửa). Dòng cuối file: `VERDICT: APPROVED` (0 CRITICAL/HIGH, ca 1–7 khớp) hoặc `VERDICT: CHANGES_REQUESTED`.
