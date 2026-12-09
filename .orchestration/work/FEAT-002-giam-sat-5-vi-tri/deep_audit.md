# Kiểm toán chuyên sâu L2 — FEAT-002 GĐ1 (deep_audit r1)

- Phạm vi: `git diff 4508cd3 -- backend config .env.example README.md` + `backend/app/{machine,writer,partitions}.py` + `backend/migrations/*`.
- Ngày: 2026-12-08, subagent kiểm toán (READ-ONLY). Không đọc/ghi PLC, không ghi DB, không chạy migration, không đụng backend cổng 8000.
- Đã chạy: `feat002_gd1_test.py` (kết quả thật bên dưới); SELECT chỉ đọc trên `paper_tension` (phiên `START TRANSACTION READ ONLY`) để **mô phỏng** kết quả migration trong RAM rồi đưa qua chính code API mới.
- Trước/sau: `git status --porcelain` và md5 các file trong phạm vi không đổi.

## Kết luận

**CHANGES_REQUESTED.** Code GĐ1 nhìn chung chắc tay: cách ly 5 máy đúng, luồng đọc không bao giờ chờ DB, SQL migration đúng cú pháp và số liệu mô phỏng khớp ca #1. Nhưng còn 2 điểm HIGH:
1. Ca **#11 không khớp 100%**: theo mô phỏng, 8/51 sự kiện cũ cho kết quả khác sau migration, và golden test M7 đã viết sẵn sẽ báo đỏ.
2. Các ca #1, #10 (DDL thật) và #11 **chưa có golden test nào chạy thật**. Runbook §3.5 bước 1 (chạy thử trên `paper_tension_test`) chưa làm được.

## 1. Số liệu — bảng đối chiếu (plan §7, các ca của GĐ1)

| # | Kỳ vọng | Code tính ra / bằng chứng | Khớp? |
|---|---|---|---|
| 1 | `samples2` SC = N, bỏ 0 dòng | Mô phỏng nguyên câu SELECT ở bước 4 của `feat002_up.sql` trên dữ liệu thật lúc kiểm toán: N = 8 030 mẫu thật → 8 030 dòng, **8 030 mốc ts khác nhau** (không trùng khóa chính), 0 dòng tràn sang giây sau | Khớp (mô phỏng) |
| 1 | `ts_est=1` = số dòng trong các giây trùng | 533 = 533 (184 giây trùng, nhiều nhất 11 dòng/giây; ≤ 1000 nên `DIV` không cho trùng ms). Plan ghi "khoảng 447" là số lúc 21:10, số liệu vẫn đang tăng; `feat002_check.sql` so động nên đúng | Khớp |
| 1 | `splice_samples` = số mẫu dày thật | 577 mẫu `is_burst=1`. Mỗi `ts_ms` là duy nhất nên phép JOIN ở bước 5 ra đúng 577 dòng | Khớp (suy luận + mô phỏng) |
| 1 | `samples_legacy_sc` giữ nguyên | Chỉ `RENAME`, không xoá dòng nào (hiện có 26 813 dòng, gồm cả mô phỏng) | Khớp |
| 1 | `events` giữ nguyên, `machine='SC'` | `ADD COLUMN ... DEFAULT 'SC'` rồi `DROP DEFAULT`. Hiện có 51 dòng (plan ghi 49; số này đang tăng), không có ts nào có phần ms | Khớp |
| 1 | Strict mode: `ROUND(float)` → SMALLINT (UNSIGNED) | Đã quét toàn bộ mẫu thật: mọi giá trị đều nguyên (`x<>ROUND(x)` = 0) và nằm trong khoảng của cột. Có dấu: dancer −/1101..3121, p_out −3085..3440, pid_out −2200..2924, out_vl −205..1997. Không dấu: speed_raw tối đa 6591, **brake_a tối đa 65 370** (vẫn ≤ 65 535). Không có NULL ở cột analog. Bit NULL (3 877 dòng cũ) → COALESCE thành 0 | Khớp (không lỗi strict) |
| 5 | Mẫu dày từ t0−10 s tới t0+40 s, khoảng 400 dòng, ts khác nhau | C2/C3: 10:00:50.000 → 10:01:40.000, 401 mẫu, không trùng, cách nhau 125 ms | Khớp |
| 6 | Hai lần nối cách 13 s: một khoảng liền t0−10…t0+53 | C5: 2 sự kiện, 505 mẫu, khe lớn nhất 0,125 s, không trùng | Khớp |
| 7 | X10 nháy 1 vòng: 1 sự kiện + khoảng mẫu dày | C6: 1 sự kiện, 401 mẫu dày | Khớp |
| 8 | MB mất mạng: 4 máy kia ≥ 95 % vòng ≤ 125 ms; MB không ghi | D1/D2: GM 48, SB 49, SC 49, MC 49 vòng/6 s, đều 100 %. MB không đưa dòng nào, `connected=False`. Dùng thiết bị giả `fail=True`, chưa thử `ModbusDevice` thật trỏ tới host không tồn tại | Khớp (giả lập) |
| 9 | Mất DB rồi có lại: 0 mẫu mất, không trùng | E2/E3: 53 dòng vào JSONL rồi đẩy lên đủ 53 dòng. **`write()` bị thay bằng lambda**, nên phần INSERT IGNORE và lọc trùng sự kiện trên DB thật chưa được thử (M9, M10 chưa chạy) | Khớp một phần |
| 10 | Phân vùng: tắt 10 ngày; hạn 60 ngày / 1 năm | B1–B4: hàm thuần `plan_changes` đúng. Tôi tính tay: hôm nay 10/02/2027 → mốc cắt 12/12/2026 → xoá p20261208..p20261211, giữ đủ 60 ngày. Hôm nay 15/01/2028 → mốc cắt 15/01/2027 → xoá p202612. `REORGANIZE pmax` và `DROP PARTITION` trên DB thật (M11, M12) **chưa chạy** | Khớp phần logic, DDL chưa thử |
| 11 | Cửa sổ sự kiện cũ (−10…+15 s, kiểm tra 30 s) giống hệt trước migration | Xem bảng chi tiết dưới đây: **8/51 sự kiện khác** | **KHÔNG khớp** |

