# Báo cáo cá nhân Day 22 OMS — Trịnh Đức Mạnh (2A202603167)

## Phần việc phụ trách

- **Vai trò**: Người A — Gán nhãn mới OMS & Pose 17 (nhóm **BFTS**, lớp K5 L2, ca sáng `class-a`).
- **Phạm vi ảnh & loại nhãn** (theo [TEAM.md](../../TEAM.md)):
  - **OMS** (box + thuộc tính `seat`, `age`, `belt`, `can_review`, `occluded`): gán mới từ ảnh trống (`prelabel=none`) trên 5 ảnh `d22_wa01.jpg`–`d22_wa05.jpg`.
  - **Pose 17** (skeleton 1–17 + thuộc tính `seat`): gán trên 4 ảnh `d22_wa01.jpg`, `d22_wa03.jpg`, `d22_wa04.jpg`, `d22_wa05.jpg` (`d22_wa02.jpg` không yêu cầu pose).

## Đóng góp và kiểm chéo

- **Thiết lập môi trường và gán nhãn lượt 1 (`exports/before/`)**:
  - Khởi tạo `.venv`, cài gói ảnh `class-a-student.zip` (`python -m oms_lab install-pack`), chạy `pytest` (`33 passed`) và `oms_lab preflight` (`OFFLINE_READY`).
  - **OMS (`d22_wa01.jpg`–`d22_wa05.jpg`)**: hoàn thành **`8` boxes** đúng seat map `zoe_rear_v1` (`0 ERROR`), gồm `4` người lớn (`wa01 S3`, `wa02 S5`, `wa03 S3/S5`), `2` trẻ em (`wa04 S3`, `wa05 S3`) và `2` `child_seat` tương ứng (`wa04 S3`, `wa05 S3`). Toàn bộ `2/2` box trẻ em (`7fceb871ac636a18-b2` và `ccd364e53932983f-b2`) đều chủ động bật `can_review=true` ngay từ lần gán đầu.
  - **Pose 17 (`d22_wa01`, `d22_wa03`, `d22_wa04`, `d22_wa05`)**: gán **`4` skeletons** đủ 17 ID theo đúng quy ước chiều ảnh (ID `1` mũi, chẵn `2–16` bên phải ảnh, lẻ `3–17` bên trái ảnh) và gắn `outside=1` cho các khớp ngoài khung hoặc không đủ căn cứ.
  - Tự đối chiếu trực tiếp toàn bộ box và skeleton trên CVAT với ảnh gốc, đồng thời chạy `oms_lab check` và `src/run_bonus.py audit` đạt `0 ERROR` trước khi xuất XML (`CVAT for images 1.1`, tắt *Save images*) bàn giao Trưởng nhóm/Reviewer (Lã Thái Hòa).
- **Kiểm chéo và xử lý ca khó cùng Reviewer (Người E)**:
  - **Ca vùng tối sâu & `OUT_OF_SCOPE` trên `d22_wa05.jpg`**: ảnh rất tối; khi tăng sáng vùng góc dưới trái (`S3`) mới nhận diện rõ ghế sơ sinh đặt ngược chiều (`child_seat` `ccd364e53932983f-b1`) và em bé sơ sinh (`person` `ccd364e53932983f-b2`, lộ 2 bàn chân đi tất trắng và cẳng chân, còn phần đầu/thân trên chìm trong bóng tối sâu). Đã giữ đủ cả 2 box OMS (`age=child`, `belt=unknown`, `occluded=true`, `can_review=true`) để không bỏ sót trẻ, và thống nhất cùng Reviewer đánh dấu **`OUT_OF_SCOPE`** (`0` skeleton trong `pose.xml`, giải trình rõ `B_POSE_MISSING_PERSON`).
  - **Ca `UNCERTAIN_SCOPE` trên `d22_wa03.jpg` (`S3`)**: người ngồi cúi gập sát mép trái che khuất toàn bộ vùng mặt phía dưới; đã đặt 4 điểm mặt úp (`1, 2, 3, 5`) sang `outside`, giữ mốc tai phải ảnh (`id=4`) ở trạng thái `occluded` (`5` điểm `visible` + `4` `occluded` → `R_SCOPE`). Reviewer kiểm chéo overlay và điều chỉnh lại tọa độ `occluded` của vai `id=7` (`176.53, 305.87 -> 185.0, 408.0`) và khuỷu `id=9` (`192.52, 388.92 -> 185.0, 445.0`) về đúng khung tay trái ảnh trong `exports/after/pose.xml`.
  - **Ca chi tiết vùng tối & phân biệt phụ kiện**: trên `d22_wa03.jpg` (`S5`) rà kỹ vùng tối góc dưới phải để mở rộng box ôm trọn ống quần tối màu (`xbr=882`); trên `d22_wa02.jpg` (`S5`) phân biệt dây quần yếm xanh với dây an toàn xe (`belt=not_fastened`); trên `d22_wa04.jpg` (`S3`) kiểm tra kỹ phần mũi/đáy ủng và trạng thái không cài dây vai–hông (`belt=not_fastened`, `can_review=true`).

