# Các trạm PLC còn lại của máy sóng 2 — tín hiệu đáng thu thập (CHỈ ĐỌC)

> Ngày 09/12/2026. Nguồn: `D:\May song_2\CTR PLC+HMI\` (comment WinProladder, PDF ladder + mnemonic,
> file IP .txt, xlsx I/O/analog). **Không kết nối PLC.** Bản trích UTF-8 nằm ở `research/plc_khac/`
> (`*_comment.txt`, `*_ladder.txt` = ladder + mnemonic, `ip_va_phan_cung.txt`, `cn*_xlsx.txt`).
> Dàn nhiệt (.48) và Phanh GL (.64) không thuộc phần này — đã có ở `research/plc_ghep_lop/`.

## Kết luận trước

| Đưa vào | Trạm | Lý do |
|---|---|---|
| **Giai đoạn 1** | **STACKER** (.68) | Đầu cuối dây chuyền: tốc độ dây chuyền `D800`, đổi đơn hàng, độ dài cắt, đếm tấm, cờ dừng (tốc độ = 0). Là “trục thời gian” để quy chiếu mọi bất thường về tấm/đơn hàng. |
| **Giai đoạn 1** | **CHÂN NGỰA 2 và 4** (.22, .24) | Có lô sấy trước (nhiệt độ giấy mặt/giấy sóng, áp suất hơi, góc ôm, cảnh báo thiếu nhiệt) — liên quan trực tiếp tới **bong lớp** ở đầu sóng C/B. |
| **Giai đoạn 1 (tần số thấp)** | **ĐÁNH HỒ** (.70) | Nhiệt độ hồ, độ nhớt (cốc Zahn), khối lượng bồn hồ ở GL/SB/SC, sự kiện bơm hồ, áp suất, alarm. Biến đổi chậm, 1 mẫu/5–10 s là đủ. |
| Giai đoạn 2 | CHÂN NGỰA 1 (.21) | Không có module analog: chỉ có tốc độ + góc ôm lô sấy; ít giá trị thêm. |
| Giai đoạn 2 (cần tài liệu) | CHÂN NGỰA 3 (.23), CHÂN NGỰA 5 (.25), PHUN SƯƠNG (.63) | **Không có PDF/comment**, chỉ có `.pdw` nhị phân (nén, không trích được). Cần in ladder bằng WinProladder trước. |
| Không cần | BĂNG TẢI RA CUỘN (.51), BĂNG TẢI NHỰA RA PHÔI (.60) | Hậu cần cuộn giấy / phôi thành phẩm, không ảnh hưởng chất lượng giấy trên dây chuyền. |

## Quy ước địa chỉ Modbus (theo `docs/plc-map.md`)

R*n* → holding *n*; D*n* → holding 6000+*n*; X*n* → coil 1000+*n*; Y*n* → coil *n*; M*n* → coil 2000+*n*;
S*n* → coil 6000+*n*. **Chưa kiểm chứng**: R4096+ (thanh ghi HSC), T/C (timer/counter) — chưa dùng.
**Không đọc được**: ngõ vào analog thô R3840+ (IR trả Illegal Data Address trên máy nối 2) ⇒ chỉ lấy
giá trị **đã quy đổi** trong D/R. Các CPU ở đây cùng dòng FBs (24MC/60MA/60MC) nên quy ước được kỳ vọng
giống máy nối, nhưng **phải đọc thử 1 lần** mỗi trạm.

---

## 1. STACKER — `PLC DAN RA PHOI` (giá xếp tấm sau dao cắt)

- **IP**: PLC `192.168.111.68`; HMI `.69` + HMI thứ 2 (`.150` theo `IP STAKER.txt`, `.151` theo bảng xlsx — **mâu thuẫn**).
  2 HMI: “STACKER 1 VH DAO” (vận hành dao) và “STACKER 2 VH RA PHOI”.
- **Phần cứng**: FBs-60MC-R2 + 2×4DA + 2×2DA. **Có** PDF (ladder + mnemonic) và comment.
- **Chức năng**: nhận tấm sau dao cắt, đếm tấm, xếp chồng, đổi pallet/bó, đổi đơn hàng, chỉnh bàn chắn theo độ dài cắt; Modbus master cổng 3 tới biến tần/servo (bảng R5050/R5100, lỗi → `M4 COMM ERR`).

| Fatek | Modbus | Ý nghĩa | Ưu tiên | Lý do / ghi chú |
|---|---|---|---|---|
| `D800` | HR 6800 | **Line SPD** — tốc độ dây chuyền (copy từ `D38` khi ≥0) | **Cao** | Tốc độ dây chuyền ở đầu cuối; `D38` **không được ghi trong ladder** ⇒ do HMI “VH DAO”/thiết bị ngoài ghi vào (suy luận: tốc độ từ bộ điều khiển dao). Nếu HMI tắt có thể bị “đứng” giá trị. |
| `D38` | HR 6038 | Tốc độ nguồn (đầu vào của D800) | TB | Đọc kèm để phát hiện D800 bị giữ cũ. |
| `X14` | coil 1014 | **Cutter ODC** — tín hiệu đổi đơn từ dao | **Cao** | Mốc **đổi đơn hàng**; ladder chụp `C20 → R1120` và bật `M45/M46/Y3` tại đây. |
| `M10` / `M40` | coil 2010 / 2040 | `Change` (đang đổi đơn) / `Lenght_#` (đổi độ dài) | **Cao** | Cùng nhóm đổi đơn; `M40` chốt khi độ dài cắt mới khác cũ. |
| `D36`, `D1100` | HR 6036, 7100 | Độ dài cắt của đơn hiện tại (copy từ `R3630 Set_Pos` trong chương trình con ORDER) | **Cao** | Khóa ghép “tấm thuộc đơn nào”; `R3096 Cut_Lenght` (HR 3096) là bản ghi khác — đọc cả hai để đối chiếu. |
| `X8` / `X10` | coil 1008 / 1010 | `Cutting PLS` (xung mỗi nhát cắt) / `Counter SS` (cảm biến đếm tấm) | TB | Muốn đếm nhát cắt cần lấy cạnh — tần số cao, **không** nên poll; dùng thanh ghi đếm bên dưới. |
| `R3090`, `R1094` | HR 3090, 1094 | SL tấm/pallet và **Stack Rema** = `R3090 − C20` (còn lại trong chồng) | TB | Suy ra `C20` (đếm tấm chồng hiện tại) mà không cần đọc counter. `R1120` (HR 1120) = số tấm chồng lúc đổi đơn. |
| `M1` / `M0` | coil 2001 / 2000 | Run (toggle bởi `X32`) / E-Stop (`= X30`) | **Cao** | Trạng thái chạy/dừng khẩn của stacker. Cực tính `X30` cần xác nhận khi đọc thử. |
| `M140…M148` | coil 2140…2148 | Loại sóng đang chạy: 3E, 3B, 3C, 3A, 4BE, 4BC, 5BE, 5BC, 5AB | TB | Cấu trúc tấm (3/5 lớp) — lọc bất thường theo loại sản phẩm. Ý nghĩa theo comment, chưa dò ladder kỹ. |
| `M4` | coil 2004 | COMM ERR (Modbus tới biến tần/servo) | Thấp | Lỗi nội bộ stacker. |

