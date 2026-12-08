# Máy nối giấy sóng 2 – Hồ sơ thiết bị & kế hoạch giám sát lực căng

> Công ty Bao bì Duy Khánh – Dây chuyền máy sóng 2
> Tổng hợp ngày 08/12/2026, cập nhật sau khi đọc tham số biến tần nhóm 01, 02, 03, 20 lúc 13:22–13:30. Các mục ghi **[chưa xác nhận]** cần kiểm tra tại máy trước khi dùng.

---

## 1. Mục tiêu & vấn đề đang gặp

**Mục tiêu:** đọc được và theo dõi liên tục lực căng giấy của máy nối (xe con/lô dancer và lực phanh), đưa dữ liệu vào database, phân tích để tìm nguyên nhân và đưa ra phương án xử lý.

**Vấn đề hiện tại:**
- Khi nối giấy rất hay bị đứt, hoặc giấy bị giật đứt khi đang chạy.
- Xe con (lô dancer) bị kéo hết về, máy **không tích trữ được giấy**.

**Cơ chế (để hiểu đúng vấn đề):**
- Xe con (小车) là kho giấy. Servo kéo xe con để tạo lực căng; phanh trên chân ngựa quyết định cuộn nhả giấy nhanh hay chậm.
- Cuộn nhả nhanh hơn máy sóng → xe con tích giấy. Cuộn nhả chậm hơn → xe con bị kéo dần về hết.
- Lúc nối, cuộn mới phải tăng tốc từ đứng yên; máy sóng lấy giấy từ kho trên xe con. Kho cạn → lực căng vọt → **đứt giấy**.
- ⇒ Đứt giấy là hậu quả; nguyên nhân gốc là **không giữ được giấy dự trữ**.

---

## 2. Danh mục thiết bị

### 2.1 Máy nối
| Hạng mục | Thông tin |
|---|---|
| Loại máy | Máy nối giấy tự động (自动接纸机) |
| Hãng | FY – 枫源 (Phong Nguyên), Trung Quốc |
| Mã tài sản | DK-000254, DK-000983 |
| Bảng điều khiển | "BẢNG ĐIỀU KHIỂN LỰC CĂNG GIẤY" |
| Phanh | Phanh đĩa khí nén nhiều xy lanh trên mỗi chân ngựa (trạm A, B) |
| Chế độ phanh | Mỗi bên có núm: **đẩy vào = Tự động** (PLC điều khiển qua van tỷ lệ), **kéo ra = Tay** (chỉnh bằng van tay) |

### 2.2 PLC
| Hạng mục | Thông tin |
|---|---|
| Hãng/dòng | Fatek dòng FBs |
| Cấu hình | 1 CPU chính (đèn POW/RUN/ERR) + module mở rộng (chỉ đèn POW) |
| Model CPU | **[chưa xác nhận]** – dạng FBs-xxMC, đọc trên tem CPU |
| Cổng 0 | Đang nối với màn hình HMI |
| Card truyền thông thêm | **[chưa xác nhận]** – kiểm tra góc trên CPU |
| Giao thức hỗ trợ | Giao thức Fatek, Modbus RTU/ASCII/TCP |

**Bảng địa chỉ Modbus Fatek FBs (tham khảo, [chưa xác nhận] – thử bằng Modbus Poll trước):**
| Vùng Fatek | Kiểu Modbus | Địa chỉ (0-based) |
|---|---|---|
| Y0… | Coil | 0… |
| X0… | Discrete input | 0… |
| M0… | Coil | 2000… |
| S0… | Coil | 6000… |
| R0…R4167 | Holding | 0… |
| D0… | Holding | 6000… |
| R3840–R3903 | Ngõ vào analog (IR) | 3840… |
| R3904–R3967 | Ngõ ra analog (OR) | 3904… |

### 2.3 Màn hình HMI
| Hạng mục | Thông tin |
|---|---|
| Model | MCGS TPC7062H (mcgsTpc, 7 inch, 24 V DC / 300 mA), Shenzhen Kunlun Tongtai |
| Cổng | COM DB9 (đang nối PLC Fatek), USB1 loại A, USB2 loại B (nạp/tải dự án) |
| Cổng LAN | Ô để trống – nhiều khả năng **không có cổng mạng** [chưa xác nhận] |
| Phần mềm | MCGS 嵌入版组态软件 (MCGS bản nhúng) |

