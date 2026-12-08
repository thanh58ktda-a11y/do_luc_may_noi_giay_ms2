# Máy nối giấy sóng 2 – Hồ sơ thiết bị & kế hoạch giám sát lực căng

> Công ty Bao bì Duy Khánh – Dây chuyền máy sóng 2
> Tổng hợp ngày 08/12/2026. Các mục ghi **[chưa xác nhận]** cần kiểm tra tại máy trước khi dùng.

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

### 2.5 Biến tần (điều khiển servo kéo xe con)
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

### 2.6 Động cơ servo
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

---

## 3. Phát hiện quan trọng (cần kiểm tra)

### 3.1 Biến tần nhỏ hơn động cơ
- Biến tần 5,5 kW / 12,9 A < động cơ 7,5 kW / 15,2 A.
- Trừ dòng kích từ (~3,3 A), biến tần chỉ cho ra ≈ 84% dòng tạo mô-men ⇒ động cơ chỉ đạt **≈ 20 Nm liên tục** thay vì 24,6 Nm.
- Nếu tỷ số hộp số **nhỏ hơn ~1:7,6** thì biến tần không giữ nổi 150 Nm liên tục ⇒ servo đuối ⇒ lực căng thắng servo ⇒ xe con bị kéo hết về.
- Cần hỏi bảo trì: biến tần này có phải **hàng thay thế** không.

### 3.2 Áp phanh thực tế có thể lệch so với lệnh PLC
- Lúc 11:21: lệnh phanh B = 0,33 KG (≈ 0,03 MPa) nhưng đồng hồ phải ≈ 0,15–0,2 MPa (gấp 5–6 lần).
- Nếu đồng hồ đó là phanh của trạm đang chạy ⇒ **phanh bóp mạnh hơn lệnh** ⇒ cuộn không nhả đủ giấy ⇒ xe con bị kéo hết về.
- Lệnh phanh A = 6.00 KG có thể là mức tối đa (van Festo thường 0–6 bar) ⇒ có thể phanh đang bão hòa hoặc đang giữ cuộn chờ.

### 3.3 Ba nhóm nguyên nhân khiến xe con bị kéo về hết
1. **Phanh bóp mạnh hơn lệnh:** núm để chế độ tay, van tỷ lệ kẹt, xả khí kém, má phanh bó cơ khí.
2. **Servo không đủ lực:** biến tần nhỏ, giới hạn mô-men/dòng, hộp số không đủ, biến tần không nhận lệnh.
3. **Cuộn quay nặng:** ổ bi trục, chấu kẹp, máy sóng tăng tốc quá gắt.

---

## 4. Thông số cần thu thập

### 4.1 Thông số cố định (khai báo một lần)
| Thông số | Trạng thái |
|---|---|
| Tỷ số hộp số động cơ servo | **Chưa có – ưu tiên số 1** |
| Bánh kéo xe con: đường kính, số lớp giấy qua xe con | Chưa có |
| Hành trình xe con (mm), vị trí 0 nằm ở đâu | Chưa có |
| Model CPU Fatek | Chưa có |
| Phanh: đường kính piston, số xy lanh, bán kính đĩa | Chưa có |
| Van tỷ lệ phanh: model, dải (vd 0–10 V ↔ 0–6 bar) | Chưa có |
| Giới hạn trên của lệnh phanh, tham số PID (màn hình 参数设置) | Chưa có |
| Đường kính lõi, đường kính cuộn tối đa | Chưa có |

**Công thức lực căng:** Lực căng (N) ≈ mô-men servo tại đầu ra (Nm) ÷ bán kính bánh kéo xe con (m) ÷ số lớp giấy qua xe con.

### 4.2 Tín hiệu ghi liên tục
| Tín hiệu | Nguồn | Để phát hiện |
|---|---|---|
| Vị trí xe con (mm) | PLC (có trên HMI) | Lượng giấy dự trữ – chỉ số chính |
| Lệnh phanh A/B (KG) | PLC (có trên HMI) | PLC muốn phanh bao nhiêu |
| **Áp phanh thực tế A/B** | **Lắp thêm 2 cảm biến 4–20 mA** | Phanh bóp lệch lệnh (nguyên nhân 1) |
| Mô-men đặt servo | PLC (có trên HMI) | Lực căng mong muốn |
| **Mô-men thực tế servo** | Biến tần (Modbus) | Servo đuối (nguyên nhân 2) |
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
Biến tần Farwide (Bus+/Bus-) ─┐
                              ├─ RS485 ─ Bộ chuyển Modbus RTU→TCP ─ Mạng nhà máy ─ Máy chủ (Python) ─ MySQL ─ Phân tích/cảnh báo
