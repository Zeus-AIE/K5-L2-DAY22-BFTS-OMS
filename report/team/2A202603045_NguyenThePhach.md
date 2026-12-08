# Báo cáo cá nhân Day 22 OMS — Nguyễn Thế Phách (2A202603045)

## Phần việc phụ trách

- **Vai trò**: Người C — Sửa prelabel OMS & hỗ trợ hạ tầng CVAT (gói ca sáng `class-a`).
- **Phạm vi ảnh & loại nhãn**:
  - Sửa và bổ sung box OMS (`person`, `child_seat`, `item` và đầy đủ thuộc tính) trên 10 ảnh có prelabel nhiễu `d22_wa11.jpg`–`d22_wa20.jpg` khởi tạo từ `data/prelabels/work_noisy.xml`.
  - Hỗ trợ thiết lập task CVAT, nạp Raw JSON schema và kiểm tra kích thước ảnh gốc khi upload/export.

## Đóng góp và kiểm chéo

- **Sửa sạch prelabel nhiễu (`data/prelabels/work_noisy.xml`) trên `10` ảnh `d22_wa11.jpg`–`d22_wa20.jpg`**:
  - Đưa tập `wa11–wa20` từ **`19` boxes (`3 ERROR`, `1 R_DUP_SEAT`)** lên **`24` boxes (`0 ERROR`)**, sửa `10/10` ảnh không giữ nguyên lỗi prelabel:
    - Sửa **`1` lỗi layout ghế `S1 -> S3`** (`d22_wa11.jpg` `865da63d190cf090-b1`, ghế hàng trước `not_present` theo `zoe_rear_v1`).
    - Sửa **`2` lỗi thiếu `belt` (`E_SCHEMA`)** trên `d22_wa12.jpg` (`aa8c7f45444d6f79-b1`) và `d22_wa19.jpg` (`d040befb22eec86a-b2`).
    - Xóa **`1` box `person` trùng lặp** tại `S3` trên `d22_wa14.jpg` (`IoU=0.97`, hết cảnh báo `R_DUP_SEAT`).
    - Sửa **`3` nhãn lớp gán nhầm `person -> item`** trên `wa12`, `wa16`, `wa19`; tách `person adult` thành `child_seat + child` trên `wa15`; và bổ sung **`6` đối tượng bị thiếu** (`4` trẻ em ở `wa13, wa17, wa18, wa20`, `1` người lớn ở `wa11`, `1` `child_seat` ở `wa15`).
- **Kiểm chéo từ `before -> after` & đối chiếu Người D (`wa11, wa13, wa15, wa17`)**:
  - Cập nhật bản cuối (`exports/after/oms.xml`): giải quyết toàn bộ `5` cảnh báo `R_CHILD_REVIEW_FLAG -> 0` bằng cách bật `can_review=true` cho cả `5` ca trẻ (`wa13, wa15, wa17, wa18, wa20`), sửa `belt` của `d22_wa12.jpg` (`unknown -> not_fastened`) và siết gọn cạnh trên `d22_wa18.jpg` (`a9386ad6dd959ee4-b1`: `ytl 380.1 -> 385.8`).
  - Đối chiếu độc lập với Người D trên `wa11, wa13, wa15, wa17` đạt `label/seat/age/can_review agreement = 1.0 (κ=1.0)`, riêng ca tranh luận `d22_wa13.jpg` (`a227a59d85cedf62-b2`, trẻ ở `S3`: `not_fastened` vs `unknown`) được Reviewer kiểm tra dây đỏ thả dọc sau lưng ghế và chốt giữ `not_fastened`.

## Bằng chứng

- Phạm vi ảnh phụ trách: `d22_wa11.jpg`–`d22_wa20.jpg` (OMS, `24` boxes cuối cùng).
- Mã `annotation_uid`, `prelabel-study` & mục `qc/review_log.csv` liên quan:
  - `865da63d190cf090-b1/-b2` (`wa11`), `aa8c7f45444d6f79-b1/-b2` (`wa12`), `a227a59d85cedf62-b1/-b2/-b3` (`wa13`), `16596c5ce08d9d01-b1` (`wa14`), `74ee075b719f8332-b1/-b2/-b3` (`wa15`), `733b1d15820c5582-b1/-b2` (`wa16`), `1de5b86e08166adf-b1/-b2/-b3` (`wa17`), `a9386ad6dd959ee4-b1/-b2/-b3` (`wa18`), `d040befb22eec86a-b1/-b2` (`wa19`), `693a2f20979fcd5f-b1/-b2/-b3` (`wa20`) — đối chiếu kết quả `prelabel-study` và `10` dòng `wa11–wa20` trong `qc/review_log.csv`.
