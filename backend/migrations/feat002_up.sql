-- FEAT-002 · Giám sát 5 vị trí · migration LÊN
-- CHẠY KHI BACKEND ĐÃ DỪNG, sau khi sao lưu (xem runbook trong plan.md §3.5):
--   .venv\Scripts\python.exe backend\migrations\run.py backend\migrations\feat002_up.sql
-- Không xoá dữ liệu: bảng samples cũ đổi tên thành samples_legacy_sc.
-- Lưu ý: trong file này không dùng dấu chấm phẩy trong chú thích/chuỗi (run.py tách lệnh theo dấu đó).

SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION,ERROR_FOR_DIVISION_BY_ZERO';

-- 1) Tầng 1: mẫu thường (1 mẫu / giây / máy), chỉ mẫu PLC thật
CREATE TABLE samples2 (
  machine     CHAR(2) CHARACTER SET ascii NOT NULL,
  ts          DATETIME(3) NOT NULL,
  speed_mpm   SMALLINT UNSIGNED NULL,
  speed_raw   SMALLINT UNSIGNED NULL,
  dancer_pos  SMALLINT NULL,
  diameter_mm SMALLINT UNSIGNED NULL,
  dia_scale   SMALLINT UNSIGNED NULL,
  torque_pct  SMALLINT UNSIGNED NULL,
  kp          SMALLINT UNSIGNED NULL,
  p_out       SMALLINT NULL,
  p_ratio     SMALLINT UNSIGNED NULL,
  pid_out     SMALLINT NULL,
  base_max    SMALLINT UNSIGNED NULL,
  base_out    SMALLINT NULL,
  out_vl      SMALLINT NULL,
  brake_a     SMALLINT UNSIGNED NULL,
  brake_b     SMALLINT UNSIGNED NULL,
  torque_ao   SMALLINT UNSIGNED NULL,
  speed_ao    SMALLINT UNSIGNED NULL,
  bits        TINYINT UNSIGNED NOT NULL COMMENT 'b0 X10, b1 X6, b2 X9, b3 M4, b4 M1023',
  ts_est      TINYINT(1) NOT NULL DEFAULT 0 COMMENT '1 = moc ms uoc luong (du lieu cu trung giay)',
  PRIMARY KEY (machine, ts)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
PARTITION BY RANGE COLUMNS(ts) (
  PARTITION p20261208 VALUES LESS THAN ('2026-12-09 00:00:00'),
  PARTITION p20261209 VALUES LESS THAN ('2026-12-10 00:00:00'),
  PARTITION p20261210 VALUES LESS THAN ('2026-12-11 00:00:00'),
  PARTITION p20261211 VALUES LESS THAN ('2026-12-12 00:00:00'),
  PARTITION p20261212 VALUES LESS THAN ('2026-12-13 00:00:00'),
  PARTITION p20261213 VALUES LESS THAN ('2026-12-14 00:00:00'),
  PARTITION p20261214 VALUES LESS THAN ('2026-12-15 00:00:00'),
  PARTITION p20261215 VALUES LESS THAN ('2026-12-16 00:00:00'),
  PARTITION pmax VALUES LESS THAN (MAXVALUE)
);

-- 2) Tầng 2: mẫu dày quanh lần nối (từ 10 s trước tới 40 s sau X10, đủ tốc độ đọc)
CREATE TABLE splice_samples LIKE samples2;
ALTER TABLE splice_samples REMOVE PARTITIONING;
ALTER TABLE splice_samples PARTITION BY RANGE COLUMNS(ts) (
  PARTITION p202612 VALUES LESS THAN ('2027-01-01 00:00:00'),
  PARTITION p202701 VALUES LESS THAN ('2027-02-01 00:00:00'),
  PARTITION pmax VALUES LESS THAN (MAXVALUE)
);

-- 3) Bảng cũ thành bản lưu
RENAME TABLE samples TO samples_legacy_sc;

-- 4) Chuyển mọi mẫu thật cũ sang samples2, KHÔNG bỏ dòng nào.
--    Các mẫu cùng giây (mất ms) được chia đều trong giây theo thứ tự id, đánh dấu ts_est = 1.
INSERT INTO samples2
  (machine, ts, speed_mpm, speed_raw, dancer_pos, diameter_mm, dia_scale, torque_pct, kp, p_out,
   p_ratio, pid_out, base_max, base_out, out_vl, brake_a, brake_b, torque_ao, speed_ao, bits, ts_est)
SELECT 'SC',
       x.ts + INTERVAL ((x.rn - 1) * 1000 DIV x.cnt) * 1000 MICROSECOND,
       ROUND(x.speed_mpm), ROUND(x.speed_raw), ROUND(x.dancer_pos), ROUND(x.diameter_mm),
       ROUND(x.dia_scale), ROUND(x.torque_pct), ROUND(x.kp), ROUND(x.p_out), ROUND(x.p_ratio),
       ROUND(x.pid_out), ROUND(x.base_max), ROUND(x.base_out), ROUND(x.out_vl), ROUND(x.brake_a),
       ROUND(x.brake_b), ROUND(x.torque_ao), ROUND(x.speed_ao),
       (COALESCE(x.splice_sig, 0) | (COALESCE(x.at_left, 0) << 1) | (COALESCE(x.at_right, 0) << 2)
        | (COALESCE(x.run, 0) << 3) | (COALESCE(x.auto_mode, 0) << 4)),
       x.cnt > 1
FROM (SELECT s.*,
             ROW_NUMBER() OVER (PARTITION BY s.ts ORDER BY s.id) AS rn,
             COUNT(*) OVER (PARTITION BY s.ts) AS cnt
      FROM samples_legacy_sc s
      WHERE s.ok = 1 AND s.sim = 0) x;

-- 5) Mẫu ghi dày cũ (is_burst = 1) chép thêm vào splice_samples với cùng mốc ms đã chia
INSERT INTO splice_samples
SELECT s2.* FROM samples2 s2
JOIN (SELECT x.ts + INTERVAL ((x.rn - 1) * 1000 DIV x.cnt) * 1000 MICROSECOND AS ts_ms
      FROM (SELECT s.ts, s.is_burst,
                   ROW_NUMBER() OVER (PARTITION BY s.ts ORDER BY s.id) AS rn,
                   COUNT(*) OVER (PARTITION BY s.ts) AS cnt
            FROM samples_legacy_sc s
            WHERE s.ok = 1 AND s.sim = 0) x
      WHERE x.is_burst = 1) b ON b.ts_ms = s2.ts
WHERE s2.machine = 'SC';

-- 6) events: thời gian có ms + cột máy (dữ liệu cũ = Sóng C), sau đó bỏ giá trị mặc định
ALTER TABLE events
  MODIFY ts DATETIME(3) NOT NULL,
  ADD COLUMN machine CHAR(2) CHARACTER SET ascii NOT NULL DEFAULT 'SC' AFTER id,
  ADD INDEX ix_events_machine_ts (machine, ts);
ALTER TABLE events ALTER COLUMN machine DROP DEFAULT;