### Bảng tóm tắt nhãn phụ trách (`exports/after/`)

| Ảnh | OMS (`boxes`) | Pose 17 (`skeletons`) | Ghi chú QC / Review |
|---|---|---|---|
| `d22_wa01.jpg` | `1` `person` (`S3`, `adult`, `not_fastened`, `occ=1`) | `1` (`S3`: `11` vis / `2` occ / `4` out) | Đủ scope (`IN_SCOPE`), `0` lỗi |
| `d22_wa02.jpg` | `1` `person` (`S5`, `adult`, `not_fastened`, `occ=1`) | Không yêu cầu (`pose_required=false`) | Không nhầm dây quần yếm thành dây an toàn |
| `d22_wa03.jpg` | `2` `person` (`S3`, `S5`, `adult`, `not_fastened`, `occ=1`) | `2` (`S3`: `5` vis / `4` occ; `S5`: `11` vis / `2` occ) | `S3` `R_SCOPE` (`confirmed`); sửa `id=7, 9` (`fixed`) |
| `d22_wa04.jpg` | `1` `child_seat` (`S3`, `occ=1`) + `1` `person` (`S3`, `child`, `not_fastened`, `can_review=true`, `occ=0`) | `1` (`S3`: `15` vis / `2` occ / `0` out) | `R_PENDING` (`confirmed`) |
| `d22_wa05.jpg` | `1` `child_seat` (`S3`, `occ=1`) + `1` `person` (`S3`, `child`, `unknown`, `can_review=true`, `occ=1`) | `0` (`OUT_OF_SCOPE`) | `R_PENDING` + `B_POSE_MISSING_PERSON` (`confirmed`) |

## Bằng chứng

- **Phạm vi ảnh đã hoàn tất**: `d22_wa01.jpg`–`d22_wa05.jpg` (OMS: `8` boxes, kích thước `960×640` khớp [qc/pack_manifest.jsonl](../../qc/pack_manifest.jsonl)) và `d22_wa01`, `d22_wa03`, `d22_wa04`, `d22_wa05` (Pose 17: `4` skeletons + `1` `OUT_OF_SCOPE`).
- **Mã `annotation_uid` & mục [qc/review_log.csv](../../qc/review_log.csv) liên quan**:
  - `d22_wa01.jpg`: `4dd4babc76e23466-b1` / `-p1`.
  - `d22_wa02.jpg`: `3b9f1166138f40e0-b1`.
  - `d22_wa03.jpg`: `9a8d59567e9aa209-b1`, `-b2`, `-p1`, `-p2` (`R_SCOPE` `confirmed` và chỉnh khớp `id=7, 9` `fixed` tại dòng 2–3 `qc/review_log.csv`).
  - `d22_wa04.jpg`: `7fceb871ac636a18-b1`, `-b2`, `-p1` (`R_PENDING` `confirmed` tại dòng 4 `qc/review_log.csv`).
  - `d22_wa05.jpg`: `ccd364e53932983f-b1`, `-b2` (`R_PENDING` và `B_POSE_MISSING_PERSON` `confirmed` tại dòng 5–6 `qc/review_log.csv`).
- **Kiểm định cục bộ**: `python -m oms_lab verify-submission` đạt **exit 0** trên bản nộp cuối; toàn bộ nhãn được kiểm chứng trực tiếp bằng mắt trên ảnh gốc theo [RULES.md](../../RULES.md) (có dùng công cụ hỗ trợ kiểm tra lệnh/script và tăng sáng vùng tối cục bộ để tránh bỏ sót đối tượng).

