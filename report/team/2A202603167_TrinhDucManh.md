# Báo cáo cá nhân Day 22 OMS — Trịnh Đức Mạnh (2A202603167)

## Phần việc phụ trách

- **Vai trò**: Người A — Gán nhãn mới (gói ca sáng `class-a`).
- **Phạm vi ảnh & loại nhãn**:
  - OMS (box + thuộc tính `seat`, `age`, `belt`, `can_review`, `occluded`): gán mới từ ảnh trống trên 5 ảnh `d22_wa01.jpg`–`d22_wa05.jpg`.
  - Pose 17 (skeleton 1–17 + thuộc tính `seat`): gán trên 4 ảnh `d22_wa01.jpg`, `d22_wa03.jpg`, `d22_wa04.jpg`, `d22_wa05.jpg`.

## Đóng góp và kiểm chéo

- **Gán nhãn mới từ ảnh trống (`exports/before/`)**:
  - OMS (`d22_wa01.jpg`–`d22_wa05.jpg`): hoàn thành `8` boxes đúng layout `zoe_rear_v1` (`0 ERROR`), gồm `4` người lớn (`wa01 S3`, `wa02 S5`, `wa03 S3/S5`), `2` trẻ em (`wa04 S3`, `wa05 S3`) và `2` `child_seat` tương ứng (`wa04 S3`, `wa05 S3`). Cả `2` ca trẻ em (`7fceb871ac636a18-b2` và `ccd364e53932983f-b2`) đều chủ động bật `can_review=true` ngay từ lần gán đầu.
  - Pose 17 (`d22_wa01`, `d22_wa03`, `d22_wa04`, `d22_wa05`): gán `4` skeletons (`wa01 S3`: `11` visible/`2` occluded; `wa03 S3`: `5` visible/`4` occluded, `wa03 S5`: `11` visible/`2` occluded; `wa04 S3`: `15` visible/`2` occluded), tuân thủ đúng quy tắc số chẵn phải ảnh / số lẻ trái ảnh và `outside` cho các điểm ngoài khung/không đủ căn cứ.
- **Kiểm chéo và xử lý ca khó với Reviewer (Người E)**:
  - **Ca khó tối & `OUT_OF_SCOPE` trên `d22_wa05.jpg`**: ảnh rất tối, trẻ sơ sinh (`ccd364e53932983f-b2`) nằm sấp quay mặt vào phía trong ghế trẻ em (`-b1`) nên không quan sát được điểm đầu/vai; đã giữ box `person` với `belt=unknown`, `occluded=true`, `can_review=true` và thống nhất cùng Reviewer đánh dấu `OUT_OF_SCOPE` (`0` skeleton trong `pose.xml`, lý giải rõ `B_POSE_MISSING_PERSON`).
  - **Ca `UNCERTAIN_SCOPE` trên `d22_wa03.jpg` (`S3`)**: người ngồi cúi sâu che phần lớn đầu mặt (`5` điểm visible + tai `id=4` `occluded`, `R_SCOPE`); Reviewer kiểm chéo overlay và điều chỉnh lại vị trí `occluded` của vai `id=7` và khuỷu `id=9` từ vùng tóc về đúng khung xương tay trái ảnh trong `exports/after/pose.xml`.

## Bằng chứng

- Phạm vi ảnh phụ trách: `d22_wa01.jpg`–`d22_wa05.jpg` (OMS, `8` boxes) và `d22_wa01`, `d22_wa03`, `d22_wa04`, `d22_wa05` (Pose, `4` skeletons + `1` `OUT_OF_SCOPE`).
- Mã `annotation_uid` & mục `qc/review_log.csv` liên quan:
  - `4dd4babc76e23466-b1/-p1` (`d22_wa01.jpg`), `3b9f1166138f40e0-b1` (`d22_wa02.jpg`), `9a8d59567e9aa209-b1/-b2/-p1/-p2` (`d22_wa03.jpg` — `R_SCOPE` và sửa `id=7, 9`), `7fceb871ac636a18-b1/-b2/-p1` (`d22_wa04.jpg` — `R_PENDING`), `ccd364e53932983f-b1/-b2` (`d22_wa05.jpg` — `R_PENDING` & `B_POSE_MISSING_PERSON` tại `qc/review_log.csv`).
