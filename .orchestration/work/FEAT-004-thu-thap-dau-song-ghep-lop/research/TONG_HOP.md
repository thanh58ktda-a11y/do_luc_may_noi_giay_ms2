# FEAT-004 — Nghiên cứu thu thập toàn dây chuyền sóng 2 (đầu sóng, ghép lớp, các trạm liên quan)

Ngày 09/12/2026. Chỉ đọc tài liệu và PLC, không ghi lệnh nào xuống PLC. Chi tiết từng cụm máy:
- `dau_song_BC.md`: đầu sóng B và C (ladder + HMI + servo)
- `ghep_lop_phanh_dan_nhiet.md`: ghép lớp, phanh ghép lớp, dàn nhiệt
- `cac_tram_khac.md`: chân ngựa 1–5, đánh hồ, stacker, các băng tải, phun sương
- Thư mục `plc_*`: mnemonic và comment UTF-8 đã trích, dùng để tra cứu

## 1. Kết luận

1. **Thu thập được toàn bộ dây chuyền**, nhưng phải dùng **hai giao thức**:
   - Modbus TCP cổng 502 (như 5 máy nối): phanh GL, dàn nhiệt, đánh hồ, stacker, chân ngựa 1–5, băng tải, phun sương.
   - **Giao thức Fatek gốc, cổng 500**: **đầu sóng B (.82), đầu sóng C (.80), ghép lớp (.62)**. Ba PLC này không bật Modbus. Cổng 502 của đầu sóng mở nhưng không trả lời; ghép lớp từ chối cổng 502.
   - Đã đọc thử được giao thức Fatek (lệnh 0x40, 0x44, 0x46, đều là lệnh đọc). Viết bộ đọc Fatek khoảng 100 dòng, không cần đổi cấu hình PLC.
2. **Dây chuyền có sẵn tín hiệu cho hầu hết các lỗi chất lượng**, nhưng nằm rải ở nhiều PLC:

| Lỗi tra cứu | Tín hiệu chính | Trạm |
|---|---|---|
| Đứt giấy ở đầu sóng | `X10` cảm biến giấy, cờ `M1502` (motor chạy + đang vào hồ + mất giấy), `S105` | Đầu sóng B/C |
| Bong sóng / hồ không đều | khe hồ thực `R1260` và đặt `R2800`, công thức `D1010`, tay/tự `M1512`, 4 áp ép `R1300/1310/1320/1330` | Đầu sóng B/C |
| Khe servo sai loại sóng | khe bóng–sóng `R1420/R1470`, khe hồ–sóng `R1520/R1570`, đích `R2500–R2506`, lỗi truyền thông `M1503` | Đầu sóng B/C |
| Giấy vào nguội/ẩm (cong, bong) | nhiệt `D2104/D2204/D2304`, áp hơi `D2010/D2020`, góc ôm `R2505/R2534`, cờ thiếu nhiệt `Y18/Y35`, áp thấp `Y55/Y56` | Chân ngựa 2 (→C), 4 (→B) |
| Bong lớp ở ghép lớp | ép keo C/B `Y20/Y21` (**tự tắt khi tốc độ < 5 m/ph, phải bấm tay bật lại**), khe keo `R1160/R1260`, chế độ 3/5 lớp `M1500/M1550`, áp ép `R3904/3906/3907`, 12 van guốc `Y0–Y11` | Ghép lớp |
| Lực căng lớp sóng vào ghép lớp | lực đặt `R1000/R1100`, lệnh mô-men `R3904/R3906`, bật phanh `S0/S10` (**vòng hở, không có phản hồi lực**) | Phanh GL |
| Cong vênh, phồng | áp hơi 3 vùng `D544/D554/D564`, van `R3905–R3907`, 4 tay ôm sấy `R2505/2515/2535/2545` | Dàn nhiệt |
| Hồ kém | nhiệt hồ `D1003`, độ nhớt `R17/D1004`, bồn hồ `D120/D130/D140`, thiếu hồ `Y47` | Đánh hồ |
| Gắn lỗi vào đơn hàng/tấm | đổi đơn `X14/M10/M40`, độ dài cắt `D36/D1100`, đếm tấm `R3090/R1094`, tốc độ `D800` | Stacker |

3. **Phải ghép theo vị trí giấy, không chỉ theo giờ.** Một mối nối ở máy nối đi qua chân ngựa → đầu sóng → cầu → ghép lớp → dàn nhiệt → dao cắt mất vài chục giây tới vài phút tùy tốc độ và lượng giấy trên cầu. Muốn biết "tấm lỗi ở stacker sinh ra từ đâu" thì phải quy đổi theo **mét giấy đã chạy** (tích phân tốc độ), cần chiều dài đường giấy giữa các trạm (hỏi anh Dũng).

## 2. Đã kiểm chứng trên PLC thật (09/12, máy đang dừng)

| Điểm | Kết quả |
|---|---|
| IP đầu sóng C | **.80** đúng (đọc được `D1010`, `R2500`…). `.39` trong dự án HMI không tồn tại trên mạng. |
| Cặp chân ngựa ↔ đầu sóng | `D1200` của SC = 30 = `D120` của CN2 (29–30); SB = 50 = CN4 (49). **CN2→C, CN4→B xác nhận.** `D1200` là dòng motor chân ngựa, không phải nhiệt độ. |
| Nhiệt chân ngựa | CN2: 154/129/143; CN4: 145/145/143 (hợp lý là °C khi hơi còn nóng). Áp hơi `D2010/D2020`: CN2 5463/5500, CN4 4116/4200 (chưa rõ đơn vị). |
| Khe hồ đầu sóng | B và C đều `R1260 = R2800 = 26`; công thức `D1010 = 2`. |
| Áp ép đầu sóng | C 42/42/44/50 %, B 40/40/40/30 %. |
| Khe servo | C 408/390/165/180, B 270/186/95/134. |
| Ghép lớp | `R10 = 60` (hệ số tốc độ), khe keo 24/24, chế độ 3 lớp `M1500 = 1`, ép keo `Y20/Y21 = 0` (máy dừng). |
| Dàn nhiệt | `D504–D589` đọc được trong một khối. |
| Analog thô `R3840+` | **Đọc được** qua Modbus ở dàn nhiệt, đánh hồ, CN2, CN4 (khác máy nối). Ở đầu sóng thì bằng 0 (ladder không dùng). |
| Tốc độ đọc | Mỗi lệnh 7–21 ms, đủ để đọc 1 Hz cho cả dây chuyền. |

