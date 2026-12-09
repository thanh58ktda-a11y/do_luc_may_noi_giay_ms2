# FIX-002 · Báo cáo kiểm toán code

## Vòng 1 — subagent — 09/12/2026 21:55

**Kết luận: 0 CRITICAL, 0 HIGH, 0 MEDIUM, 8 LOW → APPROVED.** Hằng số PLC khớp ladder ở cả 5 máy. Biên so sánh khớp đúng `>`/`<` của PLC. Chạy lại test được 46/46. Chạy lại bảng đối chiếu (chỉ đọc) ra đúng như hồ sơ. `rules_ver` đổi ở cả 5 máy.

### Kiểm chứng đã chạy (output thật)
| Lệnh | Kết quả |
|---|---|
| `.venv\Scripts\python.exe -m compileall -q backend\app` | rc=0 |
| `node --check backend/frontend/app.js` | rc=0 |
| `fix002_rules_test.py` | `KẾT QUẢ: 46 đạt, 0 lỗi`, rc=0 |
| `fix002_recon.py` (chỉ đọc DB) | 263 lần nối, 0 lỗi; bảng trước/sau và 16 lần đổi **trùng từng dòng** với `test_logs/fix002_recon.log` |
| Script riêng của người kiểm toán (chỉ đọc, ở scratchpad): `rules_ver` mới so với dòng đang lưu | GM `g5.0-096b720a9c`, SB/SC `g5.0-f63536a47a`, MB `g5.0-2b72a54b7a`, MC `g5.0-f394cd6d6f`. 263/263 dòng đang lưu là `g4.2-66fffc5d52` → **DIFF ở cả 5 máy** → tự chấm lại |
| Script riêng: phân bố Δt giữa 2 mẫu `samples2` liên tiếp, 09/12 06:00–22:00 | ≤1,2 s: ~98,8 %; 1,2–1,5 s: ~0,4 %; 1,5–3 s: ~0,8 %; >3 s: <0,4 % (cả 5 máy) |
| Script riêng: các ca biên (dữ liệu dựng) | xem R1-07 |
| `git status --porcelain` + md5 8 file trước/sau khi kiểm toán | không đổi (người kiểm toán không sửa file nào ngoài báo cáo này) |

### 1. Chuẩn kiểm toán của dự án
| Hạng mục | PASS/FAIL | file:dòng |
|---|---|---|
| Chỉ đọc PLC: không có `write_register/write_coil(s)` trong `backend/` | PASS | grep `backend/` không có kết quả; FIX-002 không sửa `collector.py`/`machine.py` |
| Không trộn dữ liệu mô phỏng: luật chạy trên mẫu `is_real` | PASS | `api.py:520-529` (`_split` → `real`), `checks.py:112-113` (`pre_speeds` lấy từ `real`) |
| Lỗi không làm chết vòng thu thập: phần sửa nằm ở luồng chấm/API, không nằm ở luồng đọc 8 Hz; mọi truy cập `pp[...]`/`speed` đều có kiểm None; luồng chấm có `try/except` | PASS | `analysis.py:246-256`, `checks.py:194-203, 256-262` |
| Frontend offline, không gọi CDN | PASS | `index.html`, `app.js`: không có URL ngoài |
| Không đổi schema; `verdict 'idle'` (4 ký tự) vừa cột `VARCHAR(16)` | PASS | `checks.py:46` |
| `splice_marks` không bị đụng | PASS | FIX-002 không sửa đoạn ghi `splice_marks` (chỉ `api.py:803-825`, có từ trước); `_cleanup` có từ trước |
| Vùng cấm `config/tags.json`: anh đã cho sửa (Q3) | PASS | `state.json` (PLAN_APPROVED), `config/tags.json:53-59` |

### 2. Đối chiếu hằng số PLC theo máy (ladder `mnemonic_<MÁY>.txt`)
Khối xoá PID: `ORGF > R500 lo; ANDF < R500 hi; (OR S10/M5) → OUT TR0; AND NOT T15 → RST R528; T15 .01 100`. Ở SC/SB khối này nằm ở dòng 1244-1261 / 1235-1252, ở MC/MB/GM nằm ngay sau `D : R528`. Khối R3907 = 0 là `ORGF < R114 n; AND NOT X8; MOV 0 → R3907`. Khối R3904 = Base là `ORGF < R114 n; MOV R544 → R3904`.

