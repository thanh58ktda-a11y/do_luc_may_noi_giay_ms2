# Bản đồ thanh ghi PLC máy nối 2 (Fatek FBs-24MC-R2 + 4DA)

> Nguồn: file `comment` (WinProladder), bản in ladder `CTR MAY NOI 2.pdf` (109 trang)
> tại `D:\TL-THANH\MAY SONG 2\CTR SONG 2\CTR PLC+HMI\MAY NOI 2`, đối chiếu với màn hình
> HMI Weintek và dò Modbus trực tiếp ngày 08/12/2026. **Chỉ đọc, không ghi.**

## 1. Kết nối

- PLC: `192.168.111.13:502` (Modbus TCP), HMI Weintek: `192.168.111.32`.
- PLC CPU: **FBs-24MC-R2 + module 4DA**; HMI là **Weintek 7 inch** (không phải MCGS như ghi đầu hồ sơ).
- Bản đồ Modbus **đã kiểm chứng bằng cách đọc thật**:

| Vùng Fatek | Cách đọc | Địa chỉ (0-based) |
|---|---|---|
| `R0…` | holding | = số R |
| `D0…` | holding | = 6000 + số D |
| `X0…` | **coil** | = 1000 + số X |
| `M0…` | coil | = 2000 + số M |
| Ngõ vào analog | – | **không đọc được qua Modbus** (IR 3840 trả `Illegal Data Address`) |

- PLC trả lời **mọi unit id** (1 và 2 cho kết quả như nhau) — unit id không phân biệt.
- Vùng D đọc được tới ~D38xx; `D3900/D3910/D3912/D3914` **trả Illegal Data Address**
  (cần tra lại cấu hình CPU hoặc đọc qua ngõ áp dụng R3907/R3906 thay thế).

## 2. HMI Weintek "lực căng" ↔ thanh ghi (đã đối chiếu số thật)

| Ô trên HMI | Thanh ghi | Số HMI (ảnh) | Số đọc Modbus 08/12/2026 |
|---|---|---|---|
| Tốc độ | `R114` = `R100 / R110` | 245 | 220 (m/phút; `R110` = 24) |
| Vị trí | `R500` | 2989 | 2988 (xung encoder) |
| Đường kính | `R1004` | 1057 | 879 (mm) |
| Scale ĐK | `D1020` | 154 | 154 |
| Lực căng % | `R3820` | 22 | 23 |
| Tốc độ căng Min/Max | `D3912` / `D3910` | 1100 | không đọc được — dùng `R3907` (giá trị đang áp) |
| Lực căng `<\/>` (khi nối) | `D3914` | 1000 | không đọc được |
| Phanh Max | `R540` (trạm A) / `R640` (trạm B) | 1000 | 1000 / 1000 |
| Base Out | `R544` | 880 | 730 (đổi theo đường kính) |
| Kp | `R510` | 500 | 500 |
| P Out | `R520` | 445 | 440 |
| VL Out | `R554` | 1271 | 1051 |

Thanh ghi trung gian phục vụ phân tích: `R502` (SV), `R524` = R/Rmax (bù theo đường kính),
`R526` = `R520 × R524`, `R528` = `R526 / 100` = **PID Output**, `R542` = `R540 × R524`,
`R544` = **Base Out**, `R554` = `R528 + R544` = **VL Out**.

## 3. Ngõ ra analog (R3904–R3907, module 4DA)

`8191 count = 10 V` — suy luận có 2 lần kiểm chứng độc lập:
- `R3907 = 1100` ↔ biến tần đọc `AI1 = 1,341 V` ↔ `201 rpm`: `201/1500 × 8191 ≈ 1098` ✓
- `R3906 = 1840` (`torque_pct 23`) ↔ `AI2 = 2,048 V`, `01.22 = 20,5 %` → **80 count/1 %**, 100 % = 8191 ✓

| Kênh | Thanh ghi | Ghi vào đó | Ý nghĩa |
|---|---|---|---|
| 1 | `R3904` | `R554` (VL Out), hoặc **4096** khi Pass, **8191** khi giữ cuộn, `D2904`, `R544` | Lệnh phanh **trạm A** → van tỷ lệ |
| 2 | `R3905` | tương tự bên phải | Lệnh phanh **trạm B** |
| 3 | `R3906` | `R3810` = `R3802` (±1) × `R3800`; khi Pass = `R50` (sàn 400) | Lệnh **mô-men** → biến tần `AI2` |
| 4 | `R3907` | `D3912` (Min) / `D3910` (Max) / `R1505` (LCNV theo vị trí) / 0 tại cữ | **Giới hạn tốc độ** → biến tần `AI1` |

