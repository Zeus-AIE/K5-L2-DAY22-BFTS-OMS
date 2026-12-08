# Báo cáo cá nhân Day 22 OMS — Nguyễn Huy Vượng (2A202603133)

## Phần việc phụ trách

- **Vai trò**: Người B — Gán nhãn mới OMS & Pose 17 (gói ca sáng `class-a`).
- **Phạm vi ảnh & loại nhãn**:
  - OMS (box + thuộc tính `seat`, `age`, `belt`, `can_review`, `occluded`): gán mới từ ảnh trống trên 5 ảnh `d22_wa06.jpg`–`d22_wa10.jpg`.
  - Pose 17 (skeleton 1–17 + thuộc tính `seat`): gán trên 4 ảnh `d22_wa08.jpg`, `d22_wa09.jpg`, `d22_wa13.jpg`, `d22_wa20.jpg`.

## Đóng góp và kiểm chéo

- **Hoàn thiện gán nhãn lượt 1 (`exports/before/`)**:
  - Thiết lập môi trường `.venv`, cài gói `class-a-student.zip` (`work/images.jsonl`), tạo 2 task CVAT local (`class-a-BFTS-Vuong-OMS` và `class-a-BFTS-Vuong-Pose`) với đúng Raw JSON schema và xuất định dạng `CVAT for images 1.1`.
  - Gán mới toàn bộ **5 ảnh OMS** (`d22_wa06.jpg`–`d22_wa10.jpg`, tổng **9 box**) và **4 ảnh Pose 17** (`d22_wa08.jpg`, `d22_wa09.jpg`, `d22_wa13.jpg`, `d22_wa20.jpg`, tổng **5 skeleton** đủ 17 điểm). Tuân thủ quy ước ID chẵn = bên phải ảnh, ID lẻ = bên trái ảnh, không xoay box (axis-aligned) và gắn `outside=1` cho điểm ngoài khung.
- **Tự kiểm định chéo & xử lý lỗi trước khi bàn giao Reviewer**:
  - Chạy bộ kiểm tra `oms_lab check` và `src/run_bonus.py audit` trên bản export cá nhân trước khi gửi Trưởng nhóm/Reviewer (Lã Thái Hòa), phát hiện và sửa triệt để 4 lỗi:
    1. `d22_wa08.jpg`: sửa box `person` trẻ em từ `seat=S1` (`E_SEAT_LAYOUT`, `R_CHILD_DRIVER`, `B_POSE_BOX_MISMATCH`) về đúng `seat=S3`.
    2. `d22_wa09.jpg`: tăng độ sáng để kiểm tra vùng tối ở `S3`, phát hiện và vẽ bổ sung 1 `child_seat` trống (`seat=S3`) bị khuất bóng.
    3. `d22_wa10.jpg`: sửa `seat` của balo `item` bên phải ảnh từ `S3` sang `S5`.
    4. `d22_wa20.jpg`: sửa thuộc tính `seat` của skeleton trẻ em từ `S3` sang `S5` để khớp với box OMS của Người C (Nguyễn Thế Phách).
  - Sau khi sửa, bản cá nhân đạt **`0 ERROR`** trên `oms_lab check` và `0` lỗi đảo trái/phải (`B_POSE_LR_SWAP`) trên `src/oms_bonus`.
- **Phối hợp kiểm chéo với Reviewer (Lã Thái Hòa) & Người D (Phan Lê Hoàng Phúc)**:
  - Giữ nguyên tính độc lập trên các ảnh trùng phạm vi với Người D (`d22_wa08`, `d22_wa13`, `d22_wa20`) khi bàn giao lượt 1 (`exports/before/`).
  - Sau khi nhận phản hồi review từ Hòa, đã chỉnh sửa đầy đủ để chốt bản cuối (`exports/after/`):
    - `d22_wa09.jpg` (OMS): mở rộng mép trái box `child_seat(S3)` từ `xtl=131.0` ra `xtl=68.0` để ôm hết phần tay cầm đen trong vùng tối.
    - Bật cờ `occluded=1` cho cả 5 box chạm/cắt mép khung ảnh (`d22_wa06`, `d22_wa07`, `d22_wa08 person S5`, `d22_wa09 child_seat S3` và `person S5`).
    - `d22_wa09.jpg` (Pose 17): rà soát lại khớp khuỷu/cổ tay phải ảnh, cập nhật điểm `8` và điểm `10` sang trạng thái `occluded=1`.
- **Các ca khó đã giải quyết**:
  - **`d22_wa09.jpg` (ánh sáng yếu & `UNCERTAIN_SCOPE`)**: người lớn ở `S5` cúi gập sát mép phải ảnh nên phần ngực/mặt/chân bị che hoặc ra ngoài khung (`belt=unknown`, skeleton chỉ có mốc đầu tai ID `5` và dưới 6 điểm `visible` → `R_SCOPE`). Đã giữ nguyên box OMS, gắn `outside=1`/`occluded=1` đúng trạng thái từng khớp và ghi nhận `UNCERTAIN_SCOPE` để Reviewer đối chiếu; đồng thời tăng sáng phát hiện thêm nôi trẻ trống (`child_seat`) ở vùng tối `S3`.
  - **`d22_wa08.jpg` (trẻ em trên `child_seat` & điểm ngoài khung)**: xác nhận `person` ở `S3` là `age=child`, `belt=not_fastened` (dây đỏ treo dọc lưng ghế) và bật `can_review=true` (`R_PENDING`) theo đúng guideline; với người lớn ở `S5`, đặt `outside=1` cho các khớp cổ chân ngoài khung (`16, 17`).
  - **`d22_wa10.jpg` (đồ vật trong vùng tối)**: ngoài hộp vuông ở `S3`, phát hiện thêm balo tối màu nằm trong bóng tối ở `S5` nhờ tăng Brightness trong CVAT và gán đủ 2 `item` đúng ghế.

## Bằng chứng

- **Phạm vi ảnh đã hoàn tất**:
  - OMS (5 ảnh, 9 box): `d22_wa06.jpg` (`1 child_seat`), `d22_wa07.jpg` (`1 child_seat`), `d22_wa08.jpg` (`1 child_seat`, `2 person`), `d22_wa09.jpg` (`1 child_seat`, `1 person`), `d22_wa10.jpg` (`2 item`).
  - Pose 17 (4 ảnh, 5 skeleton): `d22_wa08.jpg` (`S3`, `S5`), `d22_wa09.jpg` (`S5`), `d22_wa13.jpg` (`S3`), `d22_wa20.jpg` (`S5`).
- **Mã annotation & cảnh báo từ checker (`oms_lab check`: `0 ERROR`, `2 REVIEW`)**:
  - `d22_wa08.jpg` — `2e0451039b057f52-b1` (`before`) / `2e0451039b057f52-b2` (`after`, `R_PENDING`: trẻ em ở `S3` đã bật `can_review=true`), và Pose `2e0451039b057f52-p1` (Reviewer đã căn chỉnh thêm khớp gối `id=14, 15` sau IAA).
  - `d22_wa09.jpg` — `bfbfd55b1e3ce714-p1` (`R_SCOPE`: có mốc đầu nhưng dưới 6 điểm `visible` — ca `UNCERTAIN_SCOPE` đã chốt trong `qc/review_log.csv`).
- **Tệp liên quan**: `exports/before/`, `exports/after/`, `qc/review_log.csv` (các dòng `d22_wa06.jpg`–`d22_wa09.jpg`, `d22_wa13.jpg`, `d22_wa20.jpg`), `qc/qc_form.csv`, `report/team/group_report.md`.
