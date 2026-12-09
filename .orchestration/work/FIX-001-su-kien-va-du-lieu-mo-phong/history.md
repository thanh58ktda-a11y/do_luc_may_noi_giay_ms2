# History FIX-001

- 2026-12-08 DRAFT_PLAN (claude): plan.md + task_spec.json. Chờ Cổng PLAN.
- 2026-12-08 PLAN_APPROVED (anh Dũng: "Duyệt", đề xuất mặc định Q1–Q5)
- 2026-12-08 IN_DEVELOPMENT (claude). Ghi chú: modbus_client.py chưa commit, ngoài scope.
- 2026-12-08 16:25 Anh Dũng chọn khởi động lại ngay → backend PID 116688 chạy code FIX-001 (chưa kiểm toán).
- 2026-12-08 READY_FOR_REVIEW → CHANGES_REQUESTED (subagent vòng 1: R1-01 HIGH, R1-02..06 LOW)
- 2026-12-08 AUDIT_PASSED vòng 2 (APPROVED, 5 LOW). Sau đó IN_DEVELOPMENT lại: anh Dũng yêu cầu nhịp lưu 3 s / X10 1 s trong 30 s ("Bỏ, chỉ 30 s sau X10", "Không, chỉ X10"); backend 116688 mất PLC lúc 16:29:53 dù tiến trình riêng kết nối được.

## 2026-12-08 17:22 — sửa sau kiểm toán vòng 3 + hiển thị tín hiệu analog (claude)
- R3-01: _post_check: covered = có mẫu ≥ mốc 30 s; gap khi chưa có mẫu ≥ mốc (quá grace) hoặc hở > 2 × save_period_s; _fetch_post_s nạp 30 s + nhịp dài nhất + 1 (=34 s).
- R3-02: _probe_after tính bằng time.monotonic() sau khi đọc xong.
- R3-03: bỏ chữ "20 Hz" cũ (collector, app.js, index.html, README).
- R3-04: thêm test nhịp 3 s pha 0/0.5/1.2/2.9, hở giữa chừng, cửa sổ nạp, PLC chậm → test_logs/check_fix001.r3fix.out.txt: 52/52 ĐẠT.
- Yêu cầu anh Dũng "Ô số + biểu đồ": hàng ô "Tín hiệu điều khiển lực (analog 0–10 V)" (phanh A/B → van, mô-men → AI2 kèm Nm, giới hạn tốc độ → AI1 kèm rpm); biểu đồ phanh count đổi thành biểu đồ 4 đường V. Ảnh: .gstack/browse-reports/2026-12-08-1719/screenshots/ (console không lỗi).
- Đã hết 3 vòng kiểm toán (vòng 3 có HIGH) → chờ anh quyết vòng 4. Backend chưa khởi động lại (thay đổi Python chưa chạy).

## 2026-12-08 17:55 — kiểm toán vòng 4 + khởi động lại (claude)
- Anh Dũng: "Audit then restart". Vòng 4 APPROVED (0 CRITICAL/HIGH; R4-01 MEDIUM, R4-02..05 LOW). git/md5 trước-sau giống nhau.
- Sửa thêm sau vòng 4: R4-01 verdict `zero_near_limit` khi máy về 0 giữa mẫu trước mốc 30 s và mẫu sau mốc; R4-05 cửa sổ nạp 36 s. Test 54/54 (test_logs/check_fix001.r4fix.out.txt). Phần sửa này chưa qua kiểm toán độc lập.
- Để lại: R4-02 (điểm bất thường chỉ trên đường phanh A), R4-03 (trục V giãn khi số ngoài dải), R4-04 (docs/plc-map.md vùng cấm còn "20 Hz").
- Khởi động lại backend: PID 122124 (tab c1), PLC kết nối, MySQL OK.

## 2026-12-08 18:31 — R4-02, R4-03 + đổi bố cục biểu đồ (claude)
- Anh Dũng: "Sửa luôn R4-02 và R4-03 đi, bỏ biểu đồ Lực căng đặt ... Tách biểu đồ tín hiệu analog thành 2 biểu đồ, 1 cái là lực phanh tách riêng, hai mô men AI1 và AI2 tách thành 1 biểu đồ riêng".
- Bỏ biểu đồ Lực căng đặt (ô số R3820 vẫn giữ). Biểu đồ "Lực phanh A / B" (V) + "Biến tần lô dancer: mô-men AI2 / giới hạn tốc độ AI1" (V).
- R4-02: điểm bất thường đặt theo mã quy tắc (RULE_KEY): brake_sat_A/brake_jump/pid_reset → phanh A, brake_sat_B → phanh B, torque_high/torque_jump → AI2, speed_limit_zero → AI1, còn lại → vị trí xe con.
- R4-03: trục V cố định 0–10,5; số > 8191 ghim ở 10,5 V + dấu tam giác đỏ "Ngoài dải 0–10 V", tooltip hiện giá trị thật. Đường cong monotone (không vọt quá giá trị).
- Kiểm: node --check OK; ảnh .gstack/browse-reports/2026-12-08-1719/screenshots/split_live2.png (thật) và split_fake.png (dữ liệu giả vẽ trong trình duyệt: điểm bất thường đúng đường, ngoài dải ghim đỏ); console không lỗi. Chỉ đổi frontend tĩnh, không cần khởi động lại.

