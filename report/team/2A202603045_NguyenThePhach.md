# Báo cáo cá nhân Day 22 OMS — Nguyễn Thế Phách (2A202603045)

## Phần việc phụ trách

- **Vai trò**: Người C — Sửa prelabel OMS & hỗ trợ hạ tầng CVAT (gói ca sáng `class-a`).
- **Phạm vi ảnh & loại nhãn**:
  - Sửa và bổ sung box OMS (`person`, `child_seat`, `item` và đầy đủ thuộc tính) trên 10 ảnh có prelabel nhiễu `d22_wa11.jpg`–`d22_wa20.jpg` khởi tạo từ `data/prelabels/work_noisy.xml`.
  - Hỗ trợ thiết lập task CVAT, nạp Raw JSON schema và kiểm tra kích thước ảnh gốc khi upload/export.

## Đóng góp và kiểm chéo

- [Cần điền sau khi hoàn tất gán/review]: Ghi các lỗi prelabel cụ thể đã sửa (lỗi layout `S1` trên `d22_wa11`, thiếu `belt` trên `d22_wa12`/`d22_wa19`, box trùng lặp trên `d22_wa14`, và các đối tượng thiếu/lệch phát hiện thêm từ ảnh gốc), phần kiểm chéo với Người D/Reviewer và một ca đã giải quyết.

## Bằng chứng

- [Cần điền sau khi hoàn tất gán/review]:
  - Phạm vi ảnh: `d22_wa11.jpg`–`d22_wa20.jpg` (OMS).
  - Mã annotation / mục `qc/review_log.csv` / kết quả `prelabel-study`: `[Cần bổ sung]`.
