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
```

- 5 máy nối giấy (mã, tên, IP) và bảng địa chỉ PLC chung nằm trong
  [config/tags.json](config/tags.json): GM Giấy mặt .16 · SB Sóng B .15 · MB Mặt B .14 ·
  SC Sóng C .13 · MC Mặt C .12.
- **Bảng dữ liệu tạo bằng migration, ứng dụng không tự tạo bảng** (FEAT-002):
  `backend/migrations/feat002_up.sql` (xem mục 10). Chưa chạy migration thì ứng dụng
  vẫn đọc PLC nhưng chỉ ghi bộ đệm `data/spool/`, `/api/health` báo `schema_error`.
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
| `GET /api/splice-checks?machine=ALL&from=&to=&verdict=` | (GĐ4) Kết quả chấm từng lần nối X10 + đánh dấu vấn đề |
| `GET /api/splice-checks/stats?from=&to=` | (GĐ4) Thống kê theo máy: bình thường / cảnh báo / bất thường / máy dừng sau nối / thiếu dữ liệu, loại vấn đề |
| `PUT/DELETE /api/splice-marks/{id}` | (GĐ4) Người vận hành đánh dấu / bỏ đánh dấu vấn đề cho một lần nối |
| `GET /api/issue-types` | (GĐ4) Danh sách loại vấn đề |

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
  `M` → coil (2000 + số M); `Y` → coil (số Y). PLC trả lời mọi unit id.
- Các ô HMI: Tốc độ `R114`, Vị trí `R500`, Đường kính `R1004`, Scale ĐK `D1020`,
  Lực căng % `R3820`, Kp `R510`, P Out `R520`, R/Rmax `R524`, PID Out `R528`,
  Phanh Max `R540`/`R640`, Base Out `R544`, VL Out `R554`.
- Ngõ ra analog: phanh A/B `R3904`/`R3905`, mô-men→AI2 `R3906`, giới hạn tốc độ→AI1 `R3907`
  (thang **8191 = 10 V**).
- **X10 (coil 1010) = tín hiệu bắt đầu nối giấy** → phần mềm tự ghi Event("splice")
  và lưu 500 ms/mẫu (2 mẫu/giây) trong 30 giây sau X10 (ổn định: 3 giây/mẫu); bấm "Xem lực" trên dashboard để tra cứu.
- Biến tần Farwide: **tạm tắt** (`"enabled": false` trong [config/tags.json](config/tags.json))
  vì địa chỉ Modbus của hãng chưa có — trước đây đọc unit 2 trả về chính thanh ghi PLC.

## 8. Mất MySQL: bộ đệm JSONL (không mất dữ liệu)

Khi MySQL lỗi hoặc chưa chạy migration, mọi mẫu/sự kiện được ghi **nối tiếp** vào
`data/spool/spool.jsonl` (`SPOOL_DIR` trong `.env`). Có DB lại (thử mỗi 10 s) thì luồng
ghi tự đẩy toàn bộ lên DB rồi xoá file — mẫu trùng bị bỏ nhờ khoá (máy, thời gian).
Trong lúc mất DB, dashboard vẫn xem được `BUFFER_HOURS` giờ gần nhất (API trả
`source: "buffer"`). Sự kiện trong bộ đệm có **id âm**. File cũ `data/buffer.json`
(bản 1 máy) được tự chuyển sang spool một lần rồi đổi tên `.migrated-feat002`.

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

## 10. 5 máy nối giấy (FEAT-002) — dữ liệu và chạy migration

- Mỗi máy **một luồng đọc** PLC riêng, **8 Hz** (một vòng 5 lần hỏi Modbus khoảng 70–80 ms);
  PLC nào mất mạng chỉ ảnh hưởng máy đó. Tốc độ đọc thật xem ở `/api/health` → `machines.*.read`.
- Một luồng ghi DB duy nhất, gom lô mỗi giây, không bao giờ làm chậm luồng đọc.
- Bảng:
  - `samples2` — mẫu thường **1 mẫu/giây/máy**, giữ **60 ngày** (phân vùng theo ngày).
  - `splice_samples` — mẫu dày **10 s trước → 40 s sau X10**, đủ 8 Hz, giữ **1 năm** (phân vùng theo tháng).
  - `events` — thêm cột `machine`, thời gian có mili-giây.
  - `samples_legacy_sc` — bảng `samples` cũ (giữ nguyên làm bản lưu).
- Phân vùng tự tạo trước 7 ngày và tự xoá phần hết hạn lúc khởi động + mỗi ngày sau 02:00.
- Đồng hồ máy chủ bị chỉnh lùi trong lúc đang ghi dày một lần nối thì phần mẫu dày trùng
  khoảng thời gian lùi đó bị bỏ (khoá máy + thời gian); mẫu thường không ảnh hưởng.

**Runbook (anh Dũng chạy trên máy thật):**

```powershell
# 1. Dừng backend (Ctrl+C cửa sổ run.ps1)
# 2. Sao lưu (DB là MariaDB của XAMPP; tài khoản DB_USER trong .env; KIỂM TRA file khác 0 byte)
& "C:\xampp\mysql\bin\mysqldump.exe" -u song2_user -p --no-tablespaces --result-file=backup_feat002.sql paper_tension samples events
Get-Item backup_feat002.sql | Select-Object Name, Length
# 3. Lên
.venv\Scripts\python.exe backend\migrations\run.py backend\migrations\feat002_up.sql
# 4. Kiểm số (so với bảng đối chiếu)
.venv\Scripts\python.exe backend\migrations\run.py backend\migrations\feat002_check.sql
# 5. Chạy backend mới (run.ps1)
```

- Hoàn nguyên: `feat002_down.sql` rồi chạy lại bản code cũ (mất dữ liệu ghi sau khi lên).
  Nếu `feat002_up.sql` dừng giữa chừng thì xem lệnh nào đã chạy (run.py in số thứ tự lệnh)
  và chỉ đảo ngược các lệnh đó, không chạy nguyên file down.
- Cài mới trên DB trống: `feat002_up.sql` giả định đã có bảng `samples` và `events` của bản cũ;
  DB trống thì chạy bản cũ một lần cho nó tạo bảng, rồi mới chạy migration.

### 10.1 GĐ4 — chấm từng lần nối + đánh dấu vấn đề

- Bảng mới `splice_checks` (kết quả chấm, tính lại được) và `splice_marks` (đánh dấu của người
  vận hành, **không tính lại được**). Chỉ thêm bảng, không đụng bảng cũ; chạy được khi backend đang chạy.
- Backend tự chấm mỗi lần nối X10 khoảng 45 s sau khi nối (khi dữ liệu sau nối đã vào DB); lần đầu
  tự chấm lại toàn bộ lần nối cũ. Đổi luật (tăng `RULES_VER` trong `analysis.py`) hoặc đổi ngưỡng
  trong `tags.json` (rồi khởi động lại) → tự chấm lại.
- Kết quả: bình thường / cảnh báo / bất thường (≥ 1 lỗi nghiêm trọng) / **máy dừng sau nối**
  (tốc độ về 0 trong 30 s sau X10 — chưa chắc là đứt, người vận hành xác nhận bằng đánh dấu) /
  thiếu dữ liệu. Sự kiện bấm tay cũ không chấm, không thống kê.

```powershell
# 1. Tạo bảng (Navicat: Execute SQL File, hoặc:)
.venv\Scripts\python.exe backend\migrations\run.py backend\migrations\feat002_gd4_up.sql
# 2. Khởi động lại backend (run.ps1) để chạy code GĐ4
```

- Chưa chạy bước 1 thì backend vẫn ghi dữ liệu bình thường; `/api/health` → `checks.state = "missing"`,
  tab Bất thường báo thiếu bảng.
- Hoàn nguyên: sao lưu `splice_marks` trước, rồi chạy `feat002_gd4_down.sql`.
- Đề xuất ngưỡng xe con theo máy (chỉ đọc, không sửa cấu hình):
  `.venv\Scripts\python.exe backend\tools\suggest_thresholds.py --days 7` — máy có < 30 lần nối thành công thì chưa đề xuất.

## 11. Chẩn đoán đứt giấy theo PLC (FEAT-003) — dữ liệu mới và chạy migration

- Đọc thêm mỗi vòng (không tăng số lần hỏi): SV/sai lệch/tích phân xe con `R502/R504/R518`, lệnh mô-men
  `R3800/R3802`, toàn bộ ngõ vào `X0…X35` (cột `xbits`, bit i = Xi), bit `M0, M5, M50, M100, M1020–M1022`
  (cột `mbits`: b0 M0, b1 M5, b2 M50, b3 M100, b4 M1020, b5 M1021, b6 M1022).
- Đọc **luân phiên** (mỗi vòng tối đa 1 khối, khi vòng còn thời gian; khối quá 1 s chưa đọc thì đọc luôn):
  `Y0…Y27` (`ybits`), `R900` xung/vòng + `R1004` đường kính, `R640`, `R50`. Mỗi mẫu mang giá trị gần nhất
  (cũ tối đa khoảng 1,2 s), quá 2 s chưa đọc lại thì để trống. Tuổi từng khối xem ở `/api/health` →
  `machines.*.read.rotate` (`p95_s` phải ≤ 1,5).
- 4 ngõ ra analog `R3904–R3907` đọc **có dấu**: trước đây 65331 thực ra là lệnh phanh **−205**.
- Sự kiện tự tạo mới: `estop` (M0 1 → 0, chặn trùng 10 s), `drift` (chạm cữ X6/X9 mà R500 lệch > 200).

**Runbook (anh Dũng chạy trên máy thật — sau khi FEAT-002 đã lên):**

```powershell
# 1. Dừng backend (Ctrl+C cửa sổ run.ps1). Từ đây KHÔNG chạy lại bản code cũ trên DB này.
# 2. Xem bộ đệm: dòng còn lại do bản cũ ghi sẽ được bản mới đổi dấu đúng khi đẩy lên (không cần làm rỗng)
Get-ChildItem data\spool\*.jsonl | Select-Object Name, Length
# 3. Sao lưu 2 bảng mẫu (DB là MariaDB của XAMPP; tài khoản DB_USER trong .env).
#    KIỂM TRA file khác 0 byte rồi mới chạy bước 4 (bản 0 byte = sao lưu hỏng).
& "C:\xampp\mysql\bin\mysqldump.exe" -u song2_user -p --no-tablespaces --result-file=backup_feat003.sql paper_tension samples2 splice_samples
Get-Item backup_feat003.sql | Select-Object Name, Length
# 4. Lên
.venv\Scripts\python.exe backend\migrations\run.py backend\migrations\feat003_up.sql
# 5. Kiểm số: mọi dòng ket_qua phải là KHOP (chạy TRƯỚC khi mở backend)
.venv\Scripts\python.exe backend\migrations\run.py backend\migrations\feat003_check.sql
# 6. Chạy backend bản FEAT-003 (run.ps1), mở /api/health: db_ready = true, schema_error rỗng
```

- **Thứ tự bắt buộc:** DB đã chạy `feat003_up` thì chỉ chạy backend bản FEAT-003 trở lên. Bản cũ (FEAT-002)
  ghi `65331` vào cột đã có dấu bằng `INSERT IGNORE` sẽ bị **kẹp âm thầm thành 32767** (sai dữ liệu, không báo lỗi).
  Ngược lại, backend FEAT-003 trên DB chưa `feat003_up` thì tự nhận ra (`schema_error`), chỉ ghi bộ đệm,
  không mất dữ liệu, nhưng trang lịch sử chỉ xem được 2 giờ gần nhất.
- **Hoàn nguyên:** dừng backend → `feat003_down.sql` → chạy bản code FEAT-002. **Mất dữ liệu các cột mới**
  (sv, err, ki_off, torque_cmd, torque_dir, pass_torque, base_max_b, rev_pulses, xbits, ybits, mbits);
  4 ngõ ra analog trở về dạng không dấu như bản cũ ghi.
- **`feat003_up.sql` dừng giữa chừng:** `run.py` in số thứ tự lệnh đã chạy.
  - Dừng ở lệnh 2 (`CREATE TABLE _feat003_pre` đã có): migration đã chạy trước đó → chạy `feat003_check.sql` để xem.
  - Dừng ở lệnh 3–10 (đang ghi ảnh chụp `_feat003_pre`, chưa đổi bảng nào): xoá `_feat003_pre` (`DROP TABLE _feat003_pre`) rồi chạy lại nguyên file.
  - Dừng ở lệnh 11–16 (ALTER/UPDATE `samples2` rồi `splice_samples`): nếu cột mới đã có thì chỉ chạy tay các lệnh còn lại theo thứ tự
    (UPDATE chỉ đổi giá trị > 32767 nên chạy lại không đổi dấu 2 lần); không chạy lại nguyên file.
    Chạy tay thì chạy trước lệnh `SET SESSION sql_mode = ...` ở đầu file trong cùng phiên.
  - Muốn bỏ hẳn: chạy `feat003_down.sql` (bỏ qua lỗi "không có cột" của bảng chưa kịp ALTER) rồi xoá `_feat003_pre`.
