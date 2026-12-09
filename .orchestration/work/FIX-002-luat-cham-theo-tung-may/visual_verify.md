# Kiểm thử trực quan — FIX-002-luat-cham-theo-tung-may (vòng 1)

- Ngày: 2026-12-09, khoảng 22:10–22:26 (dữ liệu thật đang chạy, có lần nối mới phát sinh trong lúc kiểm thử).
- Trình duyệt: gstack headless `$B` (`~/.claude/skills/gstack/browse/dist/browse.exe`), không dùng Aside, không dùng `mcp__claude-in-chrome__*`.
- URL: `http://127.0.0.1:8000`, viewport 1920x1080 và 1366x768.
- **Không tạo bản ghi test nào.** Không bấm "Lưu", "Bỏ đánh dấu", "Đánh dấu", "Đánh dấu vấn đề lần nối vừa rồi". Network ghi nhận toàn bộ 1193 request đều là `GET` và đều trả `200`. Không sửa code, không restart dịch vụ. `git status --porcelain` trước và sau giống hệt nhau.

## Đối chiếu API (gọi lúc bắt đầu)
- `GET /api/splice-checks/stats?from=2026-12-03&to=2026-12-09`: GM normal 34, warning 1, abnormal 0, stopped 9, idle 4 (48 lần nối); MB idle 1; SB/SC/MC idle 0.
- `GET /api/splice-checks?verdict=idle&from=2026-12-03&to=2026-12-09`: count 5, gồm MB 21:26:11.869, GM 17:44:33.727, GM 16:13:31.162, GM 16:09:54.528, GM 10:09:27.601.
- `GET /api/splice-checks?verdict=warning&machine=GM&...`: 1 bản ghi, GM 08:32:11, rules `["pid_reset"]`.
- `GET /api/splice-checks?verdict=abnormal&machine=GM&...`: count 0.
- `GET /api/splice-checks?machine=GM&from=2026-12-09&to=2026-12-09`: id 202, 15:41:26, status `normal`, rules `[]`.

## Kết quả

