# visual_verify — FEAT-002 GĐ1 (vòng 1)

- Thời gian: 2026-12-09 06:28 – 06:40 (giờ máy chủ)
- Đối tượng: backend thật tại http://localhost:8000 (5 PLC + DB thật), dashboard 1 máy (SC)
- Công cụ: gstack browse (`$B`, Chromium headless, fallback vì máy Windows không có Aside), viewport 1600x1000; API đọc bằng `curl` (GET)
- Chế độ: CHỈ ĐỌC. Không bấm "Ghi lần nối" / "Ghi đứt giấy". Network log cả phiên: 782 request, **100% GET**, 0 POST/PUT/DELETE.

## Bảng kết quả

| Kịch bản | Bước | Kết quả | Ảnh | Ghi chú |
|---|---|---|---|---|
| 1 | Mở http://localhost:8000, trang tải | PASSED | 01-dashboard-t0.png | HTTP 200; chip trạng thái: MySQL OK, 5 máy (Giấy mặt, Sóng B, Mặt B, Sóng C, Mặt C) "kết nối", Dữ liệu thật, TỰ ĐỘNG |
| 1 | Ô số liệu trực tiếp cập nhật theo thời gian | PASSED | 01-dashboard-t0.png, 02-dashboard-t1.png | 06:29:40 → 06:30:18: tốc độ 208→209, xe con 2996→2980, đường kính 936→924, phanh A 1.44→1.34 V; đồng hồ "Cập nhật" chạy |
| 1 | Không lỗi console | PASSED | — | `console --errors`: (no console errors) suốt phiên |
| 2 | Biểu đồ 15 phút có dữ liệu liên tục | PASSED | 01, 02, 08-dashboard-full-end.png | Các đường vị trí xe con / tốc độ / đường kính liền mạch, không đứt đoạn trên màn hình |
| 2 | Khoảng trống quanh 06:09–06:19 | PASSED (ghi chú) | — | API `samples?machine=SC&minutes=30`: trước 06:19:43 mẫu cách 3 s (backend cũ); có lỗ 06:14:41→06:15:12 (31 s, ngay sau lần nối 06:14:26), 06:17:47→06:18:00 (13 s), 06:18:25→06:19:43 (78 s, lúc đổi backend). GM/SB/MB/MC bắt đầu 06:12:44, lỗ 06:12:44→06:18:00 (316 s) và 06:18:25→06:19:43 (78 s). Nằm trong khung đổi backend → chấp nhận |
| 2 | Không khoảng trống sau 06:20 | PASSED | — | SC sau 06:20: 663 khoảng, trung bình 1.001 s, lớn nhất 2.009 s; không có mẫu `ts_est` |
| 3 | Danh sách sự kiện có sự kiện mới sau migration + sự kiện cũ 08/12 | PASSED | 07-abn-old-0812-2328.png | Nhật ký: 06:28:18, 06:21:10, 06:14:26, 06:10:41 (x2) ngày 09/12; tab bất thường liệt kê 60 sự kiện gồm 08/12 (21:22:03 … 23:43:02) |
| 3 | Cửa sổ phân tích sự kiện mới 06:14:26 (id 70) | PASSED (ghi chú) | 03-window-new-0614.png | Biểu đồ có dữ liệu, 25 mẫu PLC thật. "Quy trình 30 s: Thiếu dữ liệu PLC thật sau 14 s (mất kết nối)" — khớp lỗ 31 s trong khung đổi backend |
| 3 | Cửa sổ phân tích sự kiện mới 06:21:10 (id 71, sau đổi backend) | PASSED | 05-window-new-0621.png | 200 mẫu PLC thật (≈ 8 Hz trong 25 s), biểu đồ đầy đủ, quy trình 30 s có kết luận |
| 3 | Cửa sổ phân tích sự kiện cũ 08/12 23:28:13 (id 52) | PASSED | 04-window-old-0812-2328.png | 30 mẫu PLC thật (mẫu dày 500 ms cũ), biểu đồ có dữ liệu, chấm đỏ bất thường hiện |
| 3 | Tab "Bất thường nối giấy" — sự kiện mới (71) | PASSED | 06-abn-new-0621.png | "0 điểm bất thường / 200 mẫu PLC thật", bảng thông số hiển thị, không lỗi |
| 3 | Tab "Bất thường nối giấy" — sự kiện cũ (52) | PASSED | 07-abn-old-0812-2328.png | "3 điểm bất thường / 30 mẫu PLC thật", bảng lý do hiển thị (xe con tụt 881; phanh A 64901 — xem ghi chú N2) |
| 4 | `/api/machines` đủ 5 máy, đúng thứ tự | PASSED | — | GM(1), SB(2), MB(3), SC(4), MC(5); đều `connected: true`; 4 máy mới `provisional: true` |
| 4 | `/api/health` 5 máy `connected: true` | PASSED | — | Cả 5 connected, error rỗng; đọc p50 70–77 ms, p95 88–99 ms, `within_period_pct` 99.7%, target 8 Hz; reads_fail 2–4/~3960; writer `last_error` rỗng; partitions last_ok 2026-12-09 |
| 4 | `/api/live?machine=GM` / `?machine=MC` có số thật | PASSED | — | GM: speed 137, dancer 2803, dia 480, ok=true, sim=false. MC: speed 99, dancer 2973, dia 673, ok=true, sim=false |
| 4 | `/api/samples?machine=SB&minutes=5` ~1 mẫu/giây | PASSED | — | 298 mẫu / 5 phút, khoảng cách trung bình 1.004 s (min 0.749, max 2.039), source=db |
| 4 | `/api/events?machine=ALL&limit=10` có trường `machine` | PASSED | — | Có `machine` (SC, SB…), gồm cả sự kiện SB 06:21:42 |
| 5 | Đối chiếu màn hình với `/api/live?machine=SC` cùng thời điểm | PASSED | — | Đo 3 lần trong trang (đọc DOM rồi fetch ngay): 06:37:43 màn hình 243/2947/764/20 = API 243/2947/764/20 (tốc độ/xe con/đường kính/lực căng); 2 lần sau lệch ≤ 3 đơn vị do API mới hơn 1 chu kỳ (≈1.5 s) |
| 6 | Lỗi console + request 4xx/5xx cả phiên | PASSED | — | 0 lỗi console; 782 request đều 200 |

