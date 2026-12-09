# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CODE FIX-001-su-kien-va-du-lieu-mo-phong (vòng 5)

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` · Hồ sơ công việc: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-001-su-kien-va-du-lieu-mo-phong`

Bạn là thanh tra độc lập, READ-ONLY. Code do Claude Code viết. KHÔNG sửa file mã nguồn, KHÔNG `git commit/push/checkout/stash/reset`, KHÔNG chạy migration, KHÔNG restart/deploy, KHÔNG POST tới API đang chạy (POST /api/events ghi thật vào DB), KHÔNG ghi Modbus (PLC chỉ đọc). File duy nhất được ghi: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-001-su-kien-va-du-lieu-mo-phong\review_report.md`. Script thử tạm (nếu cần) để ngoài repo. Thay đổi khác sẽ bị hoàn nguyên và ghi là vi phạm.

Vòng 5 do anh Dũng yêu cầu: "Kiểm toán độc lập phần sửa X10".

## Đọc trước
1. `PROJECT.md` mục 7 "Chuẩn kiểm toán riêng", 9 "Vùng cấm sửa", 3 "Lệnh kiểm tra".
2. `task_spec.json` (4 tiêu chí cuối mới thêm), `test_logs/check_fix001.py`, `test_logs/check_fix001.x10fix.out.txt`.
3. `config/tags.json` (mục `coils`), `docs/plc-map.md` (quy ước địa chỉ X → coil 1000 + số X).
4. `review_report.md`: "Vòng 4" và "Phản hồi của Coder (Claude) — sau vòng 4 + thay đổi mới". Xét từng phản hồi: chấp nhận hoặc giữ nguyên, có lý do. Giữ nguyên các mục cũ, chỉ THÊM mục Vòng 5 ở cuối file.

## Phạm vi
Repo `D:\May_Noi_GIAY_MS2`, nhánh `main`, chưa commit: `git diff` (working tree so với HEAD). `scope_files` = `files_in_scope` trong `task_spec.json`. `config/tags.json` vùng cấm nhưng anh Dũng cho đổi khóa nhịp lưu — kiểm chỉ khóa nhịp lưu đổi, địa chỉ/ngưỡng/tên tag không đổi. `.orchestration/`, `.gstack/` là hồ sơ.

## Trọng tâm
1. **X10/X6/X9** (`collector.py` `TAG_ALIASES` và vòng `_tick`): giá trị coil có thực sự tới `splice_sig/at_left/at_right` (live, mẫu lưu DB, buffer JSON)? Có tag nào khác trong `tags.json` cũng lệch tên với `SIGNAL_KEYS`/`DIGITAL_KEYS` (analysis.py) hoặc cột `models.Sample` không? Sườn lên X10 có thể sinh sự kiện giả khi khởi động lại / mất-có PLC / X10 giữ 1 lâu không? X10 dạng xung ngắn so với chu kỳ 50 ms: đánh giá rủi ro bỏ lỡ (chỉ nêu, không sửa PLC). Các quy tắc phụ thuộc `at_left` (analysis `evaluate`, `detect_anomalies`) nay mới chạy lần đầu — có báo sai/ồn không?
2. **Ghi dày 500 ms**: số mẫu/khoảng cách đúng, tải ghi MySQL (20 Hz đọc, ≤ 2 mẫu/s ghi), `_fetch_post_s`, `_post_check` (hở > 2 × save_period), phát hiện bất thường với nhịp hỗn hợp.
3. **R4-01, R4-05** và **frontend** (R4-02 `RULE_KEY` khớp đúng mã trong `analysis.detect_anomalies`, R4-03 `clampV/realV`, bỏ `torqueChart` không còn tham chiếu thừa, XSS).
4. Chấm lại "Chuẩn kiểm toán riêng" + từng tiêu chí nghiệm thu: đạt / không đạt / không kiểm được.

## Được chạy (chỉ đọc)
`.venv\Scripts\python.exe -m compileall -q backend\app`, `node --check backend/frontend/app.js`, script test (từ gốc repo: `PYTHONIOENCODING=utf-8 PYTHONPATH=backend .venv/Scripts/python.exe .orchestration/work/FIX-001-su-kien-va-du-lieu-mo-phong/test_logs/check_fix001.py`), `git diff/log`, SELECT trên MySQL, GET `http://127.0.0.1:8000/` và `/api/...` (backend đang chạy là code mới nhất, khởi động 18:43).

## Đầu ra: thêm mục "Vòng 5 — subagent — <ngày giờ>" trong `review_report.md`
- Bảng chuẩn kiểm toán: `Hạng mục | PASS/FAIL | file:dòng`.
- Bảng finding: `ID (R5-01…) | Mức (CRITICAL/HIGH/MEDIUM/LOW) | file:dòng | Nguyên nhân | Cách sửa cụ thể`.
- Bảng acceptance criteria. Kiểm phạm vi git.
- Chỉ APPROVED khi 0 CRITICAL và 0 HIGH.
- Dòng cuối file: `VERDICT: APPROVED` hoặc `VERDICT: CHANGES_REQUESTED`.