| Kịch bản | Bước | Kết quả | Ảnh | Ghi chú |
|---|---|---|---|---|
| 1 | Tab "Bất thường nối giấy", Máy = Tất cả, 03/12–09/12/2026: bảng thống kê có cột "Nối khi máy đứng" ngay sau "Máy dừng sau nối" | PASSED | `screens/01-thong-ke-1920.png`, `screens/01-thong-ke-1366.png` | Thứ tự cột: Vị trí, Lần nối, Bình thường, Cảnh báo, Bất thường, Máy dừng sau nối, **Nối khi máy đứng**, Thiếu dữ liệu, Chờ chấm, Đánh dấu vấn đề, Luật hay gặp. |
| 1 | Số liệu khớp API | PASSED | `screens/01-thong-ke-1920.png` | Màn hình: GM 48, BT 34 (71%), CB 1, BTh 0, dừng 9 (19%), **nối khi máy đứng 4**; MB **nối khi máy đứng 1**, thiếu dữ liệu 2; SB/SC/MC = 0. Khớp API. Luật hay gặp GM: "máy dừng ≤ 30 s sau nối 9 · PID tụt ngoài lúc nối 1". |
| 2 | Kết quả = "Nối khi máy đứng" | PASSED | `screens/02-loc-noi-khi-may-dung-1920.png`, `screens/02-loc-noi-khi-may-dung-1366.png` | Danh sách hiện đúng 5 dòng: MB 21:26:11, GM 17:44:33, GM 16:13:31, GM 16:09:54, GM 10:09:27. Khớp `verdict=idle` (count 5). |
| 2 | Nhãn "Nối khi máy đứng" (viền chấm, chữ phụ) | PASSED | `screens/02-loc-noi-khi-may-dung-1366.png` | Cả 5 nhãn có class `tag v-idle`, `border-style: dotted`, màu chữ `rgb(102,102,102)` = `--text-secondary` (#666666). |
| 3 | Máy = Giấy mặt, Kết quả = Bất thường | PASSED | `screens/03a-GM-bat-thuong-rong-1920.png` | Hiện "Không có lần nối nào khớp bộ lọc". Khớp API (count 0). |
| 3 | Máy = Giấy mặt, Kết quả = Cảnh báo | PASSED | `screens/03b-GM-canh-bao-1920.png`, `screens/03b-GM-canh-bao-1366.png` | Đúng 1 dòng: 2026-12-09 08:32:11 · Giấy mặt · Cảnh báo · "PID tụt ngoài lúc nối". Khớp API (`pid_reset`). |
| 4 | Tra cứu lần GM 15:41:26 | PASSED | `screens/04a-tra-cuu-GM-154126-1920.png` | Lần này giờ là "Bình thường". Kết quả tra cứu: "0 điểm bất thường / 200 mẫu PLC thật (10s trước → 15s sau)", "Không phát hiện điểm bất thường theo các luật hiện có trong cửa sổ này". Quy trình 30 s: sau 30 s máy vẫn chạy 112 m/phút. |
| 4 | Bấm "Xem trên biểu đồ (điểm đỏ)" | PASSED | `screens/04b-xem-bieu-do-GM-1920.png` | Chuyển sang tab Giám sát trực tiếp, URL `?may=GM`, nút Giấy mặt được chọn, tiêu đề "Xem lại lần nối Giấy mặt 2026-12-09 15:41:26 · 200 mẫu PLC thật", có nút "Về hiện tại"; các biểu đồ không có điểm đỏ. |
| 5 | Giám sát trực tiếp: nhãn "Đang xem máy …" và 5 nút chọn máy | PASSED | `screens/05a-live-SB-1920.png`, `screens/05b-live-SC-1920.png`, `screens/05c-live-SC-1366.png` | Bấm "Về hiện tại", rồi chọn Sóng B: "Đang xem máy Sóng B (SB)", URL `?may=SB`; ô: tốc độ 0, xe con 3115, đường kính 543, lực căng 35%, khớp `/api/live?machine=SB` (0 / 3115 / 543 / 35). Chọn Sóng C: "Đang xem máy Sóng C (SC)"; ô: xe con 2987, đường kính 628, lực căng 18%, khớp `/api/live?machine=SC`. Tốc độ trên màn hình 222, API 230: máy đang chạy và hai lần đọc cách nhau vài giây. |
| 6 | Lỗi console / request 4xx-5xx | PASSED | — | `$B console --errors`: không có lỗi console. Network: 1193 request, tất cả `GET` và `200`. Không có 4xx/5xx. |

## Phát hiện phụ (không chặn nghiệm thu)
- **LOW, giao diện:** ở tab "Bất thường nối giấy", bảng thống kê không xuống dòng (`white-space: nowrap`) và rộng khoảng 1301 px. Phần nội dung của `main` chỉ rộng 1148 px (max-width 1180, padding 16), nhưng ô lưới của `main` không có `min-width: 0` nên cả panel bị kéo rộng theo bảng.
  - Ở 1366 px: trang tràn ngang, `scrollWidth` = 1440 so với `innerWidth` = 1366, xuất hiện thanh cuộn ngang khoảng 74 px.
  - Ở 1920 px: các panel lệch khỏi khung giữa (mép phải khoảng 1717 px, trong khi khung `main` kết thúc ở 1550 px).
  - Cột mới "Nối khi máy đứng" (khoảng 114 px) làm tràn nặng hơn. Không có cột này bảng vẫn rộng khoảng 1187 px, tức lỗi tràn đã có từ trước.
  - Cột dài nhất là "Luật hay gặp" (khoảng 399 px, do chuỗi luật của Sóng C). Nội dung vẫn hiện và đọc được đầy đủ.
  - Gợi ý: thêm `min-width: 0` cho các panel trong `main`, để `.abn-stats-wrap` (đã có `overflow: auto`) tự cuộn trong khung; hoặc cho cột "Luật hay gặp" xuống dòng.
  - Tab Giám sát trực tiếp ở 1366 px không bị tràn (`scrollWidth` = 1366).
- Trong lúc kiểm thử có lần nối mới phát sinh (GM 22:19:42, SC 22:14:12), nên ảnh chụp sau có GM 49 lần nối. Số liệu đã đối chiếu ở trên là lúc bắt đầu.

VERDICT: PASSED