## 2026-12-08 18:35 — chẩn đoán "biểu đồ thẳng khi nối" (claude, chỉ đọc)
- Sự kiện 43 (18:27:26, Nối, note rỗng) là bấm tay → theo anh chốt không ghi dày; mẫu 3 s/lần.
- LỖI GỐC (có từ commit đầu af25ada): config/tags.json đặt tên coil `x10_splice`, `x6_left`, `x9_right` nhưng code dùng `splice_sig`, `at_left`, `at_right` → collector bỏ 3 giá trị này. Bằng chứng: DB từ 17:54 có 0 mẫu splice_sig=1, 0 mẫu is_burst; /api/live splice_sig=None; đọc PLC trực tiếp trả x10_splice=False, x9_right=True.
- Hệ quả: chưa bao giờ tự ghi sự kiện X10, chưa bao giờ ghi dày 1 s, quy tắc "xe con ở cữ trái (X6)" không chạy.
- Số liệu quanh 18:27:26 thật sự gần như không đổi: R3906 = 2000, R3907 = 1100 cố định; phanh A giảm bậc 17 count ~12 s; phanh B dao động 3228–3333.

## 2026-12-08 18:44 — sửa X10/X6/X9 + ghi dày 500 ms (claude)
- Anh Dũng: "có thế ghi mẫu là 500ms ... Hãy sửa lỗi x10, x6, x9 luôn".
- collector.TAG_ALIASES: x10_splice→splice_sig, x6_left→at_left, x9_right→at_right (không đổi tên trong config/tags.json).
- config/tags.json burst_period_s 1 → 0.5; mặc định tags.py 0.5; chữ hiển thị "500 ms/mẫu" (app.js, index.html, README, cảnh báo splice_start lấy từ cấu hình).
- Test 57/57 (test_logs/check_fix001.x10fix.out.txt). Khởi động lại backend 18:43: /api/live splice_sig=False, at_left=False, at_right=False (trước là None).
- Chưa kiểm toán độc lập phần này; chưa thấy một lần X10 = 1 thật (cần chờ lần nối kế tiếp).

## 2026-12-08 19:25 — kiểm toán vòng 5 (anh Dũng: "Kiểm toán độc lập phần sửa X10 đi")
- VERDICT: APPROVED (0 CRITICAL/HIGH; R5-01, R5-02 MEDIUM; R5-03..07 LOW). git/md5 trước-sau giống nhau.
- Xác nhận thật: 19:08:29 sự kiện id 44 "Tự động: X10 = 1"; 56 mẫu ghi dày 19:08:29–19:08:59 nhưng chỉ 31 giá trị ts khác nhau (cột samples.ts là DATETIME không phần lẻ giây → R5-02).
- Chưa sửa R5-01..07; chờ anh quyết.

## 2026-12-08 20:10 — sửa R5-01, R5-02 (anh Dũng: "Sửa cả 2")
- R5-01: api._row_from_sample thêm DIGITAL_KEYS → quy tắc at_left chạy trên dữ liệu MySQL.
- R5-02 (phần code, không đổi DB): order_by(Sample.ts, Sample.id) ở /api/samples và _load_event; app.js ghép điểm bất thường theo ts + value khi trùng ts.
- Test 60/60 (test_logs/check_fix001.r5fix.out.txt): sự kiện 44 có 61 mẫu, 25 mẫu trùng ts.
- Khởi động lại backend 20:09. Trình duyệt: sự kiện 44 brake_jump 19:08:31 vẽ đúng 864 (trước lệch sang 635); console không lỗi.
- Còn mở: đổi cột samples.ts/events.ts sang DATETIME(6) (L2, cần Cổng DB); R5-03..07 LOW. Chưa kiểm toán độc lập phần sửa R5.

## 2026-12-08 20:46 — thêm biểu đồ yếu tố ảnh hưởng (anh Dũng: "hãy thêm vào biểu đồ để có nhìn đầy đủ yếu tố ảnh hưởng")
- Biểu đồ "Tốc độ máy & đường kính cuộn" (2 trục: m/phút trái, mm phải) và "Thành phần lệnh phanh A" (VL Out, Base Out, PID Output, count).
- RULE_KEY: speed_zero/speed_drop → speed_mpm (biểu đồ tốc độ), pid_reset → pid_out (biểu đồ thành phần).
- Chỉ frontend tĩnh, không cần khởi động lại. node --check OK; ảnh full_live.png, full_ev44.png; console không lỗi.
