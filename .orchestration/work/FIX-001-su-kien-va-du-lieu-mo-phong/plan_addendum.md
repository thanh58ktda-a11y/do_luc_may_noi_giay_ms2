# FIX-001 — Bổ sung (anh Dũng yêu cầu trong phiên 08/12/2026, sau khi duyệt plan)

1. **Nhịp lưu mẫu** — anh viết: "lấy mẫu hiện tại nếu chạy ổn định thì lấy mẫu 3s/lần, trong trường hợp có tín hiệu x10 thì lưu 1s/lần trong vòng 30s từ khi nhận được tín hiệu x10". Trả lời 2 câu hỏi: trước X10 "Bỏ, chỉ 30 s sau X10"; nút bấm tay "Không, chỉ X10".
   - `config/tags.json`: `burst_pre_s` 10→0, `burst_post_s` 15→30, thêm `save_period_s: 3`, `burst_period_s: 1` (chỉ các khóa nhịp, không đụng địa chỉ thanh ghi). `backend/app/tags.py` đọc 2 khóa mới.
   - `collector.py`: lưu 1 mẫu / `save_period_s`; X10 → 1 mẫu / `burst_period_s` trong `burst_post_s`, lưu ngay mẫu tại X10. `api.py`: bấm tay không gọi `trigger_burst`.
2. **Bỏ hẳn mô phỏng** — anh viết: "Bỏ hẳn dữ liệu mô phỏng đi, mất dữ liệu thì không hiển thị gì để tôi còn biết".
   - `collector.py`: xóa `_simulate`, mất PLC thì số = None, `ok=False`, không lưu, dò lại mỗi 2 s sau ≥ 3 lỗi. `analysis.evaluate`: cảnh báo "MẤT KẾT NỐI PLC" mức serious. `config.py`/`main.py`/`api.py` (health): bỏ `simulate` (`.env` còn `SIMULATE=auto` nhưng Settings `extra="ignore"` nên bị bỏ qua). Frontend: ô "Dữ liệu" = "mất" (đỏ) và "Đọc PLC lần cuối". README, `.env.example` cập nhật.
   - Phân tích sự kiện vẫn giữ xử lý `sim` cho **dữ liệu cũ** đã lưu (15:27 → 16:25 ngày 08/12/2026).
3. **Kết nối Modbus** (việc L0 gộp vào): backend chạy lâu thì `ModbusTcpClient.connect()` thất bại mãi trong khi socket mở ngay sau đó lại được (ghi nhận 16:29:53). `modbus_client.py` tự mở socket (`create_connection`, thử 2 lần), gán `client.socket`, lỗi ghi lý do OSError thật.
4. Sửa R2-01 (lỗi nhãn không làm mất danh sách MySQL) và R2-05 (thông báo cảnh báo màu vàng).
