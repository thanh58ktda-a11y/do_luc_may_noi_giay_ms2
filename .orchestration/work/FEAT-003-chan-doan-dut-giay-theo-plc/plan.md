# FEAT-003 — Chẩn đoán đứt giấy theo chương trình PLC máy nối

> **Bản 2** (08/12/2026): đã sửa theo `plan_review.md` vòng 1 (16 điểm; cột "PR#" ghi số điểm tương ứng).
> Căn cứ: chương trình PLC `MAY NOI 2/` (WinProladder), bản danh sách lệnh có chú thích `evidence/ladder_mnemonic_annotated.txt` (viện dẫn `L<dòng>`; `SHORT` = luôn đóng, `OPEN` = luôn hở), đọc thử chỉ đọc 5 PLC `evidence/probe_5plc_20261208.log`, chỉ số 7 lần nối thật `evidence/golden_metrics_r2_20261208.log`.

- **Mức: L2.** Đổi schema (thêm cột, đổi 4 cột sang có dấu và chuyển đổi dữ liệu đã ghi), sửa `config/tags.json` (vùng cấm). **Mode A.**
- **Ảnh hưởng dữ liệu DB:** CÓ. `samples2`, `splice_samples` thêm cột; 4 cột `brake_a, brake_b, torque_ao, speed_ao`: giá trị > 32767 đã ghi được đổi thành số âm đúng nghĩa (v − 65536). Không xoá dòng nào. `events`: không đổi cấu trúc, thêm 2 loại `kind` tự tạo (`estop`, `drift`, §4.4).
- **Khởi động lại backend:** CÓ, theo runbook §4.1.
- **Chỉ đọc PLC.** Không có lệnh ghi Modbus. Không đề xuất sửa chương trình PLC.
- **Điều kiện trước khi code (PR#13):**
  - FEAT-002 GĐ1 đã kiểm toán xong và anh đã commit. Hiện có một phiên khác đang sửa FEAT-002 trên cùng cây thư mục: `api.py` và `machine.py` đổi lúc 22:19 trong khi phản biện FEAT-003 chạy.
  - FEAT-003 GĐ A/B và FEAT-002 GĐ2 **không làm song song** trên cùng cây thư mục; thứ tự theo Q1.

## 1. Mục tiêu

Hiện hệ thống ghi được kết quả (xe con tụt, tốc độ về 0) nhưng chưa ghi được **vì sao**. FEAT-003 bổ sung đúng những tín hiệu mà chương trình PLC dùng để quyết định lực phanh và lực căng. Mục đích là sau mỗi lần nối hoặc đứt giấy, trả lời được:

1. Bước Pass (S10) bắt đầu và kết thúc lúc nào; người vận hành bấm những nút nào, theo thứ tự nào.
2. PLC đang coi bên nào là cuộn chạy (X11), và đổi bên lúc nào so với lúc nối.
3. Đường kính PLC dùng để tính phanh có đúng với cuộn đang chạy không, và mất bao lâu mới đúng.
4. Vòng điều khiển phanh A còn chỉnh được không, hay đã chạm sàn/trần, ra lệnh âm, hoặc bị xoá ngoài các trường hợp thiết kế.
5. Có E-stop, máy dừng, hay xe con chuyển chế độ (Origin / →Left / →Right) quanh thời điểm đó không (PR#4).

## 2. Căn cứ từ chương trình PLC (đã kiểm chứng)

Thứ tự gọi chương trình con mỗi vòng quét: MAIN → TORQUE → CARRIE → PASS → BRACKI → RECOR0 → DIAMET → **TENSIO** (L160–176; `CALL PID` bị tắt). Với cùng một thanh ghi, **lệnh ghi sau cùng trong vòng quét thắng**.

| # | Sự thật trong chương trình | Bằng chứng | Hệ quả cho giám sát |
|---|---|---|---|
| F1 | `X10` là nút **Carrier_L → Left**; **chỉ X10** bật `S10` (Pass Time), giữ đúng 2 s (T60). Khi X11 = 1, bên phải ra bằng `X16`, nút này **không** bật S10 (PR#7) | L16–21, L956–965, L976–990, L1005–1014 | Mốc Pass = sườn lên X10 (8 Hz). Lần nối bằng X16 hiện **không có sự kiện** → ghi X16 trong `xbits` và báo trong chẩn đoán; tự tạo sự kiện từ X16 chờ Q2 |
| F2 | Trong S10: lệnh ghi `R3904 = 4096`, `R3906 = R50` (HMI 800–850), `R3907 = D3912`, `R502 = R500 − 500`, xoá `R518` | L804–805, L419–424, L653–663 | Cửa sổ "bước nối theo thiết kế" = [X10, X10 + 2 s] |
| **F13** | **Thứ tự ưu tiên của R3904 (ngõ ra phanh A thật), cao → thấp (PR#1):** `R114 < 20` → `R3904 = R544` (Base); `M50` (TOGG từ sườn X12/X13, tự xoá khi tốc độ > 15) → 0; `S10` → 4096; còn lại `R3904 = R554` | L803–817 | `brake_a` = ngõ ra thật; `out_vl` (R554) = lệnh của vòng điều khiển. Khi máy dừng, R554 lên tới 1800–1972 nhưng ngõ ra = R544 (probe SC/MC: 1925/550, 1972/952). **Mọi luật về vòng điều khiển chỉ xét khi tốc độ ≥ 20** |
| F3 | `M100 = X11` mỗi vòng quét (lệnh TOGG M100 ở PASS bị tắt bởi `AND OPEN`). X11 chọn Base trạm A (`R540`) hay B (`R640`), và cảm biến vòng (X2 hay X3) dùng để đo ĐK | L82–83, L1269–1270, L49–52, L734–752 | Ghi X11, R640. MB/MC đọc được `R640 = 0` |
| F4 | `R554 = R528 + R544`. Kẹp: > 2000 → 1800; < 100 → 100 **chỉ khi ĐK > 250**; ĐK ≤ 200 → 50 / 20 (nhánh → 0 bị tắt). **ĐK 200–250 không kẹp** → lệnh âm ra thẳng R3904 | L770–800 | #49 lúc +5 s: ĐK 215, `R554 = −205` (hiện là 65331). Đọc có dấu + luật `neg_cmd` |
| F5 | "PID" thực là P + I thô: `R512 = R504·R510`, `R514 = R512/100`, `R520 = R514 + R518`, `R526 = R520·R524`, `R528 = R526/100`. `R518` ±10 mỗi 2 s (biên −500…1000), **bị xoá khi**: S10/M5; \|R504\| < 20; xe con trong (1500, 2000); R500 > 2900 liền 60 s (kèm SV = 2900). `R528` bị xoá trong 1 s đầu mỗi lần vào (S10 ∨ M5 ∨ dải 1500–2000) (PR#2) | L664–733, L673–678, L705–711 | Ghi `R502`, `R504`, `R518` (R510, R524 đã có) → tính lại được R528 để kiểm tra |
| F6 | Khối PID thật (`FUN 30`, D3000–D3069) không được gọi | L163–164 | Không đọc D3xxx |
| F7 | Base Max: sườn lên > 2900 → 1000; sườn lên > 2600 → 800; **sườn xuống < 1800 hoặc S10** → 700 | L753–768 | R540 đã có + R640 |
| F8 | ĐK: trong S10, `R1004 = 666`; ngoài S10, `R1004 = R1000` (từ xung giấy/vòng `R900` của cảm biến do X11 chọn, kẹp 150…1300) | L108–129, L49–81 | ĐK chỉ đúng khi X11 đã chọn đúng bên → độ trễ hội tụ ĐK chủ yếu phản ánh **thời điểm đổi X11** (PR#11) |
| F9 | Phanh B `R3905 = LCNV(R114)` = tốc độ × 17,45 (TORQUE; mọi lệnh ghi R3905 trong BRACKI bị tắt) | L450–452, L909–922; probe GM/SB/MB đúng 17,45 | Đổi nhãn; **bỏ phanh B khỏi luật kẹp/bão hoà** (PR#15) |
| F10 | Chuỗi cắt tự động X13 → M234 → dao bị tắt; `R131–R141 = 0` trên 5 máy; BRACKI ghi analog tắt; giới hạn tốc độ theo vị trí xe con tắt; HSC2 không dùng | L1224–1231, L887–923, L434–439 | Mối nối do người bấm tay → ghi X12–X23 và Y |
| F11 | Xe con: X6 → vị trí 0; sườn lên X9 → 3000. **`M1021 ≈ X8`** (OUTS khi X8, OUTR khi NOT X8, cùng vòng quét); X8 "SS SV_Left" là **cảm biến khoá liên động** cho Y14 (xe trái ra) và Y5 (đầu sang trái), đối xứng với X34 cho Y3/Y6 (PR#4). E-stop: X35 → M0 | L259–278, L311–321, L1033–1039, L1160–1167, L14–15 | X8/M1021 có thể bật trong mỗi lần nối bên trái → **chỉ ghi nhận (info)**, không xếp serious |
| F12 | X17, X19, X24, X25, X33 không dùng trong chương trình | đếm lệnh = 0 | Lưu nguyên X0–X35 → gắn mắt quang vào X24/X25 sau này là có dữ liệu ngay |

## 3. Thu thập

### 3.1 Khai báo trong `config/tags.json` (vùng cấm — phần thêm chính xác, PR#9)

```json
"holding": {
  "...giữ nguyên các tag cũ...": {},
  "brake_a":   {"addr": 3904, "type": "int16", "label": "Ngõ ra phanh A (thật)", "unit": "cnt"},
  "brake_b":   {"addr": 3905, "type": "int16", "label": "Ngõ ra phanh B (theo tốc độ)", "unit": "cnt"},
  "torque_ao": {"addr": 3906, "type": "int16", "label": "Ngõ ra mô-men (→AI2)", "unit": "cnt"},
  "speed_ao":  {"addr": 3907, "type": "int16", "label": "Ngõ ra giới hạn tốc độ (→AI1)", "unit": "cnt"},
  "sv":        {"addr": 502,  "type": "int16", "label": "SV xe con (R502)"},
  "err":       {"addr": 504,  "type": "int16", "label": "Sai lệch PV−SV (R504)"},
  "ki_off":    {"addr": 518,  "type": "int16", "label": "Kp Offset / tích phân (R518)"},
  "torque_cmd":{"addr": 3800, "type": "int16", "label": "Lệnh mô-men trước chiều (R3800)"},
  "torque_dir":{"addr": 3802, "type": "int16", "label": "Chiều mô-men (R3802)"}
},
"coils": {
  "...giữ nguyên x10_splice, x6_left, x9_right, run, auto_mode...": {},
  "m0_ok":     {"addr": 2000, "type": "bool", "label": "M0 không E-stop"},
  "m5_stop":   {"addr": 2005, "type": "bool", "label": "M5 Stop_Bit"},
  "m50_zero":  {"addr": 2050, "type": "bool", "label": "M50 ép phanh A = 0"},
  "m100_side": {"addr": 2100, "type": "bool", "label": "M100 = X11 bên chạy"},
  "m1020":     {"addr": 3020, "type": "bool", "label": "Dancer Origin"},
  "m1021":     {"addr": 3021, "type": "bool", "label": "Dancer → Left"},
  "m1022":     {"addr": 3022, "type": "bool", "label": "Dancer → Right"}
},
"bit_blocks": {
  "xbits": {"area": "coil", "addr": 1000, "count": 36, "label": "X0…X35 (bit i = Xi)"}
},
"rotate": [
  {"key": "ybits",       "area": "coil",    "addr": 0,   "count": 28, "label": "Y0…Y27 (bit i = Yi)"},
  {"key": "rev_dia",     "area": "holding", "addr": 900, "count": 105,
   "fields": {"rev_pulses": {"offset": 0, "type": "uint16"}, "diameter_mm": {"offset": 104, "type": "uint16"}}},
  {"key": "base_max_b",  "area": "holding", "addr": 640, "count": 1, "type": "uint16"},
  {"key": "pass_torque", "area": "holding", "addr": 50,  "count": 1, "type": "uint16"}
]
```

- `diameter_mm` chuyển từ nhóm `slow` sang khối luân phiên `rev_dia`. `dia_scale` (D1020) vẫn `slow`.
- **Nhanh, mỗi vòng, không tăng số lần hỏi:** R502/504/518 nằm trong cụm R500–555; R3800/3802 nằm trong cụm R3800–3907 (cụm R3820–3907 mở rộng về R3800, 108 thanh ghi ≤ 120); `xbits` là cụm X 1000–1035 (thay cho X6–X10); bit M nằm trong cụm M 2000–3023 (1024 bit ≤ 1900; `coil_breaks [2000]` giữ X và M tách nhau). R50 **không** gộp vào cụm R100–115 (PR#8), mà đọc luân phiên.
- `tags.py`: bỏ danh sách cứng `COIL_KEYS` (đọc mọi coil khai báo); đọc `bit_blocks` và `rotate`. **Khối luân phiên không đi qua `_clusters`**, nên Y (coil 0–27) không bao giờ bị gộp với X.

### 3.2 Nhóm luân phiên (PR#7, PR#8)

- 4 khối: `ybits`, `rev_dia`, `base_max_b`, `pass_torque`. **Bỏ khối S10/S100**: S10 tính từ X10 chính xác hơn; S100 bị bật rồi xoá ngay trong cùng một vòng quét nên Modbus không bao giờ đọc thấy.
- Mỗi vòng chỉ đọc khối luân phiên kế tiếp nếu **thời gian đã dùng của vòng ≤ 125 − 30 = 95 ms**; quá thì để sang vòng sau. Vòng sau vẫn lấy đúng khối đó, không bỏ qua.
- **Lỗi khối luân phiên chỉ làm khối đó = NULL**, không đánh dấu cả vòng hỏng và không `reset()` socket. Lỗi 3 lần liền thì ghi log và để NULL cho tới lần đọc được.
- Mỗi mẫu mang **giá trị gần nhất** của từng khối. Khối nào quá 2 s chưa đọc lại thì để NULL (theo từng khối, có cột riêng, không gộp chung `mbits`).
- **Tiêu chí:** ≥ 95 % vòng ≤ 125 ms trên **mỗi máy**, đo 10 phút liên tục khi **chỉ một tiến trình đọc PLC**; tuổi mỗi khối luân phiên ≤ 1,5 s ở p95. Không đạt thì báo lại kèm số đo, không tự hạ mục tiêu.

### 3.3 Đọc có dấu, toàn vẹn đường ghi (PR#5)

- 4 tag đổi sang `int16`.
- `models.to_db_row`: cột có dấu mà giá trị > 32767 → v − 65536 (dòng do bản cũ ghi, còn nằm trong spool). Cột không dấu mà giá trị < 0 → NULL + log cảnh báo, không để `INSERT IGNORE` kẹp âm thầm.
- `models.from_db_row`: cột có dấu > 32767 → v − 65536 (đọc bảng cũ/dữ liệu chưa chuyển).
- `partitions.schema_ready`: kiểm tra thêm các cột FEAT-003 và kiểu có dấu của 4 cột. Thiếu thì backend báo lỗi rõ và **không ghi DB** (chỉ ghi spool).

## 4. Database và phân tích

### 4.1 Migration `backend/migrations/feat003_{up,check,down}.sql` + runbook (PR#12)

```sql
CREATE TABLE IF NOT EXISTS _feat003_pre (tbl VARCHAR(32), col VARCHAR(16), n_rows BIGINT, n_big BIGINT, PRIMARY KEY (tbl, col));
-- ghi số dòng và số giá trị > 32767 của từng cột cho samples2, splice_samples trước khi đổi
ALTER TABLE samples2 MODIFY brake_a INT NULL, MODIFY brake_b INT NULL, MODIFY torque_ao INT NULL, MODIFY speed_ao INT NULL, ADD COLUMN sv SMALLINT NULL, ADD COLUMN err SMALLINT NULL, ADD COLUMN ki_off SMALLINT NULL, ADD COLUMN torque_cmd SMALLINT NULL, ADD COLUMN torque_dir SMALLINT NULL, ADD COLUMN pass_torque SMALLINT UNSIGNED NULL, ADD COLUMN base_max_b SMALLINT UNSIGNED NULL, ADD COLUMN rev_pulses SMALLINT UNSIGNED NULL, ADD COLUMN xbits BIGINT UNSIGNED NULL, ADD COLUMN ybits INT UNSIGNED NULL, ADD COLUMN mbits SMALLINT UNSIGNED NULL;
UPDATE samples2 SET brake_a = IF(brake_a > 32767, brake_a - 65536, brake_a), brake_b = IF(brake_b > 32767, brake_b - 65536, brake_b), torque_ao = IF(torque_ao > 32767, torque_ao - 65536, torque_ao), speed_ao = IF(speed_ao > 32767, speed_ao - 65536, speed_ao);
ALTER TABLE samples2 MODIFY brake_a SMALLINT NULL, MODIFY brake_b SMALLINT NULL, MODIFY torque_ao SMALLINT NULL, MODIFY speed_ao SMALLINT NULL;
```

- Áp y hệt cho `splice_samples`. **Không có chú thích sau dấu `;`** (vì `run.py` chỉ tách lệnh ở dòng kết thúc bằng `;`).
- `mbits`: b0 M0, b1 M5, b2 M50, b3 M100, b4 M1020, b5 M1021, b6 M1022. `xbits` bit i = Xi; `ybits` bit i = Yi. Cột `bits` cũ giữ nguyên.
- `feat003_check.sql`: đọc `_feat003_pre`; so số dòng; số giá trị < 0 sau = `n_big` trước; không còn giá trị > 32767; có đủ cột mới.
- `feat003_down.sql`: bỏ các cột mới (**mất dữ liệu các cột mới**, ghi rõ trong runbook); đổi 4 cột về `SMALLINT UNSIGNED` qua INT với v + 65536 cho số âm.
- **Runbook (anh chạy):** (1) dừng backend; (2) kiểm tra `data/spool` rỗng hoặc đã đẩy hết (lệnh kiểm tra ghi trong README); (3) `mysqldump` hai bảng; (4) `feat002_up.sql` (nếu chưa chạy) rồi `feat003_up.sql`; (5) `feat003_check.sql`; (6) chạy backend bản FEAT-003. Khi down thì phải chạy lại bản code cũ.
- **Khuyến nghị (Q3):** chạy `feat003_up` ngay sau `feat002_up` trong cùng một lần dừng. Lúc đó bảng gần như mới nên hai lần dựng lại và lượt UPDATE gần như không tốn thời gian. Phương án gộp thẳng vào `feat002_up.sql` thì đỡ dựng lại bảng, nhưng phải kiểm toán lại SQL FEAT-002 (đang được một phiên khác sửa), nên em không chọn.
- Dung lượng: khoảng +32 B/mẫu (từ khoảng 90 lên khoảng 122 B); mẫu thường 1 s × 5 máy khoảng 53 MB/ngày, 60 ngày khoảng 3,2 GB.

### 4.2 Chỉ số chẩn đoán mỗi lần nối — `GET /api/events/{id}/diagnosis`

- Chỉ cho `kind = splice`; loại khác trả **400** "chỉ chẩn đoán sự kiện nối". Cửa sổ −10…+40 s. Không tạo bảng mới. Kết quả có `rules_ver: "F3"` (PR#13).
- Mỗi chỉ số trả `{"value": …, "reason": …}`; `reason` khác null khi không tính được (PR#10).
- **Quy ước đo (PR#16):** độ dài đoạn = ts mẫu cuối − ts mẫu đầu của đoạn liền; ngưỡng so bằng `≥`; "đang chạy" = tốc độ ≥ 20 m/phút (mẫu mới thêm điều kiện M4 = 1).

| Chỉ số | Định nghĩa | Khi thiếu dữ liệu |
|---|---|---|
| `pass_on`, `pass_off` | Sườn lên X10 (`bits` b0); `pass_off = pass_on + 2,0 s` | Mẫu cũ không bắt được sườn: mẫu đầu/cuối có `brake_a = 4096` **và** đang chạy; không có thì dùng mốc sự kiện và hằng số cũ (`SPLICE_STEP_PRE_S`/`SPLICE_STEP_S`), reason `"fallback"` |
| `start_button` | `X10` / `X16` / `khác` — nút tạo ra lần nối | null nếu không có `xbits` |
| `side_before`, `side_after`, `side_change_s` | X11 ở −1 s, ở +40 s, thời điểm đổi tính từ `pass_on` | null + `"no_xbits"` (mẫu cũ) |
| `dia_at_pass`, `dia_40`, `dia_conv_s` | ĐK trước `pass_on`, ĐK ở +40 s; số giây sau `pass_off` tới khi \|ĐK − dia_40\| ≤ 10 % · dia_40 (PR#11) | null + `"not_running_at_40s"` nếu tốc độ ở +40 s < 20 |
| `floor_s`, `cap_s` | Đoạn liền dài nhất (đang chạy) có `out_vl ≤ 100` (sau `pass_off`) / `out_vl ≥ 1800` (cả cửa sổ) | — |
| `neg_n` | Số mẫu có `out_vl < 0` hoặc `brake_a < 0` | — |
| `band_entries` | Số lần xe con đi vào (1500, 2000) sau `pass_off` | — |
| `min_dancer`, `t_min_dancer` | Đáy xe con và thời điểm | — |
| `ops` | Danh sách sườn của X8, X10–X23, X34, X35, Y3–Y6, Y9, Y10, Y14–Y20, M0, M50, M1020–M1022, theo ts | `[]` + `"no_xbits"` |

### 4.3 Luật bất thường — nơi chạy và mức (PR#6)

**(a) Trực tiếp, 8 Hz** trong `machine.tick` trên bộ đệm RAM; hiện ở cảnh báo trực tiếp:

| Mã | Điều kiện | Mức | Ghi chú |
|---|---|---|---|
| `estop` | M0 = 0 | serious | Sườn xuống → **tự tạo sự kiện `kind='estop'`** (§4.4) |
| `dancer_drift` | Sườn lên X6 (hoặc X9): \|R500 mẫu 8 Hz ngay trước − 0 (hoặc 3000)\| > 200 | warning | Chỉ tính được ở 8 Hz → **tự tạo sự kiện `kind='drift'`**, note ghi độ lệch |
| `base_zero` | Đang chạy và Base Max của bên đang dùng (R540 nếu X11 = 0, R640 nếu X11 = 1) = 0 | warning | — |
| `dancer_mode` | Đang chạy và M1020 hoặc M1022 = 1 | info | M1021/X8 chỉ ghi vào `ops` (F11); nâng mức sau Q-X8 |

**(b) Cửa sổ sự kiện** (`/anomalies`, `/diagnosis`), chạy trên mẫu 8 Hz (`splice_samples`) nếu có, không thì trên `samples2`:

| Mã | Điều kiện | Mức |
|---|---|---|
| cửa sổ thiết kế | [`pass_on` − 0,5 s, `pass_off` + 1,5 s] thay cho hằng số cũ; các luật `brake_jump`, `torque_jump` bỏ qua trong cửa sổ này | — |
| `pid_reset` (viết lại, PR#2) | Đang chạy; có `err`, `ki_off`: \|R528 − R528_tính\| > max(50, 10 % · \|R528_tính\|) với R528_tính = ((err·kp)/100 + ki_off)·p_ratio/100 (chia nguyên như PLC), **và** không nằm trong 1,2 s sau khi vào (pass ∨ M5 ∨ sườn vào dải 1500–2000) | serious |
| `pid_reset` — mẫu cũ | Không có `err`/`ki_off` → **không xét**, reason `"no_err_ki"` (luật cũ bị bỏ vì báo sai, xem PR#2) | — |
| `neg_cmd` | `out_vl < 0` hoặc `brake_a < 0`; câu báo kèm ĐK | warning |
| `brake_floor` | Đang chạy, `out_vl ≤ 100` liền ≥ 3 s; trong 40 s sau nối → info, ngoài → warning | info/warning |
| `brake_cap` (PR#3) | **Đang chạy**, `out_vl ≥ 1800` liền ≥ 3 s | warning |
| `doi_ben_cham` (gộp `dia_slow` + `side_no_change`, PR#11) | Có `xbits`: X11 không đổi trong 40 s **hoặc** `side_change_s` > 15 s. Không có `xbits`: `dia_conv_s` > 20 s | info (tuần đầu) |
| luật kẹp/bão hoà cũ | Bỏ phanh B khỏi `brake_clamp_long_*`, `brake_saturated` và `brake_sat_*` (PR#15) | — |

**(c) Quét lịch sử** `GET /api/m/{code}/scan?from&to` (≤ 2 giờ, đọc `samples2` 1 s): chạy các luật (b) không phụ thuộc lần nối (`pid_reset`, `neg_cmd`, `brake_floor` ngoài nối, `brake_cap`, `base_zero`), trả danh sách giống `/anomalies`. Dùng khi tra một lần đứt không có X10.

- Ngưỡng nằm trong `thresholds` (đặt được theo máy): `run_speed_min 20`, `floor_s 3`, `cap_s 3`, `drift_max 200`, `side_change_max_s 15`, `dia_conv_max_s 20`.
- **Tuần đầu** mọi luật mới ở mức ghi trong bảng; sau khoảng 1 tuần dữ liệu thì xem lại mức cùng anh (Q-luật).

### 4.4 Sự kiện tự tạo mới

- `estop`: sườn M0 1 → 0 khi đang kết nối; chặn trùng 10 s.
- `drift`: §4.3(a). Note dạng `"Tự động: X6 lên, R500 trước = 350"`.
- Không đổi schema `events` (`kind` VARCHAR(32)). Các trang lọc theo `kind` đã có sẵn; tab Bất thường chỉ lấy `splice`.

## 5. Giao diện (GĐ C — sau khi FEAT-002 GĐ2 đã commit)

- **Trang sự kiện nối:**
  - Bảng chỉ số §4.2.
  - Dải thời gian thao tác (mỗi tín hiệu một làn: X10/X16, X11, nút X12–X23, van phanh Y9/Y10, kẹp Y16/Y17, khoá Y18/Y19, xe Y14/Y15/Y3/Y4, đầu Y5/Y6, X8/X34, E-stop, M50, chế độ xe con).
  - Biểu đồ **"Vòng phanh A"**: R500 / R502 / R504 / R518, `out_vl` (lệnh) và `brake_a` (ngõ ra thật); vạch 100/1800 và vùng 1500–2000.
  - Biểu đồ **"Đường kính PLC"**: R1004, R900.
- **Tổng quan / trực tiếp** (`overview.js` của FEAT-002 GĐ2): thêm Bên đang chạy (X11), E-stop, chế độ xe con.
- Đổi nhãn "Phanh B" thành **"Phanh B (theo tốc độ, không theo xe con)"**; các trục phanh/mô-men vẽ được giá trị âm.

## 6. Tài liệu (GĐ D)

- `docs/plc-map.md` (vùng cấm, xin phép): sửa §3 (thứ tự ưu tiên R3904, F13), §4 (X10 là nút, S10 2 s, X16), §5 (F3–F12; bỏ "R3905 trạm B tương tự"; sửa "PID bị RST ngay sau nối" thành F5); ánh xạ coil S = 6000 + n; thêm tag mới.
- File mới `docs/plc-ladder-notes.md`: logic từng chương trình con kèm viện dẫn.
- `Máy nối giấy sóng 2 - Hồ sơ thiết bị.md`: cập nhật bảng hiện tượng → nguyên nhân theo F9 và F13 (PR#14).
- Thư mục `MAY NOI 2/` + zip: theo Q4.

## 7. Giai đoạn (mỗi GĐ bàn giao, anh commit riêng)

| GĐ | Nội dung | Phụ thuộc |
|---|---|---|
| A | `tags.json`, `tags.py`, `modbus_client.py` (bit block, luân phiên), `machine.py` (8 Hz: estop/drift/base_zero/dancer_mode), `models.py`, `partitions.py`, migration feat003 + chạy thử trên `paper_tension_test`, đo nhịp | FEAT-002 GĐ1 đã commit; không song song với FEAT-002 GĐ2 |
| B | `analysis.py` (§4.2, §4.3 b/c), `api.py` (`/diagnosis`, `/scan`), golden test | GĐ A |
| C | Giao diện §5 | GĐ B + FEAT-002 GĐ2 đã commit |
| D | Tài liệu §6 | song song |

## 8. Bảng số liệu đối chiếu (L2, anh xác nhận)

Ca 1–7 dùng dữ liệu thật đã ghi (mẫu khoảng 1 s, chưa có `xbits` → các chỉ số X11/ops = null + `"no_xbits"`); script `F/test_logs/feat003_golden.py` (dựng từ `evidence/golden_metrics.py` bản 2) phải ra đúng các số dưới. Ca 8–20 dùng PLC giả / DB thử `paper_tension_test` / hàm gọi trực tiếp, không trên hệ thống thật.

| # | Ca | Đầu vào | Kết quả phải ra |
|---|---|---|---|
| 1 | #44 (19:08:29) | cửa sổ −10…+40 s | pass 0→1 s; floor 3,0 → **info** `brake_floor`; cap 0; band 1; dia_40 1100; conv 19; neg 0; đáy 1626 @ 5 s; 0 serious |
| 2 | #45 (19:27:04) | như trên | pass 0→2; floor 5,0 (info); cap 0; band 2; dia_40 1088; conv 10; neg 0; đáy 1200 @ 6 s; 0 serious |
| 3 | #46 (19:33:10) | như trên | pass 1→2; floor 4,0 (info); cap 0; band 1; dia_40 1095; conv 1; neg 0; đáy 1522 @ 6 s; 0 serious |
| 4 | #47 (20:14:25) | như trên | pass 0→2; floor 7,0 (info); cap 0; band 2; dia_40 986; conv 12; neg 0; đáy 1126 @ 6 s; 0 serious |
| 5 | #49 (20:53:47) | như trên | pass 0→2; floor 4,0 (info); **cap 4,0 → 1 warning `brake_cap`** (+15…+19 s); band 2; dia_40 1077; conv 15; **neg 3 → 1 warning `neg_cmd`** lúc +5 s ("−205, ĐK 215 mm"); đáy 1409 @ 5 s; **không còn** "bão hoà 798 %" |
| 6 | #50 (21:22:03) | như trên | pass −1→1; floor 6,0 (info); cap 0; band 2; dia_40 855; conv 11; neg 0; đáy 1101 @ 5 s; 0 serious |
| 7 | #51 (21:53:41) | như trên | pass 1→2; floor 3,0 (info); cap 0; band 2; dia_40 641; conv 2; neg 0; đáy 1272 @ 5 s; 0 serious |
| 8 | Máy dừng, R554 cao (PR#3) | tốc độ 0, out_vl 1925 liền 200 s, brake_a 550 | 0 `brake_cap`, 0 `brake_floor` |
| 9 | `pid_reset` hợp lệ — \|err\| < 20 (PR#2) | đang chạy, err 10, ki_off 0 → 0, R528 600 → 1 | 0 cảnh báo (R528 khớp R528_tính) |
| 10 | `pid_reset` hợp lệ — vào dải | đang chạy, xe con 2100 → 1900, R528 600 → 0 trong 1 s | 0 cảnh báo |
| 11 | `pid_reset` thật | đang chạy, xe con 2500, err 300, kp 500, ki_off 0, p_ratio 50 → R528_tính 750; R528 đọc 0 | 1 serious |
| 12 | `pid_reset` dữ liệu thật #49 | quét `/scan` 20:56:20–20:58:40 (pid 423→97 @ R500 2921; 531→35 @ 2908) | 0 serious (mẫu cũ thiếu err/ki_off → reason `"no_err_ki"`) |
| 13 | Nối ở tốc độ < 20 (PR#1) | X10 lên khi tốc độ 15, brake_a = R544 (không có 4096) | pass_on = sườn X10, pass_off = +2 s; không báo `brake_jump` trong cửa sổ |
| 14 | Nối bằng X16 (PR#7) | X11 = 1, X16 lên, không có X10 | không tạo sự kiện (chờ Q2); `/scan` vẫn chạy; `start_button` = X16 nếu xem qua cửa sổ thủ công |
| 15 | X8/M1021 bật trong lúc nối (PR#4) | đang chạy, X8 = M1021 = 1 trong 3 s quanh X10 | ghi vào `ops`; 0 serious; 0 `dancer_mode` |
| 16 | E-stop | M0 1 → 0 khi đang kết nối; lặp lại sau 5 s | 1 serious trực tiếp; **1** sự kiện `estop` (chặn trùng 10 s) |
| 17 | `dancer_drift` | 8 Hz: X6 lên, R500 mẫu trước = 350 / = 120 | 1 warning + 1 sự kiện `drift` "lệch 350" / 0 cảnh báo |
| 18 | Migration (DB thử) | 3 dòng `brake_a` = 65331, 65370, 1500 ở `samples2` và 1 dòng 65331 ở `splice_samples` | sau up: −205, −166, 1500 / −205; check khớp `_feat003_pre`; down trả về 65331, 65370, 1500 / 65331 |
| 19 | Spool bản cũ (PR#5) | Dòng spool `brake_a = 65331` đẩy lên sau migration | DB = −205; không có `brake_sat_A` |
| 20 | Nhịp đọc | 5 PLC thật, chỉ đọc, chỉ một tiến trình đọc, 10 phút (đo sau khi anh chạy bản mới, hoặc chạy bản thử khi anh cho dừng bản đang chạy) | ≥ 95 % vòng ≤ 125 ms mỗi máy; tuổi khối luân phiên ≤ 1,5 s ở p95; lỗi khối luân phiên không làm mất mẫu nhanh |

## 9. Phạm vi file (PR#14)

`backend/app/{tags,modbus_client,machine,models,partitions,analysis,api}.py`; `backend/migrations/feat003_{up,check,down}.sql`; `backend/frontend/{index.html,app.js,style.css,overview.js}` (GĐ C); `config/tags.json`*, `docs/plc-map.md`* (vùng cấm, xin phép); `docs/plc-ladder-notes.md` (mới); `Máy nối giấy sóng 2 - Hồ sơ thiết bị.md`; `README.md` (runbook); `.orchestration/work/FEAT-003-…/test_logs/feat003_*.py`.

## 10. Câu hỏi anh Dũng chốt

1. **Thứ tự:** làm FEAT-003 GĐ A+B ngay sau khi commit FEAT-002 GĐ1 và **trước** FEAT-002 GĐ2 (đề xuất: dữ liệu chẩn đoán có sớm thì gom được nhiều lần đứt hơn), hay chờ xong hết FEAT-002?
2. **Tại máy:** (a) kênh analog 1/2 (R3904/R3905) nối vào van nào? (b) X11 "Signal Brack" là công tắc người vận hành gạt sau mỗi lần nối, hay tự động? (c) Khi chạy bên phải (X11 = 1), người vận hành nối bằng nút X16 (không có bước Pass 2 s), hay vẫn bấm X10? Nếu dùng X16, có tự tạo sự kiện nối từ X16 không? (d) X8 "SS SV_Left" là cảm biến gì, có bật trong mỗi lần nối bên trái không?
3. **Migration:** chạy `feat003_up` ngay sau `feat002_up` trong cùng một lần dừng (đề xuất), hay gộp vào `feat002_up.sql`, hay để riêng?
4. **Quyền:** cho sửa `config/tags.json`, `docs/plc-map.md`? Đưa `MAY NOI 2/` + zip vào git?
5. **Luật và phần cứng:** đồng ý chỉ xét luật phanh khi tốc độ ≥ 20 m/phút, tuần đầu để mức như bảng §4.3 rồi xem lại? Có gắn mắt quang đứt giấy vào X24/X25 không?