**Các ô trên màn hình chính:**
| Ô (tiếng Trung) | Nghĩa | Đơn vị |
|---|---|---|
| 小车位置 | Vị trí xe con (dancer) | mm |
| 直径显示 | Đường kính cuộn đang chạy | mm |
| 运行速度 | Tốc độ chạy | m/phút |
| 当前扭力 | Mô-men hiện tại (lực căng đặt) | Nm |
| 下笔扭力 | Mô-men đặt | Nm |
| 加减量 | Bước tăng/giảm mô-men | Nm (đang 10) |
| A卷/B卷 初始卷径 | Đường kính ban đầu cuộn A/B | mm |
| A卷/B卷 刹车输出 | Lệnh phanh A/B | KG (≈ kgf/cm² ≈ bar) |
| A卷/B卷 初始刹车 | Phanh ban đầu A/B | % |
| 生命信号 | Bộ đếm tín hiệu sống (heartbeat) | – |
| 当前长度 | Độ dài đã chạy | m |
| 生管断开 / 生管正常 | Trạng thái kết nối hệ thống quản lý sản xuất | – |
| 卷径复位 | Đặt lại đường kính | – |
| 参数设置 | Cài đặt thông số | – |
| 报警清除 / 确认 | Xóa báo động / xác nhận | – |

**Số liệu chụp lúc 11:21 ngày 08/12/2026:**
- Xe con: **-55 mm**; đường kính: 519 mm; tốc độ: 31 m/phút
- Mô-men hiện tại = mô-men đặt = **150 Nm**
- Cuộn A: Ø ban đầu 748 mm, lệnh phanh **6.00 KG**, phanh ban đầu 12%
- Cuộn B: Ø ban đầu 660 mm, lệnh phanh **0.33 KG**, phanh ban đầu 12%
- Tín hiệu sống 6673; độ dài 3224

**Nút trên bảng điều khiển:** Left ON (左运转), Right ON (右运转), EMG-Stop, Paper Remains (残纸), Splice (接纸), Safety Protection for Preparing (穿纸保护), Tension Add (张力加), Tension Reduce (张力减).

### 2.4 Đồng hồ áp suất trên bảng
| Thiết bị | Số đọc lúc 11:21 |
|---|---|
| Đồng hồ AirTAC 0–1 MPa bên trái | ≈ 0,5 MPa |
| Đồng hồ AirTAC 0–1 MPa bên phải | ≈ 0,15–0,2 MPa |
| Màn hình áp suất số Festo | 1.44 bar (chưa rõ đo đường khí nào) |

**[chưa xác nhận]:** đồng hồ nào gắn với phanh trạm nào; Festo đo đường khí nào.

### 2.5 Biến tần Farwide – điều khiển servo Megmeet kéo xe con (lô dancer)
| Hạng mục | Thông tin |
|---|---|
| Hãng | Farwide (Shenzhen Farwide Electric Co., Ltd / 弘远电气) |
| Model | **ACS580-C25-12A9-3B** |
| Công suất | **5,5 kW** |
| Ngõ vào | 3 pha 380–500 VAC, 19 A, 48–63 Hz |
| Ngõ ra | 3 pha 0–Vin, **12,9 A**, 0–500 Hz |
| Khối lượng | 3,5 kg |
| Serial | 95801010201200056150 |
| Bàn phím | Kiểu ABB ACS880 (nút Loc/Rem, Options, Menu) |
| Card 1 (I/O) | Bus+/Bus-/GND (RS485), PT+/PT- (PTC), AO1/AO2/GND, +10V/AI1/AI2/GND (AI1, AI2 đang đấu dây) |
| Card 2 | Relay NC1/COM1/NO1, NC2/COM2/NO2 |
| Card 3 | Card encoder: A+/A-/B+/B-/Z+/Z-, VCC/COM/PE, ngõ ra chia xung |
| Số đọc lúc 11:10 | REM, lệnh 202 rpm, thực tế 0 rpm, 3,3 A, 0,0 Hz, DC bus 524 V |
| Trang sản phẩm | https://www.farwide-electric.com/products-detail/id-36.html |

### 2.6 Động cơ servo SFC (chưa xác định biến tần nào điều khiển, kéo lô nào)
| Hạng mục | Thông tin |
|---|---|
| Hãng | SFC Motor (www.sfcmotor.com) |
| Loại | AC Servo Motor (servo không đồng bộ) |
| Model | ASM15L-38V7D5K-3000-E1F3 |
| Số cực | 4 |
| Công suất | **7,5 kW** |
| Điện áp / tần số | 380 V / 100 Hz |
| Dòng định mức | **15,2 A** |
| Mô-men định mức | **24,6 Nm** |
| Tốc độ định mức | 3000 v/phút |
| Encoder | 1024 xung |
| Phanh động cơ | Không có |
| IP / cách điện | IP54 / cấp F |
| Ngày sản xuất | 12/2020 |
| Số máy | D28763-01 |