| Máy | Khoá | plan | ladder | Khớp? |
|---|---|---|---|---|
| SC | pid_rst_lo / hi | 1500 / 2000 | `> R500 1500`, `< R500 2000` | Đúng |
| SC | ao_zero_speed | 5 | `< R114 5` (dòng 746-752) | Đúng |
| SC | brake_base_speed | 20 | `< R114 20 → R544→R3904` (dòng 1429-1434) | Đúng |
| SB | pid_rst_lo / hi | 1500 / 2000 | `1500` / `2000` | Đúng |
| SB | ao_zero_speed | 5 | `< R114 5` (737-743) | Đúng |
| SB | brake_base_speed | 20 | `< R114 20` (1403-1408) | Đúng |
| MC | pid_rst_lo / hi | 1500 / 2000 | `1500` / `2000` | Đúng |
| MC | ao_zero_speed | 10 | `< R114 10` (758-764) | Đúng |
| MC | brake_base_speed | 15 | `< R114 15` (1481-1486) | Đúng |
| MB | pid_rst_lo / hi | 1800 / 2000 | `1800` / `2000` | Đúng |
| MB | ao_zero_speed | 10 | `< R114 10` (741-748) | Đúng |
| MB | brake_base_speed | 15 | `< R114 15` (1379-1384) | Đúng |
| GM | pid_rst_lo / hi | 2000 / 2500 | `2000` / `2500` | Đúng |
| GM | ao_zero_speed | 5 | `< R114 5` (737-743) | Đúng |
| GM | brake_base_speed | 20 | `< R114 20` (1489-1494) | Đúng |

Cấu hình: SB/SC dùng mặc định `tags.py:25-28` (= SC). GM/MB/MC ghi đè ở `config/tags.json:53-59`. Ngưỡng chung trên cùng của `tags.json:8-16` không ghi đè 4 khoá này. `speed_mpm` = R114, uint16, hệ số 1 (`tags.json:26`), nên so trực tiếp với hằng số ladder là đúng đơn vị.

Biên so sánh khớp ladder (đã chạy ca biên):
- `rst_lo < pos < rst_hi` ứng với `>`/`<`. GM 1990→2000 vẫn báo, 1990→2001 không báo.
- `speed >= base_speed` ứng với PLC `< base` thì về Base. Tốc độ 20 tính là đang chạy.
- `speed >= ao_zero_speed` ứng với PLC `< ao` thì đặt 0. Tốc độ 5 vẫn báo.

### 3. Soát logic `detect_anomalies` (`analysis.py:201-342`)
- **Mốc vào dải** (`:248-253`): mốc được ghi khi mẫu hiện tại trong dải và `prev` (không phải `pp`) ngoài dải. Dùng `prev` là đúng ý: khi có khe hở > 1,2 s, mốc thật t_e ≤ ts nên t_e + 1 s ≤ ts + 1,2 s. Cửa sổ miễn trừ vì thế phủ hết phần còn lại của lần xoá và không bỏ sót.
  - Ra khỏi dải thì đặt lại mốc. Ra rồi vào lại thì có mốc mới, khớp hành vi PLC (T15 đặt lại khi TR0 tắt).
  - Hai trường hợp còn hở: mẫu trước có `dancer_pos = None`, và cửa sổ bắt đầu khi xe con đã ở trong dải. Cả hai đều có thể báo nhầm (xem R1-03), nhưng chỉ ở mức `warning`.
