# Review report — FIX-001-su-kien-va-du-lieu-mo-phong

## Vòng 1 — subagent — 2026-12-08 16:25

**Kết luận:** chức năng đúng plan, 25/25 mục kiểm tra đạt. Có **1 HIGH về hiệu năng**: truy vấn nhãn `data` trong `GET /api/events` quét toàn bộ bảng `samples` cho từng sự kiện (MariaDB 10.4.32). Vì vậy **CHANGES_REQUESTED**.

### Lệnh đã chạy (chỉ đọc)
| Lệnh | Kết quả |
|---|---|
| `.venv\Scripts\python.exe -m compileall -q backend\app` | exit 0 |
| `node --check backend/frontend/app.js` | exit 0 |
| `PYTHONIOENCODING=utf-8 PYTHONPATH=backend .venv/Scripts/python.exe test_logs/check_fix001.py` | `TẤT CẢ ĐẠT: 25 mục`, exit 0 (id 8/9/10/11/12 → `sim_only`, `no_real_data`, 0 điểm) |
| Gọi `api._last_manual_event` trên MySQL thật (chỉ SELECT) | since 15:35:11 → `15:54:47 splice` (bỏ đúng sự kiện "Tự động:"); since 15:55 → `None` |
| `EXPLAIN` của `_EVENTS_DATA_SQL` (chỉ đọc) | `DEPENDENT SUBQUERY s type=ALL rows≈19 765` (có `possible_keys=ix_samples_ts` nhưng không dùng, kể cả khi `FORCE INDEX`); 37 sự kiện mất **882 ms** |
| Phương án thay thế: UNION ALL, mỗi sự kiện một khoảng hằng (chỉ đọc) | `type=range key=ix_samples_ts rows≈99`; 37 sự kiện mất **37 ms**, kết quả giống hệt |
| `GET /api/health` (backend CŨ đang chạy) | db=true, plc connected=true |
| `git status --porcelain` + md5 6 file trước/sau | không đổi |

### Bảng chuẩn kiểm toán
| Hạng mục | PASS/FAIL | file:dòng |
|---|---|---|
| Chỉ đọc PLC, không có `write_*` Modbus | PASS | `backend/app/modbus_client.py` (chỉ `read_holding_registers`/`read_*`); grep `write_` trong `backend/app` chỉ ra `buffer.py:72` (`Path.write_text`, file JSON) |
| Mẫu mô phỏng không được ghi vào DB/bộ đệm | PASS | `backend/app/collector.py:185` (`ok_any and not sim`), `:95-96` (`trigger_burst` bỏ qua sim/ok=0) |
| Mô phỏng không sinh sự kiện nối và không bật ghi dày | PASS | `backend/app/collector.py:167-178` |
| Không sinh sườn lên X10 giả khi PLC kết nối lại | PASS | `backend/app/collector.py:177-178` (`_prev_splice = None`) |
| Xem lực, bất thường và post_check chỉ dùng mẫu thật | PASS | `backend/app/api.py:382`, `:436-441`, `:443-468`, `:549`; `analysis.py:is_real` |
| Số liệu thống kê không lẫn mẫu sim | FAIL (ngoài plan, LOW, xem R1-04) | `backend/app/api.py:157-190` (`/api/stats`) |
| Lỗi PLC/DB không làm chết vòng 20 Hz | PASS | `collector.py:112-115` (try/except quanh `_tick`). Code mới trong `_tick` không thêm điểm ném lỗi. Thời gian chặn khi mất PLC tăng, xem R1-03 |
| Frontend chạy offline, không gọi CDN | PASS | `app.js` không có URL ngoài; `window.confirm` có sẵn trong trình duyệt |
| Đồng thời: `_event_lock` | PASS | `api.py:38`, `:340`. Endpoint là `def` đồng bộ (chạy trong threadpool), nên `threading.Lock` là đúng. Bước kiểm tra trùng và bước ghi nằm trong cùng một khóa |
| Hiệu năng: nhãn data không N+1 | FAIL (HIGH, R1-01) | `api.py:261-274`: 1 round-trip, nhưng mỗi sự kiện vẫn quét toàn bảng |
| Tương thích MySQL: `INTERVAL :w SECOND` và `IN :ids` expanding | PASS | `api.py:261-274`; đã chạy thật trên MariaDB 10.4.32, kết quả đúng |
| XSS frontend | PASS | `app.js:23` `esc()`. Note được escape ở `:359`, `:393`, `:495`, `:538`. `detail` hiển thị bằng `textContent` (`evMessage`). Các `innerHTML` còn lại chỉ nhận số hoặc chuỗi do server tạo |

### Findings
| ID | Mức | file:dòng | Nguyên nhân | Cách sửa cụ thể |
|---|---|---|---|---|
| R1-01 | HIGH | `backend/app/api.py:261-274`, `:286-294` | Trên MariaDB 10.4, `EXISTS(... WHERE s.ts BETWEEN e.ts - INTERVAL ... AND e.ts + INTERVAL ...)` là subquery phụ thuộc với khoảng biến theo dòng ngoài, nên MariaDB không dùng được `ix_samples_ts` (EXPLAIN: `type=ALL`, kể cả `FORCE INDEX`). Chi phí là 2 × số sự kiện × số dòng `samples`. Hiện 19,7k mẫu đã mất 882 ms. Mỗi ngày thêm khoảng 86k mẫu, nên sau một tháng (khoảng 2,6M dòng) mỗi lần gọi với 50 sự kiện phải quét khoảng 260M dòng. Dashboard gọi `refreshEvents` 15 s/lần trên mỗi trình duyệt (`app.js:610`) và tab Bất thường cũng gọi. Như vậy MySQL mà collector đang ghi sẽ bị đè tải, endpoint chậm dần đến timeout | Mỗi sự kiện dùng một khoảng **hằng** để MariaDB dùng index range. Ví dụ: dựng `UNION ALL` gồm `SELECT :id_i AS id, COALESCE(MAX(sim=0 AND ok=1),0) AS has_real, COALESCE(MAX(sim=1),0) AS has_sim FROM samples WHERE ts BETWEEN :a_i AND :b_i`, với `a_i/b_i = e.ts ∓ 2 s` tính trong Python. Vẫn 1 round-trip; đã đo `type=range`, 37 ms cho 37 sự kiện, kết quả trùng khớp. Cách khác: lặp N truy vấn range nhỏ trong cùng session. Sau khi sửa, thêm vào `test_logs` một bước chạy EXPLAIN và assert không có `type=ALL` |
| R1-02 | LOW | `backend/app/api.py:393`, `:410-412` | `covered = after[-1]["ts"] >= horizon`. Nếu dữ liệu thật dừng hẳn trước mốc 30 s (mất PLC giữa chừng, backend dừng), verdict sẽ là `pending` mãi với câu "Chưa đủ 30 s dữ liệu…". Người xem dễ hiểu là đang chờ, trong khi thực tế là thiếu dữ liệu vĩnh viễn | Nếu `datetime.now() > horizon + vài giây` mà vẫn chưa `covered` thì trả verdict `gap` với câu "Thiếu dữ liệu PLC thật sau X s (mất kết nối) — không kết luận được". Chỉ dùng `pending` khi sự kiện còn mới |
| R1-03 | LOW (ngoài scope, thuộc việc L0 modbus) | `backend/app/modbus_client.py:93-99`, `:104-107` | Mỗi lần `connect()` thất bại lại mở thêm một socket thử với `timeout=1.0`, nên thời gian chặn vòng thu thập tăng gấp đôi (khoảng 1 s → 2 s/lần thử). Với `SIMULATE=off`, vòng thử mỗi tick nên chỉ còn khoảng 0,5 Hz. Với `auto`, cứ 5 s dashboard mô phỏng lại khựng khoảng 2 s | Chỉ chẩn đoán khi lỗi đổi hoặc tối đa 1 lần/30 s (lưu `_last_diag_mono`). Hoặc dùng `timeout` ngắn hơn (vd 0,3 s) cho socket thử |
| R1-04 | LOW (ngoài plan) | `backend/app/api.py:157-190` | `/api/stats` vẫn tính avg/max/min và `drained_ratio` trên mọi mẫu, gồm 18 286 dòng `sim=1` hiện có. `splice_success_ratio` cũng đếm các sự kiện "Tự động:" sinh từ mô phỏng. Điều này trái chuẩn kiểm toán số 2 của PROJECT.md. Frontend hiện không gọi `/api/stats` nên mức ảnh hưởng thấp | Thêm `Sample.sim.is_(False), Sample.ok.is_(True)` vào 2 truy vấn `samples` của `stats`. Phần đếm sự kiện: làm việc riêng, hoặc dùng cùng cơ chế nhãn `data` của R1-01 |
| R1-05 | LOW | `backend/frontend/app.js:438` | Lỗi 422 của FastAPI trả `detail` là mảng, nên `evMessage` hiện "[object Object]" | `typeof body.detail === "string" ? body.detail : \`Không ghi được sự kiện (${res.status})\`` |
| R1-06 | LOW | `backend/frontend/app.js:37` | Banner `mixed` chỉ nói về "mẫu mô phỏng". Nếu cửa sổ có mẫu `ok=0, sim=0` thì câu sẽ thành "Có 0 mẫu mô phỏng…". Collector hiện không lưu loại mẫu này nên trên thực tế gần như không xảy ra | Dùng `q.total - q.real` và ghi "mẫu mô phỏng/lỗi" |

**Ghi chú vận hành (không phải lỗi code):** backend cũ đang chạy vẫn sinh sự kiện nối "Tự động:" từ mô phỏng: id 21–37, cứ 90 s một lần đến 16:22:30, tất cả có nhãn `data=sim`. Nó cũng vẫn ghi mẫu `sim=1` vào DB, hiện tổng là 18 286 dòng. Cần khởi động lại backend để code mới có hiệu lực. Việc dọn dữ liệu cũ là việc L2 riêng, như plan mục 3. Riêng `_prev_splice = None` sau khi mất PLC thì nếu PLC kết nối lại đúng lúc X10 đang bằng 1, lần nối đó sẽ không được ghi tự động. Đây là đánh đổi có chủ đích để tránh sườn giả, chấp nhận được.

### Acceptance criteria (`task_spec.json`)
| # | Tiêu chí | Kết quả | Bằng chứng |
|---|---|---|---|
| 1 | Mô phỏng không tạo splice tự động, không bật ghi dày | Đạt | `collector.py:167-178`, `:185`, `:95`; script B1 (4 mục PASS) |
| 2 | Xem lực, bất thường và post_check chỉ dùng mẫu sim=0, ok=1; trả về `data_quality` | Đạt | `api.py:382`, `:436-468`, `:549-561`; script "Cửa sổ trộn" PASS |
| 3 | 3 sự kiện 15:35:10/12/14 cho `sim_only` | Đạt | Tự chạy script: id 8/9/10 có `real=0`, `sim≈510`, `verdict=sim_only` |
| 4 | post_check cho break phân biệt tụt tốc độ và `break_unconfirmed` | Đạt | `api.py:402-416`; script: ok_zero / break_unconfirmed / pending PASS |
| 5 | Chặn bấm tay trùng trong 10 s (409), không chặn sự kiện tự động | Đạt | `api.py:313-361`. Script dùng đường bộ đệm (PASS). Đường SQL đã chạy thật chỉ đọc: bỏ qua đúng note "Tự động:". Note `note` không bị chặn |
| 6 | Danh sách có nhãn mô phỏng / không dữ liệu; Xem lực cảnh báo khi verdict ≠ real | Đạt theo code; chưa kiểm trực quan | `app.js:28-40`, `:392`, `:494`, `:348`, `:535`; script: id 8–12 `data=sim`. Nhãn đúng nhưng hiệu năng chưa đạt (R1-01) |
| 7 | Không ghi Modbus; vòng thu thập không chết khi lỗi | Đạt | grep `write_`; `collector.py:112-115` |