## 3. Mâu thuẫn và lỗi phát hiện (cần anh xem)

- **Trùng IP:** HMI ghép lớp .25 trùng PLC chân ngựa 5 .25; HMI phanh GL .99 trùng HMI phun sương; HMI chân ngựa .31–.35 trùng HMI máy nối .31–.35; HMI stacker thứ hai .150 (file txt) khác .151 (bảng xlsx).
- **Lỗi logic ladder** (theo bản in, chưa kiểm trên máy):
  - Dàn nhiệt vùng 1 chỉ mở van dần rồi đóng đột ngột khi vượt điểm đặt, dễ gây dao động áp. Vùng 2 và 3 chỉ cập nhật khoảng 6 s/lần.
  - Tay ôm H3 khóa chéo nhầm bằng ngõ ra của H1.
  - `D590×10` tràn 16 bit.
  - Ghép lớp ghi nhầm `M1618`.
  - Phanh GL về 0 khi tốc độ < 5 m/ph, rồi tăng dốc lại: lực căng thấp vài giây đầu sau mỗi lần khởi động.
- **Phụ thuộc HMI:** vị trí servo hồ (`R1208`), tốc độ stacker (`D38`), bồn hồ đều do HMI chép vào. HMI treo thì giá trị đứng yên, nên phải đánh dấu "dữ liệu đứng yên".
- **Không có cờ báo động chuẩn** ở ghép lớp, phanh, dàn nhiệt; phải tự suy từ cờ lỗi truyền thông servo và công tắc hành trình.
- **Lớp mặt không có phanh** trong các PLC đã đọc.

## 4. Đề xuất kiến trúc (chưa làm, chờ anh duyệt plan)

- **Bộ đọc thứ hai `fatek_client.py`** (chỉ có lệnh đọc 0x44/0x46) bên cạnh `modbus_client.py`. Mỗi trạm khai giao thức trong cấu hình.
- **Cấu hình trạm mới** `config/line.json` (không đụng `tags.json` đã kiểm chứng): mỗi trạm có IP, giao thức, danh sách tag, tần số, thang đổi, mức tin cậy.
- **Bảng DB mới** `line_samples` dạng dài (`station, ts, tag, value`) hoặc mỗi trạm một cột JSON, 1 Hz, phân vùng theo ngày như `samples2`. Thêm `line_events` cho các chuyển trạng thái: chạy/dừng, mất giấy, ép keo tắt khi đang chạy, thiếu nhiệt, áp thấp, đổi đơn. **Không đổi bảng cũ.**
- **Bộ đếm mét giấy** cho từng trạm, dùng để quy đổi một thời điểm ở trạm A sang thời điểm cùng đoạn giấy đi qua trạm B.
- **Màn hình tra cứu nhiều lớp:** chọn một thời điểm hoặc một sự kiện (mối nối, đứt giấy, tấm lỗi ở stacker), hiển thị các làn thời gian xếp chồng (máy nối → chân ngựa → đầu sóng → ghép lớp → phanh → dàn nhiệt → stacker), đã dịch theo vị trí giấy, tô đỏ chỗ vượt ngưỡng.
- **Luật bất thường giai đoạn 1** (đơn giản, chắc chắn):
  - ép keo `Y20/Y21` tắt khi tốc độ > 10;
  - khe hồ thực lệch khe đặt;
  - nhiệt chân ngựa thấp hoặc cờ `Y18/Y35/Y55/Y56`;
  - `M1502` mất giấy;
  - lỗi servo `M1503`;
  - áp hơi dàn nhiệt lệch điểm đặt;
  - giá trị phụ thuộc HMI đứng yên quá N giây trong khi máy chạy.

Giai đoạn 1 nên gồm: đầu sóng B/C, ghép lớp, phanh GL, dàn nhiệt, CN2, CN4, stacker. Đánh hồ đọc thưa. CN1/3/5, phun sương, băng tải để sau.

## 5. Cần anh Dũng trả lời

1. **Chiều dài đường giấy (m)** giữa các trạm: máy nối → đầu sóng, đầu sóng → ghép lớp (có cầu, lượng giấy trên cầu thay đổi), ghép lớp → dao cắt stacker. Không có số này thì chỉ ghép được theo giờ.
2. **Lớp mặt:** lực căng giấy mặt vào ghép lớp do thiết bị nào điều khiển?
3. **Đơn vị** áp hơi `D2010/D2020` (CN) và vùng 0–16000 ở dàn nhiệt (đoán 0–16 bar); đơn vị khe hồ (0,01 hay 0,1 mm).
4. Có muốn sửa trùng IP các HMI không? Chỉ ghi nhận, phần mềm giám sát không đụng tới HMI.
5. Xếp mức: em đề xuất **L1** (bảng DB mới, không xóa/đổi bảng cũ, chỉ đọc PLC). Nếu anh coi việc thêm bảng là rủi ro A thì làm L2.
