# FEAT-002 · GĐ4 — Chấm từng lần nối (`splice_checks`) + ngưỡng riêng từng máy

- **Mức L2** (thêm bảng DB, đổi luật cảnh báo). Mode A. Làm trước GĐ2/GĐ3 theo lời anh: "Làm giai đoạn 4 luôn".
- **Ảnh hưởng DB:** thêm 1 bảng `splice_checks` (không sửa/xoá bảng cũ). Anh chạy `feat002_gd4_up.sql` bằng Navicat như GĐ1.
- **Chỉ đọc PLC.** Kèm luôn bản sửa luật phanh vượt dải (đang chờ commit).

## 1. Dữ liệu hiện có (08:25 ngày 09/12)
| Máy | Số lần nối | Từ lúc |
|---|---|---|
| GM | 6 | 06:32 |
| SB | 8 | 06:21 |
| MB | 5 | 06:45 |
| MC | 10 | 06:31 |
| SC | 74 (+3 đứt) | 08/12 15:28 |

→ 4 máy mới mới có **5–10 lần nối**, chưa đủ để chốt ngưỡng (cần ~1 tuần, ~50+ lần/máy). GĐ4 chia 2 bước:
- **4a (làm ngay):** bảng chấm điểm, tự chấm mọi lần nối, tab Bất thường 5 máy, công cụ đề xuất ngưỡng.
- **4b (khoảng 16/12):** chạy công cụ trên 1 tuần dữ liệu → bảng đề xuất ngưỡng từng máy → **anh duyệt** → ghi `tags.json`, bỏ chữ "ngưỡng tạm".

## 2. Bảng `splice_checks` (bổ sung 2 cột so với plan gốc)
```sql
CREATE TABLE splice_checks (
  event_id   BIGINT PRIMARY KEY,
  machine    CHAR(2) CHARACTER SET ascii NOT NULL,
  ts         DATETIME(3) NOT NULL,
  kind       VARCHAR(16) NOT NULL,          -- splice / break
  verdict    VARCHAR(16) NOT NULL,          -- normal / warning / abnormal / no_data
  n_serious  TINYINT UNSIGNED NOT NULL, n_warning TINYINT UNSIGNED NOT NULL,
  rules      VARCHAR(255) NOT NULL,         -- MỚI: các mã luật đã báo, vd "brake_range_A,dancer_splice_low" (lọc/thống kê theo luật)
  post_check VARCHAR(24),                   -- MỚI: kết quả kiểm tra 30 s (ok_zero / still_running / gap …)
  min_dancer SMALLINT, speed_at_30s SMALLINT UNSIGNED, n_samples SMALLINT UNSIGNED,
  rules_ver  VARCHAR(16) NOT NULL,          -- đổi luật/ngưỡng → tự chấm lại
  checked_at DATETIME NOT NULL,
  KEY ix_machine_ts (machine, ts)
);
```
Không phân vùng (≈ 200 lần nối/ngày, 70 000 dòng/năm). Giữ lâu dài.

## 3. Chấm điểm
- **Khi nào:** luồng `SpliceChecker` trong backend, 10 s/lần: lấy các sự kiện nối/đứt **chưa có** dòng chấm (hoặc `rules_ver` cũ) và đã qua **t0 + 45 s** (đủ 40 s mẫu dày + 30 s kiểm tra quy trình). Mỗi vòng ≤ 50 sự kiện → lần đầu tự chấm lại toàn bộ 108 sự kiện cũ, không chặn gì.
- **Chấm như tab hiện nay** (cùng hàm, cửa sổ −10…+15 s, ngưỡng của đúng máy): `abnormal` nếu có ≥ 1 luật NGHIÊM TRỌNG; `warning` nếu chỉ có CẢNH BÁO; `normal` nếu không có gì; `no_data` nếu không có mẫu PLC thật.
- `rules_ver` = mã phiên bản luật + băm ngưỡng của máy → đổi ngưỡng trong `tags.json` là tự chấm lại máy đó.
- Gom code chấm (hiện nằm trong `api.py`) sang `backend/app/checks.py` dùng chung cho API và luồng chấm.

## 4. API + giao diện
- `GET /api/splice-checks?machine=ALL|GM…&from=&to=&verdict=` — một truy vấn, mặc định 7 ngày.
- `GET /api/splice-checks/stats?from=&to=` — theo máy: tổng lần nối, bình thường / cảnh báo / bất thường, luật hay gặp nhất.
- Tab **Bất thường nối giấy**: bộ lọc máy + khoảng ngày + kết quả; danh sách có nhãn máy và kết quả (màu); bảng thống kê 5 máy ở đầu tab. Bấm "Tra cứu" vẫn mở chi tiết như hiện nay (đúng máy của sự kiện). Không đụng trang trực tiếp (để GĐ2).

