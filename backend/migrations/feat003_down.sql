-- FEAT-003 · migration XUỐNG (hoàn nguyên về FEAT-002). CHẠY KHI BACKEND ĐÃ DỪNG, rồi chạy lại bản code FEAT-002.
-- CHÚ Ý: MẤT DỮ LIỆU các cột mới (sv, err, ki_off, torque_cmd, torque_dir, pass_torque, base_max_b,
-- rev_pulses, xbits, ybits, mbits). Muốn giữ thì mysqldump 2 bảng trước khi chạy file này.
-- 4 ngõ ra analog trở về không dấu: số âm v thành v + 65536 (vd −205 thành 65331, như bản cũ ghi).

SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION,ERROR_FOR_DIVISION_BY_ZERO';

ALTER TABLE samples2
  MODIFY brake_a INT NULL, MODIFY brake_b INT NULL, MODIFY torque_ao INT NULL, MODIFY speed_ao INT NULL,
  DROP COLUMN sv, DROP COLUMN err, DROP COLUMN ki_off, DROP COLUMN torque_cmd, DROP COLUMN torque_dir, DROP COLUMN pass_torque, DROP COLUMN base_max_b, DROP COLUMN rev_pulses, DROP COLUMN xbits, DROP COLUMN ybits, DROP COLUMN mbits;
UPDATE samples2 SET brake_a = IF(brake_a < 0, brake_a + 65536, brake_a), brake_b = IF(brake_b < 0, brake_b + 65536, brake_b), torque_ao = IF(torque_ao < 0, torque_ao + 65536, torque_ao), speed_ao = IF(speed_ao < 0, speed_ao + 65536, speed_ao)
  WHERE brake_a < 0 OR brake_b < 0 OR torque_ao < 0 OR speed_ao < 0;
ALTER TABLE samples2 MODIFY brake_a SMALLINT UNSIGNED NULL, MODIFY brake_b SMALLINT UNSIGNED NULL, MODIFY torque_ao SMALLINT UNSIGNED NULL, MODIFY speed_ao SMALLINT UNSIGNED NULL;
ALTER TABLE splice_samples
  MODIFY brake_a INT NULL, MODIFY brake_b INT NULL, MODIFY torque_ao INT NULL, MODIFY speed_ao INT NULL,
  DROP COLUMN sv, DROP COLUMN err, DROP COLUMN ki_off, DROP COLUMN torque_cmd, DROP COLUMN torque_dir, DROP COLUMN pass_torque, DROP COLUMN base_max_b, DROP COLUMN rev_pulses, DROP COLUMN xbits, DROP COLUMN ybits, DROP COLUMN mbits;
UPDATE splice_samples SET brake_a = IF(brake_a < 0, brake_a + 65536, brake_a), brake_b = IF(brake_b < 0, brake_b + 65536, brake_b), torque_ao = IF(torque_ao < 0, torque_ao + 65536, torque_ao), speed_ao = IF(speed_ao < 0, speed_ao + 65536, speed_ao)
  WHERE brake_a < 0 OR brake_b < 0 OR torque_ao < 0 OR speed_ao < 0;
ALTER TABLE splice_samples MODIFY brake_a SMALLINT UNSIGNED NULL, MODIFY brake_b SMALLINT UNSIGNED NULL, MODIFY torque_ao SMALLINT UNSIGNED NULL, MODIFY speed_ao SMALLINT UNSIGNED NULL;
DROP TABLE IF EXISTS _feat003_pre;