- **Cổng Δt ≤ 1,2 s** (`:246`): các luật dùng `pp` là `brake_jump`, `pid_reset`, `torque_jump`, `speed_zero`, `speed_drop`, `speed_limit_zero` và mốc kẹp phanh. Đủ như plan §3.1.
  - Các luật còn dùng `prev`: `dancer_min/dancer_splice_low` (`:259-260`), `at_left` (`:337`) và mốc vào dải. Đây là phát hiện sườn, không phải so 2 giá trị, nên dùng `prev` là đúng.
  - Ở nhịp 1 s, khoảng 0,4 % cặp mẫu rơi vào 1,2–1,5 s (trễ một vòng đọc 8 Hz → 1,25 s) và bị bỏ (R1-01). Trong cửa sổ chấm [−10, +15] s đã có mẫu dày 8 Hz nên ảnh hưởng nhỏ.
  - Bảng đối chiếu chỉ mất phát hiện ở GM 117 và MB 127/151. Cả ba đều là cặp mẫu cách 1,1–3,2 s, và verdict không đổi.
- **`running`** (`:255-256`): cần cả hai mẫu ≥ `brake_base_speed` và có `pp`. Điều kiện này che `brake_jump/pid_reset/torque_jump` khi tốc độ dưới mức Base. Như vậy đúng ladder, vì dưới mức này R3904 = R544 nên bước nhảy phanh là thiết kế.
  - Trường hợp dừng thật vẫn có `speed_zero` và kiểm tra 30 s (`stop_after_splice`) bắt, nên không mất trường hợp đáng báo của verdict.
- **`pid_reset` → `warning`** (`:313-322`) đúng theo Q1.
- **`speed_limit_zero`** (`:330-335`) đúng ladder, chỉ bỏ qua điều kiện `NOT X8` vì chưa đọc X8 (R1-04).
- **Mốc kẹp phanh** dùng `pp`. Nếu kẹp bắt đầu đúng lúc mất mẫu > 1,2 s thì `brake_clamp_long_*` không bao giờ được xét (đã chạy ca dựng, R1-02).

### 4. Soát `grade` (`checks.py:103-136`)
- Thứ tự `no_data → idle → stopped → abnormal → warning → normal` đúng plan. `idle` vẫn giữ `rules`/`n_serious`/`n_warning`, không thêm `stop_after_splice`. Đúng Q2: bảng đối chiếu cho thấy lần `idle` bỏ `stop_after_splice`.
- Không có mẫu nào trong [X10 − 3 s, X10] (khe hở 3–6 s, chưa tới `HOLE_MAX_S`) thì rơi xuống `stopped` (R1-05).
- `/splice-checks/stats` (`api.py:779-784`) khởi tạo `{v: 0 for v in checks.VERDICTS}` nên `s["idle"]` tồn tại và không lỗi KeyError. Bộ lọc `verdict=idle` đi qua nhánh `checks.VERDICTS` (`api.py:723`).
- Giao diện:
  - `VERDICT_LABEL.idle` có ở `app.js:703`.
  - Có cột thống kê (`app.js:828, 835`) và option lọc (`index.html:120`).
  - Có lớp `.tag.v-idle` (`style.css:322`).
  - Đã đổi `?v=20261209c` ở cả css và js (`index.html:8, 178`).
- `IDLE_PRE_S`, `IDLE_SPEED_MPM` không nằm trong `_SCHED` nên được tính vào băm `rules_ver`. `VERDICTS` nằm trong `_SCHED`, đúng vì danh sách này không ảnh hưởng kết quả chấm.

### 5. Tự chấm lại
`rules_ver` của cả 5 máy đổi vì ba lý do: ngưỡng có thêm 4 khoá, `RULES_VER` lên `g5.0`, và băm mã nguồn `analysis`/`grade` đổi. Đã kiểm thật: 263/263 dòng DIFF. Luồng chấm lại 20 dòng mỗi vòng 10 s, nên chấm xong 263 dòng mất khoảng 2–3 phút sau khi khởi động lại. Nếu chấm lại ra `no_data` thì luồng giữ dòng cũ (C4, có từ trước).

