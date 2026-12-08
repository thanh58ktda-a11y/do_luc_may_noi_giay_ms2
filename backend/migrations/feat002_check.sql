-- FEAT-002 · kiểm tra sau migration (chỉ đọc). So với bảng đối chiếu plan.md §7 #1.
SELECT 'legacy_total' AS chi_so, COUNT(*) AS gia_tri FROM samples_legacy_sc;
SELECT 'legacy_real (N)' AS chi_so, COUNT(*) AS gia_tri FROM samples_legacy_sc WHERE ok = 1 AND sim = 0;
SELECT 'legacy_real_burst' AS chi_so, COUNT(*) AS gia_tri FROM samples_legacy_sc WHERE ok = 1 AND sim = 0 AND is_burst = 1;
SELECT 'samples2_SC (phai = N)' AS chi_so, COUNT(*) AS gia_tri FROM samples2 WHERE machine = 'SC';
SELECT 'samples2_ts_est' AS chi_so, COUNT(*) AS gia_tri FROM samples2 WHERE ts_est = 1;
SELECT 'legacy_rows_in_dup_seconds (phai = ts_est)' AS chi_so, COALESCE(SUM(n), 0) AS gia_tri
  FROM (SELECT COUNT(*) n FROM samples_legacy_sc WHERE ok = 1 AND sim = 0 GROUP BY ts HAVING n > 1) d;
SELECT 'splice_samples (phai = legacy_real_burst)' AS chi_so, COUNT(*) AS gia_tri FROM splice_samples;
SELECT 'events_total' AS chi_so, COUNT(*) AS gia_tri FROM events;
SELECT 'events_not_SC (phai = 0)' AS chi_so, COUNT(*) AS gia_tri FROM events WHERE machine <> 'SC';
SELECT 'samples2_partitions' AS chi_so, COUNT(*) AS gia_tri FROM information_schema.PARTITIONS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'samples2';
SELECT 'splice_partitions' AS chi_so, COUNT(*) AS gia_tri FROM information_schema.PARTITIONS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'splice_samples';