### Phạm vi git
- File đã sửa: 5 file trong `scope_files` cùng `backend/app/modbus_client.py` (việc L0 riêng, được phép). `.orchestration/` là hồ sơ.
- Không có file rác hay file ngoài scope. Không đụng vùng cấm (`.env`, `config/tags.json`, `docs/plc-map.md`, `backend/frontend/vendor/`, `data/buffer.json`).
- Trong lượt kiểm toán này, `git status --porcelain` và md5 6 file trước/sau giống nhau. Mọi thao tác DB chỉ là SELECT/EXPLAIN.

**Tổng:** 0 CRITICAL · 1 HIGH (R1-01) · 0 MEDIUM · 5 LOW.

VERDICT: CHANGES_REQUESTED

## Phản hồi của Coder (Claude) — sau vòng 1 — 2026-12-08 16:45
| ID | Xử lý | Vị trí |
|---|---|---|
| R1-01 | Đã sửa theo đề xuất. `_events_data_query` dựng `UNION ALL`, mỗi sự kiện một khoảng hằng `ts ± 2 s` (tính ở Python), một round-trip. `test_logs/check_fix001.py` chạy EXPLAIN trên **chính truy vấn này**: samples chỉ có `type=range`; `list_events(limit=50)` mất 40 ms | `backend/app/api.py` (`_events_data_query`, `_events_data_flags`, `list_events`) |
| R1-02 | Đã sửa. Thêm verdict `gap` khi đã quá mốc 30 s + `GAP_GRACE_S`=10 s mà vẫn thiếu số thật. `pending` chỉ dùng khi sự kiện còn mới. Có test cho cả 2 trường hợp | `api.py` `_post_check` |
| R1-03 | Đã sửa (việc L0 modbus). Chẩn đoán tối đa 1 lần / 30 s, socket thử dùng timeout 0,3 s. `test_logs/check_modbus_diag.out.txt`: lần đầu 1306 ms, các lần sau 1000 ms | `backend/app/modbus_client.py` |
| R1-04 | Đã sửa phần mẫu. Hai truy vấn `samples` trong `/api/stats` lọc `sim=0, ok=1`. Phần đếm sự kiện để lại, chưa làm (ngoài plan, frontend không dùng) | `api.py` `stats` |
| R1-05 | Đã sửa: `detail` không phải chuỗi thì hiện "Không ghi được sự kiện (mã)" | `app.js` |
| R1-06 | Đã sửa: dùng `total - real`, ghi "mẫu mô phỏng/lỗi" | `app.js` `qualityBanner` |

Ghi chú vận hành: anh Dũng đã chọn khởi động lại ngay lúc 16:25. Backend PID 116688 đang chạy code vòng 1 (chưa có các sửa ở trên), PLC đã kết nối, từ 16:25:13 chỉ ghi mẫu thật.
Kiểm tra: `test_logs/check_fix001.r2.out.txt` — 28/28 đạt; compileall và node --check OK.

## Vòng 2 — subagent — 2026-12-08 16:40

**Kết luận:** R1-01 (HIGH) đã sửa đúng và đã kiểm lại được. Truy vấn nhãn `data` dạng UNION ALL chỉ dùng `range` trên `ix_samples_ts`, kể cả ở trần `limit=500`. Các LOW R1-02…R1-06 đã xử lý. Vòng này không có CRITICAL/HIGH, chỉ còn 5 LOW → **APPROVED**.

### Lệnh đã chạy (chỉ đọc)
| Lệnh | Kết quả |
|---|---|
| `.venv\Scripts\python.exe -m compileall -q backend\app` | exit 0 |
| `node --check backend/frontend/app.js` | exit 0 |
| `PYTHONIOENCODING=utf-8 PYTHONPATH=backend .venv/Scripts/python.exe test_logs/check_fix001.py` | `TẤT CẢ ĐẠT: 28 mục`, exit 0. id 8/9/10/11/12 cho `sim_only` (real=0, sim 501–519), `no_real_data`, 0 điểm. EXPLAIN 50 sự kiện: `['range']`. `list_events(50)` = 56 ms |
| Script dò riêng (scratchpad, chỉ SELECT/EXPLAIN, không ghi gì): `_events_data_query` với **500** mốc giả trải đều trên dải `samples` (MariaDB 10.4.32, 20 494 mẫu) | EXPLAIN 500 dòng, tất cả `samples / range / ix_samples_ts`, không có `type=ALL`. SQL dạng literal dài khoảng 157 KB, dưới `max_allowed_packet` 1 MB. Đối chiếu 42 mốc với truy vấn range đơn lẻ: **0 sai lệch** |
| Thời gian `_events_data_flags` (3 lần, có cache nóng) | 60 sự kiện: 189 / 66 / 62 ms. 500 sự kiện: 906 / 498 / 391 ms. `list_events(limit=500)` thật (39 sự kiện): 132 ms |
| `GET /api/health`, `GET /api/events?limit=60` (backend PID 116688, code vòng 1) | 200. Xem ghi chú vận hành bên dưới |
| `git status --porcelain` + md5 13 file `backend/app/*.py`, `app.js`, `style.css` trước/sau | không đổi |

### Xét phản hồi của Coder sau vòng 1
| ID | Ý kiến vòng 2 | Lý do / bằng chứng |
|---|---|---|
| R1-01 | **Chấp nhận, đóng** | `api.py:262-284` dùng khoảng hằng `ts ± 2 s` tính ở Python và gộp bằng `union_all`, một round-trip. Đã EXPLAIN ở 50 và 500 phần tử: chỉ `range`. Kết quả trùng với truy vấn đơn lẻ |
| R1-02 | **Chấp nhận, đóng** | `api.py:407`, `:424-430`. Sự kiện còn mới → `pending`. Quá `30 + GAP_GRACE_S` giây → `gap`. Script có test cho cả hai |
| R1-03 | **Chấp nhận, đóng** | `modbus_client.py:97-111`. Chẩn đoán tối đa 1 lần / 30 s, socket thử timeout 0,3 s |
| R1-04 | **Chấp nhận một phần** | Phần mẫu đã lọc `sim=0, ok=1` (`api.py:171`, `:176`). Phần đếm sự kiện (`kinds`, `api.py:179`) vẫn tính cả sự kiện "Tự động:" sinh từ mô phỏng (id 11, 12, 21–37). Giữ lại thành R2-03 (LOW). Frontend không gọi `/api/stats` |
| R1-05 | **Chấp nhận, đóng** | `app.js:438` |
| R1-06 | **Chấp nhận, đóng** | `app.js:37` dùng `q.total - q.real`, câu chữ "mô phỏng/lỗi" |

### Bảng chuẩn kiểm toán
| Hạng mục | PASS/FAIL | file:dòng |
|---|---|---|
| Chỉ đọc PLC, không có `write_*` Modbus | PASS | grep `write_` trong `backend/app` chỉ ra `buffer.py:72` (ghi file JSON). `modbus_client.py` chỉ gọi `read_*`. `reset()` (`:86`) chỉ đóng/tạo client; socket chẩn đoán (`:106`) chỉ mở rồi đóng TCP, không gửi khung Modbus |
| Số mô phỏng không lẫn vào phân tích / thống kê | PASS (còn LOW R2-03 ở phần đếm sự kiện của `/api/stats`) | `collector.py:167-178`, `:185`, `:95-96`; `analysis.py:32-48`; `api.py:395-401`, `:455-460`, `:568`, `:171`, `:176` |
| Lỗi PLC/DB không làm chết vòng 20 Hz | PASS | `collector.py:112-115` bọc `_tick` bằng try/except. `modbus_client.read` bắt mọi lỗi, kể cả lỗi trong `_why_no_connect` (OSError). Ghi DB lỗi thì chuyển sang bộ đệm (`collector.py:229-239`) |
| Frontend chạy offline, không gọi CDN | PASS | `app.js` không có URL ngoài. `window.confirm` là API sẵn có |
| Đồng thời (`_event_lock`, luồng collector) | PASS | `api.py:39`, `:354`. Endpoint `def` chạy trong threadpool, bước kiểm tra trùng và bước ghi nằm trong cùng khóa. `collector.live` được gán nguyên khối (`collector.py:194`) nên API đọc không bị dở dang |
| Hiệu năng `GET /api/events` (không N+1, có index) | PASS | `api.py:262-296`: 1 truy vấn, `range`. Ở 500 sự kiện mất khoảng 0,4–0,9 s (R2-02, LOW). Frontend gọi `limit=40/60` (`app.js:384`, `:486`), mất khoảng 60–190 ms |
| Tương thích MariaDB 10.4 (UNION ALL, `IS false/true`, NOT LIKE) | PASS | Đã chạy thật trên 10.4.32 với 500 phần tử UNION. `max_allowed_packet` đủ |
| XSS frontend | PASS | `esc()` ở `app.js:23`, dùng cho note tại `:359`, `:393`, `:495`, `:538`. `dataTag` / `qualityBanner` chỉ nhận enum hoặc số từ server. `evMessage` dùng `textContent`. `post_check.text` do server tự tạo |

