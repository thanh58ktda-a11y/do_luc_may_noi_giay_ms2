# FEAT-002 — lịch sử
- 2026-12-08 21:05 claude: khảo sát chỉ đọc 5 PLC (cùng bảng địa chỉ, vòng đọc ~100 ms), DB (ts mất ms, 220 B/mẫu); lập plan.md.
- 2026-12-08 21:20 subagent plan_review r1 NEEDS_CHANGES (20 điểm); claude sửa plan bản 2, chờ Cổng PLAN.
- 2026-12-08 21:35 anh Dũng duyệt (60 ngày / 1 năm / thứ tự GM-SB-MB-SC-MC); commit 4508cd3 trên nhánh feature.
- 2026-12-08 21:55 claude: GĐ1 code xong (5 luồng đọc 8 Hz, luồng ghi + spool JSONL, phân vùng, migration up/check/down, API theo máy). feat002_gd1_test.py 23/23 PASS (log feat002_gd1_test_r1.log). Đo thật: 5 lần hỏi/vòng, 70–82 ms. feat002_migration_test.py chờ quyền DB thử (song2_user không có quyền tạo paper_tension_test). Gửi deep_audit_r1 (opus).
- 2026-12-08 22:10 anh Dũng cấp quyền paper_tension_test. feat002_migration_test.py r1: 4 FAIL M7 (lệch 1 mẫu ở giây cuối cửa sổ do mốc ms được chia lại, không mất dữ liệu) → sửa cách so trong test; r2: 18/18 PASS (log feat002_migration_test_r2.log). DB thử đã chạy down, trở về bảng cũ.
- 2026-12-08 22:50 deep_audit_r1 CHANGES_REQUESTED (HIGH1 #11 lệch 8/51 sự kiện; HIGH2 chưa chạy DB thử). Sửa: phân tích dữ liệu cũ theo mốc giây gốc (ts_disp chỉ hiển thị), giữ câu chữ + ngưỡng gap 6 s cũ, README runbook, spool RAM, 422, SQLAlchemyError, lock_wait_timeout, nhịp lưu, pending. M7 so tuyệt đối 51 sự kiện. gd1 r3 23/23, migration r4 17/17 PASS.
- 2026-12-08 23:15 deep_audit_r2 APPROVED; sửa thêm 3 LOW; test r4/r5 đạt; trạng thái AUDIT_PASSED. Chờ Cổng COMMIT.

## 2026-12-09 — Triển khai GĐ1 lên máy thật
- 06:0x anh Dũng chạy feat002_up.sql bằng Navicat. Claude chạy feat002_check.sql (chỉ đọc): N=18272=samples2_SC, ts_est 1276=1276, splice 1408=1408, events 67 toàn SC, phân vùng 9/3. ĐẠT.
- Lần chạy run.ps1 đầu lỗi bind cổng 8000 vì backend cũ (PID 110780) vẫn chạy. Backend cũ không tạo lại bảng samples, chỉ dồn vào data/buffer.json.
- Phát hiện + sửa 2 lỗi (chưa commit):
  1. buffer.py: đổi tên buffer.json → .migrated-feat002 lỗi nếu file đích đã có (backend cũ ghi lại buffer.json) → thêm hậu tố thời gian. Thử 2 lần chuyển trên bản sao: OK.
  2. writer.py: đẩy lại bộ đệm chỉ lọc sự kiện trùng với DB, không lọc trùng trong cùng lô → sự kiện SC 06:10:41.399 bị ghi 2 lần (id 68, 69 trên DB thật). Sửa: lọc trùng cả trong lô. Thử trên paper_tension_test (up → ghi trùng 3 lần → còn 1 → down): OK. gd1 test: 0 ca hỏng.
- 06:19:43 backend mới chạy: 5 máy connected, 8 Hz, 99,4–99,7% chu kỳ trong hạn, writer không lỗi.
- Chờ anh quyết: xoá sự kiện trùng id 69 trên DB thật.

## 2026-12-09 — GĐ4: plan
- plan_gd4.md bản 1 → anh "Duyệt". Phản biện plan_review_gd4.md: PLAN_NEEDS_CHANGES (0 CRITICAL, 6 HIGH). Bản 2: sửa kỹ thuật. Bản 3: anh chốt C1–C6 (stopped thay "nối hỏng", đánh dấu vấn đề tay qua bảng splice_marks, chỉ chấm X10, giữ kết quả cũ, ngưỡng chỉ xe con n≥30).
- C6: Claude xoá events #69 (trùng #68, cùng SC 06:10:41.399 splice) trên DB thật theo lời anh "em chạy luôn đi". Đã kiểm tra trước: 2 dòng giống hệt.

## 2026-12-09 — GĐ4: code + kiểm thử
- Code: checks.py (SpliceChecker, grade, rules_ver), api.py (event_report dùng chung, /splice-checks, /stats, /splice-marks, /issue-types, health.checks), models (splice_checks, splice_marks), collector (luồng chấm), migrations gd4_up/down, tools/suggest_thresholds.py, frontend tab Bất thường 5 máy + đánh dấu, bỏ nút ghi Nối/Đứt tay (C3), README §10.1.
- Test real (chỉ đọc DB thật): 104/104 sự kiện trùng baseline trước gom code (+#49/#52 phanh); "máy dừng sau nối" ⇔ kiểm tra 30 s thấy dừng (4 lần). R3 ban đầu kỳ vọng #15 = dừng (theo phản biện) — dữ liệu thật: #15 máy vẫn chạy, #16 break_unconfirmed → sửa kỳ vọng.
- Test testdb: T1–T12 ĐẠT. T0/T99 hỏng: DB thử bị một phiên Claude khác ("Cảnh báo đỏ nghiêm trọng", busy) chép dữ liệu thật vào lúc 08:49 và 09:13:52 (events bị tạo lại). Bước dọn của Claude đã xoá samples2/splice_samples trong DB thử (bản chép của phiên kia). DB thật kiểm lại: nguyên vẹn. Từ đây không ghi DB thử.
- Phát hiện: backup_feat002.sql ở gốc repo 0 byte (mysqldump 06:03 lỗi 1045). Đã báo anh.
- Deep audit GĐ4 r1 (opus) đang chạy, cấm ghi DB.
- Anh Dũng: "Ko cần lưu dữ liệu cũ, tôi chưa lưu gì" → không có bản sao lưu trước migration GĐ1, anh chấp nhận. backup_feat002.sql (0 byte) để nguyên.
- Deep audit GĐ4 r1: CHANGES_REQUESTED. Sửa: pending→no_data; rules_ver băm mã nguồn hàm chấm (api+analysis+grade), bỏ hằng điều phối khỏi băm; set_collector trước hub.start; khoảng ngày tab tự về hôm nay; esc trạng thái; suggest_thresholds lấy tốc độ trong [t0+30, t0+35]; golden G1–G15; R3a danh sách cố định #59/#92/#102/#104. LOW 7 (khe 6 s thay cho tiêu chí 50 % mẫu) và LOW 11 (C4 với sự kiện SC cũ) — chấp nhận, ghi chú.
- HIGH: Claude kiểm lại — 31 sự kiện X10 SC 08/12 15:28:30–16:24:00 (#1–4,6,11–15,17–19,21–38) đúng là mô phỏng (mọi mẫu X10=1 trước 19:08 đều sim=1). Chờ anh quyết.
- Anh "Em xoá luôn": Claude xoá 31 sự kiện X10 mô phỏng (SC 08/12 15:28:30–16:24:00, id 1–4,6,11–15,17–19,21–38) trên DB thật; còn 100 sự kiện. Test real: 73 sự kiện còn lại trùng baseline, bảng SC = 26/1/2/1/1/14 (khớp kiểm toán tính tay).
