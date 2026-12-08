# Báo cáo cá nhân Day 22 OMS — Phan Lê Hoàng Phúc (2A202603180)

## Phần việc phụ trách

- **Vai trò**: Người D — Gán độc lập lần hai (Double Annotation, gói ca sáng `class-a`).
- **Phạm vi ảnh & loại nhãn**:
  - Gán độc lập lần hai OMS (từ ảnh gốc, không mở XML của lượt 1 trước khi export) trên 5 ảnh: `d22_wa08.jpg`, `d22_wa11.jpg`, `d22_wa13.jpg`, `d22_wa15.jpg`, `d22_wa17.jpg`.
  - Gán độc lập lần hai Pose 17 trên 3 ảnh: `d22_wa08.jpg`, `d22_wa13.jpg`, `d22_wa20.jpg`.
  - Bàn giao bản gán độc lập cho Reviewer (Người E) đối chiếu và tính độ đồng thuận IAA.

## Đóng góp và kiểm chéo

- **Gán độc lập lần hai (`double-annotation`) tách biệt khỏi nhãn lượt 1**:
  - OMS (`5` ảnh `wa08, wa11, wa13, wa15, wa17`): gán `14` boxes (`0 ERROR`) không mở XML lượt 1 trước khi nộp. Khi chạy `src/run_bonus.py iaa`, bản gán độc lập khớp `14/14` boxes với lượt 1 (`Box F1 = 1.0`, `Mean IoU = 0.9578`, `Min IoU = 0.856`, `IoU pass rate = 1.0`).
  - Pose 17 (`3` ảnh `wa08, wa13, wa20`): gán độc lập `4` skeletons (`0 ERROR`, `0 REVIEW`), khớp `4/4` với lượt 1 (`0` đảo trái/phải, `Mean L2 = 7.7 px` sau tinh chỉnh).
- **Phát hiện sai khác & phối hợp Reviewer giải quyết bất đồng**:
  - **Nhắc chuẩn `can_review=true` trước bước chỉnh cuối**: ở lần đối chiếu đầu (`exports/before/`), bản độc lập của Người D đã bật đúng `can_review=true` cho cả `3` trẻ trên `wa13, wa15, wa17` (khiến chỉ số `can_review agreement` ban đầu mới là `0.625`, `κ=0.25`), giúp phát hiện và thúc đẩy cập nhật `can_review=true` đồng bộ sang `1.0 (κ=1.0)` ở `exports/after/`.
  - **Ca `belt_mismatch` trên `d22_wa13.jpg` (`a227a59d85cedf62-b2`, trẻ `S3`)**: Người D gán thận trọng `unknown` trong khi lượt 1 gán `not_fastened`; Reviewer kiểm tra lại dây đai đỏ buông dọc phía sau ghế không vắt qua thân trẻ và chốt `not_fastened` trong bản cuối.
  - **Ca `occluded` (`7` bất đồng `MINOR`) & Pose `pose_state_disagreement` (`3 MAJOR` trên `wa08 S3/S5`, `wa20 S5`)**: ở bản độc lập, Người D để hầu hết box/điểm khớp ở trạng thái mặc định (`occluded=false` / `visible`); qua kiểm chéo với Reviewer, thống nhất giữ cờ `occluded` theo quy ước cắt mép/che khuất của lượt 1 và dùng tọa độ gối chuẩn xác của Người D trên `d22_wa08.jpg` `S3` (`id=14`: `308.63, 456.06`; `id=15` tiệm cận đầu gối) để tinh chỉnh `exports/after/pose.xml`.

## Bằng chứng

- Phạm vi ảnh phụ trách: OMS (`d22_wa08`, `d22_wa11`, `d22_wa13`, `d22_wa15`, `d22_wa17` — `14` boxes) và Pose (`d22_wa08`, `d22_wa13`, `d22_wa20` — `4` skeletons).
- Báo cáo IAA, `qc/review_log.csv` & mã `annotation_uid` tiêu biểu:
  - Báo cáo IAA OMS (`Box F1=1.0`, `Mean IoU=0.9578`, `label/seat/age/can_review=1.0`) và Pose (`Mean L2=7.7 px`, `LR swaps=0`) trong `report/team/group_report.md`.
  - `2e0451039b057f52-p1/-b3` (`wa08`), `865da63d190cf090-b1/-b2` (`wa11`), `a227a59d85cedf62-b2/-b3` (`wa13`), `74ee075b719f8332-b2` (`wa15`), `1de5b86e08166adf-b1/-b2` (`wa17`), `693a2f20979fcd5f-p1` (`wa20`), cùng các dòng đối chiếu D-IAA trong `qc/review_log.csv`.
