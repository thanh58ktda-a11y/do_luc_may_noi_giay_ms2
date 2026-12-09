# FIX-001 — Phân tích sự kiện nối/đứt bị lẫn dữ liệu mô phỏng và bấm trùng

**Mức:** L1 (không đổi schema DB, không xóa dữ liệu, không đụng PLC) · **Mode:** A
**Cần khởi động lại backend:** có (sửa `backend/app/*`), anh tự khởi động lại.

## 1. Hiện trạng (đã kiểm chứng ngày 08/12/2026)
- Từ 15:27:47 đến 15:47, backend mất PLC nên tự chuyển sang mô phỏng, và **mẫu mô phỏng vẫn được ghi vào `samples`** (cột `sim = 1`): 8.694/9.611 mẫu.
- **Bộ mô phỏng tự tạo X10 = 1**, nên collector ghi thêm sự kiện `splice` "Tự động: X10 = 1" vào `events` (id 11 lúc 15:36:00, id 12 lúc 15:37:30) như một lần nối thật, kèm ghi dày 20 Hz.
- **"Xem lực" và tab "Bất thường"** phân tích mọi mẫu trong cửa sổ mà không phân biệt `sim`. Ba sự kiện bấm tay lúc 15:35:10, 15:35:12, 15:35:14 (Đứt, Nối, Đứt) được phân tích trên số giả.
- **Nút Đứt/Nối không có kiểm tra nào**: bấm 3 lần trong 4 giây thì ghi 3 sự kiện.
- **Kiểm tra "30 s"** dùng chung câu "sau thời điểm nối" cho cả sự kiện Đứt. Màn hình Xem lực luôn ghi "Xem lại lần nối" và "Tại lúc X10 = 1", kể cả với sự kiện Đứt.

## 2. Thay đổi

### B1. Collector — mô phỏng không được sinh dữ liệu "thật" (`backend/app/collector.py`)
- Khi `sim = True`: **không** tạo sự kiện `splice` tự động, **không** bật ghi dày, **không** hiện cảnh báo "Bắt đầu nối giấy".
- Đường vào/ra mô phỏng phải đặt lại `_prev_splice` để không sinh sườn lên giả khi PLC kết nối lại.
- (Tùy câu hỏi Q4) Không ghi mẫu `sim` vào MySQL/bộ đệm. Dashboard trực tiếp vẫn hiển thị số mô phỏng như hiện nay.

### B2. API phân tích chỉ dùng dữ liệu thật (`backend/app/api.py`, `backend/app/analysis.py`)
- `_load_event` / `_build_window` / `event_anomalies`: tách các mẫu `sim = 1` hoặc `ok = 0` ra. Chỉ phân tích và vẽ mẫu thật.
- Thêm vào cả hai response khối `data_quality = {real, sim, total, verdict}`, trong đó `verdict` ∈ `real | mixed | sim_only | no_data`.
- Không có mẫu thật thì `post_check.verdict = "no_real_data"`, text "Không có dữ liệu PLC thật quanh sự kiện (đang mô phỏng / mất PLC)". Không chạy luật bất thường trên số giả.
- `GET /api/events`: mỗi sự kiện có thêm `data` (`real | sim | none`), lấy từ mẫu ±2 s quanh sự kiện. Dùng **một** truy vấn gom (EXISTS / GROUP BY theo cửa sổ), không chạy N truy vấn.
- `_post_check` phân biệt loại sự kiện:
  - `splice`: giữ logic cũ (sau khi nối, nếu đứt thì ≤ 30 s tốc độ về 0).
  - `break`: kiểm tra tốc độ có tụt về ≤ 5 m/phút trong 30 s sau lúc bấm không. Không tụt → verdict `break_unconfirmed`, text "Tốc độ không giảm sau khi ghi Đứt — kiểm tra lại có đứt thật không".