### Chi tiết #11: cùng code API mới, chạy trên dữ liệu cũ nguyên trạng và trên dữ liệu sau migration (mô phỏng)

Đã chạy đủ 51 sự kiện. Kết luận 30 s (`verdict`), `summary` và `min_dancer_pos` giống nhau ở **51/51**. Các sự kiện khác nhau:

| Sự kiện | Số mẫu cũ → mới | speed_at_30s | Bất thường |
|---|---|---|---|
| #17, #44, #45, #46, #47, #50, #51 | 23→22, 33→32, 32→31, 31→30, 31→30, 32→31, 29→28 | giống | giống |
| #49 | 30→30 | **206 → 210** | `brake_sat_A` xuất hiện **2 lần → 1 lần** (mốc 52.000/54.000 thành 52.500/54.500) |

Nguyên nhân: các mẫu trong một giây trùng được rải ra .000/.500… Vì vậy mẫu thứ hai của giây t+15 thành t+15,5 > `end` và bị loại (`api.py:497-498`). Mẫu ở giây t+30 thành t+30,5 > `horizon` (`api.py:429-431`), nên `speed30` lấy mẫu .000 thay cho mẫu cuối giây.

Đối chiếu bản chụp `baseline_window_44..47.json`: số mẫu cũ 33/32/31/31, mới 32/31/30/30. **M7 trong `feat002_migration_test.py` (so `count` và `vals`) sẽ ĐỎ cả 4 sự kiện.** Còn M8 (0 bất thường) sẽ đạt với luật hiện tại, vì bản chụp anomalies được lấy từ backend đang chạy với bộ luật cũ (4–6 bất thường).

## 2. Golden test

- `PYTHONIOENCODING=utf-8 PYTHONPATH=backend .venv/Scripts/python.exe .../feat002_gd1_test.py` → **23/23 PASS, exit 0**. Phần F (DB) bị SKIP. Lưu ý: nếu thiếu `PYTHONIOENCODING=utf-8` thì script dừng ngay ở A1 với `UnicodeEncodeError` (console cp1252), vì vậy lệnh trong đề bài và trong docstring của script cần thêm biến này.
- `compileall` OK, `node --check app.js` OK.
- **Chưa chạy:** `feat002_migration_test.py` (M0–M13), tức các ca #1, #10 (DDL), #11, #9 trên DB thật, và `feat002_down.sql`.

## 3. Dữ liệu cũ & migration (đọc SQL bằng mắt, MariaDB 10.4.32)