### 2.7 Động cơ servo kéo xe con (lô dancer)
| Hạng mục | Thông tin |
|---|---|
| Hãng | Megmeet – Motion Control Low Inertia, PM 3Ø Servo Motor (đồng bộ nam châm vĩnh cửu) |
| Code | J…-40-152M (một phần mờ) |
| S/N | 5408818B |
| Tốc độ định mức | 1500 v/phút |
| **Mô-men định mức** | **40 Nm** |
| Dòng định mức | 12 A |
| Hằng số mô-men Kt | 3,33 Nm/A |
| Công suất | 6,3 kW |
| Điện áp | 330 V |
| Cảm biến | Sensor type R4; nhiệt PTC MZ6-135-DK |
| Bảo vệ / cách điện | IP65 / cấp F, S1 ΔT = 100 °C |
| Ngày sản xuất | 09/12/2020 |
| Bộ điều khiển | Biến tần Farwide ACS580-C25-12A9-3B (mục 2.5) |

### 2.8 Hộp số xe con
| Hạng mục | Thông tin |
|---|---|
| Hãng | Foshan Xinyijin Reducer Co., Ltd |
| Model | KA67-9.73-Y5.5-M1 (hộp số côn-xoắn, trục rỗng) |
| **Tỷ số truyền** | **i = 9,73** |
| Số | T1207 |
| Ngày sản xuất | 12/2020 |

---

## 3. Phát hiện quan trọng

### 3.1 Kết luận sau khi đọc tham số biến tần (08/12/2026, 13:22–13:30)
- Servo xe con chạy chế độ **điều khiển mô-men có giới hạn tốc độ** (03.05 = 转矩限速度).
- PLC điều khiển servo bằng **2 tín hiệu 0–10 V**:
  - **AI1 = giới hạn tốc độ**: 1,341 V → 201 rpm động cơ (≈ 20,7 rpm sau hộp số).
  - **AI2 = lệnh mô-men (lực căng)**: 2,048 V → 20,5 % (10 V ≈ 100 % ≈ 40 Nm).
- Mô-men thực tế (01.22 = 20,5 %) **khớp đúng** lệnh AI2; dòng 2,5 A × 3,33 Nm/A ≈ 8,3 Nm khớp 20,5 % × 40 Nm ⇒ thông số động cơ cài đúng.
- Giới hạn trên biến tần **không chặn gì** (mô-men ±150 %, tốc độ ±3000 rpm; thực tế bị chặn bởi dòng 12,9 A ≈ 43 Nm ≈ 107 %).
- ⇒ **Biến tần và servo xe con không có lỗi.** Lực căng và tốc độ xe con hoàn toàn do PLC quyết định.
- Mô-men thực tại xe con lúc đọc ≈ 8,2 Nm × 9,73 × 0,95 ≈ **76 Nm**. Số "当前扭力 150 Nm" trên HMI **không phải mô-men thật** (cần so HMI và biến tần cùng lúc để biết thang của HMI).
- Đếm lỗi encoder ABZ (01.36) = 1: encoder từng bị lỗi 1 lần; theo dõi, nếu tăng thì kiểm tra cáp/chống nhiễu.

### 3.2 Áp phanh thực tế có thể lệch so với lệnh PLC
- Lúc 11:21: lệnh phanh B = 0,33 KG (≈ 0,03 MPa) nhưng đồng hồ phải ≈ 0,15–0,2 MPa (gấp 5–6 lần).
- Nếu đồng hồ đó là phanh của trạm đang chạy ⇒ **phanh bóp mạnh hơn lệnh** ⇒ cuộn không nhả đủ giấy ⇒ xe con bị kéo hết về.
- Lệnh phanh A = 6.00 KG có thể là mức tối đa (van Festo thường 0–6 bar) ⇒ có thể phanh đang bão hòa hoặc đang giữ cuộn chờ.

### 3.3 Nguyên nhân còn lại khiến xe con bị kéo về hết (servo đã được loại trừ)
1. **Phanh bóp mạnh hơn lệnh / phanh bó** – nghi phạm số 1: núm để chế độ tay, van tỷ lệ kẹt, xả khí kém, má phanh bó cơ khí.
2. **Lệnh PLC gửi xuống servo quá thấp:**
   - Lực căng (AI2 = 20,5 %) thấp so với lực phanh/ma sát cuộn.
   - Giới hạn tốc độ (AI1 = 201 rpm) quá thấp ⇒ xe con **tích giấy lại không kịp** sau khi nối. Kiểm tra: lúc xe con chạy về phía tích giấy, nếu 01.00 dính sát 201 rpm thì bị giới hạn tốc độ chặn.