Quy đổi nhanh:
`% van = count / 8191 × 100`; `mô-men động cơ (Nm) ≈ R3906/8191 × 40`;
`mô-men tại xe con (Nm) ≈ mô-men động cơ × 9,73 × 0,95`; `rpm động cơ ≈ R3907/8191 × 1500`.

## 4. Chuỗi nối giấy (X10) — tra cứu nhanh thời điểm nối

- `X10` (Carrier_L → Left) là **tín hiệu bắt đầu nối** → kích hoạt chuỗi bước `S10` (Pass Time).
- Trong Pass: phanh A được chèn `4096` (50 %), mô-men chèn `R50` (sàn 400), giới hạn tốc độ = `D3912` (Min).
- `R528` (PID Output) bị **RST 1 giây sau** khi Pass/Stop kết thúc (rung T15) → ngõ ra phanh
  tụt từ 4096 về Base (≈730) ngay lúc cuộn mới tăng tốc.
- Khi `Y9 Bracking` + `M234 Roll→Brack` + `M100`: phanh = **8191 (100 %)** để giữ cuộn chờ.
- Nút lực căng `+/-`: `M1031`/`M1030` chỉnh `R3820` ±1, biên **18…50** (khởi động 18,
  chương trình có nhánh set 5).

Phần mềm giám sát này tự bắt `X10 = 1` (coil 1010) → ghi **Event("splice")** và ghi dày
20 Hz từ 10 giây trước tới 15 giây sau. Dashboard: bấm **"Xem lực"** ở nhật ký sự kiện.

## 5. Điểm bất thường trong phương án điều khiển hiện tại

1. **Lẫn hai thang đơn vị trên cùng ngõ ra phanh.** PID/Base làm việc thang 0–1000
   (`Phanh Max = 1000`), nhưng `R3904` cần 0–8191. `R554` được **ghi thẳng** vào `R3904`
   ⇒ dải điều khiển bình thường chỉ chạm ~12 % thang van (1123/8191 ≈ 13,7 %), trong khi
   chuỗi chèn dùng 50 % (4096) và 100 % (8191). Vòng PID gần như **mất quyền điều khiển**
   so với các lệnh chèn cứng.
2. **PID bị RST ngay sau nối** (rung T15 → `RST R528`): sau mỗi lần Pass, phần PID về 0,
   phanh tụt từ 4096 về ~Base đúng lúc cuộn mới cần giữ ⇒ nguồn gốc giật/đứt sát thời điểm nối.
3. **Mô-men khi nối lấy `R50` (giá trị cố định, sàn 400)** thay vì theo `R3820` (Lực căng %)
   đang hiển thị trên HMI ⇒ lực căng trong lúc nối không do người vận hành điều khiển.
4. **Giới hạn tốc độ = 0 khi chạm cữ trái** (`X6` + `M1021` → `R3907 = 0`): xe con ở cữ trái
   không thể tự chạy về để tích giấy, chỉ chờ lực căng máy kéo ⇒ đúng hiện tượng
   "không tích trữ được giấy" sau khi chạm cữ.
5. **Chỉ một hệ số bù đường kính `R524` dùng chung cho cả hai trạm** (`R540` × R524 cho A,
   `R640` × R524 cho B). Trạm chờ có cuộn đường kính khác bị bù sai.
6. **Chiều mô-men `R3802 = ±1` nhân vào lệnh analog đơn cực** (`R3800`) ⇒ khi đảo chiều
   (`Dancer Origin`), `R3906` nhận giá trị âm; module 4DA đơn cực sẽ bão hoà hoặc quấn số.
7. **Không có phản hồi**: PLC không đọc lại áp phanh thực, không có tín hiệu "nối thành công"
   (chỉ có X10 bắt đầu) ⇒ không thể tính tỷ lệ nối thành công nếu không thêm cảm biến/ngõ vào.
8. **Trần lực căng mềm rất thấp**: `R3820` biên 18–50 % (50 % × 40 Nm = 20 Nm ≈ 190 Nm tại xe
   con); nếu cần lực hơn trong dao động thì phần mềm không cho phép.
9. **"Lực căng %": ngõ ra mô-men không bù theo đường kính** — đúng cho lực căng không đổi
   (mô-men servo không phụ thuộc R), nhưng nếu có ma sát phụ thuộc đường kính cần kiểm chứng.

Cần xác minh tại máy: (a) đo áp phanh thực khi `R3904 = 1123` (lệnh 1,37 V → nếu van
0–6 bar thì 0,82 bar; đồng hồ hiện ~0,15–0,2 MPa ⇒ nếu áp thực cao hơn lệnh thì nghi
van/núm tay); (b) xem `R50` là gì (lệnh mô-men khi Pass); (c) biên vị trí xe con
(`D4010/D4011` không đọc được qua Modbus).