### Findings vòng 2
| ID | Mức | file:dòng | Nguyên nhân | Cách sửa cụ thể |
|---|---|---|---|---|
| R2-01 | LOW | `backend/app/api.py:299-322` | `_events_data_flags` nằm trong cùng khối `try` với truy vấn danh sách sự kiện. Nếu riêng truy vấn nhãn lỗi (timeout, mất kết nối giữa chừng), endpoint rơi vào nhánh bộ đệm JSON và trả danh sách của bộ đệm (thường rỗng) thay cho sự kiện MySQL. Người dùng thấy "không có sự kiện", và lỗi DB không được ghi log | Bọc riêng `_events_data_flags` bằng `try/except Exception` và `log.warning(...)`. Khi lỗi thì gán `data = "unknown"` cho mọi sự kiện, vẫn trả sự kiện MySQL. `dataTag` không có nhãn cho "unknown" nên không cần sửa frontend |
| R2-02 | LOW | `backend/app/api.py:299` (`le=500`), `:262-284` | Index range nhưng không phủ cột `sim`/`ok`, nên mỗi phần UNION phải đọc thêm dòng. Ở 500 sự kiện mất 0,4–0,9 s (nay dữ liệu thưa; ghi dày 20 Hz sẽ chậm hơn). Frontend hiện chỉ gọi ≤ 60 | Tùy chọn: hạ `le=500` xuống 200. Hoặc, trong một việc có duyệt DB riêng, thêm index `(ts, sim, ok)` để truy vấn chỉ đọc index. Không bắt buộc cho FIX-001 |
| R2-03 | LOW (còn lại từ R1-04, ngoài plan) | `backend/app/api.py:179-190` | `/api/stats` đếm `kinds` và `splice_success_ratio` trên mọi sự kiện, gồm sự kiện "Tự động:" do backend cũ sinh từ mô phỏng | Việc riêng: loại các sự kiện có nhãn `data != real` (dùng lại `_events_data_flags`), hoặc dọn sự kiện giả bằng việc L2 như plan mục 3 |
| R2-04 | LOW (việc L0 modbus, ngoài scope) | `backend/app/modbus_client.py:97-111` | `_diag` được giữ 30 s. Nếu kết nối chập chờn, câu "mở socket thử thì được" có thể đã cũ tới 30 s mà vẫn được ghép vào mỗi lỗi. Ngoài ra mỗi lần chẩn đoán mở thêm 1 kết nối TCP tới PLC; Fatek giới hạn số kết nối Modbus TCP đồng thời. Socket thử đóng ngay nên rủi ro thấp | Ghi kèm tuổi của chẩn đoán, ví dụ `(… — kiểm lúc hh:mm:ss)`. Theo dõi xem PLC có từ chối kết nối khi có nhiều socket thử hay không |
| R2-05 | LOW | `backend/frontend/style.css:194`, `app.js:409-445` | `.ev-msg` luôn màu `--critical`, và tham số `tone` không có CSS tương ứng. Thông báo "Đã ghi, nhưng lúc này đang mất PLC…" (ghi thành công) vì vậy cũng hiện màu đỏ như lỗi | Thêm `.ev-msg.warn { color: var(--warning); }`, và truyền `tone="error"` cho lỗi 409/không gửi được |

### Acceptance criteria (`task_spec.json`)
| # | Tiêu chí | Kết quả | Bằng chứng |
|---|---|---|---|
| 1 | Chế độ mô phỏng không tạo splice tự động, không bật ghi dày | Đạt | `collector.py:167-178`, `:185`, `:95-96`; script B1: 8 mục PASS |
| 2 | Xem lực / bất thường / post_check chỉ dùng mẫu sim=0, ok=1; trả `data_quality` | Đạt | `api.py:395`, `:455-460`, `:486`, `:568`, `:577-580`; script "Cửa sổ trộn" PASS |
| 3 | 3 sự kiện 15:35:10/12/14 cho `sim_only` | Đạt | Tự chạy script: id 8 (real 0 / sim 509), id 9 (0/519), id 10 (0/508), tất cả `sim_only` |
| 4 | post_check cho break phân biệt tụt tốc độ / `break_unconfirmed` | Đạt | `api.py:416-434`; script: `ok_zero`, `break_unconfirmed`, `pending`, `gap` PASS |
| 5 | POST chặn bấm tay trùng trong 10 s (409), không chặn sự kiện tự động | Đạt | `api.py:327-376`; script B3 PASS (bộ đệm giả). Đường SQL bỏ qua note "Tự động:" đã kiểm thật ở vòng 1 và code không đổi |
| 6 | Danh sách có nhãn mô phỏng / không dữ liệu; Xem lực cảnh báo khi verdict ≠ real | Đạt theo code; chưa kiểm trực quan | `app.js:28-40`, `:346`, `:392`, `:494`, `:535`; `list_events(500)` thật: 31 `sim` / 7 `real` / 1 `none`. Hiệu năng nay đạt |
| 7 | Không ghi Modbus; vòng thu thập không chết khi lỗi | Đạt | grep `write_`; `collector.py:112-115` |

### Phạm vi git
- `git status --porcelain`: đã sửa 5 file trong `scope_files` cùng `backend/app/modbus_client.py` (việc L0 riêng, được phép). Còn `?? .orchestration/` là hồ sơ.
- Không có file rác hay file ngoài scope. Không đụng vùng cấm (`.env`, `config/tags.json`, `docs/plc-map.md`, `backend/frontend/vendor/`, `data/buffer.json`).
- Lượt này không sửa file mã nguồn nào: md5 trước/sau giống nhau. DB chỉ có SELECT/EXPLAIN. Không POST tới API.

**Ghi chú vận hành (không phải lỗi code FIX-001):** lúc 16:38, backend PID 116688 (code vòng 1) báo `plc.connected=false` từ `last_ok 2026-12-08T16:29:53`, kèm lỗi "không mở được 192.168.111.13:502 (mở socket thử thì được — lỗi nằm trong client pymodbus)". Không thấy kết nối TCP nào tới cổng 502. `samples` dừng ở 16:29:53, nghĩa là khoảng 8 phút không có số thật. Backend vẫn trả mô phỏng trên dashboard, đúng thiết kế, và không ghi số giả vào DB. Nên báo anh Dũng. Khởi động lại bằng code mới (có `reset()` tạo client mới) rồi theo dõi xem kết nối có hồi lại không.

**Tổng:** 0 CRITICAL · 0 HIGH · 0 MEDIUM · 5 LOW (R2-01…R2-05).

VERDICT: APPROVED

## Phản hồi của Coder (Claude) — sau vòng 2 — 2026-12-08 17:00
- R2-01: đã sửa (bọc riêng `_events_data_flags`, lỗi thì `data="unknown"` + log.warning). R2-05: đã sửa (`.ev-msg.warn`, lỗi truyền `tone="error"`). R2-02, R2-03: để lại (LOW, ngoài plan). R2-04: không còn áp dụng vì đã bỏ `_why_no_connect` (xem mục 3 `plan_addendum.md`).
- Phần bổ sung theo yêu cầu anh Dũng: xem `plan_addendum.md` (nhịp lưu, bỏ mô phỏng, kết nối Modbus). Kiểm tra: `test_logs/check_fix001.r3.out.txt` — 40/40 đạt.

## Vòng 3 — subagent — 2026-12-08 17:05

**Kết luận:** các sửa R2-01 và R2-05 đạt, phần "bỏ mô phỏng" và "kết nối Modbus tự mở socket" đúng yêu cầu, script 40/40 đạt. Nhưng nhịp lưu mới 3 s/mẫu làm **kiểm tra quy trình 30 s cho ra sai `gap` ("mất kết nối")** ở khoảng 2/3 số sự kiện bấm tay và gần như mọi lần nối X10 tự động khi máy vẫn chạy. Đã đo trên **dữ liệu thật trong DB** (R3-01, HIGH). Ngoài ra, khi PLC không trả lời (timeout), vòng thu thập bị chặn liên tục (R3-02, MEDIUM). Kết quả: **CHANGES_REQUESTED**.

### Lệnh đã chạy (chỉ đọc)
| Lệnh | Kết quả |
|---|---|
| `.venv\Scripts\python.exe -m compileall -q backend\app` | exit 0 |
| `node --check backend/frontend/app.js` | exit 0 |
| `PYTHONIOENCODING=utf-8 PYTHONPATH=backend .venv/Scripts/python.exe test_logs/check_fix001.py` | `TẤT CẢ ĐẠT: 40 mục`, exit 0. id 8/9/10/11/12 cho `sim_only`, EXPLAIN `['range']`, `list_events(50)` mất 58 ms |
| Scratchpad `sim_pace.py`: collector thật + đồng hồ giả + bộ đệm giả (không DB, không PLC), sau đó chạy `api._post_check` | Mẫu lưu đúng 3 s, X10 cho 30 mẫu 1 s (giây +0 → +29). Sự kiện X10 tự động, máy vẫn chạy → **`gap`** ("mẫu cuối +29 s"). Bấm tay tại 300 thời điểm, máy vẫn chạy → Nối: `gap` 190 / `still_running` 110; Đứt: `gap` 190 / `break_unconfirmed` 110 |
| Scratchpad `db_postcheck.py` (chỉ SELECT): mẫu **thật** 16:54:46 → 17:01:38 (3 s/mẫu, backend đang chạy ghi), giả lập sự kiện mỗi 0,1 s, cửa sổ như `_load_event` (pre 10, `fetch_post` 31) | Nối: `still_running` 1024 / **`gap` 1976**. Đứt: `break_unconfirmed` 1024 / **`gap` 1976**. Câu hiển thị: "Thiếu dữ liệu PLC thật sau 30 s (mất kết nối) — không kết luận được", trong khi PLC vẫn kết nối suốt thời gian đó |
| Scratchpad `probe_block.py`: `ModbusDevice(host=192.168.111.254).read()` và collector với thiết bị giả chặn 2 s/lần đọc | Một lần `read()` tới host không trả lời mất **2,01 s** (`TimeoutError`, 2 lần × 1 s). Trong 14 s có **7 lần dò / 7 tick**: lần dò nào cũng diễn ra ngay sau lần trước, không có tick trống ở giữa |
| Scratchpad `explain500.py` (chỉ EXPLAIN/SELECT): `_events_data_query` với 500 mốc | 500 dòng EXPLAIN, tất cả `samples / range / ix_samples_ts`. `_events_data_flags(500)` mất 981 ms (lần đầu). `list_events(500)` thật mất 134 ms (41 sự kiện: 31 sim / 7 real / 3 none) |
| `SELECT` 15 mẫu cuối, 8 sự kiện cuối; `GET /api/health` | Mẫu cách đều 3 s, `ok=1 sim=0 is_burst=0`. Health không còn khóa `simulate`, `plc.connected=true`. Có vẻ backend đang chạy đã là code nhịp 3 s, khác ghi chú "PID 103120 là code trước khi bỏ mô phỏng". Em không kiểm PID |
| grep `write_` trong `backend/app` | chỉ `buffer.py:72` (`Path.write_text`, file JSON) |
| `git status --porcelain` + md5 các file `backend/app/*.py`, `backend/frontend/*`, `config/tags.json`, `README.md`, `.env.example` trước và sau | Không đổi (MD5_SAME). Không POST tới API, không ghi DB |

### Xét phản hồi của Coder sau vòng 2
| ID | Ý kiến vòng 3 | Lý do / bằng chứng |
|---|---|---|
| R2-01 | **Chấp nhận, đóng** | `api.py:305-317`: `_events_data_flags` có `try/except` riêng kèm `log.warning`. Nếu lỗi thì `data="unknown"` và vẫn trả danh sách MySQL. `dataTag` không hiện nhãn cho `unknown` |
| R2-02 | **Chấp nhận để lại (LOW)** | 500 mốc vẫn chỉ dùng `range`. Frontend chỉ gọi 40/60 |
| R2-03 | **Chấp nhận để lại (LOW, ngoài plan)** | `/api/stats` không có trên frontend |
| R2-04 | **Chấp nhận, không còn áp dụng** | `modbus_client.py` không còn `_why_no_connect`/`_diag`. Lỗi lấy trực tiếp từ OSError của `_connect` (`:93-112`) |
| R2-05 | **Chấp nhận, đóng** | `style.css`: `.ev-msg.warn` dùng màu `--warning`. `app.js` `evMessage(text, tone="error")`: lỗi 409/mạng ra màu đỏ, "Đã ghi… mất PLC" ra màu vàng |