3. **Cuộn quay nặng:** ổ bi trục, chấu kẹp, máy sóng tăng tốc quá gắt.

---

## 4. Thông số cần thu thập

### 4.1 Thông số cố định (khai báo một lần)
| Thông số | Trạng thái |
|---|---|
| Tỷ số hộp số servo xe con | **Có: 9,73** |
| Động cơ SFC 7,5 kW: biến tần nào, kéo lô nào | Chưa có |
| Giới hạn mô-men/tốc độ trên biến tần Farwide | **Có: nhóm 20 (±150 %, ±3000 rpm)** |
| Tín hiệu PLC → biến tần | **Có: AI1 = giới hạn tốc độ, AI2 = lệnh mô-men (0–10 V)** |
| Thang quy đổi "当前扭力" trên HMI ↔ AI2 | Chưa có – so HMI và biến tần cùng lúc |
| Cọc Bus+/Bus- biến tần có đang nối PLC không | Chưa có |
| Bánh kéo xe con: đường kính, số lớp giấy qua xe con | Chưa có |
| Hành trình xe con (mm), vị trí 0 nằm ở đâu | Chưa có |
| Model CPU Fatek | Chưa có |
| Phanh: đường kính piston, số xy lanh, bán kính đĩa | Chưa có |
| Van tỷ lệ phanh: model, dải (vd 0–10 V ↔ 0–6 bar) | Chưa có |
| Giới hạn trên của lệnh phanh, tham số PID (màn hình 参数设置) | Chưa có |
| Đường kính lõi, đường kính cuộn tối đa | Chưa có |

**Công thức lực căng:** Lực căng (N) ≈ mô-men tại đầu ra hộp số (Nm) ÷ bán kính bánh kéo xe con (m) ÷ số lớp giấy qua xe con.
Mô-men đầu ra = mô-men động cơ Megmeet × 9,73 × hiệu suất (~0,95); mô-men động cơ ≈ dòng × 3,33 Nm/A ≈ mô-men % × 40 / 100.

### 4.2 Tín hiệu ghi liên tục
| Tín hiệu | Nguồn | Để phát hiện |
|---|---|---|
| Vị trí xe con (mm) | PLC (có trên HMI) | Lượng giấy dự trữ – chỉ số chính |
| Lệnh phanh A/B (KG) | PLC (có trên HMI) | PLC muốn phanh bao nhiêu |
| **Áp phanh thực tế A/B** | **Lắp thêm 2 cảm biến 4–20 mA** | Phanh bóp lệch lệnh (nguyên nhân 1) |
| Mô-men đặt servo (lệnh AI2) | Biến tần 02.05 / 03.06, hoặc đo song song tín hiệu AI2 0–10 V | Lực căng PLC ra lệnh |
| Giới hạn tốc độ servo (lệnh AI1) | Biến tần 02.03 / 03.00, hoặc đo song song AI1 | Xe con tích giấy có bị giới hạn tốc độ chặn không |
| **Mô-men/dòng/tốc độ thực tế servo xe con** | Biến tần Farwide (01.22, 01.03, 01.00), hoặc ngõ ra AO2 0–10 V | So với lệnh; tốc độ có chạm giới hạn không |
| Tốc độ máy sóng, mức tăng tốc | PLC / biến tần | Tăng tốc gắt (nguyên nhân 3) |
| Đường kính cuộn, trạm đang chạy | PLC (có trên HMI) | Lực phanh cần theo đường kính |
| Sự kiện: nối, nối hỏng, đứt giấy, chế độ tự động/tay | PLC | Gắn mỗi lần đứt với diễn biến trước đó |

**Tần số lấy mẫu:**
- Chạy bình thường: gộp ghi 1 lần/giây.
- Quanh mỗi lần nối: ghi 20 lần/giây, từ 10 giây trước đến 15 giây sau.
- Cứ 10 phút ghi 1 đoạn 20 giây ở 20 lần/giây để bắt dao động.

---

## 5. Cách lấy dữ liệu

