# Nghiên cứu PLC GHÉP LỚP – PHANH GHÉP LỚP – DÀN NHIỆT (máy sóng 2)

> Chỉ đọc tài liệu: `D:\May song_2\CTR PLC+HMI\{GHEP LOP, PHANH GL, DAN NHIET}` (bản in WinProladder `.pdf`
> gồm Ladder + **Mnemonic** + Element Comment; file `comment` cp1258; `ANALOG DAN NJHIET.xlsx`; file IP).
> **Không kết nối PLC.** Danh sách lệnh đã trích: `plc_ghep_lop/mnemonic_<plc>[_annotated].txt`, chú thích
> `plc_ghep_lop/comment_<plc>.txt`. Viện dẫn dạng `GL-M 45` = Ghép lớp, Main, bước 00045; `GL-S` = Sub;
> `PH-M` = Phanh; `DN-M/DN-S` = Dàn nhiệt.
>
> Mức tin cậy: **[C]** có trong comment · **[L]** suy ra chắc từ ladder · **[Đ]** đoán, cần dò/hỏi.
> Bản đồ Modbus dùng quy ước đã kiểm chứng ở máy nối (`docs/plc-map.md`): R n → holding n; D n → holding 6000+n;
> X n → coil 1000+n; Y n → coil n; M n → coil 2000+n; S n → coil 6000+n (S/Y chưa dò ở 3 PLC này).

## 0. Kết luận nhanh

1. **GHÉP LỚP (.62)** không chỉ là “ép”: PLC điều khiển **2 cụm keo B, C** (bật ép keo `Y21/Y20`, khe keo servo
   qua Modbus RTU), **12 van guốc ép SV B1–B12** đóng/mở theo **ngưỡng tốc độ** và chế độ 3 lớp/5 lớp, áp ép
   chính + biên trong/ngoài bằng van tỷ lệ (`R3904/R3906/R3907`). Tốc độ dây chuyền `D414` (m/phút) [L].
2. **Ép keo B/C tự TẮT mỗi khi tốc độ < 5 m/ph** (`RST Y20/Y21`, GL-S 38–40, 145–147) và chỉ bật lại bằng nút
   bật/tắt (TOGG). Quên bật lại sau khi dừng máy ⇒ chạy không ép keo ⇒ **bong lớp**. Đây là tín hiệu số 1 cần ghi.
3. **PHANH GL (.64)**: 2 servo phanh cho **lớp C** và **lớp B** (lệnh mô-men `R3904`/`R3906`, lệnh tốc độ
   `R3905`/`R3907`), **vòng hở – không có phản hồi lực căng** (module 4A2D có ngõ vào nhưng ladder không dùng).
   Phanh = 0 khi tốc độ < 5 m/ph, rồi tăng dốc 300 count/0,2 s ⇒ lực căng thấp vài giây đầu khi chạy lại [L].
4. Phanh dùng `D414`, `D100`, `D110`, `R114` mà **không lệnh nào trong PLC phanh ghi vào** ⇒ dữ liệu được
   ghi từ ngoài (nhiều khả năng PLC ghép lớp qua `FUN151 CLINK` cổng 2, vì ở ghép lớp `D100` = ép C, `D110` = ép B,
   `D414` = tốc độ) [L/Đ].
5. **DÀN NHIỆT (.48)**: 3 vùng điều áp hơi bằng van tỷ lệ (`R3905/R3906/R3907`), 2 nhóm van tấm nhiệt on/off
   (`Y0–Y3`, `Y4–Y7`), van sấy sơ bộ PreH3/4/5, **4 tay ôm (wrap) sấy sơ bộ H1–H4** có encoder vị trí (%),
   18 kênh analog 4–20 mA đã quy đổi sẵn vào `D504…D589` (đọc được qua Modbus, khác ngõ vào thô R38xx).
6. Điều khiển vùng 1 **chỉ tăng dần, đóng đột ngột** khi vượt SV (dễ dao động áp); vùng 2/3 cập nhật mỗi ~6 s;
   đều là P thuần + vùng chết ±50, không I ⇒ có sai lệch tĩnh [L].

## 1. Phần cứng – IP

