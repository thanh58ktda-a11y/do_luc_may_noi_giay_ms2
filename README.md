# Giám sát lực căng – Máy nối giấy sóng 2

Hệ thống đọc **chỉ đọc** dữ liệu máy nối giấy qua Modbus TCP (PLC Fatek + biến tần
Farwide ACS580), ghi vào **MySQL**, và hiển thị dashboard chẩn đoán nguyên nhân
đứt giấy / xe con bị kéo hết về.

- `backend/` – API FastAPI + bộ thu thập Modbus nền
- `frontend/` – dashboard tĩnh (HTML/CSS/JS + Chart.js đóng gói sẵn, chạy offline)
- `config/tags.json` – bảng địa chỉ Modbus + ngưỡng cảnh báo (sửa ở đây, không cần sửa code)
- `.env` – cấu hình MySQL và IP thiết bị

## 1. Yêu cầu

- Python **3.11+** (máy hiện chưa có `python` trong PATH; có thể dùng `uv python install 3.12`)
- MySQL 8.x (ứng dụng tự tạo database nếu tài khoản có quyền `CREATE`)

## 2. Cài đặt

```powershell
cd d:\Noi_giay_may_song2

uv venv .venv
uv pip install -r backend/requirements.txt
```

Hoặc với pip thường:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r backend/requirements.txt
```

## 3. Cấu hình `.env`

```ini
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=mat_khau
DB_NAME=paper_tension

PLC_IP=192.168.111.13
PLC_PORT=502

```

- Ứng dụng tự chạy `CREATE DATABASE IF NOT EXISTS paper_tension` rồi tạo bảng `samples`, `events`.
- **Không có chế độ mô phỏng** (bỏ từ 08/12/2026): mất PLC thì dashboard hiện "—" và
  cảnh báo "MẤT KẾT NỐI PLC", không lưu gì vào DB. Cột `samples.sim` chỉ còn cho dữ liệu cũ.

## 4. Chạy

```powershell
.venv\Scripts\activate
uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
```

Mở <http://localhost:8000> — API docs ở <http://localhost:8000/docs>.

Mở từ máy khác trong nhà máy: `http://<IP-máy-chủ>:8000` (mở firewall cổng 8000).

## 5. API

| Endpoint | Ý nghĩa |
|---|---|
| `GET /api/health` | Trạng thái MySQL, PLC, biến tần, chế độ burst |
| `GET /api/live` | Mẫu mới nhất + cảnh báo chẩn đoán |
| `GET /api/samples?minutes=15` | Chuỗi thời gian (tự giảm mẫu cho biểu đồ) |
| `GET /api/stats?hours=24` | KPI: mô-men đỉnh, số mẫu xe con cạn, tỷ lệ nối/đứt |
| `GET/POST /api/events` | Sự kiện `splice` / `break` / `note`; POST chỉ ghi sự kiện (không kích hoạt ghi dày) |
| `GET /api/tags` | Bảng địa chỉ và ngưỡng đang dùng |

## 6. Nhịp lấy mẫu (anh Dũng chốt 08/12/2026)

- Luôn đọc Modbus **20 lần/giây** (dashboard trực tiếp, bắt tín hiệu X10).
- Ghi MySQL **1 mẫu / 3 giây** khi chạy bình thường (`save_period_s` trong `config/tags.json`).
- Khi **X10 = 1** (nối giấy): ghi **1 mẫu / 500 ms** trong **30 giây** kể từ X10
  (`burst_period_s`, `burst_post_s`; `burst_pre_s = 0` → không ghi trước X10).
  Cột `is_burst = 1` đánh dấu các mẫu này.
- Bấm "Ghi lần nối" / "Ghi đứt giấy" chỉ ghi sự kiện, không ghi dày.
- Chỉ lưu số PLC thật: mất PLC thì không lưu, cứ 2 giây thử kết nối lại.

## 7. Bản đồ Modbus (đã kiểm chứng trên máy 08/12/2026)

Xem chi tiết ở [docs/plc-map.md](docs/plc-map.md) — đã đối chiếu trực tiếp với chương trình
PLC (file comment WinProladder) và màn hình HMI Weintek:

- `R` → holding (địa chỉ = số R); `D` → holding (6000 + số D); `X` → **coil** (1000 + số X);
  `M` → coil (2000 + số M). PLC trả lời mọi unit id.
- Các ô HMI: Tốc độ `R114`, Vị trí `R500`, Đường kính `R1004`, Scale ĐK `D1020`,
  Lực căng % `R3820`, Kp `R510`, P Out `R520`, R/Rmax `R524`, PID Out `R528`,
  Phanh Max `R540`/`R640`, Base Out `R544`, VL Out `R554`.
- Ngõ ra analog: phanh A/B `R3904`/`R3905`, mô-men→AI2 `R3906`, giới hạn tốc độ→AI1 `R3907`
  (thang **8191 = 10 V**).
- **X10 (coil 1010) = tín hiệu bắt đầu nối giấy** → phần mềm tự ghi Event("splice")
  và lưu 500 ms/mẫu (2 mẫu/giây) trong 30 giây sau X10 (ổn định: 3 giây/mẫu); bấm "Xem lực" trên dashboard để tra cứu.
- Biến tần Farwide: **tạm tắt** (`"enabled": false` trong [config/tags.json](config/tags.json))
  vì địa chỉ Modbus của hãng chưa có — trước đây đọc unit 2 trả về chính thanh ghi PLC.

## 8. Chưa có MySQL: bộ đệm JSON (mặc định 2 giờ)

Khi chưa kết nối được MySQL, dữ liệu được ghi vào `data/buffer.json`
(`BUFFER_HOURS=2`, `BUFFER_FILE` trong `.env`) — nạp lại khi khởi động, tự xoá
qua 2 giờ. Dashboard vẫn xem biểu đồ, nhật ký, "Xem lực" như bình thường
(API trả `source: "json-buffer"`). Mỗi 60 giây chương trình tự thử lại MySQL;
khi DB xuất hiện thì tự chuyển sang ghi DB. Sự kiện trong bộ đệm có **id âm**
(id dương là của MySQL).

## 9. Quy trình 30 s và tab "Bất thường nối giấy"

- Mỗi lần nối (X10) được kiểm tra: **nếu đứt, trong 30 s máy sóng phải về 0**
  (`R114 ≤ 5 m/phút`) — kết quả hiện ở "Quy trình 30 s" trong cửa sổ xem lại.
- Tab **"Bất thường nối giấy"**: chọn một lần nối → toàn bộ thông số tại thời điểm
  X10 = 1 + bảng điểm bất thường (hàng đỏ = nghiêm trọng, kèm lý do):
  xe con chạm cữ cạn, phanh nhảy bậc 4096/8191, PID bị RST, lệnh mô-men nhảy,
  giới hạn tốc độ về 0, tốc độ tụt về 0, lực căng chạm trần.
- Điểm đỏ cũng được vẽ lên 3 biểu đồ khi mở cửa sổ xem lại.


## 8. An toàn

- Chương trình **chỉ đọc** (read holding/input registers), không ghi coil/register nào.
- Không nạp (download) chương trình xuống PLC/HMI. Sao lưu trước khi thao tác tại máy.