### 5.1 Kiến trúc đề xuất
```
Biến tần Farwide – servo xe con (Bus+/Bus-) ─┐
                              ├─ RS485 ─ Bộ chuyển Modbus RTU→TCP ─ Mạng nhà máy ─ Máy chủ (Python) ─ MySQL ─ Phân tích/cảnh báo
PLC Fatek (card RS485 thêm) ──┘
2 cảm biến áp phanh 4–20 mA → ngõ vào analog PLC (hoặc module IO Modbus riêng)
```
- Một bộ chuyển RS485→Ethernet đọc được cả biến tần và PLC (mỗi thiết bị một số trạm).
- Dây xoắn đôi có chống nhiễu, điện trở 120 Ω ở đầu cuối.
- Chỉ **đọc**, không ghi/không điều khiển.
- **Lưu ý:** biến tần có thanh ghi bus khác 0 (02.19 control word 2177, 02.22 status word 519). Cần kiểm tra cọc Bus+/Bus- có dây không; nếu PLC đang dùng RS485 này thì không cắm thêm máy đọc vào cùng đường.
- **Phương án rẻ, không đụng cài đặt biến tần:** module đọc analog có Modbus, đấu song song vào AI1, AI2 (lệnh từ PLC) và AO2 (phản hồi mô-men) – đều là tín hiệu 0–10 V.

### 5.2 Biến tần Farwide ACS580 (servo xe con) – tham số thực tế đọc trên bàn phím

**Lưu ý:** cấu trúc nhóm tham số của Farwide **khác ABB ACS580** (nhóm 01 bắt đầu từ 01.00; nhóm 13 = ngõ vào analog, 20 = giới hạn). Không dùng bảng địa chỉ ABB.

**Cách xem trên bàn phím:** Menu (phím mềm phải) → 参数列表 → 01 实际值 → cuộn ▼. Chỉ xem, không bấm OK. Không bấm Lo/Re, nút xanh, nút đỏ.

**Danh sách nhóm đã thấy:** 01 实际值 (giá trị thực tế), 02 输入输出值 (giá trị vào/ra), 03 控制值 (giá trị điều khiển), 05 定时器和计数器, 06 驱动器状态 (trạng thái), 09 系统信息, 10 启动停止方向, 11 启动停止模式, 13 模拟量输入 (AI), 14 数字量输入输出 (DI/DO), 15 模拟量输出 (AO), 16 系统, 17 数据日志, 19 速度计算, 20 限幅 (giới hạn), … (chưa xem hết).

**Nhóm 01 – giá trị thực tế (đọc lúc 13:22 ngày 08/12/2026, xe con đứng yên giữ lực):**
| Tham số | Tên | Giá trị |
|---|---|---|
| 01.00 | 电机速度 – Tốc độ động cơ | 0 rpm |
| 01.01 | 输出频率 – Tần số ra | 0,0 Hz |
| 01.02 | 直流回路电压 – Điện áp DC | 511 V |
| **01.03** | **电机电流 – Dòng động cơ** | **2,5 A** |
| 01.04 | 实际载波频率 – Tần số sóng mang | 4 kHz |
| 01.05 | 散热器温度 – Nhiệt độ tản nhiệt | 40,6 °C |
| 01.06 | 环境温度 – Nhiệt độ môi trường | 36,4 °C |
| 01.07 | CPU温度 | 65,6 °C |
| 01.08 | 编码器机械角度 – Góc cơ encoder | ≈ -0,48 |
| 01.09 | 结温估算值 – Nhiệt độ IGBT ước tính | 43,8 °C |
| 01.10 | IGBT损耗功率 – Tổn hao IGBT | 14–16 W |
| 01.11 | CPU使用率 | 61 % |
| 01.12 | 电机滑差频率 – Tần số trượt | 0,00 |
| 01.13 | 电机磁通 – Từ thông | 0,0 % |
| 01.14 | 编码器计数值 – Đếm encoder | ≈ -38 240 |
| 01.15 | 脉冲计数值 – Đếm xung | 0 |
| 01.16 | Z脉冲捕捉值 | -34 711 |
| 01.17 | 位置给定值 – Vị trí đặt | 0 |
| 01.18 | 位置反馈值 – Vị trí phản hồi | -38 055 |
| 01.19 | 电网频率 – Tần số lưới | 0,00 Hz |
| 01.20 | 电网电压 – Điện áp lưới | 607 V |
| 01.21 | 输出电压 – Điện áp ra | 4,4 V |
| **01.22** | **电机转矩 – Mô-men động cơ** | **20,5 %** |
| 01.23 | 电机温度 – Nhiệt độ động cơ | 42,5 °C |
| 01.24 | 编码器测量速度 – Tốc độ đo encoder | 0 rpm |
| 01.25 | 直流母线纹波 – Gợn DC | 1,2 V |
| 01.26 | 相位搜索结果 | 0,278 |
| 01.27 | 输出功率因数 | 0,995 |
| 01.28 | 输出有功功率 | 0,0 kW |
| 01.29 | 温度变化速率 | 0,1 |
| 01.30 | 输出调制系数 | 1,2 % |
| 01.31 | 旋变错误统计 – Đếm lỗi resolver | 0 |
| 01.32 | 差模信噪比 – SNR vi sai | 8,45 |
| 01.33 | 共模信噪比 – SNR đồng pha | 28,44 |
| 01.34 | 实时对地漏电流 – Dòng rò đất | 0,0–0,1 A |
| 01.35 | 实时位置误差值 – Sai số vị trí | 0 |
| **01.36** | **ABZ错误统计 – Đếm lỗi encoder ABZ** | **1** |