### Bảng chuẩn kiểm toán
| Hạng mục | PASS/FAIL | file:dòng |
|---|---|---|
| Chỉ đọc PLC (không `write_*` Modbus) | PASS | `modbus_client.py:120-142` chỉ gọi `read_holding_registers`/`read_input_registers`/`read_coils`. `_connect` (`:93-112`) chỉ mở TCP |
| Số mô phỏng không lẫn vào phân tích/thống kê | PASS | `collector.py:155-156` luôn ghi `sim=False`, `:180` chỉ lưu khi `ok_any`. `trigger_burst` `:100` bỏ mẫu sim/ok=0. Phân tích vẫn lọc `is_real` cho dữ liệu cũ (`api.py:401`, `:480-484`) |
| Lỗi PLC/DB không làm chết vòng 20 Hz | PASS | `collector.py:117-120` có try/except quanh `_tick`. `modbus_client.read` bắt mọi lỗi rồi `reset()` (`:146-149`). DB lỗi thì dùng bộ đệm (`collector.py:224-234`) |
| Khi mất PLC, vòng không bị chặn liên tục | **FAIL (R3-02)** | `collector.py:131`, `:153`. Thời điểm dò tiếp tính từ `mono` lúc đầu tick, trước khi `read()` chặn 2 s. Đo được 7 tick / 14 s |
| Frontend chạy offline, không gọi CDN | PASS | `app.js` không có URL ngoài. Ô "Dữ liệu = mất", "Đọc PLC lần cuối" lấy từ `health.devices` (`app.js:272-287`) |
| Đồng thời (`_event_lock`, luồng collector) | PASS | `api.py:41`, `:360-387`: kiểm tra trùng và ghi nằm trong cùng khóa. `trigger_burst` lấy `self._lock` (không lồng khóa: gọi ở `collector.py:166`, ngoài khối `with self._lock`). `self.live` gán nguyên khối (`:189`) |
| Hiệu năng `GET /api/events` (không N+1) | PASS | `api.py:262-296`, `:305-317`: 1 truy vấn UNION ALL, `range` |
| Tương thích MariaDB 10.4 (UNION ALL ≤ 500 phần tử) | PASS | Chạy thật trên 10.4.32: EXPLAIN 500 phần tử, tất cả `range/ix_samples_ts` |
| XSS frontend | PASS | `esc()` `app.js:23`. Note được escape ở danh sách và chi tiết. `qualityBanner`/`dataTag` chỉ nhận enum/số. `evMessage` dùng `textContent` |
| Kiểm tra quy trình 30 s đúng với nhịp lưu mới | **FAIL (R3-01)** | `api.py:411`, `:428-435`, `:514` |

### Findings vòng 3
| ID | Mức | file:dòng | Nguyên nhân | Cách sửa cụ thể |
|---|---|---|---|---|
| R3-01 | **HIGH** | `backend/app/api.py:411` (`covered = after[-1]["ts"] >= horizon`), `:514` (`fetch_post = 31`), `:428-435`; `backend/app/collector.py:94` | `_post_check` chỉ coi là "đủ 30 s" khi có mẫu ở khoảng [sự kiện + 30 s, sự kiện + 31 s]. Ở nhịp 3 s/mẫu, khoảng 1 s này chỉ có mẫu với xác suất ≈ 1/3. Với X10, lượt ghi dày lưu mẫu giây +0 → +29 (mẫu +30 có `ts` của tick, sớm hơn `ts` sự kiện vốn lấy `datetime.now()` sau khi đọc PLC). Mẫu kế tiếp ở +32/+33, nằm ngoài cửa sổ. Hệ quả: khi máy không về 0 (nối thành công, hoặc Đứt chưa xác nhận), verdict là `gap` kèm câu "**mất kết nối** — không kết luận được", sai sự thật. Đo trên dữ liệu thật: 1976/3000 thời điểm. `still_running` và `break_unconfirmed` (tiêu chí 4) hầu như không còn xuất hiện với sự kiện X10. Unit test chỉ dùng mẫu cách 1 s nên không bắt được | (1) `_load_event`: `fetch_post = max(post, ceil(POST_CHECK_S + max(save_period_s, burst_period_s)) + 1)`, tức 34 s, lấy `save_period_s`/`burst_period_s` từ `collector.cfg` nếu có, mặc định 3/1. (2) `_post_check`: `covered = any(r["ts"] >= horizon for r in after)`. Chỉ trả `gap` khi không có mẫu thật nào ≥ `horizon` trong cửa sổ đã nạp, hoặc khi khoảng hở lớn nhất giữa hai mẫu thật liên tiếp trong [sự kiện, horizon] > `2 × save_period_s`. `speed30` giữ nguyên (mẫu cuối ≤ horizon). (3) Tùy chọn: `trigger_burst` kéo dài thêm `burst_period_s` để luôn có mẫu ≥ +30 s. (4) Thêm test vào `check_fix001.py`: chuỗi mẫu cách 3 s với nhiều độ lệch pha (0; 0,5; 1,2; 2,9 s), cùng chuỗi do collector sinh ra (X10 + 3 s). Kỳ vọng máy chạy → `still_running`/`break_unconfirmed`, không bao giờ `gap`; máy dừng → `ok_zero` |
| R3-02 | MEDIUM | `backend/app/collector.py:131`, `:153` | `self._probe_after = mono + PROBE_OFFLINE_S` dùng `mono` lấy đầu tick, trước `dev.read()`. Khi PLC/cáp mất hẳn (SYN timeout), `read()` chặn ≈ 2 s (2 lần `create_connection` × timeout 1 s), nên `_probe_after` đã qua ngay khi tick kết thúc. Tick sau lại dò, vòng bị chặn **liên tục**: đo được 7 tick / 14 s thay vì 280. Dashboard lúc mất PLC chỉ cập nhật 2 s/lần. Khác với ý đồ trong chú thích `:133-135` ("các tick giữa hai lần dò để trống số"). Không mất dữ liệu (lúc này không có gì để lưu), nhưng trượt chuẩn "không chặn liên tục". Test hiện dùng thiết bị giả trả lời tức thì nên không phát hiện | Dùng `self._probe_after = time.monotonic() + PROBE_OFFLINE_S` (tính sau khi `read()` xong). Thêm test: thiết bị giả `time.sleep(…)` hoặc đồng hồ giả tăng trong `read()`; kiểm tra giữa hai lần dò có các tick không gọi `read()` |
| R3-03 | LOW | `backend/app/collector.py:168`, `backend/frontend/app.js:483`, `backend/frontend/index.html:84` (ngoài `scope_files`), `README.md:71`, `README.md:97` | Còn chữ cũ: "ghi dày 20 Hz", "Ghi dày 20 Hz", "ghi dày 20 mẫu/giây quanh sự kiện", "POST sẽ kích hoạt ghi dày", "lưu 20 Hz từ 10 giây trước tới 15 giây sau". Nay là 1 mẫu/s trong 30 s sau X10, không ghi trước X10, bấm tay không ghi dày | Đổi thành "ghi dày 1 mẫu/s trong 30 s sau X10". Riêng `index.html` cần anh Dũng mở rộng scope, hoặc để lại và ghi chú |
| R3-04 | LOW | `test_logs/check_fix001.py:176-190`, `:81-95` | Các test `_post_check` chỉ dùng mẫu cách 1 s. Test mất PLC dùng thiết bị trả lời tức thì, nên không bắt được R3-01 và R3-02 | Bổ sung như mục "Cách sửa" của R3-01 (4) và R3-02 |
| R3-05 | LOW (ghi nhận nghiệp vụ) | `backend/app/analysis.py` `detect_anomalies` (các luật so với `prev`: `speed_zero`/`speed_drop`, `brake_jump`, `pid_reset`) | Ngoài 30 s sau X10, mẫu cách nhau 3 s. Các luật so mẫu liền trước giờ tính trên bước 3 s thay vì 1 s / 50 ms, ví dụ "tốc độ tụt nhanh" hay "phanh nhảy bậc Δ>1500" dễ bị tính gộp. Trước X10 cửa sổ "Xem lực" (pre 10 s) chỉ còn khoảng 3 điểm. Đây là hệ quả của nhịp anh Dũng đã chốt | Không bắt buộc sửa. Ghi vào README/ghi chú cho anh Dũng biết; nếu cần, chuẩn hóa ngưỡng theo Δt |

### Acceptance criteria (`task_spec.json`)
| # | Tiêu chí | Kết quả | Bằng chứng |
|---|---|---|---|
| 1 | Chế độ mô phỏng không tạo splice tự động, không bật ghi dày | Đạt (mô phỏng đã bỏ hẳn) | `collector.py:161-172` chỉ xét X10 khi `ok_any`, mất PLC thì `_prev_splice=None`. Script: "đúng 2 sự kiện nối tự động" PASS |
| 2 | Xem lực / bất thường / post_check chỉ dùng mẫu sim=0, ok=1; trả `data_quality` | Đạt | `api.py:401`, `:480-484`, `:490`, `:568-584`. Script "Cửa sổ trộn" PASS |
| 3 | 3 sự kiện 15:35:10/12/14 → `sim_only` | Đạt | Tự chạy script: id 8 (0/509), 9 (0/519), 10 (0/508) → `sim_only` |
| 4 | post_check cho break: tụt tốc độ / `break_unconfirmed` | **Không đạt trên dữ liệu thật** (R3-01) | Logic có và unit test PASS với mẫu 1 s. Với mẫu thật 3 s: `break_unconfirmed` 1024 / `gap` 1976 |
| 5 | POST chặn bấm tay trùng trong 10 s (409), không chặn sự kiện tự động | Đạt | `api.py:360-370`. Script B3 PASS ("Vừa ghi Đứt lúc 17:04:29 — bấm lại sau 10 s") |
| 6 | Nhãn mô phỏng / không dữ liệu; Xem lực cảnh báo khi verdict ≠ real | Đạt theo code; chưa kiểm trực quan | `app.js:26-41`, `:399-403`, `:505-506`, `:356`, `:546`. Nhãn ±2 s với nhịp 3 s: 0/300 thời điểm bị rỗng (`sim_pace.py`) |
| 7 | Không ghi Modbus; vòng thu thập không chết khi lỗi | Đạt (có R3-02 về chặn liên tục) | grep `write_`; `collector.py:117-120`; `modbus_client.py:146-149` |
| 8 | Lưu 3 s/mẫu; X10 → 1 s/mẫu trong 30 s; không lưu trước X10; bấm tay không ghi dày | Đạt | `collector.py:89-106`, `:177-183`; `api.py:389-390` không gọi `trigger_burst`. Script "Nhịp lưu" 5 mục PASS. DB thật cách đều 3 s |
| 9 | Không còn mô phỏng: mất PLC → số trống, cảnh báo MẤT KẾT NỐI PLC, không lưu DB | Đạt | `collector.py:129`, `:180`; `analysis.py:55-62` (serious); `config.py`/`main.py`/`api.py` health không còn `simulate`. Script B1 PASS |
| 10 | Kết nối Modbus tự mở socket, thử 2 lần, lỗi có lý do OSError | Đạt | `modbus_client.py:93-118`. Cách gán `client.socket` khớp `ModbusTcpClient.connect()` của pymodbus 3.16.3 (`connected` = `socket is not None`). Bad host → `ConnectionError: … (TimeoutError: timed out)`, 2,01 s |

