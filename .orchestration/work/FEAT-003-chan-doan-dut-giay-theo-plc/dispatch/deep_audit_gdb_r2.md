# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CHUYÊN SÂU L2 FEAT-003 GĐ B (vòng 2)

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` · Hồ sơ công việc: `F = D:\May_Noi_GIAY_MS2\.orchestration\work\FEAT-003-chan-doan-dut-giay-theo-plc`

**Code cần kiểm nằm trong worktree** `D:\May_Noi_GIAY_MS2_feat003`, nhánh `feature/FEAT-003-chan-doan-dut-giay`. GĐ A đã commit (`bdac54c`, đã kiểm toán: `F/deep_audit.md`). GĐ B là thay đổi CHƯA commit: `git -C D:/May_Noi_GIAY_MS2_feat003 diff` (chỉ `backend/app/analysis.py`, `backend/app/api.py`). Thư mục chính `D:\May_Noi_GIAY_MS2` là của phiên khác (FEAT-002) và là backend thật đang chạy — KHÔNG đụng vào.

Bạn là thanh tra độc lập, READ-ONLY. KHÔNG sửa mã nguồn, KHÔNG `git commit/push/checkout/stash/reset/worktree/merge`, KHÔNG chạy migration lên DB thật (`paper_tension` chỉ được SELECT), KHÔNG restart/deploy, KHÔNG đọc/ghi PLC thật, KHÔNG cài gói vào `.venv`. File được ghi: `F/deep_audit_gdb.md` (kết quả) và log `F/test_logs/audit_gdb_*.log`.

Phạm vi GĐ B: plan §4.2 (chỉ số `/diagnosis`), §4.3(b) (luật cửa sổ sự kiện), §4.3(c) (`/scan`), ca 1–15 và 19 của bảng §8. Lưu ý dữ kiện mới sau khi lập plan (xem `F/history.md`, ngày 09/12):
- File ladder `MAY NOI 2/` là chương trình của máy **SC** (anh xác nhận). MB/MC đo thật khác file (DA1-01 của GĐ A).
- Ca 5 bảng §8 ghi `brake_cap (+15…+19 s)`; code ra `+16…+20 s` — tự đối chiếu với số thật trong DB.

## Đọc trước
`PROJECT.md` (§7 chuẩn kiểm toán, §8 rủi ro A), `F/plan.md` (bản 2), `F/task_spec.json`, `F/history.md`, `F/deep_audit.md` (GĐ A, các mục DA1-11/12 ghi cho GĐ B), `F/evidence/` (`golden_metrics.py` = định nghĩa tham chiếu của chỉ số; `golden_metrics_r2_20261208.log` = số golden; `ladder_mnemonic_annotated.txt` = chương trình PLC, viện dẫn L<dòng> trong plan §2).

## Vòng 2 — trọng tâm
Đọc `F/deep_audit_gdb.md` (vòng 1) và các dòng "deep_audit_gdb r1" / "claude sửa: DB1-01…" trong `F/history.md`.
1. Xét từng finding DB1-01…DB1-12: đã sửa đúng / chưa / chấp nhận có lý do; cách sửa có tạo lỗi mới không (đặc biệt `_slice`/bisect trong `find_pass`, cắt đoạn ở khe dữ liệu, điều kiện mới của `brake_cap` và `neg_cmd`, lọc mức info ở `/anomalies`).
2. Chạy lại 3 test (log `audit_gdb_*_r2.log`), và chạy lại phép thử dữ liệu thật vòng 1 (golden ca 1–7 + 64 lần nối mới + `scan_anomalies` 2 giờ mỗi máy) với code mới, chỉ SELECT.
3. Rà nhanh lại toàn bộ diff GĐ B cho lỗi mới.
Ghi kết quả thành mục "## Vòng 2" ở CUỐI `F/deep_audit_gdb.md` (giữ vòng 1; dòng VERDICT vòng 1 đổi thành `VERDICT vòng 1: CHANGES_REQUESTED` để dòng cuối file là VERDICT vòng 2). DB1-02 (mức/điều kiện `brake_cap`) là việc anh Dũng quyết — đánh giá điều kiện mới có hợp lý theo số thật không, không chặn VERDICT vì lý do "chưa được anh duyệt".

## Việc cần làm (như vòng 1, tham khảo)
1. **Số liệu (bảng đối chiếu)**: tự tính tay hoặc bằng script tạm (thư mục scratch của bạn) từng ca 1–7 theo định nghĩa §4.2 trên dữ liệu DB thật (chỉ SELECT) và so với code. Bảng `Ca | Kỳ vọng | Code ra | Tự tính | Khớp?`. Kiểm đơn vị, làm tròn, mốc thời gian (dữ liệu cũ `ts_est`), ranh giới cửa sổ, chia nguyên âm trong `pid_calc` so với lệnh chia của PLC.
2. **Đúng logic PLC**: `pid_calc`, các mốc "vào" xoá R528 (F5), cửa sổ thiết kế theo Pass (F1/F13), điều kiện "đang chạy", `neg_cmd`, `brake_floor/cap`, `doi_ben_cham`, bỏ phanh B (F9). Có luật nào sẽ báo động giả trên dữ liệu thật 5 máy không (thử `scan_anomalies` trên vài giờ dữ liệu thật của mỗi máy, chỉ SELECT).
3. **Golden / test** — chạy lại, ghi kết quả thật:
   - `cd D:/May_Noi_GIAY_MS2_feat003 && PYTHONPATH=backend PYTHONIOENCODING=utf-8 D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe F/test_logs/feat003_gd_b_test.py`
   - `... F/test_logs/feat003_api_test.py` (làm mới `paper_tension_test`, chạy feat003_up rồi down)
   - `... F/test_logs/feat003_gd_a_test.py` (hồi quy GĐ A)
   Đánh giá test có thật sự kiểm đúng các ca, có ca bị bỏ sót.
4. **API**: `/api/events/{id}/diagnosis` (400 khi không phải nối, 404, sự kiện trong bộ đệm id âm, DB mất), `/api/m/{code}/scan` (giới hạn 2 giờ, `from/to` sai, khi DB mất), tương thích `/window`, `/anomalies` và frontend hiện có (`backend/frontend/app.js` đọc kết quả bất thường thế nào — có vỡ khi luật/mã rule đổi không).
5. **Hiệu năng & an toàn**: độ phức tạp của `window_rules`/`_ops` trên 2 giờ mẫu 8 Hz (khoảng 57 600 mẫu), không có truy vấn thừa; không có đường ghi DB/PLC mới.

## Đầu ra: `F/deep_audit_gdb.md`
- Bảng chuẩn kiểm toán (`Hạng mục | PASS/FAIL | file:dòng`), bảng finding (`ID DB1-01… | Mức | file:dòng | Nguyên nhân | Cách sửa`), bảng ca 1–15, 19, kết quả 3 test, kiểm phạm vi file so với `scope_files`.
- Dòng cuối file: `VERDICT: APPROVED` (0 CRITICAL/HIGH, bảng đối chiếu khớp 100% hoặc lệch đã được giải thích bằng số thật) hoặc `VERDICT: CHANGES_REQUESTED`.