- Cú pháp: `ROW_NUMBER()/COUNT() OVER (PARTITION BY ts)` trong bảng dẫn xuất của `INSERT…SELECT` chạy được trên 10.4. Tôi đã chạy nguyên biểu thức `x.ts + INTERVAL ((x.rn - 1) * 1000 DIV x.cnt) * 1000 MICROSECOND` dưới dạng SELECT: kết quả là DATETIME(6) với µs = bội số của 1000, đưa vào DATETIME(3) không mất gì. `bits` ≤ 31 vừa TINYINT UNSIGNED. `x.cnt > 1` → 0/1.
- `CREATE TABLE … LIKE` một bảng phân vùng, rồi `REMOVE PARTITIONING`, rồi `PARTITION BY RANGE COLUMNS`: hợp lệ trên MariaDB 10.4 (LIKE chép cả phân vùng). Bước REMOVE thừa nhưng vô hại. Chưa chạy thật.
- Không có giao dịch cho DDL: chạy lại `up` khi đã lên thì dừng ngay ở lệnh 1 (`samples2` đã tồn tại), chưa đổi gì nên an toàn. Nếu lỗi giữa bước 3 và 6, `samples` đã đổi tên trong khi `events` chưa có `machine`. Khi đó chạy `down` sẽ dừng ở `DELETE … machine` (cột chưa có), nhưng lúc đó `samples` đã được đổi tên lại nên trạng thái vẫn đúng. Xem L4.
- Không sửa migration nào đã chạy trước đây (dự án chưa có migration cũ). Bảng cũ chỉ đổi tên, không xoá. Bộ đệm `data/buffer.json` (đang rỗng) được đổi tên `.migrated-feat002` sau khi chuyển. Việc này là ghi vào vùng cấm (đổi tên), nằm trong phạm vi anh cho phép ở §9.2 ("đọc chuyển đổi"), cần anh xác nhận.
- `down` xoá vĩnh viễn `samples2`, `splice_samples` và sự kiện của 4 máy mới. Điều này đã ghi rõ ở đầu file và trong README.

## 4. Cách ly 5 máy (phân quyền & cách ly dữ liệu)

Không thấy lẫn dữ liệu giữa các máy:
- Mỗi máy có `ModbusDevice` và `MachineCollector` riêng, ngưỡng là dict riêng (`tags.py:151`).
- Mọi dòng s1/s2/ev đều mang mã máy (`machine.py:326,336,341`).
- API lọc theo `machine` ở `_db_rows`, `/stats`, `_events_data_flags`, `_last_manual_event`, `_load_event`→`_window_rows(event.machine)` và `_thr(event.machine)`.
- Bộ đệm lọc `m == machine`. Id âm của sự kiện trong bộ đệm dùng một bộ đếm chung, nên không trùng giữa các máy.
- Chặn bấm trùng 10 s tính theo từng máy.

Không có đăng nhập (đúng với PROJECT.md).

## 5. Đồng thời & bất biến

- 5 luồng đọc chỉ gọi `put_nowait`. Hàng đợi đầy thì ghi thẳng ra spool (`writer.py:44-50`), không chặn luồng đọc lâu.
- `write()` ghi một giao dịch cho mỗi lô. Lỗi giữa lô → cả lô sang spool → đẩy lại bằng INSERT IGNORE và lọc trùng sự kiện theo (máy, ts, loại). Mốc ts trên DB và trong spool đều bị cắt về ms, nên so bằng (=) vẫn đúng.
- Khi đẩy lại, file được đổi tên dưới khoá và đọc ngoài khoá. Dữ liệu mới vẫn vào `spool.jsonl`. Nếu backend dừng giữa chừng thì lần sau đẩy lại từ đầu, không mất và không trùng.
- `POST /events`: khoá `_event_lock` gộp bước kiểm tra trùng và bước ghi.
- Phân vùng: thêm trước rồi mới xoá; luôn có `pmax`; `lock_wait_timeout=5`; lỗi thì 10 phút sau thử lại.
- Đồng hồ lùi: mẫu thường đặt nhịp bằng `monotonic`; PK trùng thì bị IGNORE. Mẫu dày bỏ các dòng có ts ≤ mốc đã ghi cho tới khi đồng hồ vượt qua (L6).
- Tắt backend: `Hub.stop` dừng máy trước, writer ghi nốt lô cuối.

## Findings

### HIGH
- **H1 — #11 không khớp bảng đối chiếu; golden test M7 sẽ đỏ.** `backend/app/api.py:497-498` (`shown = r["ts"] <= end`) và `api.py:429-431` (`horizon`, `speed30`), kết hợp với `feat002_up.sql:64` (rải ms). Kết quả: 7 cửa sổ thiếu 1 mẫu ở mốc +15 s; #49 có `speed_at_30s` 206→210 và `brake_sat_A` 2→1. Cách sửa, chọn 1:
  - (a) Với dòng `ts_est=1`, so mốc bằng giây đã cắt (`r["ts"].replace(microsecond=0)`) trong `_split` và `_post_check` (end, horizon, in30). Cách này trả lại đúng ngữ nghĩa cũ cho dữ liệu cũ; sau đó chạy lại mô phỏng 51/51.
  - (b) Anh Dũng chấp nhận sai khác do mốc ms ước lượng (§9.4), sửa kỳ vọng #11 trong §7 (verdict/summary giống 51/51, số mẫu có thể −1 ở biên, nêu rõ #49), và sửa M7 cho khớp.