| Cụm | PLC (file IP) | IP PLC | HMI | Ghi chú |
|---|---|---|---|---|
| Ghép lớp | FBs-**24MC**-R2-AC + FBs-40XY + **4DA** | 192.168.111.**62** | Weinview 7" – **.25** | `.pdw` xác nhận CPU FBs-24MC |
| Phanh GL | FBs-**60MA**-R2 + **4A2D** + **2DA** | 192.168.111.**64** | Weintek 10" – **.99** | 60MA không có Ethernet sẵn ⇒ có module mạng rời; **phải dò Modbus TCP 502** |
| Dàn nhiệt | FBs-**24MC**-R2-AC + 60XY + **3×6AD** + **6RTD** + **4DA** | 192.168.111.**48** | Weintek 10" – **.49** | |

**Mâu thuẫn IP (bảng toàn dây chuyền `ĐỊA CHỈ IP PLC+ HMI SÓNG 2.xlsx`):**
- HMI ghép lớp **.25** = PLC chân ngựa 5 **.25** (cả file IP riêng lẫn bảng tổng đều ghi .25).
- HMI phanh GL **.99** = HMI phun sương **.99**.
- HMI chân ngựa 1–5 (.31–.35) trùng HMI máy nối đáy C…mặt (.31–.35).
⇒ Trước khi dò cần `ping`/`arp -a` xem MAC thật; tránh nhầm thiết bị khi đọc .25/.99.

HMI `.exob/.emtp` là file nén/mã hoá (chỉ thấy “MT8000Series”, “6.10.02.300”) – **không trích được tag**.

### Analog
- Module analog Fatek 14 bit: ngõ vào 4–20 mA ≈ **3200–3277 → 16383** (bảng LCNV dùng 3200/3240/3260 làm điểm 0).
- Ngõ ra: Dàn nhiệt dùng **3300 = mức đóng (≈4 mA)**, trần 8000–15000 ⇒ thang 0–16383 (4–20 mA) [L].
  Phanh ghi **12000** và **8000** vào cùng kênh ⇒ cũng thang 0–16383 [Đ]. (Máy nối 4DA lại là 8191 = 10 V –
  **cấu hình kênh khác nhau từng PLC**, phải kiểm tra.)
- Ngõ vào thô `R3840…` ở máy nối **không đọc được qua Modbus** ⇒ dùng giá trị đã quy đổi trong D.

## 2. GHÉP LỚP (192.168.111.62)

### 2.1 Cấu trúc chương trình
Main gọi: `COMM` (servo khe keo B/C, Modbus RTU cổng 3), `GLUE-B`, `GLUE-C`, `GAP-B`, `GAP-C`, `FLY`
(servo “FLY” B/C, Modbus RTU cổng 4), `COM2` (`FUN151 CLINK` cổng 2, bảng `R5300/R5350` – nghi gửi sang phanh).

### 2.2 Tốc độ
`FUN83 SPD X0(ENC-SPD) Ti=3600 ms → D410`; `D414 = D410 / R10` (GL-M 16–19). Các dải so sánh 0–60–80–…–200–300
⇒ **D414 = m/phút** [L]. Cập nhật mỗi **3,6 s** (trễ, không dùng để căn thời gian chính xác). `R10` = hệ số
encoder (cần đọc).

