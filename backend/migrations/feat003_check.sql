-- FEAT-003 · kiểm tra sau migration lên (chỉ đọc). Chạy TRƯỚC khi mở backend (backend ghi thêm dòng sẽ làm lệch số dòng).
-- Mọi dòng ket_qua phải là KHOP.
SELECT 'samples2.brake_a' AS cot, p.n_rows AS dong_truoc, x.n_rows AS dong_sau, p.n_big AS lon_hon_32767_truoc, x.n_neg AS am_sau, IF(p.n_rows = x.n_rows AND p.n_big = x.n_neg, 'KHOP', 'LECH') AS ket_qua
  FROM _feat003_pre p, (SELECT COUNT(*) AS n_rows, COALESCE(SUM(brake_a < 0), 0) AS n_neg FROM samples2) x
  WHERE p.tbl = 'samples2' AND p.col = 'brake_a';
SELECT 'samples2.brake_b' AS cot, p.n_rows AS dong_truoc, x.n_rows AS dong_sau, p.n_big AS lon_hon_32767_truoc, x.n_neg AS am_sau, IF(p.n_rows = x.n_rows AND p.n_big = x.n_neg, 'KHOP', 'LECH') AS ket_qua
  FROM _feat003_pre p, (SELECT COUNT(*) AS n_rows, COALESCE(SUM(brake_b < 0), 0) AS n_neg FROM samples2) x
  WHERE p.tbl = 'samples2' AND p.col = 'brake_b';
SELECT 'samples2.torque_ao' AS cot, p.n_rows AS dong_truoc, x.n_rows AS dong_sau, p.n_big AS lon_hon_32767_truoc, x.n_neg AS am_sau, IF(p.n_rows = x.n_rows AND p.n_big = x.n_neg, 'KHOP', 'LECH') AS ket_qua
  FROM _feat003_pre p, (SELECT COUNT(*) AS n_rows, COALESCE(SUM(torque_ao < 0), 0) AS n_neg FROM samples2) x
  WHERE p.tbl = 'samples2' AND p.col = 'torque_ao';
SELECT 'samples2.speed_ao' AS cot, p.n_rows AS dong_truoc, x.n_rows AS dong_sau, p.n_big AS lon_hon_32767_truoc, x.n_neg AS am_sau, IF(p.n_rows = x.n_rows AND p.n_big = x.n_neg, 'KHOP', 'LECH') AS ket_qua
  FROM _feat003_pre p, (SELECT COUNT(*) AS n_rows, COALESCE(SUM(speed_ao < 0), 0) AS n_neg FROM samples2) x
  WHERE p.tbl = 'samples2' AND p.col = 'speed_ao';
SELECT 'splice_samples.brake_a' AS cot, p.n_rows AS dong_truoc, x.n_rows AS dong_sau, p.n_big AS lon_hon_32767_truoc, x.n_neg AS am_sau, IF(p.n_rows = x.n_rows AND p.n_big = x.n_neg, 'KHOP', 'LECH') AS ket_qua
  FROM _feat003_pre p, (SELECT COUNT(*) AS n_rows, COALESCE(SUM(brake_a < 0), 0) AS n_neg FROM splice_samples) x
  WHERE p.tbl = 'splice_samples' AND p.col = 'brake_a';
SELECT 'splice_samples.brake_b' AS cot, p.n_rows AS dong_truoc, x.n_rows AS dong_sau, p.n_big AS lon_hon_32767_truoc, x.n_neg AS am_sau, IF(p.n_rows = x.n_rows AND p.n_big = x.n_neg, 'KHOP', 'LECH') AS ket_qua
  FROM _feat003_pre p, (SELECT COUNT(*) AS n_rows, COALESCE(SUM(brake_b < 0), 0) AS n_neg FROM splice_samples) x
  WHERE p.tbl = 'splice_samples' AND p.col = 'brake_b';
SELECT 'splice_samples.torque_ao' AS cot, p.n_rows AS dong_truoc, x.n_rows AS dong_sau, p.n_big AS lon_hon_32767_truoc, x.n_neg AS am_sau, IF(p.n_rows = x.n_rows AND p.n_big = x.n_neg, 'KHOP', 'LECH') AS ket_qua
  FROM _feat003_pre p, (SELECT COUNT(*) AS n_rows, COALESCE(SUM(torque_ao < 0), 0) AS n_neg FROM splice_samples) x
  WHERE p.tbl = 'splice_samples' AND p.col = 'torque_ao';
SELECT 'splice_samples.speed_ao' AS cot, p.n_rows AS dong_truoc, x.n_rows AS dong_sau, p.n_big AS lon_hon_32767_truoc, x.n_neg AS am_sau, IF(p.n_rows = x.n_rows AND p.n_big = x.n_neg, 'KHOP', 'LECH') AS ket_qua
  FROM _feat003_pre p, (SELECT COUNT(*) AS n_rows, COALESCE(SUM(speed_ao < 0), 0) AS n_neg FROM splice_samples) x
  WHERE p.tbl = 'splice_samples' AND p.col = 'speed_ao';
SELECT 'samples2 cot moi (phai = 11)' AS cot, COUNT(*) AS so_cot, IF(COUNT(*) = 11, 'KHOP', 'LECH') AS ket_qua
  FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'samples2' AND COLUMN_NAME IN ('sv', 'err', 'ki_off', 'torque_cmd', 'torque_dir', 'pass_torque', 'base_max_b', 'rev_pulses', 'xbits', 'ybits', 'mbits');
SELECT 'samples2 4 cot co dau (phai = 4)' AS cot, SUM(DATA_TYPE = 'smallint' AND COLUMN_TYPE NOT LIKE '%unsigned%') AS so_cot, IF(SUM(DATA_TYPE = 'smallint' AND COLUMN_TYPE NOT LIKE '%unsigned%') = 4, 'KHOP', 'LECH') AS ket_qua
  FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'samples2' AND COLUMN_NAME IN ('brake_a', 'brake_b', 'torque_ao', 'speed_ao');
SELECT 'splice_samples cot moi (phai = 11)' AS cot, COUNT(*) AS so_cot, IF(COUNT(*) = 11, 'KHOP', 'LECH') AS ket_qua
  FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'splice_samples' AND COLUMN_NAME IN ('sv', 'err', 'ki_off', 'torque_cmd', 'torque_dir', 'pass_torque', 'base_max_b', 'rev_pulses', 'xbits', 'ybits', 'mbits');
SELECT 'splice_samples 4 cot co dau (phai = 4)' AS cot, SUM(DATA_TYPE = 'smallint' AND COLUMN_TYPE NOT LIKE '%unsigned%') AS so_cot, IF(SUM(DATA_TYPE = 'smallint' AND COLUMN_TYPE NOT LIKE '%unsigned%') = 4, 'KHOP', 'LECH') AS ket_qua
  FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'splice_samples' AND COLUMN_NAME IN ('brake_a', 'brake_b', 'torque_ao', 'speed_ao');
