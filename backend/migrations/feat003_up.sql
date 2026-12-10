-- FEAT-003 · Chẩn đoán đứt giấy theo PLC · migration LÊN
-- CHẠY KHI BACKEND ĐÃ DỪNG, SAU feat002_up.sql, sau khi sao lưu (runbook: plan.md FEAT-003 §4.1, README):
--   .venv/Scripts/python.exe backend/migrations/run.py backend/migrations/feat003_up.sql
-- Không xoá dòng nào. 4 ngõ ra analog chuyển sang có dấu: giá trị > 32767 đã ghi = v − 65536
-- (vd 65331 = lệnh phanh −205). Thêm cột tín hiệu mới + xbits/ybits/mbits.
-- Lưu ý: trong file này không dùng dấu chấm phẩy trong chú thích/chuỗi (run.py tách lệnh theo dấu đó).

SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION,ERROR_FOR_DIVISION_BY_ZERO';

-- 0) Ảnh chụp trước khi đổi: số dòng và số giá trị > 32767 của từng cột (feat003_check.sql đối chiếu)
CREATE TABLE _feat003_pre (
  tbl    VARCHAR(32) NOT NULL,
  col    VARCHAR(16) NOT NULL,
  n_rows BIGINT NOT NULL,
  n_big  BIGINT NOT NULL,
  PRIMARY KEY (tbl, col)
) ENGINE=InnoDB;

INSERT INTO _feat003_pre SELECT 'samples2', 'brake_a', COUNT(*), COALESCE(SUM(brake_a > 32767), 0) FROM samples2;
INSERT INTO _feat003_pre SELECT 'samples2', 'brake_b', COUNT(*), COALESCE(SUM(brake_b > 32767), 0) FROM samples2;
INSERT INTO _feat003_pre SELECT 'samples2', 'torque_ao', COUNT(*), COALESCE(SUM(torque_ao > 32767), 0) FROM samples2;
INSERT INTO _feat003_pre SELECT 'samples2', 'speed_ao', COUNT(*), COALESCE(SUM(speed_ao > 32767), 0) FROM samples2;
INSERT INTO _feat003_pre SELECT 'splice_samples', 'brake_a', COUNT(*), COALESCE(SUM(brake_a > 32767), 0) FROM splice_samples;
INSERT INTO _feat003_pre SELECT 'splice_samples', 'brake_b', COUNT(*), COALESCE(SUM(brake_b > 32767), 0) FROM splice_samples;
INSERT INTO _feat003_pre SELECT 'splice_samples', 'torque_ao', COUNT(*), COALESCE(SUM(torque_ao > 32767), 0) FROM splice_samples;
INSERT INTO _feat003_pre SELECT 'splice_samples', 'speed_ao', COUNT(*), COALESCE(SUM(speed_ao > 32767), 0) FROM splice_samples;

-- 1) samples2: nới 4 cột sang INT + thêm cột mới, đổi giá trị, rồi về SMALLINT có dấu
ALTER TABLE samples2
  MODIFY brake_a INT NULL, MODIFY brake_b INT NULL, MODIFY torque_ao INT NULL, MODIFY speed_ao INT NULL,
  ADD COLUMN sv SMALLINT NULL, ADD COLUMN err SMALLINT NULL, ADD COLUMN ki_off SMALLINT NULL, ADD COLUMN torque_cmd SMALLINT NULL, ADD COLUMN torque_dir SMALLINT NULL, ADD COLUMN pass_torque SMALLINT UNSIGNED NULL, ADD COLUMN base_max_b SMALLINT UNSIGNED NULL, ADD COLUMN rev_pulses SMALLINT UNSIGNED NULL, ADD COLUMN xbits BIGINT UNSIGNED NULL, ADD COLUMN ybits INT UNSIGNED NULL, ADD COLUMN mbits SMALLINT UNSIGNED NULL;
UPDATE samples2 SET brake_a = IF(brake_a > 32767, brake_a - 65536, brake_a), brake_b = IF(brake_b > 32767, brake_b - 65536, brake_b), torque_ao = IF(torque_ao > 32767, torque_ao - 65536, torque_ao), speed_ao = IF(speed_ao > 32767, speed_ao - 65536, speed_ao)
  WHERE brake_a > 32767 OR brake_b > 32767 OR torque_ao > 32767 OR speed_ao > 32767;
ALTER TABLE samples2 MODIFY brake_a SMALLINT NULL, MODIFY brake_b SMALLINT NULL, MODIFY torque_ao SMALLINT NULL, MODIFY speed_ao SMALLINT NULL;

-- 2) splice_samples: nới 4 cột sang INT + thêm cột mới, đổi giá trị, rồi về SMALLINT có dấu
ALTER TABLE splice_samples
  MODIFY brake_a INT NULL, MODIFY brake_b INT NULL, MODIFY torque_ao INT NULL, MODIFY speed_ao INT NULL,
  ADD COLUMN sv SMALLINT NULL, ADD COLUMN err SMALLINT NULL, ADD COLUMN ki_off SMALLINT NULL, ADD COLUMN torque_cmd SMALLINT NULL, ADD COLUMN torque_dir SMALLINT NULL, ADD COLUMN pass_torque SMALLINT UNSIGNED NULL, ADD COLUMN base_max_b SMALLINT UNSIGNED NULL, ADD COLUMN rev_pulses SMALLINT UNSIGNED NULL, ADD COLUMN xbits BIGINT UNSIGNED NULL, ADD COLUMN ybits INT UNSIGNED NULL, ADD COLUMN mbits SMALLINT UNSIGNED NULL;
UPDATE splice_samples SET brake_a = IF(brake_a > 32767, brake_a - 65536, brake_a), brake_b = IF(brake_b > 32767, brake_b - 65536, brake_b), torque_ao = IF(torque_ao > 32767, torque_ao - 65536, torque_ao), speed_ao = IF(speed_ao > 32767, speed_ao - 65536, speed_ao)
  WHERE brake_a > 32767 OR brake_b > 32767 OR torque_ao > 32767 OR speed_ao > 32767;
ALTER TABLE splice_samples MODIFY brake_a SMALLINT NULL, MODIFY brake_b SMALLINT NULL, MODIFY torque_ao SMALLINT NULL, MODIFY speed_ao SMALLINT NULL;
