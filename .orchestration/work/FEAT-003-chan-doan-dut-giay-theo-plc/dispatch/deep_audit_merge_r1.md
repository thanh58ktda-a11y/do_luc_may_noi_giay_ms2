# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CHUYÊN SÂU L2: GỘP `main` VÀO NHÁNH FEAT-003 (vòng 1)

Hồ sơ: `F = D:\May_Noi_GIAY_MS2_feat003\.orchestration\work\FEAT-003-chan-doan-dut-giay-theo-plc`.
Code: worktree `D:\May_Noi_GIAY_MS2_feat003`, nhánh `feature/FEAT-003-chan-doan-dut-giay`, đang ở giữa một lần
`git merge --no-commit origin/main` (main = FEAT-002 GĐ4 + FIX-002, PR #1). Thư mục `D:\May_Noi_GIAY_MS2` là của
phiên khác — KHÔNG đụng.

READ-ONLY: không sửa mã nguồn, không `git add/commit/merge --abort/checkout/reset/stash`, không sửa `config/tags.json`,
không migration lên DB thật (`paper_tension` chỉ SELECT), không PLC, không cài/gỡ gói. File được ghi DUY NHẤT:
`F/deep_audit_merge.md` và log `F/test_logs/audit_merge_*_r1.log`. Script tạm để trong scratchpad của chính subagent.

## Bối cảnh
- PR #2 (FEAT-003 → main) xung đột ở `README.md`, `backend/app/analysis.py`, `backend/app/api.py`, `backend/app/tags.py`.
- Hai bên đã qua kiểm toán riêng: FIX-002 (`.orchestration/work/FIX-002-luat-cham-theo-tung-may/`: plan.md, history.md,
  review_report.md) và FEAT-003 (`F/plan.md`, `F/deep_audit.md`, `F/deep_audit_gdb.md`, `F/history.md`).
- Anh Dũng duyệt hướng gộp ngày 10/12/2026, nguyên văn: "Gộp theo đề xuất". Hướng đề xuất đã duyệt:
  1. Phanh B: giữ luật "vượt dải" (brake_range) cho A và B; bỏ phanh B khỏi luật bão hoà, nhảy bậc, kẹp lâu.
  2. "Máy đang chạy": dùng `brake_base_speed` theo từng máy (FIX-002; MB/MC = 15) thay cho mức cố định 20 của FEAT-003.
  3. pid_reset: dùng luật mới của FEAT-003 (so R528 đọc với R528 tính lại theo ladder, chỉ máy PROGRAM_VERIFIED),
     lấy dải xoá PID theo máy của FIX-002 (`pid_rst_lo/hi`) thay cho 1500–2000 ghi cứng.
  4. Luật vượt dải phải bắt cả giá trị âm: từ FEAT-003 4 ngõ ra analog đọc CÓ dấu (65331 → −205).
- README/api.py/tags.py: giữ nội dung của cả hai bên.

Xem phần gộp: `git -C D:/May_Noi_GIAY_MS2_feat003 diff` (diff 3 chiều của file đang gộp), `git diff HEAD` (so với FEAT-003),
`git diff MERGE_HEAD` (so với main). Tự rà, không tin mô tả này.

## Bằng chứng Claude đã chạy (tự kiểm lại, không tin)
- `F/test_logs/feat003_{gd_a,gd_b,api}_test_merge.log`, `.orchestration/work/FIX-002-luat-cham-theo-tung-may/test_logs/fix002_rules_test_merge.log`.
- Test FEAT-002 (`brake_range_test.py`, `feat002_gd4_test.py real`) không chạy được với code gộp trên DB thật vì DB thật
  chưa chạy `feat003_up` (thiếu cột `sv`…). Thay bằng `F/test_logs/merge_grade_all.py`: chấm lại mọi sự kiện nối trên DB
  thật (chỉ SELECT, chỉ chọn cột đang có) bằng code main (`git archive origin/main`) và code gộp; kết quả
  `merge_grade_main.json`, `merge_grade_merged.json`, so sánh `merge_compare_main_vs_merged.log`.

## Trọng tâm
1. Mỗi chỗ gộp đúng hướng đã duyệt, không mất luật/tính năng của bên nào ngoài các thay đổi có chủ đích ở trên
   (rà cả phần Git tự gộp: `models.py`, `config/tags.json`, `checks.py`, `collector.py`, frontend nếu có).
2. Lỗi ngầm do gộp: biến/hằng thừa hay thiếu, hàm gọi sai chữ ký (`_entries`, `pid_band`, `running_w`, `detect_anomalies(machine=)`),
   `RULES_VER` (trước có 2 định nghĩa), `checks.code_signature`/`rules_ver` còn băm đúng; thứ tự đè ngưỡng
   DEFAULT → tags.json chung → MACHINE_THRESHOLDS → tags.json theo máy còn đúng với ngưỡng FIX-002 trong `config/tags.json`.
3. Luật vượt dải âm (`brake_out_of_range`) có đụng/trùng luật `neg_cmd` của FEAT-003 không; ảnh hưởng tới chấm
   (`checks.grade`) sau khi DB thật chạy `feat003_up` (giá trị âm) — có đổi nhiều lần nối sang "bất thường" không;
   ước lượng trên dữ liệu thật bằng cách đổi dấu giá trị > 32767 khi chấm thử (chỉ trong bộ nhớ).
4. Chạy lại: `cd D:/May_Noi_GIAY_MS2_feat003 && PYTHONPATH=backend PYTHONIOENCODING=utf-8 D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe <test>`
   cho `F/test_logs/feat003_{gd_a,gd_b}_test.py` và `.orchestration/work/FIX-002-luat-cham-theo-tung-may/test_logs/fix002_rules_test.py`
   (KHÔNG chạy `feat003_api_test.py` để không đụng DB thử lần nữa). Xác nhận các ca đỏ chỉ do thay đổi có chủ đích.
5. Kiểm lại phép so trên dữ liệu thật (409 sự kiện): 10 lần nối đổi kết luận có đúng do luật FEAT-003 (brake_floor/brake_cap)
   và việc bỏ pid_reset cũ, không do lỗi gộp.

## Đầu ra
`F/deep_audit_merge.md`: bảng từng chỗ gộp (đúng/sai), kết quả test, finding (ID `DM1-xx`, file:dòng, mức
CRITICAL/HIGH/MEDIUM/LOW/INFO, cách sửa). Dòng cuối file: `VERDICT: APPROVED` (0 CRITICAL/HIGH) hoặc `VERDICT: CHANGES_REQUESTED`.
