-- FEAT-002 · migration XUỐNG (hoàn nguyên). CHẠY KHI BACKEND ĐÃ DỪNG, rồi chạy lại bản code cũ.
-- CHÚ Ý: dữ liệu ghi SAU khi lên (samples2, splice_samples, sự kiện của 4 máy mới) sẽ mất.
-- Muốn giữ thì sao lưu 2 bảng đó trước khi chạy file này.
DROP TABLE IF EXISTS samples2;
DROP TABLE IF EXISTS splice_samples;
RENAME TABLE samples_legacy_sc TO samples;
DELETE FROM events WHERE machine <> 'SC';
ALTER TABLE events
  DROP INDEX ix_events_machine_ts,
  DROP COLUMN machine,
  MODIFY ts DATETIME NOT NULL;
