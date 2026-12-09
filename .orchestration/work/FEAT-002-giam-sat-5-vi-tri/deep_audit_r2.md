# Kiểm toán chuyên sâu L2 — FEAT-002 GĐ1 — vòng 2 (deep_audit r2)

- Phạm vi: `git diff 4508cd3 -- backend config .env.example README.md` + `backend/app/{machine,writer,partitions}.py` + `backend/migrations/*`. Đối chiếu plan §7 các ca GĐ1: #1, #5–#11.
- Ngày 2026-12-08 (22:20–22:40), subagent kiểm toán, chỉ đọc mã nguồn. Không đọc/ghi PLC thật, không ghi vào DB thật `paper_tension` (chỉ SELECT trong phiên `START TRANSACTION READ ONLY`), không đụng backend cổng 8000 (PID 110780, chạy từ 20:08).
- Trước/sau: md5 của mọi file trong phạm vi (gồm plan, deep_audit.md và 2 script test) **không đổi**; `git status --porcelain` không đổi. Có một tác dụng phụ đúng như thiết kế của script được phép chạy: `feat002_migration_test.py` ghi lại `test_logs/feat002_up_on_test.log` và `feat002_down_on_test.log`. Mọi script kiểm thử thêm của tôi nằm trong scratchpad, không nằm trong repo. DB thử `paper_tension_test` sau cùng ở trạng thái "down" (`samples`, `events`), giống trạng thái mà script để lại.

## Kết luận