Ghi thêm: `T10` = “Speed = 0” (D800 < 1, không Jog, không đổi đơn, > 1 s) là cờ **dừng dây chuyền** — timer chưa có ánh xạ Modbus kiểm chứng ⇒ tự suy từ `D800 = 0`. Tin cậy: nhãn **cao**; vai trò D38 (nguồn ngoài) **TB**.

## 2. CHÂN NGỰA 2 và 4 (giá cuộn + robot nạp cuộn + lô sấy trước)

- **IP**: CN2 PLC `.22` / HMI `.32`; CN4 PLC `.24` / HMI `.34`. (HMI trùng IP máy nối — xem mục Mâu thuẫn.)
- **Phần cứng**: FBs-24MC-R2 + 4XY/60XY + 24XY + 8Y + **4A2D** (có analog). HMI Weintek 7". **Có** PDF + comment + `ANALOG*.xlsx`.
- **Chức năng**: băng tải/robot (“Rùa/Thỏ/Sò”) đưa cuộn giấy lên giá; điều khiển **góc ôm lô sấy** (`WAP`) theo tốc độ; **điều nhiệt lô sấy** (van cấp hơi), giám sát áp suất hơi, dòng động cơ; CN4 còn tính **giấy còn lại trên cuộn** (chương trình con `GCUON`) và van phun (SPRAY Y38–Y51, chỉ bật khi tốc độ > 30).
- **Suy luận ghép trạm** (TB): CN2 và CN4 là hai chân ngựa duy nhất có cặp nhiệt độ `T_Liner/T_Medium` ⇒ nhiều khả năng cấp cho **đầu sóng C** (máy nối 2-SC) và **đầu sóng B** (máy nối 4-SB). Cần xác nhận tại hiện trường.