### 2.3 Ép keo, chế độ 3L/5L, guốc ép
| Logic | Bước | Mô tả |
|---|---|---|
| `X26 GLUE-C ON` TOGG `Y20 PRESS C`; `X27` TOGG `Y21 PRESS B` | GL-S 36–40, 143–147 | **Tự RST khi D414 < 5** |
| `D100 = Y20`, `D110 = Y21` (1/0) | GL-S 44–47, 148–151 | bản sao số cho liên kết |
| `M1550 5L` = Auto & Y20 & Y21; ngược lại `M1500 3L` | GL-M 21–43 | 5 lớp khi cả 2 cụm keo ép |
| `S1…S12` = (D414 ≥ ngưỡng `R2105…R2116` (3L) / `R2125…R2136` (5L)) khi Auto `M1600`; tay: `M1602…M1613` | GL-M 44–201 | số guốc ép tăng theo tốc độ |
| `Y0…Y11 SV B1…B12 = NOT S1…S12` | GL-M 202–225 | **logic đảo**: van có điện khi guốc *không* tác dụng [Đ] |
| `S13 Bien nho → Y13 SV BTrong` (X2 Size small), `S14 Bien to → Y14 SV BNgoai` (X1) | GL-M 229–244 | khổ giấy |
| Áp ép chính `R3000` % (tay ±1 qua M3/M4, Auto `M1700` = bảng `R2400…R2409` theo 10 dải tốc độ) → LCNV `R3010` → `R3014` → **`R3904`**; hiển thị `R3324` | GL-M 264–445 | |
| Biên trong `R3020` % (Auto `M1351`: `R2200,2230,…,2296`) → `R3034` → **`R3907`** (chỉ khi Y13) ; hiển thị `R3266` | GL-M 447–515 | |
| Biên ngoài `R3040` % (Auto `M1331`: `R2206,…,2297`) → `R3054` → **`R3906`** (chỉ khi Y14) ; hiển thị `R3316` | GL-M 517–585 | |

### 2.4 Khe keo (GAP) – servo Modbus RTU
- Đặt: `R1010` (B), `R1011` (C) lấy từ công thức `R2000–R2039` / `R2050–R2089` = 4 bộ A–D (`M1011/1021/1031/1041`,
  `M1111…1141`) × 10 dải tốc độ (GL-S 242–418, 420–596).
- Thực: `R1160 = R1100/200 + 10` (B), `R1260 = R1200/200 + 10` (C); `R1100/R1200` đọc từ servo qua bảng
  `R5100/R5200` [L/Đ]. Auto `M1000/M1100`: `M40/M41`, `M50/M51` chạy ±500 (`R1102/R1202 → R1104/R1204`) đến khi
  khớp. Công tắc hành trình `X20/X21` (B max/min), `X16/X17` (C max/min); về gốc `X35/X30`.
