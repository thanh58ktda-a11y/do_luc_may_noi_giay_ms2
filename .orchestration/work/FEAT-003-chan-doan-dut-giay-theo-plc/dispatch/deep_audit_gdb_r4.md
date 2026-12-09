# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CHUYÊN SÂU L2 FEAT-003 GĐ B (vòng 4, chỉ phần sửa DB3-01)

Hồ sơ: `F = D:\May_Noi_GIAY_MS2\.orchestration\work\FEAT-003-chan-doan-dut-giay-theo-plc`. Code: worktree `D:\May_Noi_GIAY_MS2_feat003` (nhánh `feature/FEAT-003-chan-doan-dut-giay`), thay đổi GĐ B chưa commit (`git -C D:/May_Noi_GIAY_MS2_feat003 diff`). Thư mục chính `D:\May_Noi_GIAY_MS2` là của phiên khác — KHÔNG đụng mã nguồn ở đó.

READ-ONLY như các vòng trước: không sửa mã nguồn, không sửa `config/tags.json`, không git ghi, không migration lên DB thật (`paper_tension` chỉ SELECT), không PLC, không cài gói. File được ghi: `F/deep_audit_gdb.md` (thêm mục "## Vòng 4" ở CUỐI; đổi dòng `VERDICT: APPROVED` của vòng 3 thành `VERDICT vòng 3: APPROVED`) và log `F/test_logs/audit_gdb_*_r4.log`. Script tạm (nếu cần) để trong thư mục scratchpad của chính subagent, không để trong repo.

## Bối cảnh
Vòng 3 APPROVED, còn finding DB3-01 (MEDIUM): mức kẹp lệnh phanh A (R554) 1800/100 lấy từ ladder SC nhưng áp cho cả 5 máy. Anh Dũng quyết ngày 09/12/2026, nguyên văn: "1. Oki, đặt mức riêng cho từng máy. 2. Oki, đồng ý 3. Code theo số thật" (1 = DB3-01 chọn phương án (a) ngưỡng theo máy; 2 = giữ `cap_dancer_below` 2900; 3 = ca #49 theo số thật "+16…+20 s").

Phần sửa từ vòng 3 (tự rà diff, không tin mô tả này): `backend/app/tags.py` (khóa ngưỡng mới `brake_cap_level`/`brake_floor_level`, `MACHINE_THRESHOLDS`, `parse_config`), `backend/app/analysis.py` (`clamp_levels`, `window_rules`, `diagnose`), `backend/app/api.py` (`_thr`), test `F/test_logs/feat003_gd_b_test.py` (B13, B13b, B14, B15).

## Trọng tâm
1. Tự kiểm chứng bằng dữ liệu thật (SELECT `samples2`, `splice_samples`, `events` của `paper_tension`) mức kẹp TRẦN và SÀN thực tế của từng máy SC/SB/GM/MB/MC khi chạy (tốc độ ≥ 20), so với mức code đang dùng cho từng máy. Đối chiếu ladder SC (`F/plan.md` dòng F4, F13). Báo rõ chỗ nào số liệu chưa đủ để kết luận.
2. Xét DB3-01 đã xử lý đúng chưa: mọi nơi dùng mức kẹp (luật `brake_cap`/`brake_floor`, chỉ số `cap_s`/`floor_s`, câu chữ cảnh báo) có lấy theo máy không; đường lấy ngưỡng cho máy không còn trong cấu hình; thứ tự ưu tiên ghi đè (mặc định chung → `thresholds` chung trong tags.json → mặc định theo máy → `thresholds` của máy).
3. Chạy lại phép đếm `brake_cap`/`brake_floor` trên dữ liệu thật như vòng 3 (V3.3, mọi lần nối + quét 2 giờ mỗi máy), so trước/sau phần sửa. Ca #49 vẫn phải còn 1 `brake_cap` warning "+16…+20 s".
4. Chạy lại 3 test: `cd D:/May_Noi_GIAY_MS2_feat003 && PYTHONPATH=backend PYTHONIOENCODING=utf-8 D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe F/test_logs/feat003_{gd_b,gd_a,api}_test.py` (api test làm mới `paper_tension_test`, up rồi down).
5. Rà diff phần sửa tìm lỗi mới (hồi quy, khóa thiếu, kiểu dữ liệu, test kiểm không đủ chặt).

## Đầu ra
Mục "## Vòng 4" cuối `F/deep_audit_gdb.md`: bảng mức kẹp đo thật theo máy so với code, trạng thái DB3-01, kết quả 3 test, số `brake_cap`/`brake_floor` trước/sau, finding mới (nếu có, kèm file:dòng, mức, cách sửa). Dòng cuối file: `VERDICT: APPROVED` (0 CRITICAL/HIGH, bảng đối chiếu ca 1–7 khớp) hoặc `VERDICT: CHANGES_REQUESTED`.