| Fatek | Modbus | Ý nghĩa | Ưu tiên | Lý do / ghi chú |
|---|---|---|---|---|
| `D2204` | HR 8204 | **T_Liner** (°C, LCNV từ R3842, thang 0–200) | **Cao** | Nhiệt giấy mặt vào đầu sóng — thiếu nhiệt ⇒ bong lớp. |
| `D2304` | HR 8304 | **T_Medium** (°C, từ R3843) | **Cao** | Nhiệt giấy sóng. |
| `D2104` | HR 8104 | Nhiệt độ thứ 3 (từ R3841; không có comment — có thể hơi/lô thứ 3) | TB | Dùng trong điều kiện Heat Low (< 120). |
| `D2010` / `D2020` | HR 8010 / 8020 | **P_Value** áp suất hơi (lọc trung bình, từ R3840) / P_SV | **Cao** | Pressure Low khi `D2020 − D2010 > 300`. Đơn vị chưa rõ (thang 0–16000). |
| `Y18` (CN2) / `Y35` (CN4) | coil 18 / 35 | **HEAT LOW**: D2104<120 hoặc D2204<100 hoặc D2304<100 | **Cao** | Cờ thiếu nhiệt sẵn có. |
| `Y55` (CN2) / `Y56` (CN4) | coil 55 / 56 | Pressure Low | **Cao** | |
| `Y19` (CN2) / `Y57` (CN4) | coil 19 / 57 | Alarm motor (CN2 gộp cả heat/pressure) | TB | Dòng `D120` (HR 6120) = D100/10 > `D110` (HR 6110). `D100` không ghi trong ladder (nguồn ngoài). |
| `R2522` | HR 2522 | Tốc độ đo bằng xung `X3` (FUN SPD) | TB | Dùng làm tốc độ cục bộ; LCNV 12…200 → góc ôm 25…90 % ⇒ đơn vị gần m/phút (suy luận). |
| `R2534` / `R2505` | HR 2534 / 2505 | Góc ôm lô sấy **mục tiêu** % / **thực tế** % (HSC0 → %) | TB | Góc ôm sai lệch ⇒ nhiệt giấy không đạt. |
| CN4 `D308`,`D311` / `D316`,`D319` | HR 6308, 6311 / 6316, 6319 | Chiều dài / khối lượng **giấy còn lại** cuộn trái / cuộn phải | TB | Đầu vào `D306/D309/D304/D305` (dài, nặng, quy cách) có lẽ do HMI nhập — tin cậy thấp–TB. |
| CN4 `X37` | coil 1037 | “noi” — tín hiệu nối từ máy nối (reset bộ đếm cuộn) | Thấp | Trùng thông tin đã có từ máy nối; dùng để kiểm chéo đồng hồ. |
| `S201` | coil 6201 | Roll Ready (cuộn sẵn sàng) | Thấp | Hậu cần nạp cuộn. |

Tin cậy: nhãn + công thức Heat/Pressure **cao** (đọc từ mnemonic); đơn vị áp suất, ý nghĩa D2104 và tính toán cuộn còn lại **TB**.

