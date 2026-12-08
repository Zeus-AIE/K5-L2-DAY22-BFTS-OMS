# Báo cáo cá nhân Day 22 OMS — Nguyễn Huy Vượng (2A202603133)

## Phần việc phụ trách

- **Vai trò**: Người B — Gán nhãn mới OMS & Pose 17 (gói ca sáng `class-a`).
- **Phạm vi ảnh & loại nhãn**:
  - OMS (box + thuộc tính `seat`, `age`, `belt`, `can_review`, `occluded`): gán mới từ ảnh trống trên 5 ảnh `d22_wa06.jpg`–`d22_wa10.jpg`.
  - Pose 17 (skeleton 1–17 + thuộc tính `seat`): gán trên 4 ảnh `d22_wa08.jpg`, `d22_wa09.jpg`, `d22_wa13.jpg`, `d22_wa20.jpg`.

## Đóng góp và kiểm chéo

- **Gán nhãn mới OMS (`wa06–wa10`) & Pose 17 (`wa08, wa09, wa13, wa20`)**:
  - OMS (`d22_wa06.jpg`–`d22_wa10.jpg`): hoàn thành `9` boxes (`0 ERROR`) gồm `3` `child_seat` trống (`wa06 S3`, `wa07 S3`, `wa09 S3`), `1` cặp `child + child_seat` (`wa08 S3`), `2` người lớn (`wa08 S5`, `wa09 S5`), và `2` `item` túi/hành lý đủ kích thước trên `wa10 S3/S5`; chủ động bật `can_review=true` cho trẻ `2e0451039b057f52-b2` (`wa08`).
  - Pose 17 (`4` ảnh, `5` skeletons): hoàn thành đầy đủ `wa08 S3/S5`, `wa09 S5`, `wa13 S3` (`15` visible/`1` occluded) và `wa20 S5` (`14` visible/`2` occluded) theo chuẩn `chẵn = phải ảnh / lẻ = trái ảnh` (`0` lỗi đảo trái/phải khi đối chiếu IAA).
- **Chỉnh sửa từ `before -> after` và kiểm chéo với Người D & Reviewer**:
  - Tự rà soát cập nhật `exports/after/`: bật `occluded=true` cho `5` box bị cắt mép khung hình/che khuất trên `wa06` (`-b1`), `wa07` (`-b1`), `wa08` (`-b3` `S5`), `wa09` (`-b1`, `-b2`); mở rộng `xtl` box `child_seat S3` trên `d22_wa09.jpg` từ `131.0` về `68.0`; và chuyển cổ tay `id=10` bị che bởi thân người trên `d22_wa09.jpg` (`bfbfd55b1e3ce714-p1`) từ `visible` sang `occluded`.
  - **Ca khó & đối chiếu IAA với Người D (`Phan Lê Hoàng Phúc`)**:
    - `d22_wa09.jpg` (`bfbfd55b1e3ce714-p1`, `S5`): người lớn ngả người về phía cửa phải chỉ nhìn rõ `4` điểm + tai `id=5` `visible` (`R_SCOPE` — `UNCERTAIN_SCOPE`), phần ngực bị khuất nên chốt `belt=unknown`.
    - Trên `wa08, wa13, wa20`: kết quả đối chiếu Pose với Người D đạt `Mean L2 = 7.7 px` sau khi thống nhất giữ trạng thái `occluded` chính xác cho các điểm hông/chân bị che (`id=12, 13` trên `wa20 S5` và `wa08`), đồng thời Reviewer điều chỉnh 2 điểm đầu gối `id=14, 15` trên `d22_wa08.jpg` `S3` (`2e0451039b057f52-p1`).

## Bằng chứng

- Phạm vi ảnh phụ trách: `d22_wa06.jpg`–`d22_wa10.jpg` (OMS, `9` boxes) và `d22_wa08`, `d22_wa09`, `d22_wa13`, `d22_wa20` (Pose, `5` skeletons).
- Mã `annotation_uid` & mục `qc/review_log.csv` / IAA liên quan:
  - `27536920911a2cff-b1` (`wa06`), `22da5db6e05d25b9-b1` (`wa07`), `2e0451039b057f52-b1/-b2/-b3/-p1/-p2` (`wa08`), `bfbfd55b1e3ce714-b1/-b2/-p1` (`wa09`), `97140d707cb88cbb-b1/-b2` (`wa10`), `a227a59d85cedf62-p1` (`wa13`), `693a2f20979fcd5f-p1` (`wa20`), cùng các dòng tương ứng trong `qc/review_log.csv` và báo cáo Pose IAA.