## 5. Công cụ đề xuất ngưỡng (4b)
`backend/tools/suggest_thresholds.py` (chỉ đọc DB) — với mỗi máy, trên các cửa sổ nối "bình thường":
| Ngưỡng | Cách đề xuất |
|---|---|
| `dancer_splice_min` | phân vị 1 % của đáy xe con khi nối, trừ biên 10 % |
| `dancer_min` | phân vị 0,5 % xe con lúc chạy thường (ngoài nối) |
| `dancer_max` | phân vị 99,5 % xe con lúc chạy thường |
| `torque_pct_warn` / `_hmi_max` | giữ 45 / 50 (giới hạn HMI, giống nhau 5 máy) — chỉ báo nếu máy nào thường chạy > 40 % |
| `speed_warn_mpm` | phân vị 99,5 % tốc độ + 10 % |
In bảng: hiện tại ↔ đề xuất ↔ số lần nối dùng để tính ↔ số lần nối sẽ đổi kết quả nếu áp dụng. **Không tự ghi `tags.json`.** Chạy thử ngay trên dữ liệu hiện có để anh xem mẫu báo cáo.

## 6. File
Mới: `backend/app/checks.py`, `backend/tools/suggest_thresholds.py`, `backend/migrations/feat002_gd4_{up,down}.sql`. Sửa: `api.py`, `collector.py` (thêm luồng chấm), `models.py` (bảng `splice_checks`), `db.py` (kiểm tra bảng có chưa), `analysis.py` (đã sửa luật phanh, thêm `RULES_VER`), `frontend/{app.js,index.html,style.css}`, `README.md`.

## 7. Bảng đối chiếu (L2)
| # | Ca | Kết quả phải ra |
|---|---|---|
| 1 | Chấm lại 108 sự kiện cũ | Số điểm bất thường / luật của từng sự kiện **trùng khớp** `/events/{id}/anomalies` (baseline `test_logs/baseline_brake/` + luật phanh mới); #49, #52 = `abnormal` với `brake_range_A` |
| 2 | Lần nối mới | Có dòng chấm trong ≤ t0 + 60 s; không chấm trước t0 + 45 s |
| 3 | Đổi ngưỡng 1 máy | Chỉ các dòng của máy đó được chấm lại (rules_ver mới) |
| 4 | Mất DB lúc chấm | Không mất, vòng sau chấm tiếp; không chặn luồng đọc PLC |
| 5 | Thiếu bảng (chưa chạy migration) | Backend vẫn chạy, `/health` báo "chưa có bảng splice_checks", tab hiện thông báo |
| 6 | Thống kê | Tổng theo máy = COUNT(events) cùng khoảng ngày |