### Phạm vi git
- `git status --porcelain`: 12 file `M`, đều nằm trong `files_in_scope` (đã mở rộng), cùng `?? .orchestration/` (hồ sơ). Không có file rác. `__pycache__`, `.env`, `data/`, `logs/` bị bỏ qua (`!!`).
- `config/tags.json`: diff chỉ đổi `burst_pre_s` 10→0, `burst_post_s` 15→30, thêm `save_period_s: 3`, `burst_period_s: 1`. **Không** đổi địa chỉ thanh ghi hay ngưỡng.
- Không đụng `.env`, `docs/plc-map.md`, `backend/frontend/vendor/`, `data/buffer.json`. Nếu sửa R3-03 ở `index.html` thì vượt scope, cần anh Dũng cho phép.
- Lượt này không sửa file mã nguồn nào: md5 trước và sau giống nhau. DB chỉ SELECT/EXPLAIN. Không POST API.

**Tổng:** 0 CRITICAL · 1 HIGH (R3-01) · 1 MEDIUM (R3-02) · 3 LOW (R3-03…R3-05) · còn lại R2-02, R2-03 (LOW, để lại).

VERDICT: CHANGES_REQUESTED

---

## Phản hồi của Coder (Claude) — sau vòng 3

| ID | Xử lý | Chỗ sửa |
|---|---|---|
| R3-01 | Đã sửa theo đúng cách đề xuất: `covered = any(ts ≥ mốc 30 s)`; thêm `_save_period_s()`, `_fetch_post_s()` (nạp 30 s + nhịp dài nhất + 1 = 34 s); `gap` khi chưa có mẫu ≥ mốc (sau grace) hoặc khoảng hở lớn nhất trong [sự kiện, mẫu đầu tiên ≥ mốc] > 2 × save_period_s | `backend/app/api.py` `_save_period_s`, `_fetch_post_s`, `_post_check`, `_load_event` |
| R3-02 | Đã sửa: `_probe_after = time.monotonic() + PROBE_OFFLINE_S` (sau khi đọc xong) | `backend/app/collector.py` |
| R3-03 | Đã sửa chữ "20 Hz" cũ | collector.py (cảnh báo splice_start), app.js (nhãn is_burst), index.html (nhật ký sự kiện), README.md (mục API + mục 6) |
| R3-04 | Đã thêm test: nhịp 3 s pha 0/0.5/1.2/2.9 (nối → still_running, đứt → break_unconfirmed), hở ~15 s → gap, sự kiện cũ dừng ở ~19 s → gap, cửa sổ nạp ≥ 34 s, PLC chậm 3 s → mốc dò = lúc đọc xong + 2 s | `test_logs/check_fix001.py` → `test_logs/check_fix001.r3fix.out.txt` 52/52 ĐẠT |
| R3-05 | Ghi nhận, đã báo anh Dũng (nghiệp vụ: ngoài 30 s sau X10 quy tắc bất thường thấy bước 3 s) | — |

Thay đổi thêm theo yêu cầu mới của anh Dũng (cùng FIX-001): hiển thị tín hiệu analog điều khiển lực — hàng ô "Tín hiệu điều khiển lực (analog 0–10 V)" và biểu đồ phanh count đổi thành biểu đồ 4 đường V (`backend/frontend/app.js` `voltOf`, `renderAoTiles`, `brakeChart`; `index.html` `#tiles-ao`; `style.css` `--series-3/4`, `.ao-row`). Tiêu chí nghiệm thu bổ sung trong `task_spec.json`.

## Vòng 4 — subagent — 2026-12-08 17:52

**Kết luận:** R3-01…R3-04 đã sửa đúng. Hết `gap` giả: cả 100 lần X10 chạy mô phỏng lúc máy vẫn chạy đều cho `still_running`. Phần hiển thị analog dùng đúng công thức trong `docs/plc-map.md` §3, mất PLC thì hiện "—", ngoài dải thì tô đỏ, không có XSS. Còn 1 MEDIUM: nhịp lưu 3 s làm `late_zero` bị báo sai khi máy dừng sát mốc 30 s (R4-01). Không có CRITICAL hay HIGH. Kết quả: **APPROVED**.

### Lệnh đã chạy (chỉ đọc)
| Lệnh | Kết quả |
|---|---|
| `.venv\Scripts\python.exe -m compileall -q backend\app` | exit 0 |
| `node --check backend/frontend/app.js` | exit 0 |
| `PYTHONIOENCODING=utf-8 PYTHONPATH=backend .venv/Scripts/python.exe test_logs/check_fix001.py` | `TẤT CẢ ĐẠT: 52 mục`, exit 0. Gồm: pha 0/0,5/1,2/2,9 → `still_running`/`break_unconfirmed`; hở 15 s → `gap`; cửa sổ nạp 34; PLC chậm → mốc dò = lúc đọc xong + 2 s; id 8–12 → `sim_only`; EXPLAIN `range`; `GET /api/events?limit=50` mất 62 ms |
| Scratchpad `r4_sim.py`: `Collector` thật, đồng hồ giả (cả `time.monotonic` và `datetime.now`), mỗi lần đọc PLC giả mất 5–40 ms, tick 50 ms. Sau đó chạy `api._post_check` trên cửa sổ như `_load_event` (pre 10, `_fetch_post_s`) | **X10, máy chạy:** `still_running` 100/100, không có `gap`. **X10, máy dừng ở giây 20–33:** đúng 100/100 (`ok_zero` 78, `late_zero` 22). **Bấm tay Đứt (nhịp 3 s), máy dừng ở giây 24–33:** `ok_zero` đúng 141. **`late_zero` sai 51** (máy thật dừng ≤ 30 s, sai ở 51/192 = 27 % số trường hợp dừng trong 24–30 s). `late_zero` đúng 82. Máy dừng ở giây 30–33 → `break_unconfirmed` 26 lần (lúc 30 s máy còn chạy nên câu chữ vẫn đúng) |
| Biên trong cùng script | `collector = None` → `_save_period_s()` = 3,0 và `_fetch_post_s(15)` = 34 (không lỗi). Chỉ 1 mẫu ở +31 → `gap`. Chỉ 1 mẫu đúng +30 → `gap` (hở 30 s > 6 s, đúng). Sự kiện vừa xảy ra → `pending` (test có sẵn PASS) |
| `GET /` | Trang có `#tiles-ao` (frontend mới) |
| `GET /api/live` | `brake_a 1800, brake_b 3473, torque_ao 2000, speed_ao 1100, speed_ao_rpm 201`. Đối chiếu: 1100/8191×1500 = 201 rpm ✓ (khớp mốc kiểm chứng trong plc-map). 2000 cnt → 2,44 V · 24,4 % · 9,77 Nm động cơ · ≈ 90 Nm tại xe con |
| `GET /api/health` | db=true, plc connected=true, burst=false |
| grep `write_` / URL ngoài | Chỉ `buffer.py:72` (`Path.write_text`). `app.js`/`index.html` không có URL CDN |
| `git status --porcelain` + md5 (so với `test_logs/md5_before_audit_r4.txt`) | **MD5_SAME**, status không đổi. Không POST API, không ghi DB, không ghi Modbus |

### Xét phản hồi của Coder sau vòng 3
| ID | Ý kiến vòng 4 | Lý do / bằng chứng |
|---|---|---|
| R3-01 | **Chấp nhận, đóng** | `api.py:427`: `covered = any(ts ≥ mốc)`. `api.py:430-438`: hở lớn nhất trong [sự kiện, mẫu đầu ≥ mốc]. `api.py:464`: điều kiện `hole_s > 2 × save_p`. `api.py:394-405`: hàm `_fetch_post_s` cho 34 s. `_load_event` (`:546`) dùng 34 s cho cả MySQL lẫn bộ đệm JSON. Chạy collector thật: X10 → mẫu 1 s tới +29, sau đó +32 (≥ mốc, hở 3 s ≤ 6 s) → `still_running` 100/100. Chỉ báo `gap` khi chưa có mẫu ≥ mốc (sau grace 10 s) hoặc khi hở > 6 s. Đúng tiêu chí 12 |
| R3-02 | **Chấp nhận, đóng** | `collector.py:150-154`: `_probe_after = time.monotonic() + 2` tính sau khi `read()` xong, chỉ khi mọi thiết bị lỗi ≥ 3 lần. Test "PLC chậm 3 s" PASS |
| R3-03 | **Chấp nhận, đóng (phần trong scope)** | Trong scope không còn chữ "20 Hz". Còn `docs/plc-map.md:73-74` ("ghi dày 20 Hz từ 10 giây trước tới 15 giây sau"), nhưng file này thuộc vùng cấm nên ghi thành R4-04 (LOW) cho anh Dũng |
| R3-04 | **Chấp nhận, đóng** | Đã thêm 12 test (nhịp 3 s nhiều pha, hở, sự kiện cũ, cửa sổ nạp, PLC chậm) |
| R3-05 | **Chấp nhận (ghi nhận nghiệp vụ)** | Không đổi |
| R2-02, R2-03 | Giữ LOW, để lại | Không đổi |

### Phần hiển thị analog mới
| Hạng mục | Kết quả | file:dòng |
|---|---|---|
| V = count/8191×10 | Đúng | `app.js:16`, `:26` |
| % = count/8191×100 | Đúng | `app.js:24` |
| Nm động cơ = count/8191×40; tại xe con ×9,73×0,95 | Đúng, khớp `docs/plc-map.md:60-61` | `app.js:28-29`, `:243-244` |
| rpm = count/8191×1500 | Đúng (tính ở backend) | `api.py:67-69` |
| Mất PLC → "—" | Đúng. `voltOf`/`pctOf`/`fmt` trả null hoặc "—" khi giá trị null. `motorNm`/`dancerNm` cũng null theo. Biểu đồ không vẽ điểm null | `app.js:22-26`, `:242-244` |
| Ngoài 0–8191 → tô đỏ | Đúng (`.tile.bad .value`). Các kênh đọc `uint16`, nên giá trị âm sẽ hiện thành > 8191 và bị tô đỏ | `app.js:239`, `config/tags.json:37-40` |
| XSS | Không có. `tile()` chỉ chèn nhãn hằng và chuỗi số đã `fmt`/`toFixed` | `app.js:229-257` |
| Biểu đồ 4 đường V; điểm bất thường trên trục V | Đúng. `mark("brake_a").map(voltOf)` cùng đơn vị V với đường phanh A. `y.min = 0`, `suggestedMax = 10`, tooltip ghi "V" | `app.js:145-170`, `:217-224` |
| Màu offline / dark mode | Có `--series-3/4` cho cả 2 chế độ, không gọi CDN | `style.css:13-14`, `:33-34` |

### Bảng chuẩn kiểm toán
| Hạng mục | PASS/FAIL | file:dòng |
|---|---|---|
| Chỉ đọc PLC (không `write_*` Modbus) | PASS | `modbus_client.py` chỉ gọi `read_*`. grep `write_` chỉ ra `buffer.py:72` (file JSON) |
| Số mô phỏng không lẫn vào phân tích/thống kê | PASS (còn R2-03 LOW, `/api/stats`) | `collector.py:157-158` (`sim=False`), `:181` (chỉ lưu khi `ok_any`), `:100-101`; `api.py:415`, `_split` `:493-497` |
| Lỗi PLC/DB không làm chết vòng 20 Hz | PASS | `collector.py` có try/except quanh `_tick`; DB lỗi thì dùng bộ đệm |
| Mất PLC không chặn vòng liên tục | PASS | `collector.py:150-154` |
| Frontend chạy offline, không gọi CDN | PASS | `app.js`, `index.html` |
| XSS frontend | PASS | `esc()` `app.js:30-31`; ô analog chỉ chèn số. `post_check.text` do server tự tạo từ số |
| Kiểm tra 30 s đúng với nhịp lưu 3 s (không `gap` giả) | PASS | `api.py:394-475`; scratchpad 100/100 `still_running` |
| Phân loại `ok_zero`/`late_zero` ở sát mốc 30 s | **Có lưu ý (R4-01, MEDIUM)** | `api.py:443-455` |
| Hiệu năng / MariaDB 10.4 | PASS | Không đổi so với vòng 3. Script: EXPLAIN `range`, 62 ms |