**Kiểm chứng:** 20,5 % mô-men ↔ 2,5 A × 3,33 Nm/A ≈ 8,3 Nm ⇒ 100 % ≈ 40 Nm (khớp động cơ Megmeet). Lúc đó mô-men tại xe con ≈ 8,2 × 9,73 × 0,95 ≈ **76 Nm**.

**Nhóm 02 – giá trị vào/ra (đọc lúc 13:25 ngày 08/12/2026):**
| Tham số | Tên | Giá trị | Ý nghĩa |
|---|---|---|---|
| 02.00 | DI状态 – Trạng thái DI | 0…0001 | DI1 bật (lệnh chạy) |
| 02.01 | DO状态 | 0 | |
| 02.02 | AI1实际值 | 1,341 V | |
| 02.03 | AI1换算值 | 201,3 rpm | **AI1 = giới hạn tốc độ** từ PLC (10 V ≈ 1500 rpm) |
| **02.04** | **AI2实际值** | **2,048 V** | |
| **02.05** | **AI2换算值** | **20,5 %** | **AI2 = lệnh mô-men từ PLC** (10 V ≈ 100 % ≈ 40 Nm) |
| 02.06 | AO1实际值 | 0,000 V | không dùng |
| 02.07 | AO2实际值 | 2,050 V | ngõ ra analog bám theo mô-men (có thể gửi về PLC) |
| 02.08–02.10 | DIO1/DIO2 xung | 0 | |
| 02.11 | 控制面板给定1 | 1500 rpm | giá trị đặt từ bàn phím (không dùng ở REM) |
| 02.12 | 控制面板给定2 | 0,0 % | |
| 02.13 / 02.14 | 现场总线给定1/2 – Đặt qua bus | 0 rpm / 0,0 % | |
| 02.15 | 系统脉冲速度 | 0 rpm | |
| 02.16 | 总线位置给定 | 0 | |
| 02.17 / 02.18 | AI3实际值 / 换算值 | 0,189 V / 1,9 % (hoặc 0) | |
| 02.19 | 总线原始控制字 – Control word bus | 2177 | |
| 02.20 / 02.21 | 给定1/2原始值 | 0 / 0 | |
| 02.22 | 总线状态字 – Status word bus | 519 | |
| 02.23 / 02.24 | 总线实际值1/2 | 0 / 204 | |

**Kết luận từ nhóm 02:** lệnh mô-men PLC gửi xuống (AI2 = 20,5 %) **khớp đúng** mô-men thực tế (01.22 = 20,5 %) ⇒ servo làm đúng lệnh. Lực căng thực tế do PLC quyết định qua AI2. Cần so số "当前扭力" trên HMI với AI2 cùng lúc để biết thang quy đổi của HMI (nếu HMI ghi 150 Nm thì mô-men thật tại xe con chỉ ≈ 76 Nm).

**Nhóm 03 – giá trị điều khiển (đọc lúc 13:27 ngày 08/12/2026):**
| Tham số | Tên | Giá trị |
|---|---|---|
| 03.00 | 实际速度给定 – Tốc độ đặt thực tế | 201 rpm |
| 03.01 | 电位计速度给定 | 0 rpm |
| 03.02 | 多段速给定 | 0 rpm |
| 03.03 | 斜坡前速度给定 – Tốc độ đặt trước dốc | 201 rpm |
| 03.04 | 斜坡速度给定 – Tốc độ đặt sau dốc | 201 rpm |
| **03.05** | **实际控制模式 – Chế độ điều khiển** | **转矩限速度 – điều khiển mô-men, giới hạn tốc độ** |
| **03.06** | **转矩给定 – Mô-men đặt** | **20,5 %** |
| 03.07 | 斜坡转矩给定 – Mô-men đặt sau dốc | 20,5 % |
| 03.08 | 速度调节器给定 | 201 rpm |
| 03.09 | 速度调节器输出 | 20,5 % |
| 03.10 | 速度实时反馈值 | 0 rpm |
| 03.11–03.17 | 新增参数 (dự phòng) | 0 |

