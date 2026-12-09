-- FEAT-002 GĐ4 · hoàn nguyên: xoá bảng chấm (dữ liệu chấm tính lại được từ events + mẫu).
-- Backend vẫn chạy được khi không có bảng (luồng chấm tự tắt, /api/health báo).

-- CẢNH BÁO: splice_marks là dữ liệu người vận hành nhập tay, KHÔNG tính lại được.
-- Sao lưu trước khi chạy:  mysqldump ... paper_tension splice_marks > backup_splice_marks.sql
DROP TABLE IF EXISTS splice_checks;
DROP TABLE IF EXISTS splice_marks;