- Trạng thái Modbus servo: FO0/FO1/FO2 = đang/xong/**lỗi** → `S110–S115` (B), `S210–S215` (C), `S300–S311`
  (FLY), `S600–S602` (CLINK).
- **FLY** C/B: chạy tay ±1000 (`X14/X15`, `X18/X19`), vị trí hiển thị `R1360 = R1310/(-20)+180`,
  `R1460 = R1410/(-20)+180` — chức năng thực (trục ép/“rider”?) **chưa rõ** [Đ].

### 2.5 Bất thường trong chương trình ghép lớp
- GL-M 555 `OUT M1618` (dải 100–120 biên ngoài) – đáng lẽ `M118`; trùng cuộn với GL-M 358 ⇒ cờ dải tốc độ sai.
- `R3906/R3907` chỉ ghi khi `Y14/Y13` = 1 ⇒ tắt van biên thì ngõ ra analog **giữ giá trị cũ**.
- Không có cờ báo động/dừng khẩn nào trong chương trình (không E-stop, không lỗi servo đẩy ra ngõ ra) – chỉ
  suy ra từ S lỗi Modbus và công tắc hành trình.

## 3. PHANH GHÉP LỚP (192.168.111.64) – toàn bộ 150 bước

| Kênh | C (lớp sóng C) | B (lớp sóng B) |
|---|---|---|
| Bật phanh (TOGG) | `X0` → `S0 Brake C` [C] | `X5` → `S10 Brake B` [C] |
| Servo ON / Tension | `Y0` (luôn ON), `Y2 Tension C` = S0 | `Y6 S.on B`, `Y8 Tension B` = S10 |
| Chế độ kéo theo tốc độ | `X1` → `Y1 SW Speed C` | `X6` → `Y7 SW Speed B` |
| Đặt lực % (0–100, ±1) | `R1000` (X2/X3 hoặc M2/M3) | `R1100` (X7/X8 hoặc M7/M8) |
| Quy đổi | LCNV bảng `R1005` → **`R1010`** | bảng `R1105` → **`R1110`** |
| **Lệnh mô-men (analog)** | **`R3904`** | **`R3906`** |
| Lệnh tốc độ (analog) | `R3905` = LCNV(`D414`, bảng `R1015`) = `R1020` | `R3907` = `R1120` (bảng `R1115`) |

Logic (PH-M):
- `R3904 = 0` khi: phanh tắt, **hoặc `D414 < 5`**, hoặc (`D100 = 0` liên tục 10 s → `M20` & không ở chế độ tốc độ) (9–19).
- Bật phanh (cạnh lên S0): `R3904 = 500`, sau đó **+300 mỗi 0,2 s** tới `R1010`; nếu `R1010 < R3904` thì gán thẳng (45–61).
  Nhánh B: +100 mỗi 0,3 s (121–132).
- `S30/S31`: `M30/M31` (HMI) khi ép keo tắt → `R3904/R3906 = 12000` (giữ phanh mạnh), tự hết sau 10 s (`M20/M21`).
- Chế độ tốc độ `Y1`: `R3904 = 8000`, `R3905` = tốc độ theo D414; `Y7`: `R3906 = 5000`, `R3907` theo D414.
- Nhánh B dùng `R114 > 10` (bước 90) – `R114` không được ghi trong PLC phanh [L] ⇒ nguồn ngoài.
- **Không đọc ngõ vào analog nào** (không có R3840–R3843 trong chương trình) ⇒ không có cảm biến lực căng/đường kính.

## 4. DÀN NHIỆT (192.168.111.48)

### 4.1 Kênh analog (bảng `ANALOG DAN NJHIET.xlsx` + DN-S 18–67)
Bảng LCNV: `[x_min, x_max, y_min, y_max]`. 18 kênh = 3 module 6AD (`R3840–R3857`).

| Kênh | Comment | Kết quả (Modbus) | Thang (raw → kỹ thuật) | Ý nghĩa / dùng ở đâu |
|---|---|---|---|---|
| R3840 | P_Pre1 [C] | `D504` (6504); TB 20 s `R1028` | 3200–16383 → 0–16000 | áp hơi sấy sơ bộ 1; TRIP `Y21` |
| R3841 | P_Pre2 [C] | `D590` (6590), `D509 = D590×10` | 3260–16383 → 0–16000 | áp sấy sơ bộ 2; TRIP `Y20`. **`D590×10` tràn 16 bit khi D590 > 3276** |
| R3842 | Sóng C [C] | `D514 T_SóngC` (6514) | 0–16383 → 0–3000 | nhiệt độ giấy sóng C, 0,1 °C [Đ] |
| R3843 | Mặt C [C] | `D519 T_MatC` (6519) | 0–16383 → 0–3000 | nhiệt độ mặt C [Đ] |
| R3844 | Mặt phôi [C] | `D524` (6524) | 3260–16383 → 0–3100 | nhiệt độ mặt phôi [Đ] |
| R3845 | – | `D529` | (bảng trống) | không rõ |
| R3846 | – | `D534` (6534) | 3260–16383 → 0–16000 | **< 4000 → `S513`** (khoá van xả/trip) ⇒ áp hơi tổng [Đ] |
| R3847 | – | `D539` | → 0–2000 | không dùng |
| R3848 | → `D544 P_1` [C] | (6544) | 3260–16383 → 0–16000 | **PV vùng 1** |
| R3849 | – | `D549` (6549) | → 0–2000 | so `R549` → van `Y10`; `>1000` kết thúc hâm sáng [Đ: nhiệt vùng 1] |
| R3850 | – | `D554` (6554) | 3240–16383 → 0–16000 | **PV vùng 2** |
| R3851 | – | `D559` (6559) | → 0–2000 | so `R559` → `Y11`; `<1250` → mở van tấm [Đ: nhiệt vùng 2] |
| R3852 | – | `D564` (6564) | → 0–16000 | **PV vùng 3** |
| R3853 | – | `D569` (6569) | 3260–16383 → 0–2000 | so `R569` → `Y12` [Đ: nhiệt vùng 3] |
| R3854 | IR_DF [C] | `D574` (6574); TB 20 s `R1078 T_0` | → 0–3750 | nhiệt hồng ngoại ở ghép lớp (DF) [Đ] |
| R3855 | IR_BF [C] | `D579` (6579) | → 0–3000 | IR cầu/lớp B [Đ] |
| R3856 | IR_Liner [C] | `D584` (6584) | → 0–3000 | IR giấy mặt |
| R3857 | – | `D589` | → 0–3000 | không rõ |

Đơn vị 0–16000: nhiều khả năng **0–16,000 bar (1 count = 0,001 bar)** vì SV vùng bị kẹp 4500/5500 [Đ – đối chiếu HMI].
**6RTD**: ladder không gọi trực tiếp. 6 thanh ghi liền `D1002–D1007` được so với 1250/1200/1100/850 (giống °C×10)
⇒ nhiều khả năng là 6 kênh RTD [Đ]. `D110–D113` (so 1200; `D111`, `D112` là PV tấm nhiệt) có thể đến từ Modbus RTU
cổng 4 (bảng `R5000/R5050`) hoặc RTD [Đ].

### 4.2 Vùng nhiệt & cơ cấu
| Khối | PV | SV (giới hạn) | Ngõ ra | Ghi chú |
|---|---|---|---|---|
| Vùng 1 | `R1104 = D544 + R1102 (offset)` | `R1105` ≤ 4500 | **`R3905`** (3280–8000) | sai số `R1106`; LCNV `R1108` (−500→8000, 0→3300); vùng chết ±50; **chỉ tăng dốc +150/0,2 s, giảm khi lệnh < 3300** |
| Vùng 2 | `R1202 = D554` | `R1203` ≤ 5500 | **`R3906`** (3300–8000) | sai số `R1204` (kẹp −500); cập nhật khi `T0` (≈6 s) |
| Vùng 3 | `R1304 = D564 + R1302` | `R1305` ≤ 5500 | **`R3907`** (3280–6000) | bảng `R1308` (−500→6000); cập nhật ≈6 s |
| Công thức SV | Mode A/B/C `S200–S202` → `S210–S212` | `R2000–R2008` | | 3 bộ × 3 vùng |
| Tấm nhiệt nhóm 1 | `R2090 = D111` vs `R2092` | | `Y0–Y3` | thiếu nhiệt: 10 s bật/10 s tắt; đủ: 50 s/5 s; hoặc `D559 < 1250` |
| Tấm nhiệt nhóm 2 | `R2120 = D112` vs `R2122` | | `Y4–Y7` | như trên |
| Sấy sơ bộ PreH3/4/5 | `D1006/D1002`, `D1007/D1003` | `R933`, `R943` | `Y17`, `Y16`, `Y15` [C] | xung 30 s/3 s… |
| Van trip/xả [Đ] | `D504<R912`, `D509<R922`, `D1004<R913`, `D1005<R923` | | `Y21`, `Y20`, `Y19`, `Y18` | |
| Van xả vùng [Đ] | `D549<R549`, `D559<R559`, `D569<R569` 30 s | | `Y10`, `Y11`, `Y12` | đếm `C8–C10` |
| Tay ôm H1–H4 | `R2505`, `R2515`, `R2535`, `R2545` (% = xung/8, từ HSC `R4112`, `R4100`, `R4116`, `R4104`) | `R2507/2517/2537/2547` (= HMI `R2506…` khi chạy; dừng: 15/1/10/1) | `Y22–Y29` [C], hành trình `X21–X28` [C] | **góc ôm sấy sơ bộ** |
| Phun sương | `D216` qua bảng `R900` (30→330 … 150→9000) | | `R3904`, `Y9`; % `R1405` | `S300 Spray` [C] |

Tốc độ dàn nhiệt: ngắt X0 đo chu kỳ (`HSTA` → `D200`), `D216 = 600000/D200 × 564/1000` (m/phút [L]);
`S10 Running` khi `D216 > 20`; mất xung → `D216 = 0`.

### 4.3 Trạng thái/khoá đặc biệt
- `S511 Stop` → mọi van tỷ lệ về 3300 (đóng), tắt Y10–Y12, Y18–Y21. Bị **xoá lúc 06:40 hằng ngày** (`R4130=6`, `R4129=40`)
  cùng lúc bật `S512` **hâm sáng**: ép ngõ ra 10000; tự thoát khi `D549 > 1000` và `R1202 > 3000`.
- `S513` (áp `D534` < 4000): khoá van xả vùng/sấy.
- Bất thường: tay ôm H3 khoá chéo bằng `Y22/Y23` của H1 (DN-S 725, 735) thay vì `Y26/Y27`.
- `D3000–D3007` = khối gom (`D216`, `D574`, `D584`, `D579`, `D110–D113`) – nhưng holding 9000–9007 **có thể trùng
  vùng PV timer của bảng Modbus Fatek** ⇒ đọc thanh ghi gốc thay vì khối này cho tới khi dò xác nhận.

## 5. TÍN HIỆU ĐỀ XUẤT THU THẬP

Ưu tiên: **P1** bắt buộc · **P2** nên có · **P3** bổ sung. Nhóm đọc liền khối để giảm số request.

### 5.1 Ghép lớp – 192.168.111.62
| Fatek | Modbus | Ý nghĩa | Đơn vị/thang | Tần số | Phát hiện | Tin cậy |
|---|---|---|---|---|---|---|
| `D414` | HR 6414 | Tốc độ dây chuyền | m/phút | 2 Hz | chạy/dừng, khởi động lại, căn trễ vận chuyển | L |
| `D410`, `R10` | HR 6410, HR 10 | xung/3,6 s; hệ số | – | 1 Hz / 1 lần | kiểm encoder | L |
| `Y20`, `Y21` | coil 20, 21 | **Ép keo C / B đang ép** | 0/1 | 5 Hz | **chạy mà không ép keo → bong lớp** | C |
| `M1500`, `M1550`, `M1600`, `M1700` | coil 3500, 3550, 3600, 3700 | 3L / 5L / Auto guốc / Auto áp | 0/1 | 1 Hz | sai chế độ so với đơn hàng | C |
| `Y0–Y14` | coil 0–14 (1 khối) | SV B1–B12, BTrong, BNgoai | 0/1 (đảo) | 2 Hz | số guốc ép vs tốc độ → bong/phồng/cong | C (nghĩa đảo: Đ) |
| `X1`, `X2` | coil 1001, 1002 | khổ to / nhỏ | 0/1 | 1 Hz | sai biên ép | C |
| `R3000`, `R3014`, `R3324` | HR 3000, 3014, 3324 | Áp ép chính %, count, hiển thị | % / count | 1 Hz | áp thấp/cao bất thường | L |
| `R3904`, `R3906`, `R3907` | HR 3904–3907 | Lệnh analog áp chính / biên ngoài / biên trong | count 14 bit | 2 Hz | đối chiếu % đặt | L |
| `R3020`, `R3040`, `R3266`, `R3316` | HR | % biên trong/ngoài, hiển thị | % | 1 Hz | | L |
| `R1160`, `R1010` | HR 1160, 1010 | Khe keo B thực / đặt | đơn vị HMI | 2 Hz | lệch khe → thiếu/thừa keo → bong, phồng | L/Đ |
| `R1260`, `R1011` | HR 1260, 1011 | Khe keo C thực / đặt | | 2 Hz | như trên | L/Đ |
| `M1000`, `M1100`, `M1011…M1041`, `M1111…M1141` | coil 3000, 3100, 3011…3141 | Auto khe B/C, bộ công thức A–D | 0/1 | 1 Hz | | C/L |
| `Y15–Y18` | coil 15–18 | GL-C/B Auto/Manual | 0/1 | 1 Hz | | C |
| `X16,X17,X20,X21` | coil 1016–1021 | Khe chạm max/min | 0/1 | 2 Hz | khe kẹt biên | C |
| `S112,S115,S212,S215,S302,S305,S308,S311,S602` | coil 6112… | **Lỗi Modbus servo / CLINK** | 0/1 | 1 Hz | servo mất kết nối → khe không theo đặt | L |
| `R1360`, `R1460` | HR | Vị trí FLY C/B | | 1 Hz | | Đ |

### 5.2 Phanh ghép lớp – 192.168.111.64
| Fatek | Modbus | Ý nghĩa | Đơn vị | Tần số | Phát hiện | Tin cậy |
|---|---|---|---|---|---|---|
| `S0`, `S10` | coil 6000, 6010 | Phanh C / B bật | 0/1 | 5 Hz | chạy mà phanh tắt → chùng giấy, nhăn, phồng | C |
| `R3904`, `R3906` | HR 3904, 3906 | **Lệnh mô-men phanh C / B (ngõ ra thật)** | count (0–16383?) | 5 Hz | lực căng thấp lúc khởi động, dao động | L |
| `R3905`, `R3907` | HR 3905, 3907 | Lệnh tốc độ C / B | count | 2 Hz | | L |
| `R1000`, `R1100` | HR 1000, 1100 | Lực đặt % C / B | 0–100 | 1 Hz | thay đổi đặt trước sự cố | C/L |
| `R1010`, `R1110` | HR 1010, 1110 | Mục tiêu count | count | 1 Hz | | L |
| `Y1`, `Y7`, `Y2`, `Y8` | coil 1, 7, 2, 8 | Chế độ tốc độ C/B, Tension C/B | 0/1 | 2 Hz | | C |
| `S30`, `S31`, `M20`, `M21` | coil 6030, 6031, 2020, 2021 | Giữ phanh 12000 / ép keo tắt 10 s | 0/1 | 2 Hz | | L |
| `D414`, `D100`, `D110`, `R114` | HR 6414, 6100, 6110, 114 | Bản sao tốc độ, ép C, ép B | | 1 Hz | **kiểm liên kết với ghép lớp** (lệch ⇒ phanh sai) | Đ |

### 5.3 Dàn nhiệt – 192.168.111.48
| Fatek | Modbus | Ý nghĩa | Đơn vị | Tần số | Phát hiện | Tin cậy |
|---|---|---|---|---|---|---|
| `D216`, `S10` | HR 6216, coil 6010 | Tốc độ, Running | m/phút | 2 Hz | so với D414; căn thời gian | L/C |
| `D500–D590` | HR 6500–6590 (1 khối 91 thanh ghi) | Toàn bộ 18 kênh đã quy đổi (bảng 4.1) | xem 4.1 | 1 Hz | áp/nhiệt vùng thấp → bong lớp; cao → cong vênh/giòn | C/L |
| `R1100–R1115`, `R1200–R1215`, `R1300–R1315` | HR (3 khối) | PV/SV/sai số/ngõ ra 3 vùng | | 1 Hz | vùng không đạt SV, van bão hoà 8000 | C/L |
| `R3904–R3907` | HR 3904–3907 | Ngõ ra van tỷ lệ: phun sương, vùng 1–3 | count | 1 Hz | | L |
| `R2000–R2008`, `S200–S202`, `S210–S212` | HR / coil 6200…6212 | Công thức SV, Mode A/B/C | | 0,2 Hz | đổi chế độ nhiệt | C |
| `R2505,R2507,R2515,R2517,R2535,R2537,R2545,R2547` | HR (khối 2500–2547) | Tay ôm H1–H4: thực % / đặt % | % | 1 Hz | **góc ôm sai → giấy quá khô/ẩm → cong vênh, bong** | L |
| `Y0–Y29` | coil 0–29 (1 khối) | Van tấm, van xả, PreH3–5, phun sương, motor tay ôm | 0/1 | 1 Hz | | C/Đ |
| `X21–X28` | coil 1021–1028 | Hành trình tay ôm | 0/1 | 1 Hz | kẹt hành trình | C |
| `S511`, `S512`, `S513`, `S300` | coil 6511–6513, 6300 | Stop, hâm sáng, áp thấp, phun sương | 0/1 | 1 Hz | dàn nhiệt dừng khi máy chạy | C/L |
| `D1002–D1007`, `D110–D113` | HR 7002–7007, 6110–6113 | Nhiệt RTD / sấy sơ bộ, tấm nhiệt | °C×10 [Đ] | 1 Hz | | Đ |
| `R2090,R2092,R2120,R2122` | HR | PV/SV tấm nhiệt nhóm 1, 2 | | 1 Hz | | L |

Tổng lượt đọc mỗi chu kỳ ≈ 5–6 request/PLC — phù hợp 1–2 Hz (dàn nhiệt), 2–5 Hz (ghép lớp, phanh).
Sự kiện nên tự sinh: cạnh `Y20/Y21`, `S0/S10`, `M1500/M1550`, `D414` qua ngưỡng 5 m/ph (dừng/chạy), đổi `S210–S212`.

## 6. Logic quan trọng cho chẩn đoán

| Hiện tượng | Cơ chế trong PLC | Tín hiệu kiểm |
|---|---|---|
| Bong lớp sau khi dừng/chạy lại | Ép keo B/C RST khi D414<5, bật lại bằng tay | `Y20/Y21 = 0` trong khi `D414 > 10` |
| Bong/phồng lúc tăng tốc | Guốc ép bật theo bậc tốc độ (`R2105…`/`R2125…`), áp ép auto theo 10 dải | `Y0–Y11`, `R3904` theo `D414` |
| Chùng/nhăn sau khởi động | Phanh = 0 khi tốc độ <5, tăng dốc 300/0,2 s; vòng hở | `R3904/R3906` vs `R1010/R1110` |
| Phanh “nhả” khi tắt ép keo | `D100/D110 = 0` 10 s → R3904 = 0 | `M20/M21`, `D100/D110` ở PLC phanh |
| Nhiệt dao động | Vùng 1 chỉ tăng dần, đóng đột ngột khi vượt SV; P thuần, vùng chết ±50; vùng 2/3 bước 6 s | `R1106`, `R3905`, `D544` |
| Cong vênh khi chạy lại | Tay ôm về vị trí dừng (15/1/10/1 %) khi `S10` tắt, rồi chạy về đặt HMI | `R2505…`, `S10` |
| Dàn nhiệt tự tắt | `S511 Stop` (HMI) → tất cả van đóng; chỉ tự xoá 06:40 | `S511` |

## 7. Chưa chắc chắn – cần dò Modbus thật / hỏi anh Dũng

1. PLC phanh **FBs-60MA**: module Ethernet nào, có Modbus TCP 502 không? Unit id? (ghép lớp, dàn nhiệt 24MC – thử như máy nối).
2. Vùng **S → coil 6000+n**, **Y → coil n** chưa kiểm ở 3 PLC; holding **9000–9007** (D3000–D3007) có bị trùng PV timer không.
3. `R10` (ghép lớp) và hệ số 564 (dàn nhiệt): so `D414`, `D216` với tốc độ trên HMI/đầu sóng.
4. Thang ngõ ra analog từng PLC (0–16383 4–20 mA hay ±8191 10 V); phanh ghi 12000 có bão hoà không.
5. Đơn vị PV vùng (0–16000 = 0–16 bar?) và nghĩa `D549/D559/D569`, `D534`, `D514/D519/D524` — đối chiếu màn hình HMI dàn nhiệt.
6. 6RTD nằm ở `D1002–D1007` hay chỗ khác; `D110–D113` đến từ đâu (Modbus RTU cổng 4 bảng `R5000`?).
7. Nội dung bảng CLINK `R5300/R5350` ghép lớp: có đúng gửi `D100/D110/D414/R114` sang phanh không? (đọc `R5300…` và so 2 bên).
8. Phanh “C/B” = lớp sóng C và sóng B (single-facer web) vào ghép lớp? Lớp **mặt (liner)** không có phanh trong 3 PLC này — phanh mặt ở đâu?
9. Nghĩa vật lý: SV B1–B12 (guốc ép trên tấm nhiệt?) và logic đảo; “FLY”; `Y18–Y21`, `Y10–Y12` dàn nhiệt; `Y12` ghép lớp (`M1550 & M12`).
10. Xung đột IP .25 (HMI ghép lớp vs PLC chân ngựa 5) và .99 (HMI phanh vs HMI phun sương).
11. Không có tín hiệu **báo động** chuẩn trong cả 3 PLC (không E-stop, không mã lỗi) — báo động có thể chỉ ở HMI (không trích được file HMI).