**Kết luận từ nhóm 03:** servo chạy chế độ **mô-men có giới hạn tốc độ**: mô-men = lệnh AI2; tốc độ tối đa = AI1 (đang 201 rpm động cơ ≈ 20,7 rpm sau hộp số). Cần kiểm tra: (1) giới hạn 201 rpm có làm xe con **tích giấy lại quá chậm** sau khi nối không (nếu lúc xe con chạy về phía tích giấy mà 01.00 chạm đúng 03.00 thì đang bị giới hạn tốc độ chặn); (2) thời gian dốc mô-men (03.06 → 03.07) có làm servo phản ứng chậm lúc nối không.

**Nhóm 20 – giới hạn (đọc lúc 13:30 ngày 08/12/2026):**
| Tham số | Tên | Giá trị |
|---|---|---|
| 20.00 | 正转速度限定 – Giới hạn tốc độ thuận | 3000 rpm |
| 20.01 | 反转速度限定 – Giới hạn tốc độ nghịch | -3000 rpm |
| 20.02 | 正转使能 – Cho phép quay thuận | CONST.TRUE |
| 20.03 | 反转使能 – Cho phép quay nghịch | CONST.TRUE |
| 20.04 / 20.05 | 保留 – Dự phòng | 0 % |
| **20.06** | **转矩最大值 – Mô-men tối đa** | **150 %** |
| **20.07** | **转矩最小值 – Mô-men tối thiểu** | **-150 %** |

**Kết luận từ nhóm 20:** giới hạn trên biến tần **không chặn gì** (mô-men cho tới 150 %, tốc độ tới 3000 rpm). Trên thực tế mô-men tối đa bị chặn bởi dòng biến tần 12,9 A ≈ 43 Nm ≈ 107 %. Lệnh đang dùng chỉ 20,5 %. Giới hạn tốc độ 201 rpm hoàn toàn do PLC gửi xuống qua AI1. ⇒ **Biến tần và servo không phải nguyên nhân**; còn lại: lệnh của PLC (AI1, AI2) và phanh.


**Tín hiệu cần đọc qua Modbus:** 01.00 tốc độ, 01.03 dòng, 01.22 mô-men, 01.23 nhiệt độ động cơ, 01.36 lỗi encoder; 02.03 / 03.00 giới hạn tốc độ (AI1); 02.05 / 03.06 mô-men đặt (AI2); 02.07 AO2.

**Địa chỉ Modbus [chưa xác nhận]:** cổng RS485 Bus+/Bus-; nhóm truyền thông chưa tìm thấy. Địa chỉ thanh ghi có thể là dạng nhóm×256 + chỉ số (01.03 → 0x0103) hoặc theo kiểu ABB; phải thử bằng Modbus Poll và đối chiếu với bàn phím, hoặc xin bảng địa chỉ từ hãng Farwide.

### 5.3 PLC Fatek
- Cổng 0 đã dùng cho HMI ⇒ cần **card RS485 hoặc module Ethernet** cho FBs (chọn theo model CPU).
- Địa chỉ thanh ghi của từng ô trên HMI: lấy bằng cách **tải dự án HMI** (MCGS bản nhúng, cáp USB vào cổng USB2, chọn 上传工程). Nếu bị khóa ⇒ xin file dự án HMI + chương trình PLC từ hãng FY (枫源).
- **Tuyệt đối không nạp (download) xuống HMI/PLC.** Sao lưu trước khi làm gì.
- Ô 生管断开/生管正常 + 生命信号 ⇒ máy có thể đã có sẵn cổng kết nối hệ thống quản lý sản xuất – hỏi hãng FY giao thức.

---

## 6. Bảng chẩn đoán: hiện tượng → nguyên nhân → phương án
| Hiện tượng trong dữ liệu | Nguyên nhân | Phương án |
|---|---|---|
| Xe con về phía cạn, lệnh phanh đã thấp nhưng áp thực tế cao | Phanh bóp hơn lệnh | Kiểm tra núm tự động/tay, van tỷ lệ, đường xả, má phanh bó |
| Xe con về phía cạn, mô-men thực tế = lệnh AI2 nhưng lệnh thấp | Lệnh lực căng từ PLC thấp so với phanh | Kiểm tra phanh trước; sau đó xem lại thang lực căng trên PLC/HMI |
| Xe con chạy về phía tích giấy, tốc độ 01.00 dính sát giới hạn AI1 | Giới hạn tốc độ PLC đặt quá thấp | Xin hãng FY / chỉnh thông số trên PLC cho giới hạn tốc độ xe con cao hơn |
| Lệnh phanh nằm ở 100% kéo dài | Phanh không đủ lực | Má phanh mòn/dính dầu, áp khí cấp thấp |
| Xe con giật mạnh lúc nối, mô-men vọt | Cuộn mới tăng tốc không kịp | Giảm tốc độ nối, chỉnh thời điểm nhả phanh cuộn mới |
| Xe con dao động đều, tần số = vòng quay cuộn | Cuộn méo / kẹp lõi lỏng | Kiểm tra cuộn, chấu kẹp (không chỉnh PID) |
| Xe con dao động, tần số ≠ vòng quay cuộn | PID quá gắt | Giảm Kp, tăng Ti |
| Áp phanh thực tế lệch lệnh | Van tỷ lệ / rò khí | Thay/vệ sinh van, kiểm tra đường ống |
| Cùng đường kính, áp phanh cần cao dần theo tuần | Má phanh mòn | Lên lịch thay trước khi hỏng |
| Tỷ lệ nối hỏng tăng theo tốc độ | Vượt giới hạn tốc độ nối | Chốt tốc độ nối tối đa từ dữ liệu |

