# ĐỀ BÀI CHO SUBAGENT KIỂM TOÁN — KIỂM THỬ TRỰC QUAN FEAT-002 (GĐ1)

Dự án: `D:\May_Noi_GIAY_MS2` · Hồ sơ dự án: `D:\May_Noi_GIAY_MS2\.orchestration\PROJECT.md` · Hồ sơ công việc: `D:\May_Noi_GIAY_MS2\.orchestration\work\FEAT-002-giam-sat-5-vi-tri` (gọi là F)

Dùng trình duyệt gstack `/browse` (không dùng mcp__claude-in-chrome). KHÔNG sửa code, KHÔNG commit, KHÔNG restart dịch vụ.

## Bối cảnh bắt buộc đọc
- `F/plan.md` (mục GĐ1) và `F/task_spec.json` (acceptance_criteria của GĐ1).
- Backend đang chạy là **bản thật nối với 5 PLC và DB thật** tại http://localhost:8000. GĐ1 chưa làm giao diện 5 máy — giao diện hiện tại vẫn là dashboard 1 máy (Sóng C, mã `SC`); GĐ2 mới làm trang tổng quan 5 máy.
- DB thật vừa migrate sang bảng mới (`samples2`, `splice_samples`, `events` có cột `machine`). Mốc migration: ~06:09–06:19 ngày 2026-12-09.

## RÀNG BUỘC AN TOÀN (khác mẫu chung)
- **CHỈ ĐỌC.** KHÔNG bấm nút "Nối", "Đứt" hay bất kỳ nút nào tạo/sửa/xoá sự kiện, KHÔNG gửi POST/PUT/DELETE. Đây là dữ liệu sản xuất thật. Bỏ qua yêu cầu "tạo → sửa → xoá" của mẫu chung.
- Không ghi file nào ngoài `F/visual_verify.md` và `F/screens/*`.

## Kịch bản
1. Mở http://localhost:8000 — trang tải, không lỗi console, các ô số liệu trực tiếp (lực căng, tốc độ, đường kính…) cập nhật theo thời gian (chụp 2 ảnh cách nhau vài giây, giá trị/đồng hồ thay đổi).
2. Biểu đồ 15 phút có dữ liệu liên tục; ghi nhận nếu có khoảng trống quanh 06:09–06:19 (khoảng đổi backend — chấp nhận được nếu có, chỉ ghi chú) và **không** có khoảng trống sau 06:20.
3. Danh sách sự kiện: có các sự kiện nối mới sau migration (vd 06:10:41, 06:14:26 ngày 09/12) và sự kiện cũ (ngày 08/12). Mở cửa sổ phân tích 1 sự kiện cũ và 1 sự kiện mới → biểu đồ cửa sổ nối có dữ liệu, tab/phần "bất thường" hiển thị được (không lỗi).
4. API (GET, đọc bằng trình duyệt hoặc curl): `/api/machines` liệt kê đủ 5 máy theo thứ tự GM, SB, MB, SC, MC; `/api/health` cả 5 máy `connected: true`; `/api/live?machine=GM` và `?machine=MC` trả số liệu thật (khác null); `/api/samples?machine=SB&minutes=5` có mẫu ~1 mẫu/giây; `/api/events?machine=ALL&limit=10` có trường `machine`.
5. Đối chiếu 1–2 con số trên màn hình với `/api/live` cùng thời điểm.
6. Ghi lỗi console và mọi request 4xx/5xx trong suốt phiên.

## Tiêu chí
- Số liệu phải hiện trên màn hình (API 200 chưa đủ). Không hiện / lỗi 5xx / lỗi JS = FAILED_NEED_FIX.
- Chữ giao diện cũ "Ghi dày 500 ms" là lỗi đã biết (L10, để GĐ2) — chỉ ghi chú, không tính lỗi.

## Đầu ra
Ảnh: `F/screens/<stt>-<ten>.png`. File `F/visual_verify.md`: bảng `Kịch bản | Bước | PASSED/FAILED_NEED_FIX | Ảnh | Ghi chú`, mục lỗi console/network.
Dòng cuối: `VERDICT: PASSED` hoặc `VERDICT: FAILED_NEED_FIX`.