### 6. Bảng finding
| ID | Mức | file:dòng | Nguyên nhân | Cách sửa cụ thể |
|---|---|---|---|---|
| R1-01 | LOW | `analysis.py:175` | `MAX_PAIR_GAP_S = 1.2` bỏ cả cặp mẫu chỉ trễ một vòng đọc (1,25 s). Theo dữ liệu 09/12, khoảng 0,4 % cặp mẫu ở nhịp 1 s rơi vào 1,2–1,5 s | Đặt 1,3, hoặc tính theo cấu hình `save_period_s + 2/poll_hz` (= 1,25) cộng dung sai. Nếu đổi thì thêm ca test 1,25 s |
| R1-02 | LOW | `analysis.py:269-279` | Mốc bắt đầu kẹp phanh dùng `pp`. Kẹp bắt đầu đúng lúc mất mẫu (100 → 4096 cách 1,5 s) thì `clamp_since` không được ghi, nên kẹp 7 s vẫn không báo `brake_clamp_long_*` (đã chạy ca dựng). Gốc là plan §3.1 có đưa "mốc kẹp phanh" vào cổng, nên đây là lựa chọn thiết kế | Cho riêng mốc kẹp dùng `prev` và đặt `clamp_since = ts`. Cách này tính thời gian kẹp ngắn hơn thực tế nên không gây báo nhầm |
| R1-03 | LOW | `analysis.py:249-253` | Mốc vào dải cần `prev.dancer_pos` khác None. Hai trường hợp không ghi được mốc: mẫu trước thiếu R500, và cửa sổ bắt đầu khi xe con đã trong dải. Khi đó PID về 0 theo thiết kế vẫn bị báo `pid_reset` mức warning (đã chạy ca dựng). Thêm nữa, ở MB dải chỉ rộng 200 count; với mẫu 1 s, xe con có thể vượt qua hết dải giữa 2 mẫu. Trong cửa sổ có mẫu dày 8 Hz nên hiếm gặp | Giữ biến `last_pos` = R500 gần nhất khác None (trong ≤ `MAX_PAIR_GAP_S`) để xác định ngoài/trong dải. Có thể miễn thêm khi đoạn thẳng `last_pos → pos` cắt qua `rst_lo`/`rst_hi` |
| R1-04 | LOW | `analysis.py:331-332` | Ladder chỉ đặt R3907 = 0 khi `R114 < ao AND NOT X8`. Code chưa đọc X8 nên miễn cả khi X8 = 1. Nếu X8 = 1 mà R3907 về 0 thì có thể bị che | Ghi chú lại. Khi FEAT-003 đọc thêm X8 thì thêm điều kiện `not r.get("x8")` |
| R1-05 | LOW | `checks.py:112-116` | `idle` cần ít nhất 1 mẫu trong [X10 − 3 s, X10]. Máy đứng mà mất mẫu 3–6 s trước X10 (chưa thành `no_data`) thì bị xếp `stopped` (đã chạy ca dựng) | Lấy thêm mẫu thật gần nhất trước X10 trong `HOLE_MAX_S` khi khoảng [−3, 0] trống |
| R1-06 | LOW | `checks.py:45` | `IDLE_SPEED_MPM = 5.0` trùng giá trị với `api.ZERO_SPEED_MPM`, nhưng plan §4 ghi dùng `ZERO_SPEED_MPM`. Hai hằng số có thể lệch nhau nếu sau này đổi một chỗ | Thêm ghi chú "giữ bằng api.ZERO_SPEED_MPM", hoặc truyền giá trị vào `grade` |
| R1-07 | LOW | `test_logs/fix002_rules_test.py` | Test thiếu ca biên. Người kiểm toán đã tự chạy các ca này và **hành vi đều đúng/chấp nhận được**. Các ca còn thiếu: `pos == lo/hi` (GM 2000/2500); `speed == base_speed`; `speed == ao_zero_speed`; Δt đúng 1,2 s và 1,25 s; mẫu trước thiếu R500; cửa sổ bắt đầu trong dải; ra rồi vào lại dải; `idle` khi không có mẫu trong [−3, 0]; kẹp phanh qua khe hở; `rules_ver` đổi theo từng máy; `/stats` đếm `idle` | Thêm các ca trên vào test (đặc biệt biên `>`/`<` và Δt) để khoá hành vi khớp ladder |
| R1-08 | LOW | `api.py:779-787` (bản cũ) | Rủi ro khi quay lui: nếu quay về code cũ trong lúc DB đã có dòng `verdict='idle'`, `/splice-checks/stats` bản cũ sẽ gặp `KeyError` ở `s[status] += 1` và trả 500. Lỗi kéo dài tới khi luồng chấm cũ chấm lại hết | Ghi vào hướng dẫn quay lui: sau khi quay về, chờ luồng chấm lại xong (khoảng 3 phút) hoặc chạy `UPDATE splice_checks SET rules_ver=''` (cần anh duyệt) |