- **H2 — Chưa có golden test chạy thật cho #1, #10 (DDL) và #11; migration chưa từng chạy trên DB thử.** Liên quan `test_logs/feat002_migration_test.py` và runbook plan §3.5 bước 1. Cách sửa: anh Dũng cấp quyền `paper_tension_test.*` cho `song2_user` (hoặc chạy bằng root), chạy `feat002_migration_test.py` và lưu log vào `test_logs/`. Phải đạt M0–M13 (riêng M7 sửa theo H1) rồi mới qua cổng COMMIT. Phần mô phỏng chỉ đọc của tôi đã khớp phần dữ liệu ca #1 nhưng không thay được việc chạy DDL thật.

### MEDIUM
- **M1 — Runbook trong README bị hỏng ký tự điều khiển.** `README.md:144,146,148`: các chuỗi `\b`, `\r`, `\f` đã bị biến thành backspace/CR/form-feed (`C:\laragon^Hin\…`, `backend\migrations^Mun.py`, `…^Leat002_up.sql`). Anh dán vào PowerShell sẽ chạy sai lệnh. Cách sửa: viết lại đường dẫn bằng dấu `\` thật (soạn file không qua chuỗi có escape) và kiểm tra lại bằng `cat -A`.
- **M2 — Khởi động khi spool lớn có thể ngốn rất nhiều RAM.** `backend/app/buffer.py:57-62`: nạp **mọi** dòng của `spool.replaying.jsonl` và `spool.jsonl` vào deque `recent` rồi mới cắt về 2 giờ. Mất DB 1 ngày ≈ 0,5 triệu dict, khoảng vài trăm MB, ngay lúc khởi động. Cách sửa: đếm `pending` khi đọc, chỉ `_remember` các dòng có `ts ≥ now − hours` (hoặc giữ deque có `maxlen`).

### LOW
- **L1** — `partitions.py:454`: `SET SESSION lock_wait_timeout = 5` còn dính lại trên kết nối trong pool, sau đó luồng ghi hoặc API có thể nhận đúng kết nối này. Cách sửa: dùng `engine.connect().execution_options(...)` với kết nối riêng (`engine.raw_connection()` rồi đóng), hoặc đặt lại giá trị cũ trong `finally`.
- **L2** — `api.py:70-75`: `POST /events` với mã máy sai trả 404, trong khi plan §5 ghi 422. Sửa trả 422 hoặc sửa plan.
- **L3** — `api.py:140`: `except Exception` nuốt cả lỗi lập trình rồi chuyển sang bộ đệm, nên API trả cửa sổ rỗng / "no_real_data" mà không báo gì. Cách sửa: chỉ bắt `sqlalchemy.exc.OperationalError/DBAPIError` và ghi log lỗi khác.
- **L4** — `feat002_down.sql:8`: không chạy được khi `up` dừng giữa chừng (cột `machine` chưa có). Ghi chú cách xử lý trong README, hoặc tách `down` theo bước.
- **L5** — `machine.py:324`: `_last_save = mono` làm nhịp lệch dồn lại. Với nhịp vòng 125 ms, mẫu thường thỉnh thoảng cách nhau 1,125 s (ít hơn 1 mẫu/giây một chút). Cách sửa: `self._last_save = max(self._last_save + save_period, mono - save_period)`.
- **L6** — `machine.py:335`: đồng hồ lùi Δ trong lúc đang ghi dày thì mất Δ giây mẫu dày. Chấp nhận được, nên ghi chú.
- **L7** — `buffer.py:319-322`: dòng hỏng bị bỏ qua không được trừ khỏi `pending`, nên `pending` > 0 mãi và `/health` báo sai số dòng chờ.
- **L8** — `db.py:118`: cài mới (DB trống) thì không có đường nào tạo `events`, và `feat002_up.sql` lại giả định đã có `samples`/`events`. Nên ghi vào README hoặc thêm script tạo mới.
- **L9 (INFO, có từ trước)** — `brake_a` khai `uint16` và dữ liệu thật có 65 331 / 65 370 (có lẽ là −205 / −166 theo int16), làm luật `brake_sat_A` báo bão hoà giả (≥ 8000), như ở sự kiện #49. Cột mới là SMALLINT UNSIGNED nên kiểu này sẽ bị "đóng cứng". Cần anh/kỹ sư PLC xác nhận trước GĐ4. Nếu đổi sang int16 thì phải đổi kiểu cột.
- **L10** — `backend/frontend/app.js:622`: chữ "Ghi dày 500 ms/mẫu (30 s sau X10)" đã cũ (nay là 125 ms, −10…+40 s). Sửa ở GĐ2.
- **L11** — `feat002_gd1_test.py` docstring và lệnh trong đề bài thiếu `PYTHONIOENCODING=utf-8`, nên script không chạy được trên console Windows mặc định.

Không có lệnh ghi Modbus (`write_*`) nào trong `backend/app`. Mẫu mô phỏng không lọt vào `samples2` (`WHERE ok=1 AND sim=0`; bộ đệm cũ bỏ `sim`).

VERDICT: CHANGES_REQUESTED