## 3. CHÂN NGỰA 1, 3, 5

- **CN1**: PLC `.21` / HMI `.31`; FBs-24MC + 60XY + 24XY, **không có analog**. Có PDF + comment + `I O CN1.xlsx`.
  Có `R2522` (tốc độ, xung X3 “TỐC ĐỘ CHO GÓC ÔM LÔ SẤY”), `R2534/R2505` (góc ôm), `X0` “TỐC ĐỘ MÁY NỐI”, `S610 Line Busy`, `M210 R2 Running`;
  CLINK cổng 2 (bảng R5000/R5050, file `CN 1.tab`) — liên kết CPU với PLC khác chưa rõ. ⇒ Ưu tiên **Thấp**.
- **CN3** (`.23`/`.33`) và **CN5** (`.25`/`.35`): chỉ có `.pdw` (FBs-24MC theo header) + HMI. **Thiếu PDF/comment**.
  Thư mục CN2 lại chứa `PLC CN33 BK.fsb` (bản backup CN3 đặt nhầm chỗ). Không suy địa chỉ cho CN3/CN5 — cần in ladder.

## 4. ĐÁNH HỒ (bếp hồ, trộn và cấp hồ)

- **IP**: PLC `192.168.111.70` / HMI `.79` (khớp bảng xlsx). FBs-60MA-R2 + 60XY + 6AD + 4A2D + 16Y; HMI Weintek 10". **Có** PDF + comment.
- **Chức năng**: trộn hồ theo công thức 13–15 bước (cân loadcell), cấp NaOH/hàn the, đo độ nhớt cốc Zahn, bơm hồ ra 3 bồn **GL (ghép lớp), SB (sóng B), SC (sóng C)** theo khối lượng, đèn áp suất.
- **Lưu ý comment lệch**: comment ghi `R2515 Zanh Cup`, `R2516 Temp` nhưng ladder `MOV D1004→R2514`, `D1003→R2515`, `D1002→R2516` ⇒ dùng **D gốc**, không tin nhãn R2514–R2516.

| Fatek | Modbus | Ý nghĩa | Ưu tiên | Lý do / ghi chú |
|---|---|---|---|---|
| `D1003` | HR 7003 | **Nhiệt độ hồ** (LCNV từ R3846) | **Cao** | Alarm `M28` Temp_L (< R108) / `M29` Temp_H (coil 2028/2029). |
| `R17` / `D1004` | HR 17 / 7004 | **Thời gian chảy cốc Zahn** (T18, 0,01 s, giữa X37 Low và X36 High) / độ nhớt quy đổi theo bảng D600/D700 | **Cao** | Độ nhớt hồ ⇒ bám dính. Cập nhật theo mẻ đo (`M19 Zanh Finish`, coil 2019). |
| `D120` / `D130` / `D140` | HR 6120 / 6130 / 6140 | **Khối lượng hồ** bồn GL / SB / SC | **Cao** | Cạn hồ ở một trạm ⇒ thiếu hồ ⇒ bong lớp. **Không được ghi trong ladder** (HMI/thiết bị ngoài ghi) — kiểm khi đọc thử; so với `D1200/D1300/D1400` (HR 7200/7300/7400, loadcell analog Tank1–3). |
| `Y49` / `Y50` / `Y51` | coil 49 / 50 / 51 | Bơm hồ đang cấp cho GL / SB / SC | TB | Mốc **châm hồ** (hồ mới, nhiệt/nhớt thay đổi). |
| `Y47` | coil 47 | Alarm Glue < SV (bồn trạm dưới mức) | **Cao** | Cờ thiếu hồ sẵn có. |
| `R2165` | HR 2165 | Áp suất (từ R3848, ngưỡng 4000/5000/5500) | TB | `Y48` đèn xanh / `Y63` đèn đỏ áp suất (coil 48/63). Đơn vị chưa rõ. |
| `M240` / `M3` / `M0` | coil 2240 / 2003 / 2000 | Process Alarm / Drive Err / E-Stop | TB | Lỗi bếp hồ. |
| `M1000`, `M101`, `R999` | coil 3000, 2101 / HR 999 | Đang chạy mẻ tự động / mẻ xong / số mẻ | TB | Mốc **mẻ hồ mới** để đối chiếu với bong lớp sau đó vài chục phút. |