### Findings vòng 4
| ID | Mức | file:dòng | Nguyên nhân | Cách sửa cụ thể |
|---|---|---|---|---|
| R4-01 | MEDIUM | `backend/app/api.py:443-455` (`time_to_zero` lấy mẫu 0 đầu tiên trong cả cửa sổ 34 s), `:394-405` | Ngoài lượt ghi dày, mẫu cách nhau 3 s. Nếu máy dừng thật trong khoảng (mẫu cuối < 30 s, 30 s], mẫu 0 đầu tiên rơi vào +30…+33 và bị kết luận `late_zero`: "Tốc độ về 0 sau 32 s — **quá 30 s theo quy trình**". Câu này là cáo buộc sai, đúng ở vùng sát ngưỡng là chỗ cần chính xác nhất. Đo trên collector thật (bấm tay Đứt): 51/192 trường hợp máy dừng ≤ 30 s bị báo `late_zero`. Với X10 thì có burst 1 s tới +29, nên chỉ còn khe +29…+30 | Trong `_post_check`: lấy `prev_ts` = mẫu thật cuối cùng trước mẫu 0 đầu tiên. Nếu `prev_ts < horizon < zero_ts` thì không kết luận `late_zero`. Trả verdict riêng, ví dụ `zero_near_limit`, với câu "Tốc độ về 0 trong khoảng {prev}–{zero} s (nhịp lưu 3 s, không xác định được có quá 30 s hay không)". Hoặc coi là `ok_zero` kèm ghi chú. Frontend chỉ hiện `text` nên không cần sửa. Thêm test: nhịp 3 s, máy dừng ở 28,5 s → không ra `late_zero` |
| R4-02 | LOW | `backend/frontend/app.js:223` | Trên biểu đồ V có 4 đường, nhưng mọi điểm bất thường đều được đặt lên đường phanh A, kể cả `torque_jump` (R3906 → AI2) và `speed_limit_zero` (R3907 → AI1). Người xem dễ hiểu là phanh A bất thường. Cách đặt điểm này đã có từ trước, nhưng nay biểu đồ có thêm đường AI1/AI2 nên dễ gây nhầm hơn | Đặt điểm theo mã: `torque_jump` → `voltOf(torque_ao)`, `speed_limit_zero` → `voltOf(speed_ao)`, còn lại → `brake_a` |
| R4-03 | LOW | `backend/frontend/app.js:162-166` | Nếu một kênh đọc ra > 8191 (ví dụ 65535 khi giá trị âm), trục y tự giãn tới khoảng 80 V. Bốn đường bình thường bị ép sát đáy. Trên ô số đã có tô đỏ, nhưng biểu đồ không đánh dấu | Tùy chọn: cắt hiển thị bằng `Math.min(v, 8191)` hoặc đặt `y.max = 10.5`, rồi đánh dấu điểm ngoài dải bằng dataset bất thường |
| R4-04 | LOW (vùng cấm, chỉ ghi nhận) | `docs/plc-map.md:73-74` | Vẫn ghi "ghi dày 20 Hz từ 10 giây trước tới 15 giây sau", trái với nhịp mới | Anh Dũng cho phép thì sửa thành "1 mẫu/s trong 30 s sau X10, chạy ổn định 3 s/mẫu" |
| R4-05 | LOW | `backend/app/api.py:400-405`, `collector.py:181` | Cửa sổ nạp 34 s chỉ dư khoảng 1 s so với mẫu đầu tiên ≥ mốc (thường ở +30…+33,05). Nếu một tick bị trễ > 1 s (PLC phản hồi chậm hoặc ghi DB chậm), mẫu ≥ mốc nằm ngoài cửa sổ. Khi đó sự kiện đủ cũ bị kết luận `gap` | Tùy chọn: `_fetch_post_s` dùng `POST_CHECK_S + 2 × period + 1` (37 s). Ngưỡng hở `2 × save_p` giữ nguyên |

### Acceptance criteria (`task_spec.json`)
| # | Tiêu chí | Kết quả | Bằng chứng |
|---|---|---|---|
| 1 | Mô phỏng không tạo splice tự động, không bật ghi dày | Đạt (mô phỏng đã bỏ hẳn) | `collector.py:162-174`; script B1 PASS |
| 2 | Xem lực / bất thường / post_check chỉ dùng sim=0, ok=1; trả `data_quality` | Đạt | `api.py:415`, `:493-497`; "Cửa sổ trộn" PASS |
| 3 | id 8/9/10 (15:35:10/12/14) → `sim_only` | Đạt | Script đọc MySQL thật: 0/509, 0/519, 0/508 |
| 4 | post_check cho break: tụt tốc độ / `break_unconfirmed` | Đạt (lưu ý R4-01 ở sát mốc 30 s) | Pha 3 s PASS; scratchpad: máy chạy → `break_unconfirmed`, máy dừng sớm → `ok_zero` |
| 5 | POST chặn bấm tay trùng 10 s (409), không chặn tự động | Đạt | Script B3 PASS |
| 6 | Nhãn mô phỏng / không dữ liệu; cảnh báo khi verdict ≠ real | Đạt theo code; chưa kiểm trực quan | `app.js:33-46` |
| 7 | Không ghi Modbus; vòng không chết khi lỗi | Đạt | grep; `collector.py:150-154` |
| 8 | 3 s/mẫu; X10 → 1 s/mẫu trong 30 s; không lưu trước X10; bấm tay không ghi dày | Đạt | `collector.py:89-104`, `:179-184`; scratchpad: mẫu 1 s từ +0 tới +29, sau đó +32 |
| 9 | Không còn mô phỏng: mất PLC → số trống, cảnh báo, không lưu | Đạt | Script B1 PASS |
| 10 | Modbus tự mở socket, thử 2 lần, lỗi có lý do OSError | Đạt (không đổi so với vòng 3) | `modbus_client.py` |
| 11 | Hiển thị analog: 4 ô V/%/count, Nm, rpm, biểu đồ 4 đường V, ngoài dải tô đỏ, mất PLC hiện "—" | Đạt theo code và GET thật; chưa kiểm trực quan bằng trình duyệt | `index.html:28-34`, `app.js:145-170`, `:217-224`, `:239-257`; `/api/live` R3907 = 1100 → 201 rpm |
| 12 | Kiểm tra 30 s đúng nhịp 3 s (không `gap` giả); `gap` chỉ khi thiếu mẫu tới mốc hoặc hở > 2 × save_period_s | Đạt | `api.py:427-467`; 100/100 `still_running`; test hở 15 s → `gap` |

### Phạm vi git
- `git status --porcelain`: 13 file `M`, tất cả nằm trong `files_in_scope`. Thêm `?? .orchestration/` (hồ sơ). Không có file rác. `.env`, `.venv`, `data/`, `logs/`, `.gstack/` bị bỏ qua.
- `config/tags.json`: chỉ đổi `burst_pre_s` 10→0, `burst_post_s` 15→30, thêm `save_period_s: 3`, `burst_period_s: 1`. **Không** đổi địa chỉ thanh ghi hay ngưỡng.
- Không đụng `.env`, `docs/plc-map.md`, `backend/frontend/vendor/`, `data/buffer.json`.
- Lượt này không sửa file mã nguồn nào (MD5_SAME). Script tạm nằm trong scratchpad của phiên, ngoài repo.

**Tổng:** 0 CRITICAL · 0 HIGH · 1 MEDIUM (R4-01) · 4 LOW (R4-02…R4-05) · còn lại R2-02, R2-03 (LOW, để lại).

VERDICT: APPROVED

---

## Phản hồi của Coder (Claude) — sau vòng 4 + thay đổi mới

| ID | Xử lý | Chỗ sửa |
|---|---|---|
| R4-01 | Đã sửa: verdict `zero_near_limit` khi mẫu thật liền trước mẫu 0 đầu tiên < 30 s và mẫu 0 > 30 s | `api.py` `_post_check` (biến `prev_s`) |
| R4-02 | Đã sửa: `RULE_KEY` đặt điểm bất thường theo mã quy tắc lên đúng đường | `app.js` `RULE_KEY`, `ruleKey`, `drawSamples` |
| R4-03 | Đã sửa: trục V cố định 0–10,5; giá trị ghim bằng `clampV`, dataset "Ngoài dải 0–10 V", tooltip dùng `realV` | `app.js` `voltChart`, `setVoltData` |
| R4-04 | Để lại: `docs/plc-map.md` thuộc vùng cấm | — |
| R4-05 | Đã sửa: cửa sổ nạp = 30 + nhịp dài nhất + 3 (= 36 s) | `api.py` `_fetch_post_s` |

Thay đổi mới theo yêu cầu anh Dũng:
1. Bỏ biểu đồ Lực căng đặt; tách biểu đồ analog thành "Lực phanh A / B" và "mô-men AI2 / giới hạn tốc độ AI1" (`index.html`, `app.js`).
2. Lỗi gốc từ commit đầu: tên coil trong `config/tags.json` (`x10_splice`, `x6_left`, `x9_right`) khác khóa code (`splice_sig`, `at_left`, `at_right`) → X10/X6/X9 luôn bị bỏ. Sửa bằng `TAG_ALIASES` trong `collector.py` (không đổi tên trong tags.json).
3. Ghi dày sau X10: 500 ms/mẫu (`config/tags.json` `burst_period_s` 0.5, mặc định `tags.py`, chữ hiển thị).
Test: `test_logs/check_fix001.x10fix.out.txt` 57/57. Backend đã khởi động lại 18:43 với code này.

---

## Vòng 5 — subagent — 2026-12-08 19:14

**Kết luận:** phần sửa X10 đã chạy đúng trên máy thật. Lúc **19:08:29** có một lần nối thật: backend tự ghi sự kiện **id 44** "Tự động: X10 = 1", lưu **56 mẫu `is_burst`** từ 19:08:29 đến 19:08:59, sau đó trở lại nhịp 3 s (19:09:02, :05…). Với sự kiện này, `post_check` cho `still_running` và có 5 điểm bất thường hợp lý (phanh A chèn 4096, mô-men 2000→850→2000, PID bị RST), không có báo động ồn. Vòng này không có CRITICAL hay HIGH. Còn 2 MEDIUM:
- R5-01: quy tắc X6 `at_left` vẫn không chạy với dữ liệu MySQL.
- R5-02: cột `samples.ts` trong DB thật chỉ lưu đến giây, nên cứ 2 mẫu 500 ms lại trùng nhau một `ts`.

Kết quả: **APPROVED**.