## Lỗi console / network

- Console: không có lỗi, không có cảnh báo (`console --errors` → "(no console errors)", đọc lại cuối phiên vẫn vậy).
- Network (782 request, tất cả GET, tất cả 200): `/api/live` 577, `/api/health` 115, `/api/events` 40, `/api/samples` 35, `/api/events/{70,71,52}/window` + `/anomalies`, file tĩnh. Không có 4xx/5xx.

## Ghi chú (không tính lỗi GĐ1)

- N1 (lỗi đã biết L10): chữ "ghi dày 500 ms/mẫu trong 30 s sau X10" vẫn hiện ở "Nhật ký sự kiện" trong khi mẫu dày mới là 8 Hz (200 mẫu/25 s). Để GĐ2.
- N2: sự kiện cũ 52 có `brake_a = 64901` (đi cùng `out_vl = -632`), nghĩa là giá trị âm bị đọc thành số không dấu. Màn hình hiện "phanh A đỉnh 64901 cnt" và luật bất thường báo "bão hoà 792%" / "nhảy bậc Δ+64881". Đây là dữ liệu cũ; plan FEAT-003 đã nêu việc đổi các giá trị > 32767 sang số âm. Hiển thị không lỗi.
- N3: có 2 sự kiện nối trùng nhau của SC lúc 2026-12-09 06:10:41 (id 68 và 69), nằm trong khung đổi backend. Có thể do 2 tiến trình cùng ghi trong lúc chuyển. Nên kiểm tra xem có cần xoá bản trùng không (không xử lý ở đây vì chỉ đọc).
- N4: `events.ts` trả về không có phần mili-giây (vd `06:28:18`), còn `samples` có `.xxx`. Plan §3.1-5 ghi events dùng DATETIME(3); có thể là đầu ra API làm tròn hoặc mili-giây = 0. Chỉ ghi chú.
- N5 (UX đã có từ trước): trục X của biểu đồ cửa sổ nối chia theo số mẫu, không theo thời gian. Ở sự kiện 06:14:26, đoạn 06:14:18→06:14:27 (mẫu 3 s) rộng bằng 06:14:27→06:14:29 (mẫu dày), làm méo hình dạng theo thời gian.
- N6: thư mục trạng thái `.gstack/` của công cụ browse (đã có từ 08/12, tự gitignore) được cập nhật log daemon. Ngoài ra có 1 file nháp `.gstack_cmp_tmp.js` lỡ chép vào gốc repo lúc 06:37 và đã xoá ngay. `git status --porcelain` sau đó giống lúc bắt đầu.

VERDICT: PASSED
