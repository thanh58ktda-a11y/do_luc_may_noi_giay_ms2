# ĐẦU SÓNG B và ĐẦU SÓNG C (single facer) — nghiên cứu PLC/HMI để thu thập Modbus

> Chỉ đọc tài liệu, **không kết nối PLC**. Nguồn: `D:\May song_2\CTR PLC+HMI\DAU SONG B|C\` (PDF ladder + Mnemonic,
> `comment`, `IP *.txt`, `HMI *.exob`, `CÀI DẶT THÔN SỐ HMI ĐÀU SÓNG.doc` (10 ảnh chụp HMI), `CÀI ĐẶT SERVO ... .docx`, `TABLE 1.tab`).
> File trích: `plc_dau_song/mnemonic_SB.txt`, `mnemonic_SC.txt`, `comment_SB.txt`, `comment_SC.txt`, `diff_SB_vs_SC.txt`.
>
> Mức tin cậy: **[C]** chắc (comment PLC / ảnh HMI / macro HMI) · **[L]** suy ra từ logic ladder · **[Đ]** đoán, phải dò.
> Lưu ý: file `.doc`/`.docx` là bản **giải thích do AI viết** (có chỗ sai, vd gọi D1200 là nhiệt độ) — chỉ tin phần ảnh HMI và tham số servo.

## 0. Kết luận nhanh

1. **Không có nhiệt độ nào trong ladder đầu sóng.** Không lệnh nào đọc AD/RTD (R3840…); đầu sóng B khai có `6RTD + 4DA` nhưng ladder không dùng. Nhiệt giấy/hơi vào đầu sóng nằm ở **Chân ngựa 4 (→B) và Chân ngựa 2 (→C)** (xem `cac_tram_khac.md`) — **HMI đầu sóng nối thẳng tới chính 2 PLC này** (B→`192.168.111.24`, C→`.22`), xác nhận ghép trạm.
2. Tín hiệu đứt giấy: **`X10` SS Paper** (coil 1010) + **`S105`** (HMI "Phát hiện đứt giấy") + cờ **`M1502`** (motor chạy + đang vào hồ + mất giấy). **Cực tính X10 ở C có thể ngược B** (C thêm T60) ⇒ phải dò.
3. Tốc độ: **`R3624`** đo từ cảm biến X5 (FUN83, cửa sổ 3 s) và **`R1340`** tốc độ đặt (m/ph, 0–300 B / 0–350 C) → AO4 `R3908` biến tần chính.
4. Khe hồ (glue gap): PV **`R1260`** vs SV **`R2800`** (bảng công thức hồ theo dải tốc độ × 4 công thức `D1010`); auto/tay `M1512`. PV đến từ servo Delta qua **macro HMI** (Modbus RTU 4x1313 → `R1208`) ⇒ HMI chết là PV đứng.
5. 4 servo Delta ASDA-B3 qua M-BUS (FUN150) cổng 3/4: khe **Bóng–Sóng** ĐC/VH `R1420`/`R1470`, khe **Hồ–Sóng** ĐC/VH `R1520`/`R1570`; đích theo loại sóng A/B/C/E `R2500–R2506`; lỗi truyền thông `S211/S221/S231/S241/S251` → `M1503`.
6. Áp lực ép (van tỷ lệ) `R1300/R1310/R1320/R1330` (0–100 %) → DA `R3904–R3907`.

## 1. Phần cứng, IP, analog

| | Đầu sóng B | Đầu sóng C |
|---|---|---|
| PLC | Fatek FBs-24MC-R2-AC + 2×40XY + 2×4DA **+ 1×6RTD + 1×4DA** | FBs-24MC-R2-AC + 2×40XY + 2×4DA |
| IP PLC (file IP + bảng IP) | `192.168.111.82` | `192.168.111.80` |
| IP HMI | `.87` (Weintek 10") | `.85` (Weintek 10") |
| HMI → PLC (trong `.exob`, cổng 500 Fatek) | `192.168.111.82` ✓ | **`192.168.111.39`** ✗ (khác `.80`!) [C] |
| HMI → "MILL2" (Fatek, cổng 500) | `.24` = **Chân ngựa 4** | `.22` = **Chân ngựa 2** |
| HMI → "MODBUS RTU" (RS-485 của HMI) | servo hồ, 4x1313 | như B |

I/O vật lý [L]: 24MC (X0–X13, Y0–Y9) + 2×40XY ⇒ **X0–X61, Y0–Y41**. `X62–X65, X200/X201, Y170–Y172, Y200/Y201` là bit nội (không có chân thật).

Analog (chỉ DA được dùng):

| DA | Thanh ghi | Nguồn (LCNV, bảng [xmin,xmax,ymin,ymax]) | Ý nghĩa (ảnh HMI "Cài đặt thông số") | Tin cậy |
|---|---|---|---|---|
| AO0 | `R3904` | `R1300` (0–100 %) qua `R1301–1304` = 0,100,0,16383 | Áp lực ép **bóng ngoài** (phía VH) | C |
| AO1 | `R3905` | `R1310` qua `R1311–1314` | Áp lực ép **bóng trong** (phía ĐC) | C |
| AO2 | `R3906` | `R1320` qua `R1321–1324`; =16383 khi `S115` (thay lô) | Áp lực ép **sóng ngoài** | C |
| AO3 | `R3907` | `R1330` qua `R1331–1334`; =16383 khi `S115` | Áp lực ép **sóng trong** | C |
| AO4 | `R3908` | `R1340` (m/ph) qua `R1342–1345` = 0,350,0,16383 | Tốc độ **động cơ chính** | C |
| AO5 | `R3909` | `R1340` qua `R1351–1354` | Tốc độ **động cơ lô hồ** | C |
| AO6 | `R3910` | `R1340` qua `R1361–1364` | Tốc độ **băng tải** 1 | C |
| AO7 | `R3911` | `R1340` qua `R1371–1374` = 0,350,**1400**,16383 | Tốc độ **băng tải** 2 (sàn 1400) | C |

- DA 14-bit **0–16383** (ảnh HMI: áp lực 40 % → 6553 = 40 % × 16383) [C]. Khác máy nối (8191 = 10 V) ⇒ module DA ở chế độ đơn cực [Đ].
- Không có kênh AD nào trong ladder; `6RTD`/`4DA` thứ 3 của B không được tham chiếu (`R3912–R3915` không dùng) [L].
- Bộ đếm tốc độ cao [L]: `R4096` HSC0 (X0 Enc Measure), `R4100` HSC1, `R4104` HSC2, `R4116` HSC5 = encoder **cữ hồ ngoài** (X6/X7), `R4120` HSC6 = **cữ hồ trong** (X8/X9).

## 2. Bản đồ Modbus dùng trong tài liệu

`R n` → holding `n` (R0–R4167; R5000–R5999 → `n` [Đ, cần thử]) · `D n` → holding `6000+n` · `Y n` → coil `n` · `X n` → coil `1000+n` · `M n` → coil `2000+n` · `S n` → coil `6000+n` · `T n` trạng thái → coil `9000+n`, `C n` → `9500+n` [Đ, bảng Fatek chuẩn chưa kiểm]. Giá trị **có dấu 16-bit** ở các thanh ghi vị trí/sai lệch.

## 3. TÍN HIỆU ĐỀ XUẤT THU THẬP

### 3.1 Bit (đọc theo khối coil, rẻ ⇒ 8 Hz như máy nối)

| Fatek | Modbus | Ý nghĩa | Tần số | Phát hiện | TC |
|---|---|---|---|---|---|
| `X10` | coil 1010 | SS Paper – cảm biến quang có/mất giấy | **8 Hz** | **Đứt giấy**, mốc thời gian ghép với máy nối | C (cực tính C: Đ) |
| `X35` / `M1500` | 1035 / 3500 | E-STOP; `M1500 = NOT X35` = **an toàn (1)**, 0 = đang dừng khẩn | 8 Hz | Dừng khẩn | L |
| `X61` | 1061 | **Báo lỗi biến tần động cơ chính** | 8 Hz | Trip biến tần → reset tốc độ `R1340` | C |
| `X31` | 1031 | **Báo lỗi biến tần lô hồ** | 8 Hz | Trip lô hồ | C |
| `X33` / `X34` | 1033/1034 | Cữ hành trình hồ max/min (X34 = về gốc khe hồ) | 8 Hz | Kẹt cơ cấu hồ | C |
| `X30`, `X38` | 1030/1038 | LS xác nhận vị trí cụm hồ / LS chốt cụm hồ | 1 Hz | Cụm hồ chưa vào/chốt | C |
| `X49–X52` | 1049–1052 | LS Min servo S-B ĐC/VH, H-S ĐC/VH (về gốc) | 1 Hz | Về gốc servo | C |
| `X12`,`X14`,`X16`,`X17`,`X22–X25`,`X41–X48`,`X53–X60` | 1012… | Nút vận hành (motor, ép bóng, ép sóng, vào/ra hồ, hồ ±, tốc ±, áp lực ±, khe ±) | 8 Hz | Thao tác của thợ trước/sau sự cố | C |
| `Y19` | coil 19 | **ON Main Motor** (cần `Y40` bơm dầu + `Y20` + `M1500`) | 8 Hz | Chạy/dừng máy | C+L |
| `Y13` | 13 | Xylanh **ép bóng** (`M1574`) | 8 Hz | Nhả ép ⇒ hỏng dán | C |
| `Y27` | 27 | Xylanh **ép sóng** (`S25`) | 8 Hz | Nhả ép sóng | C |
| `Y39` | 39 | **Vào/Ra hồ** (cụm hồ đang tiếp giấy, `S130`) | 8 Hz | Rút hồ ⇒ **bong sóng/thiếu hồ** | C+L |
| `Y15` / `Y22` | 15/22 | Quay lô hồ (tự động `M1578`) / lô hồ chạy tay | 8 Hz | Lô hồ không quay | C |
| `Y17`,`Y31` | 17/31 | Quạt hút chân không, sao→tam giác sau 3 s (`T100`) | 1 Hz | Mất hút ⇒ sóng lệch/bong | C |
| `Y18`,`Y20`,`Y40` | 18/20/40 | Băng tải lên giấy, `Y20` (HMI: xylanh căng dây), bơm dầu | 1 Hz | Liên động không đủ | C |
| `Y30` | 30 | Tấm chắn gió | 1 Hz | | C |
| `Y5–Y8` | 5–8 | **Sấy sóng ±, sấy đáy ±** (HMI) — chỉnh góc ôm lô sấy | 8 Hz (sự kiện) | Đổi nhiệt giấy ⇒ bong | C (HMI) |
| `Y34–Y36` | 34–36 | Servo ON, tăng/giảm khe hồ | 8 Hz | Hồ đang tự chỉnh | C |
| `Y41` | 41 | Đèn báo lỗi (= `NOT M1500 AND M1922` nhấp nháy) | 1 Hz | | L |
| `M1502` | coil 3502 | **Alarm: motor chính ON + đang vào hồ + mất giấy** (`M1572·Y39·¬X10`) | **8 Hz** | **Đứt giấy khi đang chạy** | L |
| `M1503` | 3503 | Lỗi truyền thông servo (OR `S211,S221,S231,S241,S251`) | 1 Hz | Mất điều khiển khe | L |
| `M1504` | 3504 | `D1200 > 80` – dòng motor chân ngựa quá 80 | 1 Hz | Quá dòng/kẹt cuộn | L+C |
| `M1501`,`M1505` | 3501/3505 | Cụm hồ chưa chốt; lô hồ chạy tay khi đang vào hồ | 1 Hz | | L |
| `M1589` | 3589 | Fault_Gap (motor hồ chạy > 15 s `T222`) | 1 Hz | Kẹt chỉnh hồ (nhánh cũ Y170/171) | L |
| `M1572`,`M1568`,`M1560`,`M1574`,`M1576`,`M1578` | 3572… | Chốt lệnh: motor chính, quạt hút, băng tải, ép bóng, ép sóng, quay lô hồ | 1 Hz | Nguyên nhân dừng | L |
| `M1512` | 3512 | **Auto_Gap** – khe hồ tự động (HMI nút TAY/TỰ ĐỘNG) | khi đổi | Chế độ tay/tự động | C+L |
| `M1900` | 3900 | Auto ADJ Roll – servo đang tự định vị theo loại sóng | khi đổi | Đổi loại sóng | C+L |
| `M1850` | 3850 | Auto Size – cữ hồ tự theo khổ | khi đổi | | C |
| `S105` | coil 6105 | **SW Auto Paper** – HMI "Phát hiện đứt giấy" bật | khi đổi | Có/không tự phản ứng đứt giấy | C+L |
| `S115` | 6115 | **Change Roll** – chế độ thay lô sóng | khi đổi | Không phải sản xuất | C |
| `S130`, `S120`, `S101`, `S102` | 6130… | Vào hồ / bơm dầu / motor lô ép / dao gạt | 1 Hz | | C+L |
| `S500–S503` | 6500–6503 | Loại sóng đang chọn **A/B/C/E** | khi đổi | **Đổi đơn/loại sóng** | C+L |
| `M1611/M1631/M1641/M1651` | 3611… | Công thức hồ 1–4 đang dùng | khi đổi | Đổi công thức | L |
| `T60` (chỉ C) | coil 9060 [Đ] | Timer Auto Paper 0,5 s → nhả ép bóng, rút hồ, giảm tốc về 10 m/ph | 8 Hz | **Phản ứng đứt giấy ở C** | C+L |

### 3.2 Thanh ghi

| Fatek | Modbus HR | Ý nghĩa | Đơn vị / thang | Tần số | Phát hiện | TC |
|---|---|---|---|---|---|---|
| `R3624` | 3624 | **Tốc độ đo** = `R2000×R2004/100` (`R2000` = xung X5 trong 3 s) | m/ph (phụ thuộc hệ số `R2004`) | 1 Hz (cập nhật 3 s/lần) | Tốc độ thực, tụt tốc | L |
| `R1340` | 1340 | **Tốc độ đặt** = `R1338/10`; ±1 m/ph mỗi giây khi giữ nút; =0 khi motor tắt/E-stop/`X61`/`X31`/`¬Y20` | m/ph (B ≤300, C ≤350) | 1 Hz | Lệnh tăng/giảm tốc; chọn dải hồ | L |
| `R2000`, `R2004` | 2000/2004 | Xung tốc độ / hệ số chu vi | | 1 Hz / khi đổi | Kiểm cảm biến X5 | L |
| `R1260` | 1260 | **PV khe hồ** (`R1208` ⇒ /600 (B) /450 (C), đảo dấu, + offset `R1266`) — HMI "Hồ thực tế" | có dấu; [Đ] 0,01 mm | 1 Hz | **Hồ không đều/dày-mỏng** | C+L |
| `R2800` | 2800 | **SV khe hồ** tra bảng theo `R1340` và `D1010` — HMI "Hồ cài đặt" | như R1260 | 1 Hz | | C+L |
| `R1265` | 1265 | Sai lệch `R1260 − R2800` | có dấu | 1 Hz | Lệch khe hồ kéo dài | L |
| `R1208` | 1208 | Vị trí encoder servo hồ (HMI macro ghi từ RTU 4x1313) | PUU | 1 Hz | Đứng yên ⇒ HMI/servo mất kết nối | C |
| `R1300/R1310/R1320/R1330` | 1300… | Áp lực ép bóng ngoài/trong, sóng ngoài/trong | 0–100 % | 1 Hz (log khi đổi) | **Áp lô ép** | C |
| `R3904–R3911` | 3904–3911 | Giá trị DA đang xuất (AO0–AO7) | 0–16383 | 1 Hz | Đối chiếu lệnh thực ra van/biến tần | C |
| `R1420` / `R1470` | 1420/1470 | **Khe Bóng–Sóng** phía ĐC / phía VH (= −pos/1000 + offset `R1416/R1466`) | có dấu, đơn vị HMI (ảnh: 280/170) | 1 Hz | Khe ép thay đổi ⇒ sóng dập/bong | C+L |
| `R1520` / `R1570` | 1520/1570 | **Khe Hồ–Sóng** phía ĐC / VH (pos/800 + offset) | có dấu (ảnh: 53/59) | 1 Hz | Hồ ăn vào sóng không đều | C+L |
| `R1438`,`R1448`,`R1500`,`R1550` | 1438… (DWord) | Vị trí thô P5.016 của 4 servo (đọc M-BUS) | PUU, 32-bit | 1 Hz | Mất cập nhật ⇒ lỗi truyền thông | L+C |
| `R2500–R2506` | 2500–2506 | Đích S-B ĐC, S-B VH, H-S ĐC, H-S VH theo loại sóng | đơn vị HMI | khi đổi | | L+C |
| `R2510–R2516` | 2510–2516 | Sai lệch đích − thực (4 trục) | có dấu | 1 Hz | Chưa về vị trí | L |
| `R3012` / `R3112` | 3012/3112 | **Vị trí cữ hồ** ngoài(VH)/trong(ĐC) (ảnh: 900/816) | đơn vị HMI | 1 Hz | Cữ lệch khổ ⇒ tràn/thiếu hồ biên | C+L |
| `R3240` | 3240 | Khổ giấy (1350–2500, bước 50) | mm | khi đổi | **Đổi khổ/đơn hàng** | C+L |
| `D1100` / `D1110` | 7100/7110 | Hiệu chỉnh cữ hồ ngoài/trong (ảnh 1245/1250) | | khi đổi | | C |
| `D1010` | 7010 | Công thức hồ đang chọn 1–4 | | khi đổi | Đổi công thức | C+L |
| `D1200` | 7200 | **Dòng motor chân ngựa** (macro HMI: `MILL2 D120` → `D1200`); CN4 `D120` = "current motor" | A [Đ] | 1 Hz | Quá dòng >80 ⇒ `M1504` | C |
| `R1202`/`R1404`/`R1454`/`R1504`/`R1554` | | Lệnh tốc độ jog servo hồ / 4 servo khe (±3000 / ±5000 = ±300/±500 rpm) | 0,1 rpm | 1 Hz | Servo đang chạy | L+C |
| `R2600–R2678` | 2600–2678 | Bảng công thức hồ: 4 công thức × 10 dải tốc (0–60…200–300) | như R2800 | 60 s / khi đổi | Ai sửa công thức | C+L |
| `R2400–R2436` | 2400–2436 | Bảng khe theo loại sóng A/B/C/E (4 trục) | | 60 s / khi đổi | | C+L |
| `R1301–R1375` | | Bảng LCNV analog (thang áp/tốc) | | 60 s | Ai sửa thang | C |

Không đề xuất: khối "Order/Bridge/Measure/Cutter" (`R10–R1148`, `D0–D322`, M7–M600…) — copy từ chương trình cắt khác; nhiều nhánh `OPEN` (tắt). Có thể đọc thử 1 lần xem có ≠ 0 không.

Khối đọc gợi ý (≤125 thanh ghi/lần): `HR 1200–1275`, `HR 1300–1375`, `HR 1400–1530`, `HR 1550–1577`, `HR 2000–2010`, `HR 2500–2516`, `HR 2800`, `HR 3000–3246` (hoặc lẻ), `HR 3624`, `HR 3904–3911`, `HR 7010/7100/7110/7200`; coil `0–41`, `1000–1061`, `3500–3600`, `3610–3660`, `3850–3910`, `6100–6140`, `6200–6260`, `6500–6503`.

## 4. Chuỗi trạng thái quan trọng (không có bước S tuần tự; S dùng làm chốt)

| Pha | Điều kiện / bit nhận biết | TC |
|---|---|---|
| Khởi động | `Y40` bơm dầu (`S120`, nút HMI `S103`) → `Y20` → nhấn `X12` ⇒ `M1572` ⇒ `Y19` motor chính + `Y16` quạt; `Y19` ⇒ `M1578` ⇒ `Y15` quay lô hồ | L |
| Quạt hút | `X20` ⇒ `M1568` ⇒ `Y17`; sau 3 s `T100` ⇒ `Y31` (sao→tam giác) | L |
| Tăng/giảm tốc | `X24`/`X25` (khi `Y19`) ±1 `R1338` mỗi 0,1 s (`M1921`) ⇒ `R1340` ⇒ `R3908`; giới hạn 3000 (B) / 3500 (C) | L |
| Vào hồ | `X17` (khi `Y32` chốt cụm hồ & `Y19`) ⇒ `S130` ⇒ `Y39` (cần `X30`) | L |
| Ép | `X14` ⇒ `M1574` ⇒ `Y13`; `X16` ⇒ `M1576` ⇒ `S300`/`S25` ⇒ `Y27` | L |
| Dừng khẩn | `M1500`=0 ⇒ reset `M1568/M1560/M1572/M1574/S130/S105/M1512…`, mọi ngõ ra AND `M1500` | L |
| Trip biến tần | `X61` (chính) hoặc `X31` (lô hồ) ⇒ `R1340 = R1338 = 0` (tốc độ đặt về 0) | L |
| **Đứt giấy – B** | `S105`=1 và `X10`=0 ⇒ rút hồ (`S130`→0, `Y39`→0), tắt tấm chắn gió `Y30`, `Y201` giảm tốc 1 m/ph/s tới khi `R3624 < 12`; `M1502` báo nếu motor chạy + đang vào hồ. `Y14` "dừng nhanh" bị tắt (`AND OPEN`). `S105` chỉ do HMI bật | L |
| **Đứt giấy – C** | `S105` do HMI bật (rung `Y39·X10 OR M1924 → OUTS S105` có `AND OPEN` nên không tác dụng). **`T60` = `S105·X10` 0,5 s** ⇒ nhả ép bóng `M1574`, rút hồ `S130`, tắt `Y30`, giảm `R1338` về 100 (10 m/ph). Nhánh `¬X10`→`Y201` không còn tác dụng. ⇒ **ở C, X10=1 có vẻ là MẤT giấy** (ngược B) | L, cực tính Đ |
| Đổi loại sóng | HMI `M1902/1904/1906/1908` ⇒ `S500..S503` ⇒ nạp `R2500–R2506`; `M1900` auto định vị, tự tắt khi cả 4 sai lệch = 0 (`M1819·M1820`) | C+L |
| Thay lô sóng | `S115` (HMI "Kết nối/Thay lô") ⇒ tắt motor/hút/băng tải, áp ép sóng max; `S110`→`S20`→`Y26` chốt lô; `M1150/1151`→`S25`; `M1160/1161`→`Y29/Y28` cam xe | C+L |
| Về gốc servo | Cạnh lên `X49/X50/X51/X52` ⇒ `S49/S50/S51/S52` ⇒ bảng M-BUS ghi 0 vào P5.016, offset `R1416=-55`, `R1466=10`, `R1516=12`, `R1566=12`; xong (`S352/S235/S245/S255`) thì reset | L |
| Khe hồ auto | `M1512` & (`R1260 < R2800`, `R1265 ≤ -1`) ⇒ `Y35`; ngược lại ⇒ `Y36`; `Y34` Servo ON. Chạm `X34` ⇒ `R1266 = 10` (gốc) | L |

Bit đặc biệt Fatek (theo tài liệu FBs, [Đ] nhẹ): `M1921` xung 0,1 s, `M1922` xung 1 s, `M1924` xung quét đầu; `M1936/M1938` điều kiện cổng M-BUS. Timer: T0–49 0,01 s, T50–199 0,1 s, T200–255 1 s ⇒ `T222`=15 s, `T223`=30 s.

M-BUS (FUN150) [L+C]: `FO0`=đang chạy, `FO1`=**lỗi**, `FO2`=xong.

| Bảng | Cổng | Trục | Đọc → | Ghi ← | Cờ lỗi |
|---|---|---|---|---|---|
| `R5300` / về gốc `R5350` | 3 | S-B phía ĐC (slave 21, 38400 bps) | P5.016 (1313) → `R1438` | `R1404` → P1.009 (275) | `S221`/`S351` |
| `R5400` / `R5450` | 3 | S-B phía VH (slave 31 theo doc) | → `R1448` | `R1454` | `S231`/`S234` |
| `R5500` / `R5550` | 4 | H-S phía ĐC (slave 41) | → `R1500` | `R1504` | `S241`/`S244` |
| `R5600` / `R5650` | 4 | H-S phía VH (slave 51) | → `R1550` | `R1554` | `S251`/`S254` |
| `R5200` / `R5250` | 2 | Servo hồ (slave 11, 115200) | ? (doc nói `R1200`) | `R1204` | `S211`/`S214` |

`TABLE 1.tab` (C) giải mã: 2 dòng `slave 21, đọc 2 word 0x0521→R1438` và `slave 21, ghi 2 word R1404→0x0113`, khớp tham số servo trong `.docx` [C].

## 5. Khác biệt B vs C (luật phải theo từng máy)

| Mục | B | C |
|---|---|---|
| Comment | — | thêm `T60 Timer Auto Paper` |
| Tốc độ đặt tối đa `R1338` | 3000 (300 m/ph) | **3500 (350 m/ph)** |
| Ngưỡng giảm tốc khi mất giấy (`R3624 ≥`) | 12 | 10 (nhánh không còn tác dụng) |
| Phản ứng đứt giấy | `S105·¬X10` (HMI bật S105) | **`T60 = S105·X10` 0,5 s** (S105 vẫn do HMI bật) |
| Quy đổi khe hồ | `R1206 = R1208+1` (16-bit), **/600** | 32-bit, **/450** |
| `M1578` quay lô hồ | `Y19` | `Y19 OR X13` |
| `T65` (dừng nhanh, đang tắt) | 0,5 s | 1,0 s |
| M-BUS H-S VH vùng làm việc | `WR R5620` (trùng vùng sau `SR R5600` [Đ lỗi]) | `WR R5630` |
| Nhãn `MODBUS` | không | có, rỗng, lệnh gọi bị `OPEN` |
| Phần cứng | thêm 6RTD + 4DA (không dùng) | — |
| HMI → PLC IP | `.82` | **`.39`** (≠ `.80` trong bảng IP) |
| HMI → chân ngựa | CN4 `.24` | CN2 `.22` |

## 6. Thông số HMI cài đặt ↔ thanh ghi (từ ảnh HMI trong `.doc`, màn hình đầu sóng C)

| Màn hình HMI | Ô | Thanh ghi | Giá trị trên ảnh |
|---|---|---|---|
| Chính | Khe hở Bóng-Sóng ngoài / trong | `R1470` / `R1420` [L] | 170 / 280 |
| Chính | Áp lực Bóng-Sóng ngoài / trong | `R1300` / `R1310` | 40 / 40 |
| Chính | Vị trí cữ hồ ngoài / trong | `R3012` / `R3112` [L] | 900 / 816 |
| Chính | Hồ cài đặt / thực tế | `R2800` / `R1260` | 25 / 10 |
| Chính | Khe hở Hồ-Sóng ngoài / trong | `R1570` / `R1520` | 59 / 53 |
| Chính | Áp lực ép sóng ngoài / trong | `R1320` / `R1330` | 40 / 36 |
| Chính | Nút: Kết nối motor, Bật bơm dầu, Nâng dao gạt, Dừng lô ép, **Phát hiện đứt giấy** | `S115`?, `S103`, `S102`, `S101`?, **`S105`** | [Đ] cho S115/S101 |
| Công thức hồ | 4 cột × 10 dải tốc (0~60, 80…200, 220>>) | `R2600+20(k−1)+2i` | cột 1: 25,22,20,19,18,17,16,15,14,12 |
| Điều chỉnh khoảng cách | Độ dày-mỏng hồ, B-S ĐC, B-S VH, H-S ĐC, H-S VH | `R1260`,`R1420`,`R1470`,`R1520`,`R1570`; nút `M1100/1101`,`M1110–M1141` | 10, 280, 170, 53, 59 |
| Giá trị các loại sóng | A/B/C/E × 4 trục, nút "Điều chỉnh tự động" | `R2400–R2436`, `M1902–M1908`, `M1900` | B-S ĐC 285, B-S VH 345, H-S ĐC 32/32/20/32, H-S VH 28/28/29/28 |
| Điều chỉnh cữ hồ | Cữ ĐC/VH, hiệu chỉnh, khổ giấy, tự động | `R3112`/`R3012`, `D1110`/`D1100`, `R3240`, `M1850` | 816/900, 1245/1250, 2000 |
| Cài đặt thông số (AO0–AO7) | 4 hàng = bảng LCNV | `R13x1–R13x4` | áp 0,100,0,16383; tốc 0,350,0(1400),16383 |
| Tín hiệu vào/ra | nhãn X/Y (đã dùng ở mục 3) | | |
| Phun Sương | cửa sổ riêng (PLC phun sương .63) | — | không có trong PLC đầu sóng |

Servo (`.docx`): Delta ASDA-B3-M, Modbus RTU 8N1; S-B ĐC slave 21 @38400 cổng 3; servo hồ slave 11 @115200; P1.009 tốc độ nội (Modbus 275), P5.016 vị trí PUU (1313), 100 PUU/vòng; lịch sử lỗi AL.022 quá áp DC bus [C].

## 7. Chưa chắc — cần dò Modbus thật / hỏi anh Dũng

1. **IP PLC đầu sóng C**: `.80` (bảng IP) hay `.39` (HMI)? Thử Modbus TCP 502 cả hai. B: `.82`.
2. **Cực tính `X10` ở C** (và B): đọc coil 1010 khi máy chạy có giấy ⇒ 1 hay 0? Từ đó định nghĩa sự kiện "đứt giấy" riêng từng máy. Đọc `S105` (coil 6105), `T60` (C).
3. **Nhiệt độ**: B có 6RTD — giá trị nằm đâu (thử `R3840–R3903` dù máy nối báo illegal; hoặc cấu hình RTD ghi vào R/D riêng)? Nếu không có ⇒ lấy nhiệt từ CN4/CN2 (`D2204` T_Liner …).
4. `R3624` có ≠ 0 khi chạy không (HMI để trống nhãn X5; cửa sổ 3 s) — so với `R1340` và tốc độ ghép lớp/máy nối; xác nhận hệ số `R2004`.
5. Đơn vị khe (`R1260`, `R1420…R1570`, `R3012`) — 0,01 mm hay 0,1 mm? Hỏi thợ/đo thực.
6. Servo hồ: PV đi qua **macro HMI** (RTU 4x1313 → `R1208`) hay M-BUS cổng 2 (`R5200`)? Đọc `R5200–R5299` để giải mã bảng; macro chạy theo chu kỳ hay sự kiện?
7. `D1200` là dòng motor chân ngựa (A) — motor gì (motor cuộn/phanh)? Ngưỡng 80 có ý nghĩa gì?
8. Thứ tự slave/trục: "ngoài" = phía vận hành, "trong" = phía động cơ (suy từ HMI) — xác nhận tại máy.
9. Khoảng cách đường giấy (m) từ máy nối SB/MB → đầu sóng B và SC/MC → đầu sóng C để quy đổi trễ thời gian = L / `R3624`.
10. Khối Order/Bridge/Measure có còn dùng không (đọc `R1010`, `R122`, `R1148` thử).
11. Bảng `R5300…R5699` có đọc được qua Modbus (vùng R5000+) không — xác nhận địa chỉ 5000+n.
