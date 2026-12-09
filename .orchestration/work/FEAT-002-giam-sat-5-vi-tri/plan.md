# FEAT-002 — Giám sát 5 vị trí máy nối giấy (Giấy mặt, Mặt B, Sóng B, Mặt C, Sóng C)

> Bản 2: đã sửa theo `plan_review.md` vòng 1 (20 điểm). Cột "PR#" ở các mục ghi số thứ tự điểm phản biện tương ứng.

- **Mức: L2** (đổi schema + chuyển dữ liệu cũ; PROJECT.md §8). **Mode A.**
- **Ảnh hưởng dữ liệu DB:** CÓ. Có bảng mới; chuyển toàn bộ mẫu thật cũ sang bảng mới, **không bỏ dòng nào**; `events` thêm cột `machine` và `ts` thêm mili-giây. Bảng cũ đổi tên làm bản lưu, không xoá.
- **Khởi động lại:** CÓ. Anh Dũng chạy migration theo runbook §3.5 rồi khởi động lại.
- **Chỉ đọc PLC.** Không có lệnh ghi Modbus nào.
- **Điều kiện trước khi code (PR#9):** cây git đang có 13 file sửa dở trên `main`. Anh commit phần đó trước, sau đó FEAT-002 làm trên nhánh `feature/FEAT-002-giam-sat-5-vi-tri`.

## 1. Mục tiêu

Mở rộng hệ thống đang chạy cho Sóng C ra cả 5 máy nối giấy, với cùng biểu đồ và cùng phân tích. Xem trực tiếp phải mượt, kể cả khi dữ liệu tích luỹ nhiều tháng.

| Thứ tự | Vị trí | IP | Mã |
|---|---|---|---|
| 1 | Giấy mặt | 192.168.111.16 | `GM` |
| 2 | Sóng B | 192.168.111.15 | `SB` |
| 3 | Mặt B | 192.168.111.14 | `MB` |
| 4 | Sóng C | 192.168.111.13 | `SC` (đang chạy) |
| 5 | Mặt C | 192.168.111.12 | `MC` |

## 2. Khảo sát thực tế 08/12/2026 (chỉ đọc)

**2.1 Bốn PLC mới trả lời Modbus và có cùng bảng địa chỉ với Sóng C:**

| Máy | Tốc độ | Xe con R500 | ĐK R1004 | Lực % | Phanh A/B | AI2 / AI1 | M4 / M1023 |
|---|---|---|---|---|---|---|---|
| SC .13 | 208 | 2978 | 1127 | 25 | 1339 / 3630 | 2000 / 1100 | 1 / 1 |
| MC .12 | 144 | 2983 | 1232 | 26 | 1459 / 2513 | 2080 / 1200 | 1 / 1 |
| MB .14 | 138 | 2888 | 1107 | 18 | 948 / 2408 | 1440 / 1100 | 1 / 1 |
| SB .15 | 183 | 2921 | 1168 | 18 | 1071 / 3193 | 1440 / 1100 | 1 / 1 |
| GM .16 | 157 | 2880 | **150** | 21 | 108 / 2740 | 1680 / 1200 | 1 / 1 |

→ Dùng chung một bảng địa chỉ (profile). Mức AI2 lúc chạy thường khác nhau giữa các máy, nên ngưỡng phải đặt theo từng máy. Từ GĐ1 đến GĐ3, 4 máy mới dùng **tạm** ngưỡng của SC và giao diện ghi rõ chữ "ngưỡng tạm" (PR#16).

**2.2 Một vòng đọc đủ tag mất khoảng 100 ms**, tức tối đa khoảng 10 Hz chứ không phải 20 Hz như cấu hình. Đọc 5 PLC nối tiếp trong một luồng thì mỗi máy chỉ còn khoảng 2 Hz, và một PLC treo sẽ làm đứng các máy khác.

**2.3 Lỗi DB đang có:** `samples.ts` và `events.ts` đều là `datetime`, không có mili-giây. Do đó các mẫu ghi dày 500 ms bị trùng giây: **306/473 mẫu dày thật** nằm trong các giây trùng, có giây trùng tới 11 dòng.

**2.4 Số liệu DB:** khoảng 220 B/mẫu. Mẫu thật (`ok=1, sim=0`) = **6 951** lúc 21:10 và vẫn đang tăng; khoảng 18 800 dòng còn lại là mô phỏng cũ. Có 49 sự kiện; hai lần nối gần nhau nhất cách 13 s (4 cặp < 40 s). MariaDB 10.4.32, plugin partition ACTIVE, `event_scheduler` OFF.

## 3. Thiết kế database

### 3.1 Nguyên tắc
1. **Ba tầng dữ liệu**: mẫu thường (xu hướng), mẫu dày quanh lần nối (chẩn đoán), tổng hợp theo phút (xem dài ngày). Không bao giờ quét mẫu thô nhiều tháng để vẽ một biểu đồ.
2. **Khoá chính `(machine, ts)`**: InnoDB lưu dữ liệu theo thứ tự khoá chính, nên đọc "máy X từ t1 đến t2" chỉ là một dải liền nhau. Không dùng id tự tăng.
3. **Số nguyên đúng kiểu PLC** (SMALLINT); `machine CHAR(2) CHARACTER SET ascii`; các bit gom vào 1 byte. Khi nạp profile, tag nào không phải 16 bit hoặc `scale ≠ 1` thì báo lỗi (PR#16, PR#18).
4. **Phân vùng theo ngày/tháng, luôn có phân vùng `pmax VALUES LESS THAN (MAXVALUE)` để rỗng.** Thêm ngày mới bằng `REORGANIZE PARTITION pmax`. Nhờ vậy, nếu dọn dẹp bị lỡ hay backend tắt nhiều ngày thì INSERT vẫn không lỗi (PR#3).
5. `ts DATETIME(3)` cho mọi bảng, gồm cả `events` (PR#6).
6. **Bảng phân vùng chỉ tạo bằng SQL migration**, không để `create_all` tạo. Lúc khởi động, backend kiểm tra `information_schema.PARTITIONS`: thiếu thì báo lỗi rõ, không tự tạo. Bỏ model `Sample` cũ để `create_all` không tạo lại bảng `samples` rỗng (PR#4).

### 3.2 Bảng

```sql
CREATE TABLE samples2 (                       -- tầng 1: mẫu thường, 1 mẫu/save_period_s/máy, chỉ mẫu PLC thật
  machine CHAR(2) CHARACTER SET ascii NOT NULL,
  ts      DATETIME(3) NOT NULL,
  speed_mpm SMALLINT UNSIGNED, speed_raw SMALLINT UNSIGNED, dancer_pos SMALLINT,
  diameter_mm SMALLINT UNSIGNED, dia_scale SMALLINT UNSIGNED, torque_pct SMALLINT UNSIGNED,
  kp SMALLINT UNSIGNED, p_out SMALLINT, p_ratio SMALLINT UNSIGNED, pid_out SMALLINT,
  base_max SMALLINT UNSIGNED, base_out SMALLINT, out_vl SMALLINT,
  brake_a SMALLINT UNSIGNED, brake_b SMALLINT UNSIGNED, torque_ao SMALLINT UNSIGNED, speed_ao SMALLINT UNSIGNED,
  bits TINYINT UNSIGNED NOT NULL,               -- b0 X10, b1 X6, b2 X9, b3 M4, b4 M1023
  ts_est TINYINT(1) NOT NULL DEFAULT 0,         -- 1 = mốc ms ước lượng (dữ liệu cũ, §3.4)
  PRIMARY KEY (machine, ts)
) PARTITION BY RANGE COLUMNS(ts) (PARTITION p20261208 VALUES LESS THAN ('2026-12-09'), ..., PARTITION pmax VALUES LESS THAN (MAXVALUE));

CREATE TABLE splice_samples ( ...cùng cột samples2..., PRIMARY KEY (machine, ts) )   -- tầng 2: mẫu dày, đủ tốc độ đọc
  PARTITION BY RANGE COLUMNS(ts) ( ...một phân vùng/tháng..., PARTITION pmax VALUES LESS THAN (MAXVALUE));

CREATE TABLE samples_1m (                     -- tầng 3: tổng hợp 1 phút từ MỌI mẫu đọc được trong RAM
  machine CHAR(2) CHARACTER SET ascii NOT NULL, ts DATETIME NOT NULL,   -- đầu phút
  n SMALLINT UNSIGNED NOT NULL, run_n SMALLINT UNSIGNED NOT NULL, splices TINYINT UNSIGNED NOT NULL,
  -- với mỗi khoá K ∈ {speed_mpm, dancer_pos, torque_pct, pid_out, base_out, out_vl, p_out,
  --                   brake_a, brake_b, torque_ao, speed_ao}: K_min, K_max, K_sum (INT)
  PRIMARY KEY (machine, ts)
);  -- trung bình = K_sum / n, làm tròn khi trả API; ghi bằng ON DUPLICATE KEY UPDATE n=n+…, min=LEAST, max=GREATEST, sum=sum+… (khởi động lại giữa phút vẫn gộp đúng) (PR#14)

CREATE TABLE splice_checks (                  -- kết quả đánh giá mỗi lần nối, tính lúc +40 s (PR#15)
  event_id BIGINT PRIMARY KEY, machine CHAR(2) CHARACTER SET ascii NOT NULL, ts DATETIME(3) NOT NULL,
  verdict VARCHAR(16) NOT NULL,              -- normal / abnormal / no_data
  n_serious TINYINT UNSIGNED, n_warning TINYINT UNSIGNED, min_dancer SMALLINT, speed_at_30s SMALLINT UNSIGNED,
  rules_ver VARCHAR(16) NOT NULL,            -- đổi luật thì tính lại được
  KEY ix_machine_ts (machine, ts)
);

ALTER TABLE events
  MODIFY ts DATETIME(3) NOT NULL,
  ADD COLUMN machine CHAR(2) CHARACTER SET ascii NOT NULL DEFAULT 'SC',
  ADD INDEX ix_events_machine_ts (machine, ts);
ALTER TABLE events ALTER COLUMN machine DROP DEFAULT;   -- sau khi gán 'SC' cho dữ liệu cũ (PR#5)
```

- **Danh mục máy chỉ có một nguồn: `config/tags.json`** (khối `profile` + `machines`). Bỏ bảng `machines` để tránh hai nguồn lệch nhau (PR#16).
- **Tầng 2 ghi theo khoảng thời gian, không theo sự kiện (PR#2).** Khi X10 lên, ghi các mẫu từ t0 − 10 s (lấy từ bộ đệm RAM) đến t0 + 40 s. Hai lần nối cách nhau < 40 s thì hai khoảng tự gộp; INSERT dùng `IGNORE` để chống trùng thật. Bảng không có cột `event_id`; cửa sổ của một sự kiện được tra theo `machine + khoảng ts`.
- **Cửa sổ sự kiện (`/events/{id}/window`, `/anomalies`, kiểm tra 30 s) (PR#7):** lấy `splice_samples` trong khoảng cần xem, ghép thêm `samples2` cho phần còn thiếu (trước −10 s, sau +40 s, sự kiện Đứt/ghi chú, sự kiện cũ), rồi sắp theo ts và bỏ trùng. Nhãn `data` và `/stats` được viết lại theo bảng mới (bảng mới chỉ có mẫu thật nên không cần cột `ok`/`sim`).

### 3.3 Dung lượng (5 máy), đã tính lại với khoảng 90 B/mẫu (PR#18)

| Tầng | Dòng / ngày | Dung lượng / ngày | 1 năm |
|---|---|---|---|
| Mẫu thường **1 s** | 432 000 | khoảng 40 MB | khoảng 14 GB |
| *(hoặc 3 s như hiện nay)* | 144 000 | khoảng 13 MB | khoảng 4,7 GB |
| Mẫu nối 8 Hz (−10…+40 s = 400 mẫu × khoảng 40 lần nối × 5 máy) | 80 000 | khoảng 7 MB | khoảng 2,6 GB |
| Tổng hợp 1 phút | 7 200 | khoảng 1 MB | khoảng 0,4 GB |

**Thời hạn lưu (anh chốt):** mẫu thường **60 ngày** (khoảng 2,4 GB ở mức 1 s), mẫu nối **1 năm**, tổng hợp 1 phút và `splice_checks` **lâu dài**. Đo lại dung lượng thật sau 1 ngày chạy.

### 3.4 Chuyển dữ liệu cũ, không bỏ dòng nào (PR#1)
- `RENAME TABLE samples TO samples_legacy_sc` (giữ nguyên toàn bộ, kể cả mẫu mô phỏng).
- Chép **mọi** mẫu thật (`ok=1 AND sim=0`) sang `samples2` với `machine='SC'`. Với các giây bị trùng: xếp theo `id` và cộng `(thứ tự − 1) × 1000 / (số dòng trong giây)` ms (dùng `ROW_NUMBER()` và `COUNT() OVER (PARTITION BY ts)`), đánh dấu `ts_est = 1`. Mẫu dày cũ (`is_burst=1`) chép thêm vào `splice_samples`.
- `UPDATE events SET machine='SC'`; `ts` cũ giữ `.000`.

### 3.5 Runbook migration (PR#4)
1. **Claude** chạy thử toàn bộ trên DB thử `paper_tension_test` (chép bằng `mysqldump` từ bản thật, chỉ đọc bản thật). Lưu log và số dòng vào `test_logs/`.
2. **Anh Dũng** trên máy thật: dừng backend → `mysqldump paper_tension samples events > backup_feat002.sql` → chạy `backend/migrations/feat002_up.sql` → chạy `feat002_check.sql` (so số dòng với bảng đối chiếu §7) → chạy backend mới.
3. Hoàn nguyên: `feat002_down.sql` (xoá bảng mới, `RENAME samples_legacy_sc TO samples`, bỏ cột `machine` và trả `events.ts` về `datetime`) rồi chạy lại bản code cũ.
4. Bộ đệm `data/buffer.json` cũ (nếu còn mẫu) được đẩy lên với `machine='SC'` lúc khởi động đầu tiên.

## 4. Thu thập

```
 PLC GM ─► [luồng đọc GM] ─┐   mỗi luồng: ModbusDevice riêng, bộ đệm RAM 10 phút (~4 800 mẫu),
 PLC MB ─► [luồng đọc MB] ─┤   bắt X10, cảnh báo, ảnh chụp live, cộng dồn tổng hợp 1 phút.
 PLC SB ─► [luồng đọc SB] ─┼─► KHÔNG BAO GIỜ chờ DB.
 PLC MC ─► [luồng đọc MC] ─┤
 PLC SC ─► [luồng đọc SC] ─┘
                │  hàng đợi có giới hạn (ví dụ 20 000 dòng; đầy thì đổ thẳng ra bộ đệm JSON)
                ▼
        [luồng ghi DB duy nhất]: gom lô 1 s, INSERT IGNORE nhiều dòng, max_allowed_packet 1 MB → lô ≤ 2 000 dòng
                │ lỗi DB
                ▼
        bộ đệm JSONL theo máy (ghi nối tiếp, không dump cả file) → có DB lại thì đẩy lên
```

- **Số lần hỏi Modbus (PR#12):** thanh ghi R100–115, R500–555, R1004, R3820–3907 (gộp, 88 thanh ghi), D1020 = 5 lần; coil X6–X10, M4, M1023 = 3 lần (hoặc 2 nếu gộp được M4–M1023). Tổng 7–8 lần × khoảng 11 ms ≈ 80–90 ms. **Mục tiêu 8 Hz**, tiêu chí: ≥ 95 % số vòng xong trong 125 ms trong 10 phút liên tục, đo bằng bộ đếm trong RAM. Trước khi chốt, thử đọc (chỉ đọc) khối R3820–3907 và cụm coil gộp trên cả 5 PLC. `speed_raw` vẫn giữ.
- **Đẩy lại bộ đệm JSON (PR#10):** thứ tự là sự kiện trước (đổi id âm → id thật), rồi tới mẫu; dùng `INSERT IGNORE`; xoá khỏi bộ đệm sau khi commit. Định dạng mới là JSONL theo máy. `data/buffer.json` (vùng cấm) chỉ được đọc một lần để chuyển đổi, cần anh cho phép.
- **Dọn phân vùng:** chạy lúc 02:00 trong backend với `SET SESSION lock_wait_timeout = 5`; lỗi thì thử lại sau 10 phút. Lúc khởi động cũng chạy một lần để luôn có hôm nay + 7 ngày tới (PR#3, PR#11).
- **Đồng hồ lùi (NTP):** trùng khoá thì `INSERT IGNORE` bỏ đúng dòng trùng, không hỏng cả lô (PR#11).

## 5. Hiển thị không giật lác

| Nguyên nhân giật | Cách làm |
|---|---|
| Trình duyệt hỏi DB liên tục | **Xem trực tiếp không đọc DB.** Backend đẩy từ RAM qua **SSE** `/api/stream?focus=SC`: 2 lần/giây; máy đang mở nhận **mọi mẫu mới** (khoảng 4 mẫu/lần), 4 máy kia chỉ nhận ảnh chụp mới nhất. Mỗi gói khoảng 1–2 KB |
| Mở trang phải chờ tải lịch sử | `GET /api/m/{code}/recent?seconds=600` đọc từ RAM (đã rút gọn ≤ 1 200 điểm) để vẽ ngay, rồi nối tiếp bằng SSE (PR#13d) |
| Vẽ lại toàn bộ biểu đồ | Trình duyệt giữ bộ đệm vòng, thêm điểm vào cuối, bỏ điểm đầu, `chart.update('none')`; mỗi đường ≤ 1 200 điểm |
| Gửi quá nhiều điểm khi xem dài | `GET /api/m/{code}/series?from&to&keys&max_points=1500`: gom ô **ngay trong SQL** (`GROUP BY FLOOR(UNIX_TIMESTAMP(ts)/ô)` lấy min và max), nên gai như đỉnh phanh hay đáy xe con không bị mất. Khoảng xem ≤ 2 giờ dùng `samples2` thô; ≤ 6 giờ dùng `samples2` gom ô; > 6 giờ dùng `samples_1m`. `keys` chỉ nhận danh sách cho phép (PR#19) |
| JSON nặng | Trả theo cột (`{"ts":[...],"dancer_pos":[...]}`) + `GZipMiddleware` (starlette đã tự loại trừ `text/event-stream`) |
| Nhiều biểu đồ cùng chạy | Trang **Tổng quan**: 5 thẻ số + 1 sparkline xe con/máy. Biểu đồ đầy đủ chỉ chạy cho máy đang mở; tab trình duyệt ẩn (`document.hidden`) thì ngừng vẽ |
| Chart.js | `animation:false`, `parsing:false`, `normalized:true`, `pointRadius:0`, trục x số (ms), plugin `decimation`. Dùng bản trong `vendor/`, chạy offline |
| Tab Bất thường gọi API từng sự kiện | Đọc sẵn từ `splice_checks` (một truy vấn, lọc theo máy/ngày) (PR#15) |
| SSE treo khi tắt server | Generator **async** (`asyncio.sleep`), kiểm tra `request.is_disconnected()`, cờ dừng khi app shutdown, gửi `retry: 3000` và nhịp giữ kết nối 15 s; `run.ps1` thêm `--timeout-graceful-shutdown 5` để lô dữ liệu cuối vẫn kịp ghi (PR#13) |

**Màn hình:** (1) **Tổng quan 5 vị trí** (mặc định): mỗi thẻ có kết nối/chạy/tự động/X10, tốc độ, thanh xe con có vạch ngưỡng, phanh A/B, lần nối gần nhất và kết quả, cảnh báo, sparkline 2 phút; không có nút ghi sự kiện. (2) **Chi tiết một máy**: dashboard hiện tại + bộ chọn máy; chế độ Trực tiếp / Lịch sử. (3) **Bất thường nối giấy**: lọc theo máy/ngày + thống kê theo máy.

**API:** `GET /api/machines`, `GET /api/stream`, `GET /api/m/{code}/recent`, `GET /api/m/{code}/series`. `POST /api/events` bắt buộc có `machine` (sai mã → 422); chặn bấm trùng 10 s và kiểm tra mất PLC **theo từng máy**; nút Nối/Đứt ghi cho máy đang mở ở trang chi tiết (PR#5). `GET /api/events?machine=&from=&to=`. Giữ `/api/live` (= SC) cho tới hết GĐ2.

## 6. Giai đoạn (mỗi GĐ bàn giao và anh commit riêng)

| GĐ | Nội dung |
|---|---|
| 1 | Migration (up/check/down) + chạy thử trên `paper_tension_test`; profile + 5 máy trong `tags.json`; collector 5 luồng + luồng ghi + JSONL; ms; tầng 2 (−10…+40 s); viết lại các API cũ theo bảng mới để trang cũ vẫn chạy cho SC |
| 2 | SSE, `/recent`, trang Tổng quan, bộ chọn máy, nút Nối/Đứt theo máy |
| 3 | `samples_1m`, `/series`, chế độ Lịch sử, dọn phân vùng |
| 4 | `splice_checks`; ngưỡng/luật riêng cho từng máy từ khoảng 1 tuần dữ liệu nối của 4 máy mới |

## 7. Bảng số liệu đối chiếu (L2, anh xác nhận)

Các ca #5–#10 chạy trong **script test** với PLC giả (Modbus server giả cục bộ hoặc host không tồn tại), DB thử `paper_tension_test` và đồng hồ giả. Không làm trên hệ thống thật (PR#8).

| # | Ca | Đầu vào | Kết quả phải ra |
|---|---|---|---|
| 1 | Chuyển dữ liệu cũ | N = số mẫu thật lúc dừng backend (21:10 là 6 951, có 473 mẫu dày) | `samples2` SC = **N**, bỏ 0 dòng; số dòng `ts_est=1` = số dòng trong các giây trùng (khoảng 447); `samples_legacy_sc` giữ nguyên số dòng; `events` 49 dòng, `machine='SC'` |
| 2 | Tổng hợp 1 phút | 60 mẫu xe con: 59 × 2900, 1 × 1100 | min 1100, max 2900, sum 172 200, n 60 → TB 2870 |
| 3 | Khởi động lại giữa phút | Phút đó có 30 mẫu trước + 30 mẫu sau khi chạy lại | Một dòng duy nhất, n = 60, min/max/sum gộp đúng |
| 4 | Rút gọn không mất gai | 3 600 mẫu phanh A = 600, có 1 mẫu = 4096 ở giây 1 800; max_points = 100 | ≤ 100 điểm (50 ô × min/max), **có** 4096 |
| 5 | Mẫu nối có đoạn trước | X10 lên lúc t0, đọc 8 Hz | `splice_samples` từ t0 − 10 s đến t0 + 40 s, khoảng 400 dòng, ts khác nhau tới ms |
| 6 | Hai lần nối cách 13 s | X10 lên ở t0 và t0 + 13 s | Một khoảng liền t0 − 10 … t0 + 53 s, không lỗi trùng khoá, không lô nào rơi vào JSON; cửa sổ của cả hai sự kiện đều đủ mẫu |
| 7 | X10 nháy 1 chu kỳ | X10 = 1 trong đúng 1 vòng đọc | Có 1 sự kiện + 1 khoảng mẫu dày |
| 8 | Một PLC mất mạng | MB trỏ host không tồn tại | 4 máy còn lại ≥ 95 % vòng ≤ 125 ms; MB "mất kết nối", không ghi mẫu |
| 9 | DB mất rồi có lại | Writer trỏ cổng DB sai 2 phút, rồi trỏ lại đúng | 0 mẫu mất: JSONL nhận đủ, đẩy lên đủ, không trùng |
| 10 | Phân vùng | Đồng hồ giả: backend tắt 10 ngày rồi bật lại; hạn 60 ngày (mẫu thường), 1 năm (mẫu nối) | INSERT không lỗi (vào `pmax`, sau đó tách ra); có phân vùng hôm nay + 7 ngày; phân vùng mẫu thường ngày thứ 61 bị DROP; phân vùng mẫu nối tháng thứ 13 bị DROP |
| 11 | Cửa sổ sự kiện cũ | Sự kiện #47 sau migration | Đủ mẫu −10…+15 s và kiểm tra 30 s ra giống hệt trước migration |

## 8. Phạm vi file
`backend/app/{models,db,collector,api,tags,buffer,analysis,main,config}.py`; file mới `backend/app/{machine,writer,rollup,series,stream,partitions}.py`; `backend/migrations/feat002_{up,check,down}.sql`; `config/tags.json`*, `docs/plc-map.md`*, `data/buffer.json`* (chỉ đọc để chuyển đổi); `backend/frontend/{index.html,app.js,style.css}` + file mới `overview.js`; `run.ps1`, `.env.example`, `README.md`, `.orchestration/PROJECT.md` (sửa "20 Hz", thêm 5 máy). (*) là vùng cấm, cần anh cho phép.

## 9. Anh Dũng đã chốt (08/12/2026)
1. Mẫu thường **1 s/mẫu**, giữ **60 ngày**; mẫu nối giữ **1 năm**; bảng tổng hợp giữ lâu dài.
2. Cho phép sửa `config/tags.json`, `docs/plc-map.md`, đọc chuyển đổi `data/buffer.json`, tạo DB thử `paper_tension_test`. Migration DB thật: anh chạy theo runbook §3.5.
3. Claude commit phần đang dở: commit `4508cd3` trên nhánh `feature/FEAT-002-giam-sat-5-vi-tri` (`main` không đổi).
4. Đồng ý gán mốc ms ước lượng (`ts_est=1`) cho mẫu dày cũ trùng giây.
5. Thứ tự dây chuyền: **Giấy mặt → Sóng B → Mặt B → Sóng C → Mặt C**. (ĐK 150 mm ở Giấy mặt: chưa có trả lời, theo dõi thêm.)
