# FIX-002 · Lịch sử

- 09/12/2026 21:20 — Claude lập plan sau khi đối chiếu 5 chương trình PLC (`D:\May song_2\CTR PLC+HMI`) với dữ liệu thật. Anh Dũng xác nhận: X11 = ON bên trái, OFF bên phải.
- 09/12/2026 — Anh Dũng trả lời Gate PLAN: "Q1: oki, q2: nối khi máy đứng nghĩa là máy dừng ah? Q3: oki, q4: oki". Q1 = hạ pid_reset không giải thích được xuống Cảnh báo; Q3 = được sửa config/tags.json; Q4 = dừng dây chuyền để việc sau. Q2 đang giải thích lại, CHƯA duyệt plan.
- Anh hỏi lấy thêm dữ liệu từ PLC khác trong dây chuyền: Đầu sóng B (.82) / C (.80) có X10 "SS Paper" + encoder tốc độ; Ghép lớp (.62) có X0 ENC-SPD. Đề xuất thành việc riêng (FEAT mới), không gộp FIX-002.
- 09/12/2026 ~21:45 — Code xong. `fix002_rules_test.py` 46/46 đạt. `fix002_recon.py` (chỉ đọc) 263 lần nối: GM bất thường 6→0, cảnh báo 0→1 (#108), dừng 13→9, nối khi máy đứng 0→4; MB dừng 7→6, idle 0→1 (#309, tốc độ 0 suốt 5 s trước X10, đã kiểm tay); SC/SB/MC không đổi.
- Test hồi quy FEAT-002 (`brake_range_test` T5–T7, `feat002_gd4_test` R1) đỏ vì so baseline luật cũ: chỉ lệch #96 (pid_reset vào dải GM) và #104 (speed_limit_zero lúc dừng) — đúng thay đổi cố ý của FIX-002; không sửa test FEAT-002 (ngoài phạm vi). `feat002_gd1_test` E4 đỏ: ca bộ đệm khi mất DB, không liên quan file FIX-002 (chưa kiểm lại trước FIX-002).
- 09/12/2026 ~22:00 — code_audit r1 APPROVED (8 LOW để lại). Chờ anh khởi động lại backend để kiểm thử trực quan + Cổng COMMIT.
- 09/12/2026 22:04 — Theo lời anh ("em khởi động lại và kiểm thử luôn"): Claude dừng backend cũ (pid 68544/98368), chạy lại `run.ps1` ở tab Terminal "backend". Luồng chấm lại xong 22:07: 263/263 dòng `g5.0`, số theo máy khớp đúng `fix002_recon.log`.
- 09/12/2026 ~22:30 — visual_verify r1 PASSED. Sửa LOW tràn ngang (style.css `main > * {min-width:0}`, `?v=20261209d`), đo lại: scrollWidth = clientWidth ở 1366 và 1920.
