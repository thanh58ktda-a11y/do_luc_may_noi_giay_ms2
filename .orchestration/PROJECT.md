---
name: May_Noi_GIAY_MS2 — Giám sát lực căng máy nối giấy sóng 2
root: D:\May_Noi_GIAY_MS2
artifacts_dir: .orchestration/work
state_file: state.json
id_format: FEAT-<NNN>-<slug> | FIX-<NNN>-<slug>
min_level: L0                             # anh Dũng chốt 08/12/2026
branch_prefix: feature/
protected_branches: [main]
has_ui: true
mode_b_allowed: false
status: DRAFT                             # chờ anh Dũng duyệt → ACTIVE
---

# Hồ sơ điều phối — Giám sát lực căng máy nối giấy sóng 2

## 1. Tổng quan
Đọc **chỉ đọc** PLC Fatek (Modbus TCP) của **5 máy nối giấy** (GM .16, SB .15, MB .14, SC .13, MC .12 — từ FEAT-002), đọc 8 Hz/máy, lưu 1 mẫu/giây + mẫu dày 8 Hz quanh mỗi lần nối vào MySQL `paper_tension`, dashboard chẩn đoán nguyên nhân đứt giấy. Đang chạy thật trên máy chủ nhà máy (giai đoạn thử nghiệm tại máy).

## 2. Repo & nhánh
| Repo (đường dẫn) | Stack | Nhánh nền | Ghi chú |
|---|---|---|---|
| `D:\May_Noi_GIAY_MS2` (origin: github `do_luc_may_noi_giay_ms2`) | Python 3.10 (laragon) · FastAPI · SQLAlchemy 2 · PyMySQL · pymodbus 3.16 · frontend tĩnh HTML/JS + Chart.js | `main` | Một repo; backend `backend/app/`, frontend `backend/frontend/` |

## 3. Lệnh kiểm tra
Chưa có bộ test, lint hay CI.

| Repo | Nhanh (sau mỗi task) | Đầy đủ (trước khi giao subagent kiểm toán) |
|---|---|---|
| gốc | `.venv\Scripts\python.exe -m compileall -q backend\app` | Nhanh + script kiểm tra riêng của task trong `F/test_logs/` (chạy bằng `PYTHONPATH=backend .venv/Scripts/python.exe`) + `node --check backend/frontend/app.js` |

TODO(anh Dũng): có muốn thêm pytest vào `backend/requirements.txt` để có test cố định không?

## 4. Dịch vụ, URL, tài khoản test
- Backend + dashboard: `run.ps1` → uvicorn `0.0.0.0:8000`. Kiểm tra: `GET http://127.0.0.1:8000/api/health`.
- **Chỉ anh Dũng khởi động lại backend.** Sửa `backend/frontend/*` thì chỉ cần tải lại trang; sửa `backend/app/*` thì phải khởi động lại.
- Trước khi chạy, kiểm tra cổng 8000 chỉ có **một** tiến trình nghe (`Get-NetTCPConnection -LocalPort 8000 -State Listen`). Hai backend chạy cùng lúc sẽ ghi lẫn dữ liệu vào DB.
- MySQL local `paper_tension` (user `song2_user`, mật khẩu trong `.env`, không chép ra ngoài).
- Không có đăng nhập.

## 5. Luật phải đọc
1. `README.md`
2. `docs/plc-map.md` — bản đồ Modbus đã kiểm chứng
3. `Máy nối giấy sóng 2 - Hồ sơ thiết bị.md` — nghiệp vụ, bảng hiện tượng → nguyên nhân
4. `config/tags.json` — địa chỉ và ngưỡng

## 6. Chuẩn plan riêng
- Ghi rõ thay đổi có ảnh hưởng tới **dữ liệu ghi vào DB** (bảng `samples`, `events`) hay không.
- Ghi rõ cần khởi động lại backend hay chỉ cần tải lại trang.

## 7. Chuẩn kiểm toán riêng
- **Chỉ đọc PLC**: cấm mọi lệnh ghi Modbus (`write_*`).
- Dữ liệu mô phỏng (`sim = 1`) không được trộn vào phân tích hay thống kê như dữ liệu thật.
- Lỗi PLC/DB không được làm chết vòng thu thập (mỗi máy một luồng 8 Hz; luồng đọc không bao giờ chờ DB).
- Frontend chạy offline, không gọi CDN.

## 8. Rủi ro A riêng
- Mọi thứ **ghi xuống PLC** hoặc điều khiển máy → luôn L2 (hiện tại cấm hẳn).
- Xóa/sửa dữ liệu đã ghi trong `samples` / `events`, đổi schema → L2.
- TODO(anh Dũng): còn vùng nào khác cần L2?

## 9. Vùng cấm sửa (phải hỏi trước)
- `.env` (bí mật), `config/tags.json` (địa chỉ đã kiểm chứng trên máy), `docs/plc-map.md`, `backend/frontend/vendor/`, `data/buffer.json` / `data/spool/`.

## 10. Ghi chú môi trường
- Windows Server 2022, Git Bash + PowerShell. Python của `.venv` là bản 3.10 của laragon (README ghi 3.11+ nhưng thực tế đang chạy 3.10).
- PLC chặn ping; kiểm tra bằng TCP 502 hoặc đọc thử 1 thanh ghi.
- Log: `logs/uvicorn.log`.

## 11. Kiểm thử trực quan
- URL `http://127.0.0.1:8000`, rộng 1920 và 1366.
- Kịch bản: tab "Giám sát trực tiếp" (ô trạng thái, nút Nối/Đứt, danh sách sự kiện → Xem lực) và tab "Bất thường nối giấy" (Tra cứu).
- **Không bấm nút ghi sự kiện trên hệ thống thật** khi chưa được anh cho phép (nút này ghi thật vào DB).
