# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM THỬ TRỰC QUAN FIX-002-luat-cham-theo-tung-may

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` (mục 4 "Dịch vụ, URL, tài khoản test" và mục 11 "Kiểm thử trực quan") · Hồ sơ công việc: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-002-luat-cham-theo-tung-may`

Dùng trình duyệt gstack `/browse` (không dùng `mcp__claude-in-chrome__*`). Trên Windows không có Aside → dùng trình duyệt headless `$B` = `~/.claude/skills/gstack/browse/dist/browse.exe` (đọc `~/.claude/skills/browse/SKILL.md` phần "Browser fallback"). Thao tác như người dùng thật. KHÔNG sửa code, KHÔNG commit, KHÔNG restart dịch vụ.

**ĐÂY LÀ HỆ THỐNG THẬT, CHỈ ĐỌC:** không bấm "Lưu", "Bỏ đánh dấu", hay bất kỳ nút ghi nào (PUT/POST/DELETE) — chỉ được mở form "Đánh dấu" rồi bấm "Huỷ". Không bấm "Đánh dấu vấn đề lần nối vừa rồi" nếu nó dẫn tới lưu. Không tạo dữ liệu test.

Backend đang chạy tại `http://127.0.0.1:8000` đã nạp code FIX-002 và đã chấm lại xong 263 lần nối (rules_ver `g5.0`).

## Kịch bản (rộng 1920 và 1366)
1. Tab **Bất thường nối giấy**, Máy = Tất cả, khoảng ngày có 09/12/2026: bảng thống kê có cột **"Nối khi máy đứng"** (sau "Máy dừng sau nối"); số trên bảng khớp `GET /api/splice-checks/stats?from=2026-12-03&to=2026-12-09` (đặc biệt GM: bình thường 34, cảnh báo 1, bất thường 0, máy dừng 9, nối khi máy đứng 4; MB: nối khi máy đứng 1).
2. Bộ lọc **Kết quả = "Nối khi máy đứng"**: danh sách hiện đúng các lần GM 09/12 10:09:27, 16:09:54, 16:13:31, 17:44:33 và MB 21:26:11, mỗi dòng có nhãn "Nối khi máy đứng" (viền chấm, màu chữ phụ); khớp `GET /api/splice-checks?verdict=idle&from=...&to=...`.
3. Bộ lọc **Máy = Giấy mặt, Kết quả = Bất thường** → danh sách rỗng ("Không có lần nối nào khớp bộ lọc"). **Kết quả = Cảnh báo** → 1 dòng GM 09/12 08:32:11 với luật "PID tụt ngoài lúc nối".
4. Bấm **Tra cứu** ở lần GM 15:41:26 (trước đây "Bất thường" vì PID tụt): kết quả 0 điểm bất thường; bấm "Xem trên biểu đồ (điểm đỏ)" → tab Giám sát chuyển sang máy **Giấy mặt**, tiêu đề "Xem lại lần nối Giấy mặt …".
5. Tab **Giám sát trực tiếp**: nhãn "Đang xem máy …" và 5 nút chọn máy vẫn hoạt động (đổi sang Sóng B rồi Sóng C, số ô đổi theo `/api/live?machine=`).
6. Không có lỗi console, không có request 4xx/5xx (ghi lại nếu có).

## Tiêu chí
- Nội dung PHẢI hiện trên màn hình (API trả 200 chưa đủ). Không hiện = FAILED_NEED_FIX.
- Số liệu trên màn hình khớp API với ít nhất 1–2 bản ghi mỗi kịch bản.

## Đầu ra
Ảnh: `D:\May_Noi_GIAY_MS2\.orchestration\work\FIX-002-luat-cham-theo-tung-may\screens\<stt>-<ten>.png`. File `...\FIX-002-luat-cham-theo-tung-may\visual_verify.md`: bảng `Kịch bản | Bước | PASSED/FAILED_NEED_FIX | Ảnh | Ghi chú`. Ghi rõ "không tạo bản ghi test nào".
Chỉ được ghi: thư mục `screens/` và file `visual_verify.md` (và thư mục tạm `.gstack/` của trình duyệt).
Dòng cuối: `VERDICT: PASSED` hoặc `VERDICT: FAILED_NEED_FIX`.