### B3. Chặn bấm trùng (`backend/app/api.py`)
- `POST /api/events` với `splice`/`break`: nếu sự kiện **bấm tay** trước đó (note không bắt đầu bằng "Tự động:") cách chưa tới **N giây** (Q1) thì trả `409` kèm text "Vừa ghi <loại> lúc hh:mm:ss". Sự kiện tự động X10 không bị chặn.
- (Tùy Q2) Lúc PLC mất / đang mô phỏng: vẫn cho ghi nhưng note tự thêm "[lúc ghi: mất PLC]", hoặc chặn hẳn.

### B4. Giao diện (`backend/frontend/app.js`, `style.css`)
- Bấm **Đứt** thì hỏi xác nhận (`confirm`). Lỗi 409 thì hiện lý do.
- Danh sách sự kiện ở cả hai tab: sự kiện có `data = sim` thì có nhãn xám "mô phỏng", `none` thì "không dữ liệu".
- Xem lực / Tra cứu: `verdict` khác `real` thì hiện dải cảnh báo "Dữ liệu mô phỏng / thiếu — không dùng để kết luận". Tiêu đề và nhãn đổi theo loại ("lần nối" / "lần đứt", "Tại thời điểm sự kiện").

## 3. Ngoài phạm vi
- **Không xóa** dữ liệu mô phỏng cũ (15:27 → 15:47) và 2 sự kiện giả id 11, 12. Nếu anh muốn dọn thì làm việc riêng mức L2, có bảng đối chiếu số dòng.
- Không đổi schema. Không thêm cột `events.source` (phân biệt tay/tự động bằng tiền tố note "Tự động:" như hiện có).

## 4. Thay đổi DB
Không đổi schema, không migration. Chỉ thay đổi **dữ liệu ghi mới**: không còn sự kiện tự động giả. Theo Q4 có thể thêm: không ghi mẫu `sim`.

## 5. Câu hỏi nghiệp vụ cho anh
1. **Q1 — Chặn bấm trùng:** bấm Nối/Đứt bằng tay cách nhau dưới bao nhiêu giây thì từ chối? Em đề xuất 10 s.
2. **Q2 — Bấm Nối/Đứt lúc mất PLC:** vẫn cho ghi và tự gắn chú thích "[lúc ghi: mất PLC]" (đề xuất), hay chặn hẳn?
3. **Q3 — Kiểm tra sự kiện Đứt:** sau khi bấm Đứt, nếu 30 s mà tốc độ không về ≤ 5 m/phút thì gắn "chưa xác nhận đứt". Anh đồng ý ngưỡng 30 s / 5 m/phút chứ?
4. **Q4 — Mẫu mô phỏng:** thôi không ghi vào DB nữa (đề xuất, DB chỉ chứa số thật), hay vẫn ghi với `sim = 1`?
5. **Q5 — Xác nhận khi bấm Đứt:** có cần hộp thoại "Xác nhận ghi ĐỨT GIẤY?" không? Đề xuất có, riêng nút Nối thì không hỏi.

## 6. Kiểm tra
- `compileall` + `node --check`.
- Script `test_logs/check_fix001.py` gọi trực tiếp các hàm: chạy `_tick` ở chế độ mô phỏng thì không có sự kiện tự động; `_build_window`/`detect_anomalies` trên tập mẫu trộn chỉ dùng mẫu thật; `_post_check` cho `break` có tụt / không tụt tốc độ; chặn bấm trùng (409); `list_events` gắn `data`. Chạy trên dữ liệu thật trong DB, chỉ đọc, và đối chiếu 3 sự kiện 15:35 phải ra `sim_only`.
- Sau khi anh khởi động lại backend: subagent kiểm toán code, rồi subagent kiểm thử trực quan (không bấm ghi sự kiện).

## 7. Điều kiện trước khi code
Cây git phải sạch: `backend/app/modbus_client.py` đang có sửa chưa commit (bản tự tạo lại kết nối Modbus), anh commit trước.
