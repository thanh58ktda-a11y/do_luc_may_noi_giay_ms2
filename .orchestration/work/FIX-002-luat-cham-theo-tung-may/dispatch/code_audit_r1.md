# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CODE FIX-002-luat-cham-theo-tung-may (vòng 1)

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` · Hồ sơ công việc: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-002-luat-cham-theo-tung-may`

Bạn là thanh tra độc lập, READ-ONLY. Code do Claude Code viết. KHÔNG sửa file mã nguồn, KHÔNG `git commit/push/checkout/stash/reset`, KHÔNG chạy migration, KHÔNG restart/deploy, KHÔNG gửi POST/PUT/DELETE tới backend. File duy nhất được ghi: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-002-luat-cham-theo-tung-may\review_report.md`. Thay đổi khác sẽ bị hoàn nguyên và ghi là vi phạm.

## Đọc trước
1. `PROJECT.md` mục "Chuẩn kiểm toán riêng", "Vùng cấm sửa", "Lệnh kiểm tra", "Rủi ro A riêng".
2. Hồ sơ công việc: `plan.md` (đã được anh Dũng duyệt, gồm trả lời Q1–Q4), `task_spec.json`, `history.md`, thư mục `test_logs/` (`fix002_rules_test.py` + `.log`, `fix002_recon.py` + `.log`, `md5_before.txt`, `git_status_before.txt`).
3. Nguồn sự thật của hằng số PLC: ladder đã trích tại `D:\May_Noi_GIAY_MS2\.orchestration\work\FEAT-003-chan-doan-dut-giay-theo-plc\evidence\plc_5may\` (`mnemonic_<MÁY>.txt`, `diff_SC_vs_<MÁY>.txt`). Bản gốc PDF: `D:\May song_2\CTR PLC+HMI\MAY NOI n-XX\`.

## Phạm vi
Repo `D:\May_Noi_GIAY_MS2`, nhánh `feature/FEAT-002-giam-sat-5-vi-tri`. LƯU Ý: cây làm việc đã có sẵn thay đổi CHƯA commit của việc khác (FEAT-002 GĐ4 — đã kiểm toán riêng; bộ chọn máy ở tab Giám sát trực tiếp — việc L0) trong cùng các file. `git diff` sẽ thấy lẫn. Chỉ kiểm toán phần thuộc FIX-002:
- `config/tags.json`: khối `machines` — thêm `thresholds` cho GM, MB, MC.
- `backend/app/tags.py`: 4 khoá mới trong `DEFAULT_THRESHOLDS`.
- `backend/app/analysis.py`: `RULES_VER`, `MAX_PAIR_GAP_S`, `PID_RST_HOLD_S`, và trong `detect_anomalies`: biến `rst_lo/rst_hi/ao_zero_speed/base_speed/band_enter`, `pp`, `in_band`, `running`, vòng kẹp phanh, luật tốc độ, `brake_jump`, `pid_reset`, `torque_jump`, `speed_limit_zero`.
- `backend/app/checks.py`: `IDLE_PRE_S`, `IDLE_SPEED_MPM`, `VERDICTS`, nhánh `idle` trong `grade`.
- `backend/app/api.py`: chỉ chuỗi mô tả tham số `verdict` của `/splice-checks`.
- `backend/frontend/app.js` (`VERDICT_LABEL.idle`, cột "Nối khi máy đứng" trong `renderStats`), `index.html` (option `idle` trong `#abn-verdict`, `?v=20261209c`), `style.css` (`.tag.v-idle`).
File nào ngoài danh sách `files_in_scope` của `task_spec.json` bị FIX-002 sửa = HIGH.

## Việc cần làm
1. Chấm theo "Chuẩn kiểm toán riêng" của dự án (chỉ đọc PLC; không trộn dữ liệu mô phỏng; lỗi không làm chết vòng thu thập; frontend offline).
2. Tự đối chiếu bảng hằng số ở `plan.md` §2 với ladder (`mnemonic_*.txt` / `diff_SC_vs_*.txt`): dải `RST R528` (khối `OUT TR 0 … AND NOT T15 … RST R528 … T15`), ngưỡng `R114 <` cho `R3907 = 0` và cho `R3904 = R544`. Ghi rõ đúng/sai từng máy.
3. Soát logic `detect_anomalies` mới: biên dải (PLC dùng `>` lo và `<` hi), cách xác định mốc "vào dải" khi mẫu trước ở ngoài dải / khi cửa sổ bắt đầu trong dải / khi mất mẫu; cổng Δt ≤ 1,2 s có làm mất phát hiện thật nào không (nhịp lưu thường 1 s — kiểm `config/tags.json` `save_period_s`); `running` có che mất trường hợp đáng báo không; luật nào còn dùng `prev` thay vì `pp` và việc đó có đúng ý không.
4. Soát `grade`: thứ tự `no_data → idle → stopped → abnormal → warning → normal`; `idle` khi không có mẫu trước X10; ảnh hưởng tới `/splice-checks/stats` (đếm theo `checks.VERDICTS`) và giao diện.
5. Soát cơ chế tự chấm lại: `checks.rules_ver` (băm ngưỡng theo máy + hằng số module + mã nguồn) có đổi cho cả 5 máy sau sửa không; `splice_marks` có bị đụng không.
6. Chạy lại để tự kiểm chứng (chỉ đọc):
   - `cd D:\May_Noi_GIAY_MS2; .venv\Scripts\python.exe -m compileall -q backend\app`
   - `node --check backend/frontend/app.js`
   - Bash: `cd /d/May_Noi_GIAY_MS2 && PYTHONPATH=backend PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe .orchestration/work/FIX-002-luat-cham-theo-tung-may/test_logs/fix002_rules_test.py`
   - (tuỳ chọn, chỉ đọc DB, ~3–5 phút) `fix002_recon.py` như trên.
   - Được gọi GET `http://127.0.0.1:8000/api/...` (backend đang chạy là bản CŨ, chưa nạp FIX-002).
7. Đánh giá test có đủ ca biên không (thiếu ca nào thì ghi finding MEDIUM/LOW).

## Đầu ra: mục "Vòng 1 — subagent — <ngày giờ>" trong `review_report.md`
- Bảng chuẩn kiểm toán: `Hạng mục | PASS/FAIL | file:dòng`.
- Bảng đối chiếu hằng số PLC theo máy: `Máy | Khoá | plan | ladder | Khớp?`.
- Bảng finding: `ID (R1-01…) | Mức CRITICAL/HIGH/MEDIUM/LOW | file:dòng | Nguyên nhân | Cách sửa cụ thể`.
- Bảng acceptance criteria (`task_spec.json`): đạt / không đạt / không kiểm được.
- Kiểm phạm vi git (file ngoài scope, file rác do FIX-002).
- Chỉ APPROVED khi 0 CRITICAL và 0 HIGH.
- Dòng cuối file: `VERDICT: APPROVED` hoặc `VERDICT: CHANGES_REQUESTED`.
