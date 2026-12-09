-- FEAT-002 GĐ4 · bảng chấm từng lần nối/đứt (plan_gd4.md §2)
-- Chạy được khi backend đang chạy (chỉ tạo bảng mới, không đụng bảng cũ):
--   Navicat: chuột phải database paper_tension → Execute SQL File → file này
--   hoặc: .venv\Scripts\python.exe backend\migrations\run.py backend\migrations\feat002_gd4_up.sql
-- Backend tự chấm lại toàn bộ sự kiện cũ trong vài phút sau khi có bảng.
-- Lưu ý: trong file này không dùng dấu chấm phẩy trong chú thích/chuỗi (run.py tách lệnh theo dấu đó).

CREATE TABLE IF NOT EXISTS splice_checks (
  event_id     BIGINT NOT NULL,
  machine      CHAR(2) CHARACTER SET ascii NOT NULL,
  ts           DATETIME(3) NOT NULL,
  kind         VARCHAR(16) NOT NULL,
  verdict      VARCHAR(16) NOT NULL,
  n_serious    SMALLINT UNSIGNED NOT NULL,
  n_warning    SMALLINT UNSIGNED NOT NULL,
  rules        VARCHAR(512) NOT NULL DEFAULT '',
  post_check   VARCHAR(24) NULL,
  min_dancer   SMALLINT NULL,
  speed_at_30s SMALLINT UNSIGNED NULL,
  n_samples    SMALLINT UNSIGNED NOT NULL,
  rules_ver    VARCHAR(32) NOT NULL,
  checked_at   DATETIME NOT NULL,
  PRIMARY KEY (event_id),
  KEY ix_splice_checks_machine_ts (machine, ts),
  KEY ix_splice_checks_ts (ts)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Đánh dấu vấn đề do người vận hành chọn cho từng lần nối (luồng chấm không bao giờ ghi bảng này)
CREATE TABLE IF NOT EXISTS splice_marks (
  event_id   BIGINT NOT NULL,
  issue      VARCHAR(32) NOT NULL,
  note       VARCHAR(255) NOT NULL DEFAULT '',
  marked_at  DATETIME(3) NOT NULL,
  PRIMARY KEY (event_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

SELECT 'splice_checks' AS bang, COUNT(*) AS so_dong FROM splice_checks;
SELECT 'splice_marks' AS bang, COUNT(*) AS so_dong FROM splice_marks;