Ghi chú ngoài phạm vi (không tính finding):
- Theo `history.md`, test hồi quy FEAT-002 `brake_range_test` T5–T7 và `feat002_gd4_test` R1 đỏ vì so với kết quả luật cũ (#96, #104). Cần cập nhật kết quả gốc của các test này ở việc FEAT-002.
- `feat002_gd1_test` E4 cũng đỏ. Người kiểm toán không chạy lại test này.
- `history.md` không ghi dòng "Duyệt" của anh, chỉ có ở `state.json`. Nên bổ sung để hai hồ sơ khớp nhau.

### 7. Tiêu chí nghiệm thu (`task_spec.json`)
| # | Tiêu chí | Kết quả |
|---|---|---|
| 1 | Hằng số PLC theo máy đúng bảng §2, mặc định = SC | **Đạt**: đối chiếu ladder cả 5 máy (mục 2) và test mục 0 |
| 2 | `pid_reset` không báo khi PID về 0 trong 1,2 s sau khi vào dải, trong bước nối, hoặc khi tốc độ < `brake_base_speed` | **Đạt**: code `:313-322`, test mục 1, ca biên. Hạn chế nêu ở R1-03 |
| 3 | Mọi luật so mẫu trước chỉ so khi Δt ≤ 1,2 s | **Đạt**: các luật so 2 giá trị đều dùng `pp`. Các luật dùng `prev` là phát hiện sườn, đúng ý |
| 4 | `brake_jump/torque_jump` chỉ khi tốc độ ≥ `brake_base_speed` ở cả 2 mẫu; `speed_limit_zero` chỉ khi tốc độ ≥ `ao_zero_speed` | **Đạt** |
| 5 | `idle` khi tốc độ lớn nhất trong [X10 − 3 s, X10] ≤ 5 m/phút; không tính vào stopped/abnormal; có trong bộ lọc, thống kê và nhãn giao diện | **Đạt** (soát code). Phần hiển thị thật trên giao diện **chưa kiểm được**, vì backend đang chạy là bản cũ; để vòng kiểm thử trực quan |
| 6 | Đối chiếu chỉ đọc trước/sau: GM 202, 194, 130, 121, 96 → normal; 4 lần GM nối khi đứng → idle; SC/SB/MC không đổi ngoài dự kiến | **Đạt**: chạy lại trùng log. Có thêm MB #309 → idle; theo history Claude đã kiểm tay (tốc độ 0 suốt 5 s trước X10) |
| 7 | Không có lệnh ghi Modbus; không đổi schema; compileall + node --check + test luật đạt | **Đạt** |

### 8. Kiểm phạm vi git
- So `git_status_before.txt` với hiện tại: FIX-002 chỉ làm 2 file đang sạch thành ` M` là `backend/app/tags.py` và `config/tags.json`. Cả hai đều trong `files_in_scope`.
- `md5_before.txt` → `md5_after_dev.txt`: đổi đúng 8 file trong `files_in_scope`.
- Tìm file mới hơn `md5_before.txt` (trừ `.git`, `.venv`, `__pycache__`, `logs`, `data`): chỉ có 8 file trong scope và hồ sơ `.orchestration/work/FIX-002…`. **Không có file ngoài phạm vi, không có file rác.**
- Người kiểm toán chỉ ghi `review_report.md` này. Script phụ để ở scratchpad của phiên, ngoài repo. `git status` và md5 trước/sau khi kiểm toán trùng nhau.

VERDICT: APPROVED