**Chỉ tiêu theo dõi (KPI bảo trì):** tỷ lệ nối thành công; số lần xe con chạm cữ; tỷ lệ thời gian phanh bão hòa; xu hướng áp phanh theo đường kính; mô-men servo đỉnh lúc nối.

---

## 7. Việc cần làm

**Đã xong (08/12/2026):**
- Đọc tem động cơ, hộp số, biến tần xe con; đọc tham số biến tần nhóm 01, 02, 03, 20 ⇒ loại trừ biến tần/servo.

**Ngay (không tốn tiền) – ưu tiên:**
1. **Quay video một lần nối giấy** (30 giây trước đến 1 phút sau), 2 người quay cùng lúc:
   - Người 1: màn hình HMI (小车位置, 刹车输出, 当前扭力, 运行速度).
   - Người 2: màn hình chính biến tần (tốc độ, dòng) và đồng hồ áp phanh.
2. Chụp **2 núm phanh tự động/tay**; lần theo ống khí ghi **đồng hồ nào = phanh trạm nào**; khi chạy so áp đồng hồ với lệnh phanh trên HMI (1 KG ≈ 0,1 MPa).
3. Chụp màn hình **参数设置** trên HMI.
4. So số **当前扭力** trên HMI với 02.05 / 01.22 trên biến tần **cùng lúc** ⇒ biết thang quy đổi.
5. Khi xe con chạy về phía tích giấy: xem **01.00 có dính sát 201 rpm** không; ghi 201 rpm có đổi theo tốc độ máy sóng không.
6. Khi máy dừng, xả khí phanh, quay tay trục cuộn kiểm tra bó/nặng.

**Bổ sung (khi rảnh):**
- Video tên tất cả nhóm tham số biến tần (tới nhóm cuối); Menu → 故障日志 (nhật ký lỗi).
- Đo đường kính bánh/puly kéo xe con + số lớp giấy qua xe con; hành trình xe con và vị trí 0.
- Cọc Bus+/Bus- biến tần có dây không; tem CPU Fatek; động cơ SFC 7,5 kW do biến tần nào điều khiển, kéo lô nào.

**Tuần 1–2:**
- Tải dự án HMI hoặc xin file từ hãng FY ⇒ bảng địa chỉ thanh ghi PLC.
- Xin hãng Farwide: "ACS580-C 用户手册 + Modbus 通讯地址表" (kèm model + serial).
- Đọc thử biến tần bằng Modbus Poll / QModMaster qua USB-RS485, đối chiếu bàn phím (nếu Bus+/Bus- đang trống).

**Tuần 2–4:**
- Lắp bộ thu thập: module analog đọc AI1/AI2/AO2 hoặc bộ chuyển RS485→Ethernet; card truyền thông PLC; 2 cảm biến áp phanh.
- Chạy chương trình Python thu thập (đã có khung: Modbus RTU/TCP, địa chỉ kiểu Fatek, ghi MySQL, ghi nhanh quanh lần nối).
- Lấy số liệu nền 2 tuần ⇒ chốt ngưỡng ⇒ bật chẩn đoán tự động và KPI bảo trì.

---

## 8. Tài liệu tham khảo
- Farwide – trang tải tài liệu: https://www.farwide-electric.com/download.html
  - Tài liệu: https://www.farwide-electric.com/download/cid-4.html
  - Phần mềm: https://www.farwide-electric.com/download/cid-3.html
  - (Danh sách chưa thấy tài liệu riêng ACS580 / Modbus – xem thêm trang 2 hoặc hỏi hãng)
- Farwide ACS580 – trang sản phẩm: https://www.farwide-electric.com/products-detail/id-36.html
- ABB ACS580 Firmware Manual (chỉ tham khảo – Farwide đánh số tham số **khác** ABB): https://www.manualslib.com/manual/1636864/Abb-Acs580.html
- Động cơ SFC: www.sfcmotor.com