**APPROVED.** Cả hai finding HIGH của vòng 1 đã được xử lý và có bằng chứng chạy thật. Bảng đối chiếu các ca GĐ1 khớp 100%, kể cả hai ca tôi tự chạy lại đầu-cuối (#8 với `ModbusDevice` thật trỏ tới host không tồn tại, #9 với DB thử thật). Không còn CRITICAL hoặc HIGH. Còn lại 1 MEDIUM về quy trình (chưa có `review_report.md`) và vài LOW, không chặn bàn giao.

## 0. Xác minh các finding của vòng 1

| Finding r1 | Trạng thái | Bằng chứng |
|---|---|---|
| H1: ca #11 lệch 8/51 sự kiện | **Đã sửa** | `models.py:274-277`: với dòng `ts_est=1`, phân tích dùng mốc giây gốc (`ts`), còn mốc ms chỉ để hiển thị (`ts_disp`). `api.py:126-144`: `_merge` bỏ trùng theo `ts_disp`, sắp theo `(ts, ts_disp)` (đúng thứ tự id cũ), nạp dư 1 s rồi lọc theo `ts`. M7 so **tuyệt đối** cả 51 sự kiện với bản chụp backend cũ: tôi chạy lại, kết quả **0 lệch** (log bên dưới) |
| H2: chưa chạy migration trên DB thử | **Đã sửa** | `feat002_migration_test.py` r4 17/17; tôi chạy lại ra **17/17 PASS, exit 0** với N = 8 483 |
| M1: README có ký tự điều khiển | Đã sửa | `grep -P '[\x08\x0c]' README.md` → 0; đường dẫn runbook ở `README.md:144-148` đúng dấu `\` |
| M2: spool lớn ngốn RAM lúc khởi động | Đã sửa | `buffer.py:51-58`: đọc file theo dòng, chỉ `_remember` các dòng có `ts ≥ now − hours` |
| L1: `lock_wait_timeout` dính lại trên pool | Đã sửa | `partitions.py:107-111`: trả về giá trị `@@GLOBAL` trong `finally` |
| L2: mã máy sai trả 404 | Đã sửa | `api.py:379-381` trả 422 |
| L3: `except Exception` nuốt lỗi | Đã sửa | `api.py:145,217,246,343,370,403,581` chỉ bắt `SQLAlchemyError`. Riêng nhãn dữ liệu (`api.py:339`) vẫn bắt rộng, nhưng có ghi log và đây là chủ ý |
| L4: down không chạy được khi up dừng giữa chừng | Đã ghi tài liệu | `README.md:151-153` |
| L5: nhịp lưu bị lệch dồn | Đã sửa | `machine.py:153-157`; C4 = 120 mẫu / 120 s |
| L6: đồng hồ lùi trong lúc ghi dày | Chấp nhận, **chưa ghi chú** | `machine.py:165-168` không đổi. Xem L-c |
| L7: `pending` bị kẹt > 0 | Đã sửa | `buffer.py:161-165` đếm lại theo file còn lại |
| L8: cài mới trên DB trống | Đã ghi tài liệu | `README.md:154-155` |
| L9: kiểu `brake_a` (uint16, có 65 370) | Để lại có chủ ý (GĐ4, anh Dũng/kỹ sư PLC) | Đã ghi nhận trong đề bài. Dữ liệu thật vẫn có max 65 370 (≤ 65 535, cột UNSIGNED nhận được) |
| L10: chữ "500 ms" trên giao diện | Để lại có chủ ý (GĐ2) | Đã ghi nhận. `app.js` chỉ đổi phần `MACHINE`/`DEVICE_LABEL` |
| L11: thiếu `PYTHONIOENCODING` | Đã sửa | Cả 2 script gọi `sys.stdout.reconfigure(encoding="utf-8")` |

## 1. Số liệu — bảng đối chiếu (plan §7, GĐ1)

Số liệu thật tại lúc kiểm toán, đo bằng SELECT chỉ đọc trên `paper_tension`, 22:3x: 27 422 dòng, N = 8 639 mẫu thật (backend cũ vẫn ghi thêm), 577 mẫu dày, 533 dòng nằm trong 184 giây trùng (nhiều nhất 11 dòng/giây), 51 sự kiện, không sự kiện nào có phần ms.

| # | Kỳ vọng | Code tính ra (tự tính tay / chạy thật) | Khớp? |
|---|---|---|---|
| 1 | `samples2` SC = N, bỏ 0 dòng | `feat002_up.sql:60-76`, chạy thật trên DB thử: 8 483 → **8 483**. Tự tính trên dữ liệu thật hiện tại: biểu thức rải ms cho **8 639 dòng với 8 639 mốc khác nhau** = N. Phần cộng thêm `(rn−1)·1000 DIV cnt` ms, với cnt ≤ 11, luôn < 1000 ms nên không tràn sang giây sau và không trùng khoá | ✅ |
| 1 | `ts_est=1` = số dòng trong giây trùng (plan ghi khoảng 447 lúc 21:10) | 533 = 533 (M2). 533 dòng này là toàn bộ mẫu dày 500 ms cũ; mẫu mới 3 s/mẫu không tạo thêm giây trùng nào. `feat002_check.sql` so động nên vẫn đúng | ✅ |
| 1 | `splice_samples` = số mẫu dày cũ | 577 = 577 (M3); `ts_ms` là duy nhất nên JOIN không nhân dòng | ✅ |
| 1 | `samples_legacy_sc` giữ nguyên | 27 266 = 27 266 (M4); chỉ `RENAME`, không xoá dòng nào | ✅ |
| 1 | `events` 49 (nay 51) dòng, đều SC, ts có ms | 51/51 SC, `DATETIME_PRECISION=3` (M5) | ✅ |
| 1 | Làm tròn / kiểu / số âm | Mọi giá trị thật đều là số nguyên (`x<>ROUND(x)` = 0). Các cột có dấu: dancer 1101..3121, pid_out −2200..2924, p_out −3085..3440, out_vl min −205. Các cột không dấu: speed_raw ≤ 6 591, brake_a ≤ 65 370. Tất cả nằm trong khoảng của SMALLINT(UNSIGNED), và lệnh migration chạy ở strict mode không báo lỗi | ✅ |
| 5 | Mẫu dày t0−10 … t0+40 s, khoảng 400 dòng, ts khác nhau tới ms | Tính tay: 80 mẫu trước (−10,000 … −0,125 s) + 321 mẫu từ t0 tới t0+40,000 s = **401**. C2/C3 ra 401 mẫu, không trùng, cách nhau 125 ms | ✅ |
| 6 | Hai lần nối cách 13 s → một khoảng liền t0−10 … t0+53 | Tính tay: 63 s × 8 + 1 = **505**. C5 ra 505 mẫu, khe lớn nhất 0,125 s, 2 sự kiện. `_put_splice` bỏ mẫu có `ts ≤ _splice_saved` nên không ghi trùng | ✅ |
| 7 | X10 nháy 1 vòng → 1 sự kiện + 1 khoảng mẫu dày | C6: 1 sự kiện, 401 mẫu dày | ✅ |
| 8 | MB mất mạng: 4 máy kia ≥ 95 % vòng ≤ 125 ms; MB không ghi | D1/D2 (thiết bị giả): 100 %. **Tôi chạy thêm với `ModbusDevice` thật** trỏ tới 192.0.2.1 (TEST-NET, không có thiết bị) trong 10 s: GM/SB/SC/MC mỗi máy 81 vòng (8,1 Hz), p95 76 ms, 100 % vòng ≤ 125 ms. MB: 0 dòng, `connected=False`, `TimeoutError` | ✅ |
| 9 | Mất DB rồi có lại: 0 mẫu mất, đẩy đủ, không trùng | E2/E3 (giả) và M9/M10 (DB thật) PASS. **Tôi chạy thêm đầu-cuối trên DB thử**: `DbWriter` thật trỏ cổng sai 12 s rồi trỏ lại đúng, ts có µs lẻ. s1 gửi 59 → DB 59 (59 mốc khác nhau); s2 gửi 471 → DB 471/471; sự kiện 2 → 2; buffered 276 → replayed 276, pending 0; không còn µs lẻ (MariaDB 10.4 cắt về ms, `CAST('…123999' AS DATETIME(3))` → .123, khớp với `_enc` cắt ms của spool nên lọc trùng sự kiện bằng `=` vẫn đúng) | ✅ |
| 10 | Tắt 10 ngày: INSERT vào `pmax` rồi tách; có hôm nay + 7; xoá ngày thứ 61; xoá tháng thứ 13 | Tính tay `plan_changes`: hôm nay 25/12 → thêm p20261216 … p20270101 (mốc cuối 02/01 = 25/12 + 8 ngày) → M11 ra đúng 17 phân vùng, mẫu 20/12 trong `pmax` vẫn còn. Hôm nay 10/02/2027 → mốc cắt 12/12/2026 → xoá các phân vùng có mốc trên ≤ 12/12, tức p20261208..p20261211 → M12 đúng, dữ liệu giữ đủ 60 ngày. Bảng nối: hôm nay 15/01/2028 → mốc cắt 15/01/2027 → xoá p202612 (B4). DDL `DROP` trên bảng nối chỉ thử bằng hàm thuần, nhưng dùng cùng đường code với bảng `samples2` đã chạy thật | ✅ |
| 11 | Sự kiện cũ: đủ mẫu −10…+15 s, kiểm tra 30 s giống hệt trước migration | M7 (tôi chạy lại): **51/51 giống hệt** (count, giá trị theo thứ tự, `post_check`, `summary`), mốc hiển thị không trùng; M8 #44–#47 có 0 bất thường. Lưu ý: 34/51 bản chụp là `no_real_data` (thời kỳ mô phỏng), nên phần có ý nghĩa là **17 sự kiện có số thật** và cả 17 đều khớp. M7 bỏ `dancer_hit_min` khi so: tôi đã kiểm, chỗ khác nằm ở luật trong `analysis.py` của commit 4508cd3 (backend 8000 chạy từ 20:08, trước commit đó), còn `analysis.py` không nằm trong diff. Đầu vào của luật (`real`) giống hệt nhau nên không có hồi quy | ✅ |

Chia 0: `/stats` có `drained_ratio` và `splice_success_ratio`, cả hai đều chặn mẫu bằng 0 (`api.py:258,260`). Ranh giới ngày/tháng: tên phân vùng lấy theo mốc dưới, bước tháng tính bằng `year*12+month` (`partitions.py:62-67`), không lỗi khi qua tháng 12 → 1. Frontend không tính số mới (diff `app.js` chỉ có 3 dòng).

## 2. Golden test (chạy thật trong lượt này)

- `PYTHONPATH=backend .venv/Scripts/python.exe …/feat002_gd1_test.py` → **23/23 PASS, exit 0** (phần F được SKIP vì đã có script migration).
- `PYTHONPATH=backend .venv/Scripts/python.exe …/feat002_migration_test.py` → **17/17 PASS, exit 0** (M0–M13; N = 8 483, ts_est 533, splice 577, legacy 27 266, events 51; M7 51 sự kiện, 0 lệch; M13 down trả về đúng `samples`/`events`, samples = 27 266).
- Thêm (script ở scratchpad, không nằm trong repo): #8 với `ModbusDevice` thật trỏ tới host không tồn tại (PASS) và #9 đầu-cuối trên DB thử (PASS), số liệu ở bảng trên.
- Thiếu nhỏ: ca #10 chưa có test DDL `DROP PARTITION` thật cho `splice_samples` (tháng thứ 13). Phần logic đã có B4, và lệnh DDL dùng chung đường code với M12 (xem L-e).

## 3. Dữ liệu cũ & migration

- `up` không xoá gì: bảng cũ chỉ đổi tên, mẫu mô phỏng ở lại `samples_legacy_sc`, `samples2` chỉ nhận `ok=1 AND sim=0`. Chạy `up` lần hai dừng ngay ở `CREATE TABLE samples2` và chưa đổi gì. Chạy `down` lần hai dừng ở `RENAME` và cũng không hỏng gì. Dự án chưa có migration cũ nên không có migration đã chạy nào bị sửa.
- `down` xoá vĩnh viễn dữ liệu ghi sau khi lên. Điều này đã ghi rõ trong file và README.
- Bộ đệm cũ `data/buffer.json` hiện rỗng (`samples` 0, `events` 0), nên lúc chuyển đổi không có nguy cơ hai mẫu trùng giây bị `INSERT IGNORE` bỏ mất.
- Dữ liệu cũ trong `samples2` đều nằm ở phân vùng `p20261208`, vì phân vùng này không có mốc dưới. Phân vùng đó sẽ bị xoá cùng hạn 60 ngày (khoảng 07/02/2027). Mẫu gốc vẫn còn ở `samples_legacy_sc`, mẫu dày cũ còn ở `splice_samples` 1 năm. Cách làm này đúng chính sách anh Dũng đã chốt.

## 4. Phân quyền & cách ly 5 máy

- Không có đăng nhập (đúng PROJECT.md).
- Cách ly giữa 5 máy được giữ đúng: mỗi máy có `ModbusDevice`, `MachineCollector`, ring và ngưỡng riêng (dict sao chép riêng, `tags.py`). Mọi dòng s1/s2/ev đều mang mã máy. Mọi truy vấn API lọc theo `machine`: `_db_rows`, `/stats`, `_events_data_flags`, `_last_manual_event`, `_window_rows(event.machine)`, `_thr(event.machine)`, và bộ đệm lọc theo `m == machine`. POST kiểm tra mã máy (sai → 422) và chuẩn hoá chữ hoa. Chặn bấm trùng tính theo từng máy.
- Phép thử #8 thật cho thấy một máy treo không làm chậm 4 máy còn lại.

## 5. Đồng thời & bất biến

- 5 luồng đọc chỉ gọi `put_nowait`. Hàng đợi đầy thì ghi thẳng ra spool, chỉ khoá trong lúc append file.
- Luồng ghi ghi mỗi lô trong một giao dịch. Lỗi giữa lô thì cả lô sang spool, đẩy lại bằng `INSERT IGNORE` cộng lọc trùng sự kiện. Đã kiểm thật ở #9.
- Commit thành công nhưng client mất kết nối trước khi nhận OK: khi đẩy lại, mẫu bị IGNORE và sự kiện bị lọc trùng, nên vẫn đúng.
- Tắt backend giữa lúc đẩy lại: file `replaying` vẫn còn, lần sau đẩy lại từ đầu, không mất và không trùng. Dòng ghi dở bị bỏ và có log; `pending` được đếm lại.
- `POST /events` dùng `_event_lock`, nên kiểm tra trùng và ghi là một bước (uvicorn 1 worker).
- Phân vùng: thêm trước, xoá sau, luôn có `pmax`, `lock_wait_timeout=5` và trả lại giá trị cũ. Lỗi thì 10 phút sau thử lại.
- Đồng hồ lùi: s1 trùng PK thì bị IGNORE; s2 bị chặn bởi `_splice_saved`; phân vùng dùng `date.today()`.
- Thứ tự dừng: máy → phân vùng → luồng ghi ghi nốt lô cuối. Nhánh này không có duyệt/chốt/hủy duyệt.

## Findings

### CRITICAL / HIGH
Không có.

### MEDIUM
- **M-a — Quy trình: chưa có `review_report.md` (kiểm toán code thường).** Đề bài ghi deep audit chạy SAU khi kiểm toán thường đã APPROVED, nhưng thư mục hồ sơ không có `review_report.md` và `state.json` vẫn là `IN_DEVELOPMENT`. Cách sửa: Claude chạy lượt `code_audit` (hoặc ghi rõ trong `history.md` rằng anh Dũng cho bỏ qua), cập nhật `state.json`, rồi mới tới Cổng COMMIT. Đây không phải lỗi mã nguồn.

### LOW
- **L-a — Runbook sao lưu nên dùng `--result-file`.** `README.md:144` dùng `… > backup_feat002.sql` trong PowerShell. Khi đó mã hoá của file phụ thuộc phiên bản PowerShell và cấu hình console: Windows PowerShell 5.1 mặc định ghi UTF-16, hoặc UTF-8 có BOM như ở môi trường này. Chữ tiếng Việt trong `events.note` có thể bị đổi mã, và `mysql` có thể không nạp lại được file. Cách sửa: `mysqldump.exe … --result-file=backup_feat002.sql paper_tension samples events`, và thêm một dòng hướng dẫn khôi phục. Bản lưu này chỉ là lớp an toàn thứ hai, vì `up` không xoá dữ liệu.
- **L-b — Nhãn "không dữ liệu" sai cho sự kiện nối sau 60 ngày.** `api.py:303-319`: `_events_data_flags` chỉ xem `samples2` (giữ 60 ngày), trong khi `splice_samples` giữ mẫu dày quanh lần nối 1 năm. Sau 60 ngày, danh sách sự kiện gắn thẻ "không dữ liệu", dù cửa sổ vẫn xem được. Cách sửa: đếm thêm `splice_samples` trong cùng khoảng (`UNION ALL` hoặc `OR EXISTS`), hoặc để GĐ4 lấy nhãn từ `splice_checks`.
- **L-c — Chưa ghi chú hành vi đồng hồ lùi trong lúc ghi dày (L6 r1).** `machine.py:165-168`: nếu đồng hồ lùi Δ giây giữa lúc ghi dày thì mất Δ giây mẫu dày. Cách sửa: thêm 1 dòng chú thích hoặc ghi vào README, mục "Đồng hồ (NTP)".
- **L-d — `_thr()` trả `{}` cho mã máy không còn trong `tags.json`.** `api.py:81-85`. Nếu sau này tắt hoặc xoá một máy (`enabled:false`) mà vẫn mở sự kiện cũ của máy đó, `detect_anomalies` sẽ gặp `KeyError` ở `analysis.py:240` và API trả 500. Cách sửa: dùng ngưỡng mặc định thay thế, ví dụ `collector.cfg.thresholds` hoặc `DEFAULT_THRESHOLDS`.
- **L-e — Golden test #10 chưa chạy DDL xoá phân vùng của `splice_samples`.** Trong `feat002_migration_test.py`, M12 chỉ kiểm `samples2`. Cách sửa: thêm `maintain(..., today=date(2028,1,15))` và kiểm `p202612` không còn.
- **L-f (INFO) — Đẩy lại spool rất lớn chạy liền một mạch trong luồng ghi** (`writer.py:317-342`). Sau khi mất DB nhiều ngày, lô mới phải chờ cho tới khi đẩy xong. Hàng đợi 20 000 dòng chịu được vài phút, đầy thì đổ ra spool, nên không mất dữ liệu. Có thể chia nhỏ mỗi lượt (ví dụ ≤ 50 000 dòng) ở GĐ sau.

Không có lệnh ghi Modbus (`write_*`) nào trong `backend/app`. Mẫu mô phỏng không lọt vào bảng mới.

VERDICT: APPROVED