### Lệnh đã chạy (chỉ đọc)
| Lệnh | Kết quả |
|---|---|
| `.venv\Scripts\python.exe -m compileall -q backend\app` | exit 0 |
| `node --check backend/frontend/app.js` | exit 0 |
| `PYTHONIOENCODING=utf-8 PYTHONPATH=backend .venv/Scripts/python.exe …/test_logs/check_fix001.py` | `TẤT CẢ ĐẠT: 57 mục`, exit 0 |
| md5 13 file trong scope so với `test_logs/md5_before_audit_r5.txt`, lúc bắt đầu và lúc kết thúc | Giống hệt (MD5_SAME). `git status --porcelain` không đổi |
| Scratchpad `r5/sim.py`: `Collector` thật + `config/tags.json` thật, đồng hồ giả, PLC giả mất 5–40 ms mỗi lần đọc và tick lệch 0–10 ms (không DB, không PLC) | Sau khi qua `TAG_ALIASES`, mọi tag trong `tags.json` đều nằm trong `SIGNAL_KEYS`/`DIGITAL_KEYS`, và mọi khóa của row đều là cột `Sample`. X10 trong 50 lần chạy: 57–58 mẫu burst, cách nhau 0,50–0,56 s, tối đa 2 mẫu/giây. Mẫu burst cuối ở +29,5…+30 s, mẫu đầu tiên ≥ 30 s ở +32,5…+33 s. `post_check` cho `still_running` 50/50. X10 giữ 60 s → 1 sự kiện. X10 = 1 ngay lúc khởi động → 0 sự kiện. X10 đảo 0/1 mỗi 100 ms trong 1 s → **5 sự kiện**. Xung 40 ms bắt được 168/200, xung 80 ms bắt được 200/200. Quy tắc `at_left`: đi qua bộ đệm JSON thì báo 1, đi qua `_row_from_sample` (MySQL) thì báo **0** |
| Scratchpad `r5/poll_live2.py`: GET `/api/live` 1437 lần trong 5 s, đếm các `ts` khác nhau | Tick thật cách nhau **87–101 ms (trung vị 89 ms) ≈ 11 Hz**, không phải 20 Hz. Mỗi tick đọc 9 khối Modbus: 6 khối holding và 3 khối coil |
| SELECT MySQL (`samples`, `events`, `SHOW COLUMNS`) | Từ 18:44 có 439 mẫu thật với `splice_sig`/`at_left` khác NULL; trước đó các mẫu thật đều NULL. Sự kiện 44 lúc 19:08:29 như trên. X10 = 1 ở 2 mẫu đầu, khoảng 0,5–1,5 s. `samples.ts` và `events.ts` có kiểu **`datetime` (không có phần lẻ giây)** trên MariaDB 10.4.32, nên 14 cặp mẫu trùng `ts` |
| GET `/api/live`, `/api/health`, `/api/events?limit=5`, `/api/events/44/window`, `/api/events/44/anomalies?pre=10&post=40` | `splice_sig/at_left/at_right` = `false` (không còn `None`). `last_splice` có giá trị. Sự kiện 44: `data=real`, 62 mẫu thật, `still_running` 123 m/phút, 5 điểm bất thường. `/window` có 14 `ts` trùng |
| Scratchpad `r5/pc.py` (`_post_check` thuần) | Mất số từ 0 đến 33 s, sau đó mẫu đầu tiên có tốc độ 0 → `zero_near_limit` "trong khoảng 0–33 s (nhịp lưu 3 s)" (xem R5-05) |
| grep `write_` / URL ngoài | Chỉ có `buffer.py:72` (`Path.write_text`, ghi file JSON). Frontend không có URL CDN |

Không POST tới API, không ghi DB (chỉ SELECT/SHOW), không ghi Modbus. Các script tạm nằm trong scratchpad của phiên, ngoài repo.

### Xét phản hồi của Coder sau vòng 4 và các thay đổi mới
| ID / mục | Ý kiến vòng 5 | Lý do / bằng chứng |
|---|---|---|
| R4-01 | **Chấp nhận, đóng** | `api.py:455-460` có `zero_near_limit` khi `prev_s < 30 < time_to_zero`. Test 28,5 s → `zero_near_limit`, test 32 s → `late_zero`, cả hai PASS. Còn một trường hợp biên khi có lỗ dữ liệu, ghi thành R5-05 (LOW) |
| R4-02 | **Chấp nhận, đóng** | `RULE_KEY` (`app.js:199-208`) phủ hết 11 mã trong `detect_anomalies`. `brake_sat_A`, `brake_jump`, `pid_reset` → phanh A. `brake_sat_B` → phanh B. `torque_high`, `torque_jump` → AI2. `speed_limit_zero` → AI1. `dancer_min`, `speed_zero`, `speed_drop`, `at_left` đi theo mặc định → vị trí xe con. Điểm đánh dấu có thể lệch sang mẫu kề khi `ts` trùng, xem R5-02 |
| R4-03 | **Chấp nhận, đóng** | `app.js:126-148`, `:211-219`: trục 0–10,5 V cố định, `clampV` ghim giá trị, `realV` giữ số thật cho tooltip, dataset "Ngoài dải" hiện ở mép trên |
| R4-04 | Giữ LOW, để lại | `docs/plc-map.md:73-74` thuộc vùng cấm |
| R4-05 | **Chấp nhận, đóng** | `_fetch_post_s(15)` = 36 (`api.py:400-405`). Ở sự kiện 44 thật, mẫu ≥ mốc 30 s nằm ở 19:08:59, trong cửa sổ |
| Bỏ biểu đồ Lực căng đặt / tách 2 biểu đồ V | **Chấp nhận** | `index.html` không còn `chart-torque`. `app.js` không còn `torqueChart`. Mọi `$("#id")` trong `app.js` đều có trong `index.html`, trừ `ev-msg` và `abn-chart` là phần tử tạo động. Ô "Lực căng đặt" R3820 vẫn giữ |
| Sửa X10/X6/X9 (`TAG_ALIASES`) | **Chấp nhận** | `collector.py:38`, `:149-152`. Đã kiểm thật: sự kiện 44 và 56 mẫu burst. Không còn tag nào lệch tên. Riêng quy tắc `at_left` chưa đến được MySQL, xem R5-01 |
| Ghi dày 500 ms | **Chấp nhận, có lưu ý** | `tags.json` `burst_period_s: 0.5`, `collector.py:186-192`. Thực tế được 56 mẫu/30 s, nhiều nhất 2 mẫu/giây, khoảng 0,5–0,6 s vì tick 89 ms. Tải ghi MySQL: khi burst 2 insert/s, bình thường 1 insert/3 s |

### Trả lời trọng tâm của đề bài
- **X10/X6/X9 đến được `splice_sig/at_left/at_right`.** Live: có (`/api/live`). Mẫu lưu DB: có (439 mẫu không NULL kể từ 18:44, sự kiện 44). Bộ đệm JSON: có, vì row đầy đủ khóa. Không còn tag nào lệch tên với `SIGNAL_KEYS`/`DIGITAL_KEYS`/cột `Sample`.
- **Sườn lên giả:**
  - Khởi động lại khi X10 đang = 1 → không sinh sự kiện (`_prev_splice=None`).
  - Mất rồi có lại PLC → không sinh sự kiện.
  - X10 giữ = 1 lâu → chỉ 1 sự kiện.
  - Rủi ro còn lại: X10 rung tiếp điểm thì mỗi lần rung sinh một sự kiện (R5-04). Ngược lại, nếu đúng tick X10 lên mà đọc PLC lỗi 1 lần thì lần nối đó bị bỏ, không ghi sự kiện. Đây là đánh đổi đã chấp nhận ở vòng 1.
- **Xung ngắn.** Chu kỳ thật khoảng 89 ms, không phải 50 ms. Xung dưới ~90 ms có thể bị bỏ lỡ (mô phỏng: 40 ms bắt được 84 %). Nhưng ở lần nối thật, X10 = 1 kéo dài ít nhất 0,5 s nên rủi ro thấp (R5-03).
- **Quy tắc phụ thuộc `at_left`.** `evaluate` không dùng `at_left`. `detect_anomalies` chỉ phát hiện sườn lên và có cooldown 2 s nên không ồn. Nhưng quy tắc này chỉ chạy khi dữ liệu lấy từ bộ đệm JSON; với MySQL thì không bao giờ chạy (R5-01). Cảnh báo `splice` (X10 = 1) trên live nay mới xuất hiện lần đầu; nó ở mức info, chỉ hiện trong lúc X10 = 1.
- **Nhịp hỗn hợp 0,5 s / 3 s trong phát hiện bất thường.** Ở sự kiện 44, các luật so với mẫu trước cho kết quả hợp lý. Trước X10 các luật nhìn bước 3 s, sau X10 nhìn bước 0,5 s. Việc này đã được ghi nhận ở R3-05.

### Bảng chuẩn kiểm toán
| Hạng mục | PASS/FAIL | file:dòng |
|---|---|---|
| Chỉ đọc PLC (không `write_*` Modbus) | PASS | `modbus_client.py:114-149` chỉ dùng `read_holding_registers`/`read_input_registers`/`read_coils`. grep `write_` chỉ ra `buffer.py:72` (file JSON) |
| Số mô phỏng không lẫn vào phân tích/thống kê | PASS (còn R2-03 LOW) | `collector.py:163-164` (`sim=False`), `:189` (chỉ lưu khi `ok_any`); `api.py` `_split`/`_post_check` lọc `is_real` |
| Lỗi PLC/DB không làm chết vòng thu thập | PASS | `collector.py:121-124` (try/except quanh `_tick`). Code mới (`TAG_ALIASES`, f-string `splice_start`) không thêm chỗ có thể ném lỗi. DB lỗi thì chuyển sang bộ đệm (`:233-243`) |
| Mất PLC không chặn vòng liên tục | PASS | `collector.py:157-161` |
| Vòng đạt `poll_hz` = 20 | **Lưu ý (R5-03)** | Đo thật khoảng 11 Hz, do mỗi tick đọc 9 khối Modbus (`modbus_client.py:120-142`) |
| Frontend chạy offline, không gọi CDN | PASS | `app.js`, `index.html` |
| XSS frontend | PASS | `esc()` ở `app.js:30-31` dùng cho note. Các ô analog và biểu đồ chỉ chèn số qua `fmt`. `a.text` và `post_check.text` do server tạo từ chuỗi hằng và số |
| Kiểm tra 30 s với nhịp hỗn hợp | PASS | Sự kiện 44 thật → `still_running`. Mô phỏng 50/50. Biên có lỗ dữ liệu: R5-05 |
| Tải ghi MySQL | PASS | Nhiều nhất 2 mẫu/giây khi burst, 1 mẫu/3 s khi bình thường. Flush khi có hàng đợi và đã ≥ 0,5 s kể từ lần trước (`collector.py:193-196`) |