PLC Fatek (card RS485 thêm) ──┘
2 cảm biến áp phanh 4–20 mA → ngõ vào analog PLC (hoặc module IO Modbus riêng)
```
- Một bộ chuyển RS485→Ethernet đọc được cả biến tần và PLC (mỗi thiết bị một số trạm).
- Dây xoắn đôi có chống nhiễu, điện trở 120 Ω ở đầu cuối.
- Chỉ **đọc**, không ghi/không điều khiển.

### 5.2 Biến tần Farwide ACS580 – Modbus RTU (theo cấu trúc ABB ACS580, [chưa xác nhận] trên hàng Farwide)
**Cài đặt nhóm 58:**
| Tham số | Giá trị |
|---|---|
| 58.01 Protocol enable | Modbus RTU |
| 58.03 Node address | 1 |
| 58.04 Baud rate | 19,2 kbit/s |
| 58.05 Parity | 8 E 1 |
| 58.33 Addressing mode | Mode 0 |
| 58.14 Comm loss action | **Không làm gì** (tránh dừng máy khi mất kết nối) |
| 58.06 | Refresh để áp dụng |

**Không** đổi nguồn lệnh chạy / nguồn mô-men (20.01, 26.11) sang fieldbus.

**Địa chỉ (Mode 0):** thanh ghi = 400000 + 100 × nhóm + chỉ số (pymodbus dùng địa chỉ 0-based).
| Thông số | Tham số | Địa chỉ pymodbus |
|---|---|---|
| Tốc độ động cơ (rpm) | 01.01 | 100 |
| Tần số ra (Hz) | 01.06 | 105 |
| Dòng điện (A) | 01.07 | 106 |
| **Mô-men thực tế (%)** | 01.10 | 109 |
| Điện áp DC | 01.11 | 110 |
| **Mô-men đặt đang dùng** | 26.02 | 2601 |
| AI1 / AI2 | 12.11 / 12.21 | 1210 / 1220 |
| Mã lỗi gần nhất | 04.01 | 400 |
| Dòng tối đa (giới hạn) | 30.17 | 3016 |
| Thông tin hệ thống | 07.03–07.05 | 702–704 |

Hệ số quy đổi: đọc thử rồi so với số trên bàn phím để chốt.
Quy đổi mô-men: mô-men động cơ (Nm) = mô-men % × 24,6 / 100.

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
| Xe con về phía cạn, mô-men servo thực tế chạm trần | Servo đuối | Kiểm tra hộp số, giới hạn dòng 30.17; thay biến tần ≥ 7,5 kW |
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

**Ngay (không tốn tiền):**
1. Đọc **tỷ số hộp số** động cơ servo.
2. Xác định đồng hồ áp nào = phanh trạm nào; khi chạy so áp đồng hồ với lệnh phanh trên HMI (1 KG ≈ 0,1 MPa).
3. Kiểm tra hai núm phanh đang **đẩy vào (tự động)**.
4. Trên biến tần: xem 30.17 (dòng tối đa); khi xe con bị kéo về, xem 01.10 (mô-men thực tế) có chạm trần không.
5. Khi máy dừng, xả khí phanh, quay tay trục cuộn kiểm tra bó/nặng.
6. Chụp màn hình 参数设置; đọc tem CPU Fatek; hỏi bảo trì biến tần có phải hàng thay thế.

**Tuần 1–2:**
- Tải dự án HMI hoặc xin file từ hãng FY ⇒ bảng địa chỉ thanh ghi.
- Xin hãng Farwide: "ACS580-C 用户手册 + Modbus 通讯地址表" (kèm model + serial).
- Đọc thử biến tần bằng Modbus Poll / QModMaster qua USB-RS485, đối chiếu bàn phím.

**Tuần 2–4:**
- Lắp bộ chuyển RS485→Ethernet, card truyền thông PLC, 2 cảm biến áp phanh.
- Chạy chương trình Python thu thập (đã có khung: hỗ trợ Modbus RTU/TCP, địa chỉ kiểu Fatek, ghi MySQL, ghi nhanh quanh lần nối).
- Lấy số liệu nền 2 tuần ⇒ chốt ngưỡng ⇒ bật chẩn đoán tự động và KPI bảo trì.

---

## 8. Tài liệu tham khảo
- Farwide – trang tải tài liệu: https://www.farwide-electric.com/download.html
  - Tài liệu: https://www.farwide-electric.com/download/cid-4.html
  - Phần mềm: https://www.farwide-electric.com/download/cid-3.html
  - (Danh sách chưa thấy tài liệu riêng ACS580 / Modbus – xem thêm trang 2 hoặc hỏi hãng)
- Farwide ACS580 – trang sản phẩm: https://www.farwide-electric.com/products-detail/id-36.html
- ABB ACS580 Firmware Manual (tham chiếu cấu trúc tham số): https://www.manualslib.com/manual/1636864/Abb-Acs580.html
- Động cơ SFC: www.sfcmotor.com