## 7b. Bản 2 — sửa theo phản biện `plan_review_gd4.md` (22 điểm)
**Kỹ thuật (em tự sửa, không đổi nghiệp vụ):**
- (#1) Kiểm tra bảng `splice_checks` là hàm riêng của luồng chấm + API chấm; **không** đụng `schema_ready`/luồng ghi. Thiếu bảng → luồng chấm ngủ 60 s, `/health.checks = "missing"`, mẫu vẫn ghi DB bình thường.
- (#3, #10) Chỉ chấm khi: bộ đệm rỗng, hàng đợi ghi không tồn, **và** DB đã có mẫu của máy đó ≥ t0 + 35 s (hoặc đã quá t0 + 5 phút thì mới chấp nhận `gap`). Nạp mẫu **chỉ từ DB**, lỗi DB → bỏ vòng (không lấy bộ đệm). Chỉ chấm sự kiện id > 0. Dòng `no_data/gap` được chấm lại trong 2 giờ đầu.
- (#7) `rules_ver` = `RULES_VER` + băm(ngưỡng máy + mọi hằng số luật/kiểm tra 30 s + nhịp lưu + cửa sổ). Có test: mã nguồn luật đổi mà quên tăng `RULES_VER` → test hỏng.
- (#8) Mỗi vòng: sự kiện **chưa chấm trước** (mới nhất trước), sau đó ≤ 20 dòng chấm lại. `/health` báo số đang chờ.
- (#9) Ghi bằng `INSERT … ON DUPLICATE KEY UPDATE`, mỗi sự kiện một giao dịch; lỗi 1 sự kiện → bỏ qua 10 phút, luồng không chết.
- (#11) Mọi truy vấn chấm/thống kê **JOIN events** (sự kiện bị xoá thì không hiện), mỗi giờ dọn dòng thừa.
- (#12) Cửa sổ có < 50 % số mẫu kỳ vọng hoặc kiểm tra 30 s = `gap` → kết quả `no_data` (không ra "bình thường" trơn). Lưu thêm `data_quality`.
- (#6) Bảng đối chiếu so với **baseline lưu trước khi gom code** (`baseline_brake/`, 105 sự kiện + #49/#52 theo `brake_range_test.log`) và kèm bảng số kết quả theo máy để anh xem.
- (#14, #15) Công cụ ngưỡng: "chạy thường" = M4=1 và tốc độ > 20 và ngoài [t0−1, t0+30] mọi lần nối; "nối thành công" lấy theo kiểm tra 30 s (máy vẫn chạy, không đứt trong 60 s), không theo ngưỡng cũ; đáy xe con lấy từ mẫu dày 8 Hz; in n/min/P5/P10/trung vị; **n < 30 lần nối thành công thì không đề xuất**, chỉ in số liệu. Tập trung `dancer_min`, `dancer_splice_min`.
- (#17, #18, #19, #22) Cột đếm SMALLINT, `rules` 512 ký tự lọc bằng `FIND_IN_SET`, thêm index `ts`; cần **khởi động lại backend**; test đổi ngưỡng dùng cấu hình tạm, không sửa `tags.json`.

**Nghiệp vụ — cần anh chốt (C1–C6, em đề xuất):**
| # | Câu hỏi | Em đề xuất |
|---|---|---|
| C1 | Ấn nối xong mà máy dừng trong 30 s (đứt khi nối) | Kết quả riêng **"nối hỏng"** (đỏ đậm), xếp trên "bất thường" |
| C2 | Sự kiện Đứt (bấm tay) | Không chấm riêng; gắn vào lần nối gần nhất trước nó ≤ 60 s → lần nối đó "nối hỏng"; thống kê đếm số lần đứt riêng |
| C3 | Một lần nối có cả X10 tự động + bấm tay | Đếm **1 lần**, ưu tiên X10, coi là cùng lần nối nếu cách nhau ≤ 30 s (bấm tay đó hiện nhãn "trùng") |
| C4 | Đổi luật khi mẫu lần nối cũ đã hết hạn | **Giữ kết quả cũ**, ghi "chấm theo luật cũ" |
| C5 | Ngưỡng theo máy (4b) | Chỉ `dancer_min`, `dancer_splice_min`; máy < 30 lần nối thành công thì chưa đề xuất |
| C6 | Sự kiện trùng #69 | Xoá trước khi bật luồng chấm (anh chạy câu DELETE em đưa, hoặc cho em chạy) |

## 7c. Bản 3 — anh Dũng chốt C1–C6 (09/12)
Nguyên văn: "C1 có một trường hợp nữa là sau khi nối có thể dừng máy ko hẳn đứt giấy, hiện tại tôi chưa có phương án phân biệt được. C2: đúng, chọn lần nào là lần có vấn đề hoặc tick chọn trước lần nối giấy nào? Sau đó chọn là có vấn đề, ngoài đứt giấy có thể có các vấn đề khác nữa, C3: ko qua bấm tay nữa, 100% nối giấy đều qua x10, C4: oki, C5: oki, C6: em chạy luôn đi"

- **C1 → kết quả `stopped` "Máy dừng sau nối — cần xác nhận"** (không gọi là "nối hỏng", vì máy dừng chưa chắc là đứt). Kiểm tra 30 s ra máy dừng (`ok_zero`, `zero_near_limit`, `late_zero`) → `stopped`, mã luật `stop_after_splice`. Người vận hành xác nhận nguyên nhân bằng C2.
- **C2 → người vận hành đánh dấu vấn đề cho từng lần nối.** Trong tab Bất thường: tick chọn một lần nối → chọn loại vấn đề + ghi chú → Lưu (bỏ đánh dấu được). Bảng mới **`splice_marks`** (không bị luồng chấm ghi đè):
  ```sql
  CREATE TABLE splice_marks (
    event_id BIGINT PRIMARY KEY, issue VARCHAR(32) NOT NULL, note VARCHAR(255) NOT NULL DEFAULT '',
    marked_at DATETIME(3) NOT NULL
  );
  ```
  Loại vấn đề (danh sách trong code, sửa dễ): **Đứt giấy · Dừng máy (không đứt) · Mối nối hở/lệch · Nhăn/gấp giấy · Khác**. Thống kê theo máy có thêm số lần theo từng loại vấn đề.
- **C3 → chỉ chấm và thống kê lần nối X10 (sự kiện tự động).** Sự kiện bấm tay cũ (11 nối + 3 đứt của SC) vẫn xem được, nhãn "bấm tay (cũ)", không chấm, không thống kê. Bỏ nút "Nối" bấm tay; nút "Đứt" đổi thành "Đánh dấu vấn đề" (mở tab Bất thường ở lần nối X10 gần nhất của máy đó).
- **C4** giữ kết quả cũ khi mẫu đã hết hạn (ghi "chấm theo luật cũ"). **C5** đồng ý. **C6** đã xoá #69 (Claude chạy theo lời anh, 09/12).

## 8. Câu hỏi cho anh (bản 1 — đã được trả lời "Duyệt")
1. Kết quả 4 mức **bình thường / cảnh báo / bất thường / không có dữ liệu** (bất thường = có ít nhất 1 lỗi NGHIÊM TRỌNG) — đồng ý?
2. Ngưỡng: làm 4a ngay, **4b chốt ngưỡng sau ~1 tuần** (khoảng 16/12) khi anh duyệt bảng đề xuất — đồng ý?
3. Bản sửa luật phanh vượt dải: gộp vào commit GĐ4 hay commit riêng ngay bây giờ?
