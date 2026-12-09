# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM TOÁN CHUYÊN SÂU L2 · FEAT-002 GĐ4 (vòng 1)

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` · Hồ sơ công việc: `D:\May_Noi_GIAY_MS2\.orchestration\work\FEAT-002-giam-sat-5-vi-tri` (gọi là F)

Cổng cuối trước khi anh Dũng commit GĐ4. **READ-ONLY**: chỉ được ghi `F/deep_audit_gd4.md` (và file nháp trong thư mục scratchpad/temp của bạn, ngoài repo).

## RÀNG BUỘC AN TOÀN (bắt buộc)
- **KHÔNG ghi vào bất kỳ database nào** — kể cả `paper_tension_test`: DB thử hiện đang bị một phiên Claude khác dùng chung (nó chép dữ liệu thật vào lúc 08:49 và 09:13). Chỉ được SELECT trên `paper_tension` (DB thật) và `paper_tension_test`. Không chạy migration, không chạy `feat002_gd4_test.py testdb`.
- Được chạy: `feat002_gd4_test.py real` (chỉ đọc DB thật), `brake_range_test.py`, `feat002_gd1_test.py` (không đặt TEST_DB), `node --check`, và script Python tự viết **chỉ đọc** hoặc chạy hàm thuần với dữ liệu giả trong bộ nhớ.
- Không sửa code, không commit, không khởi động/dừng backend (backend thật đang chạy cổng 8000; được GET các API cũ của nó nhưng code GĐ4 CHƯA chạy trên đó).

## Đọc trước
- Plan: `F/plan_gd4.md` (bản 3: mục 7b, 7c là quyết định của anh Dũng — C1 "máy dừng sau nối", C2 đánh dấu vấn đề, C3 chỉ chấm X10, C4 giữ kết quả cũ, C5 ngưỡng, C6 đã xoá #69), `F/plan_review_gd4.md` (phản biện 22 điểm — kiểm xem các điểm HIGH/MEDIUM đã được xử lý thật trong code chưa).
- Code GĐ4 (chưa commit, xem `git diff` + file mới): `backend/app/{checks,api,analysis,models,collector}.py`, `backend/migrations/feat002_gd4_{up,down}.sql`, `backend/tools/suggest_thresholds.py`, `backend/frontend/{app.js,index.html,style.css}`, `README.md` §10.1.
- Test + log thật: `F/test_logs/feat002_gd4_test.py`, `feat002_gd4_real.log`, `feat002_gd4_testdb.log` (lần chạy testdb có 2 ca dựng/dọn hỏng do DB thử bị phiên khác chép đè — các ca chức năng T1–T12 chạy trên bản chép đó), `brake_range_test.log`, `suggest_thresholds_sample.log`, `rules_src.sha`.

## Tập trung
1. **Số liệu / bảng đối chiếu**: tự kiểm `grade()` (thứ tự ưu tiên no_data > stopped > abnormal > warning > normal, khe hở > 6 s, post_check), so với log thật: bảng theo máy trong `feat002_gd4_real.log`; chọn tay ≥ 5 sự kiện (gồm #49, #52, #59, #70, #96, #104 và 1 sự kiện SC cũ no_real_data) và tính lại từ dữ liệu DB thật. `stats` (tổng = các kết quả + chờ chấm; bấm tay đếm riêng).
2. **Golden test**: test có thật sự kiểm đúng các ca §7/§7b/§7c không; có ca nào tự khớp vô nghĩa không. Chạy lại phần được phép và ghi kết quả.
3. **Dữ liệu & migration**: gd4_up/down an toàn với DB thật đang chạy (CREATE IF NOT EXISTS, không khoá bảng cũ lâu); backend chạy khi chưa có bảng không làm hỏng việc ghi mẫu; `splice_marks` không bị luồng chấm ghi đè; dọn dòng thừa không xoá nhầm.
4. **Đồng thời & bất biến**: luồng chấm vs luồng ghi/đọc PLC; 2 backend cùng chạy; chấm lại hàng loạt không làm chậm lần nối mới; `rules_ver` bắt được đổi ngưỡng/hằng số; C4 (giữ kết quả cũ) đúng; sự kiện id âm/bộ đệm không bị chấm; dữ liệu chưa vào DB thì chưa chấm.
5. **API/giao diện**: validate (issue sai 422, sự kiện bấm tay 422, không có 404), lọc verdict, khoảng ngày, XSS (esc mọi chuỗi từ DB trong app.js), nút "Đánh dấu vấn đề lần nối vừa rồi" khi không có lần nối, thiếu bảng → thông báo rõ.

## Đầu ra: `F/deep_audit_gd4.md`
Bảng finding `# | Mức CRITICAL/HIGH/MEDIUM/LOW | file:dòng | Vấn đề | Bằng chứng | Cách sửa`; bảng đối chiếu `Dòng | Kỳ vọng | Code tính ra | Khớp?`; kết quả chạy test thật.
Dòng cuối: `VERDICT: APPROVED` (0 CRITICAL/HIGH, đối chiếu khớp 100%) hoặc `VERDICT: CHANGES_REQUESTED`.