Tin cậy: nhiệt độ/Zahn/bơm **cao–TB**; nguồn `D120/130/140` và đơn vị áp suất **TB–thấp**.

## 5. Các trạm giá trị thấp

- **BT RA CUỘN** — PLC `.51` / HMI `.50`; FBS-60MC + 40XY. PDF **chỉ có comment** (không có ladder). Băng tải đưa cuộn từ kho tới 10 vị trí “Sò/Thỏ”, có bước RFID/Database (`S117 RFID OK`, `S119 Database`). Giá trị duy nhất: **định danh cuộn** — dữ liệu RFID nhiều khả năng nằm ở HMI/PC, không ở PLC. Ưu tiên **Thấp**.
- **BT NHỰA RA PHÔI** — PLC `.60` / HMI `.65`; FBs-60MA. Có PDF + comment + I/O xlsx. Băng tải phôi sau stacker tới máy bó A/B/C (`S961–S963 Only A/B/C`). Không liên quan bất thường giấy. **Không thu thập**.
- **PHUN SƯƠNG** — PLC `.63` / HMI `.99`; FBs-60MA (header .pdw). **Không có PDF/comment/IP .txt**. Có thể ảnh hưởng độ ẩm/cong vênh — để giai đoạn 2 sau khi có ladder.

## 6. Mâu thuẫn IP và thiếu tài liệu

1. **HMI chân ngựa 1–5 (`.31–.35`) trùng HMI 5 máy nối (`.31–.35`)** trong cùng bảng xlsx; các file `CN*.txt` cũng ghi `.31/.32/.34`. `docs/plc-map.md` đã xác nhận HMI máy nối 2 = `.32` ⇒ ít nhất một nhóm HMI ghi sai IP (hoặc không cắm mạng). Không ảnh hưởng thu thập (chỉ đọc PLC) nhưng cần sửa bảng.
2. **HMI GHÉP LỚP `.25` trùng PLC CHÂN NGỰA 5 `.25`** — nếu đúng là trùng, đọc `.25` có thể trúng HMI chứ không phải PLC CN5.
3. **HMI PHANH GL `.99` trùng HMI PHUN SƯƠNG `.99`**.
4. **HMI stacker thứ 2**: `.150` (txt) vs `.151` (xlsx).
5. **Thiếu tài liệu**: CN3, CN5, PHUN SƯƠNG (chỉ có `.pdw` nén); BT RA CUỘN (PDF chỉ comment). File `~$ĐỊA CHỈ IP…xlsx` cho thấy bảng IP đang được mở/sửa — có thể có bản mới hơn.
6. Một số thanh ghi quan trọng **không được ghi trong ladder** (stacker `D38`, đánh hồ `D120/130/140`, chân ngựa `D100`) ⇒ phụ thuộc HMI/thiết bị ngoài; cần đọc thử đối chiếu màn hình HMI.

## 7. Việc tiếp theo đề xuất

- Đọc thử 1 lần (khi được duyệt) các thanh ghi Cao ở stacker `.68`, CN2 `.22`, CN4 `.24`, đánh hồ `.70`, so với màn hình HMI — chốt đơn vị (D800, D2010, R2165) và xác nhận ánh xạ D→6000+n trên CPU 60MA/60MC.
- Tần số đề xuất: stacker 2–5 Hz (D800, cờ đổi đơn); chân ngựa 1 Hz; đánh hồ 0,1–0,2 Hz.
- In ladder CN3/CN5/PHUN SƯƠNG bằng WinProladder (Print → Ladder + Mnemonic + Comment) để bổ sung.

Mức tin cậy chung: **TB–cao** cho nhãn và địa chỉ (lấy từ comment + mnemonic); **TB** cho ý nghĩa suy luận và đơn vị; **chưa kiểm chứng** bằng đọc thật ở bất kỳ trạm nào trong tài liệu này.