### Findings vòng 5
| ID | Mức | file:dòng | Nguyên nhân | Cách sửa cụ thể |
|---|---|---|---|---|
| R5-01 | MEDIUM | `backend/app/api.py:43-46` (`POINT_KEYS`), `:92-101` (`_row_from_sample`), `analysis.py:200-201` | `_row_from_sample` chỉ lấy các khóa trong `POINT_KEYS`, mà danh sách này không có `at_left`/`at_right`/`run`/`auto_mode`. Vì vậy với mọi sự kiện lấy từ MySQL, `detect_anomalies` luôn thấy `at_left = None`, và quy tắc "Xe con đang ở cữ trái (X6 = 1)" không bao giờ chạy. Đây đúng là quy tắc mà phần sửa X6 muốn bật lên (history 18:35). Chỉ đường bộ đệm JSON là chạy được quy tắc này. Đo bằng scratchpad: bộ đệm báo 1, MySQL báo 0. Dữ liệu `at_left` vẫn được lưu đúng trong DB, nên sửa phía API xong là các sự kiện cũ cũng được phân tích lại | Trong `_row_from_sample`, thêm `**{k: getattr(s, k) for k in DIGITAL_KEYS}`. Tùy chọn: thêm `at_left`/`at_right` vào `POINT_KEYS` để dashboard và tab Bất thường hiển thị được. Thêm test: tạo đối tượng `Sample` có `at_left=True` → `_row_from_sample` → `detect_anomalies` phải có `rule == "at_left"` |
| R5-02 | MEDIUM (sửa cần Cổng DB/L2) | DB thật: `samples.ts`, `events.ts` có kiểu `datetime` (fsp = 0), trong khi `models.py:19`, `:58` khai `DateTime(6)`. Liên quan `api.py:137`, `:581` (`order_by(Sample.ts)`), `app.js:223` | Bảng được tạo trước khi model khai `DateTime(6)`, và `create_all` không sửa bảng đã có. MariaDB cắt bỏ phần lẻ giây, nên mỗi giây burst có 2 mẫu trùng `ts`: sự kiện 44 có 14 cặp. Hệ quả: (a) dữ liệu không còn thể hiện được nhịp 500 ms. (b) Thứ tự hai mẫu trong cùng một giây chỉ đúng nhờ thứ tự index `(ts, id)`, không được bảo đảm; nếu đảo, `detect_anomalies` có thể báo nhảy bậc giả. (c) Ở frontend, `idx = new Map(ts → i)` (`app.js:223`) giữ chỉ số của mẫu sau, nên điểm bất thường bị vẽ lệch sang mẫu kề. Ví dụ `brake_jump` 19:08:31 có giá trị 864 nhưng được vẽ ở 635 | (1) Ngay bây giờ, không cần đổi DB: đổi thành `order_by(Sample.ts, Sample.id)` ở `api.py:137` và `:581`. Ở frontend, tạo `idx` theo cặp `ts` + `value`, hoặc API trả kèm `id` để ghép. (2) Việc L2 riêng, cần anh Dũng duyệt: `ALTER TABLE samples MODIFY ts DATETIME(6) NOT NULL; ALTER TABLE events MODIFY ts DATETIME(6) NOT NULL;`. Dữ liệu cũ vẫn giữ, phần lẻ = 0 |
| R5-03 | LOW | `backend/app/modbus_client.py:120-142`, `_clusters` (`gap=40`); `README.md:76` | Mỗi tick đọc 9 khối Modbus nối tiếp, mất khoảng 85–90 ms. Vòng thật chạy khoảng 11 Hz chứ không phải 20 Hz như `poll_hz`/README. Hệ quả: (a) xung X10 ngắn hơn ~90 ms có thể bị bỏ lỡ. Lần nối thật kéo dài ≥ 0,5 s nên hiện chưa phải vấn đề. (b) Burst được 56 mẫu thay vì 60, khoảng cách 0,53 s | Không bắt buộc. Có thể giảm số lần đọc: tăng `gap` để gộp R3820 với R3904–R3907 (cùng nằm trong 120 thanh ghi), và đọc khối coil chứa X10 trước. Có thể neo nhịp lưu bằng `self._last_slow += period` thay vì `= mono`. Sửa README "20 lần/giây" thành số đo được. Ở lần nối kế tiếp, nên đo độ dài X10 |
| R5-04 | LOW | `backend/app/collector.py:169-179` | Sườn lên X10 không có chống rung. Mô phỏng X10 đảo trạng thái mỗi 100 ms trong 1 s sinh ra 5 sự kiện "Tự động". Lần nối thật 44 sạch (1 sườn), nên hiện chỉ là rủi ro | Bỏ qua sườn lên mới nếu sự kiện X10 trước đó cách chưa tới `burst_post_s` (30 s) hoặc một ngưỡng riêng, ví dụ 5 s. Hoặc chỉ nhận X10 khi đọc được = 1 ở 2 tick liên tiếp |
| R5-05 | LOW | `backend/app/api.py:451-463` | Nhánh `zero_near_limit` (và `ok_zero`/`late_zero`) được xét trước điều kiện lỗ dữ liệu `hole_s > 2 × save_p`. Ví dụ: mất số từ 0 đến 33 s, mẫu kế tiếp có tốc độ 0 → kết quả "Tốc độ về 0 trong khoảng 0–33 s (nhịp lưu 3 s)". Nguyên nhân thật là mất kết nối, không phải nhịp lưu | Trong nhánh `zero_near_limit`: nếu `time_to_zero - prev_s > 2 × save_p` thì trả `gap` "Thiếu dữ liệu PLC thật … — không kết luận được". Thêm test cho trường hợp này |
| R5-06 | LOW (tiềm ẩn) | `backend/app/collector.py:169-170` | `splice = bool(values.get("splice_sig"))` coi `None` là `False`. Nếu sau này bật thêm thiết bị (`vfd`), khi PLC lỗi mà thiết bị kia vẫn đọc được thì `ok_any` vẫn True và `_prev_splice` bị gán `False`. Lần đọc PLC kế tiếp mà X10 đang = 1 sẽ sinh sự kiện giả. Hiện `vfd` đang tắt nên chưa xảy ra | Nếu `values.get("splice_sig") is None` thì gán `self._prev_splice = None` và bỏ qua phần xét sườn |
| R5-07 | LOW | `collector.py:3-4` ("1 mẫu / burst_period_s (1 s)"), `app.js:350` (cố định chữ "500 ms/mẫu"), `app.js:139` (tooltip "xem ô số" ở chế độ xem lại sự kiện) | Chữ cũ hoặc chữ cố định không còn khớp cấu hình, hoặc gây hiểu nhầm | Sửa docstring thành "(0,5 s)". Lấy `burst_period_s` từ `/api/tags`. Tooltip đổi thành "> 10 V (ngoài dải)" |

Các mục LOW còn để lại từ trước: R2-02, R2-03, R4-04.

### Acceptance criteria (`task_spec.json`)
| # | Tiêu chí | Kết quả | Bằng chứng |
|---|---|---|---|
| 1 | Mô phỏng không tạo splice tự động, không bật ghi dày | Đạt (đã bỏ mô phỏng) | Script B1 PASS |
| 2 | Xem lực / bất thường / post_check chỉ dùng sim=0, ok=1; trả `data_quality` | Đạt | Script "Cửa sổ trộn" PASS. Sự kiện 44: `verdict=real` |
| 3 | id 8/9/10 → `sim_only` | Đạt | Script: 0/509, 0/519, 0/508 |
| 4 | post_check cho break: tụt tốc độ / `break_unconfirmed` | Đạt | Script: pha 3 s và `ok_zero` PASS |
| 5 | POST chặn bấm tay trùng 10 s (409), không chặn sự kiện tự động | Đạt | Script B3 PASS |
| 6 | Nhãn mô phỏng / không dữ liệu; cảnh báo khi verdict ≠ real | Đạt theo code | `/api/events`: 44 `real`, 39–41 `none` |
| 7 | Không ghi Modbus; vòng không chết khi lỗi | Đạt | grep; `collector.py:121-124` |
| 8 | 3 s/mẫu; X10 → nhịp dày 30 s; không lưu trước X10; bấm tay không ghi dày | Đạt (nhịp dày nay là 500 ms, theo tiêu chí 14) | DB thật: 3 s trước 19:08:29, burst đến 19:08:59, sau đó lại 3 s. Không có mẫu burst trước X10 |
| 9 | Không còn mô phỏng: mất PLC → số trống, cảnh báo, không lưu | Đạt | Script B1 PASS |
| 10 | Modbus tự mở socket, thử 2 lần, lỗi có lý do OSError | Đạt | Script: `ConnectionError … (TimeoutError: timed out)` |
| 11 | Ô analog V/%/count, Nm, rpm; ngoài dải tô đỏ; mất PLC "—" | Đạt theo code + GET; chưa kiểm trực quan | `app.js` `renderAoTiles`; `/api/live` R3907 = 1100 → 201 rpm |
| 12 | Kiểm tra 30 s đúng nhịp 3 s; `gap` chỉ khi thiếu mẫu hoặc hở > 2 × save_period_s | Đạt | Sự kiện 44 → `still_running`. Script: các test pha 3 s, hở 15 s, sự kiện cũ PASS |
| 13 | X10/X6/X9 → `splice_sig/at_left/at_right`; live không None; X10 sinh sự kiện "Tự động: X10 = 1" và bật ghi dày | **Đạt (đã thấy trên máy thật)** | `/api/live` cho `false/false/false`. Sự kiện 44 lúc 19:08:29, có 56 mẫu burst. Lưu ý R5-01 (quy tắc X6 trên MySQL) |
| 14 | Sau X10 lưu 1 mẫu/500 ms trong 30 s; bình thường 3 s; bấm tay không ghi dày | Đạt, có lưu ý | 56 mẫu/30 s, tối đa 2/s (R5-03). `ts` trong DB chỉ đến giây (R5-02). Bấm tay: script B3 "không bật ghi dày" PASS |
| 15 | Bỏ biểu đồ Lực căng đặt; 2 biểu đồ V riêng; điểm bất thường đúng đường; ngoài dải ghim mép + đánh dấu, tooltip giá trị thật | Đạt theo code; chưa kiểm trực quan | `index.html` (`chart-brake`, `chart-ao`); `app.js:126-240`. Lệch điểm khi `ts` trùng: R5-02 |
| 16 | Máy về 0 giữa mẫu trước và sau mốc 30 s → `zero_near_limit`, không `late_zero` | Đạt | Script R4-01 PASS (2 test). Biên có lỗ dữ liệu: R5-05 |

### Phạm vi git
- `git status --porcelain`: 13 file `M`, tất cả nằm trong `files_in_scope`, cùng `?? .orchestration/` (hồ sơ). Không có file rác.
- `config/tags.json` so với HEAD chỉ đổi khóa nhịp lưu: `burst_pre_s` 10→0, `burst_post_s` 15→30, thêm `save_period_s: 3` và `burst_period_s: 0.5`. **Không** đổi địa chỉ, ngưỡng hay tên tag (`x10_splice`/`x6_left`/`x9_right` giữ nguyên, ánh xạ nằm trong code).
- Không đụng `.env`, `docs/plc-map.md`, `backend/frontend/vendor/`, `data/buffer.json`. Lượt kiểm toán này không sửa file mã nguồn nào (MD5_SAME lúc đầu và lúc cuối).

**Tổng:** 0 CRITICAL · 0 HIGH · 2 MEDIUM (R5-01, R5-02) · 5 LOW (R5-03…R5-07) · còn để lại R2-02, R2-03, R4-04 (LOW).

VERDICT: APPROVED
