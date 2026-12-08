# Báo cáo nhóm Day 22 OMS — Nhóm BFTS

## Seat map và bộ dữ liệu

- **Nhóm**: BFTS (`K5 L2`, Ca sáng — `class-a`)
- **Repository nộp bài**: https://github.com/Zeus-AIE/K5-L2-DAY22-BFTS-OMS
- **Mã gói đề**: `class-a` (`class-a-student.zip`), gồm **20 ảnh bài làm** (`d22_wa01.jpg`–`d22_wa20.jpg`, kích thước gốc `960×640`), kiểm định SHA-256 theo [qc/pack_manifest.jsonl](../../qc/pack_manifest.jsonl):
  - `10` ảnh vẽ mới OMS (`prelabel=none`): `d22_wa01.jpg`–`d22_wa10.jpg`.
  - `10` ảnh sửa từ prelabel nhiễu (`prelabel=noisy`, `work_noisy.xml`): `d22_wa11.jpg`–`d22_wa20.jpg`.
  - `8` ảnh yêu cầu gán Pose 17 (`pose_required=true`): `d22_wa01`, `d22_wa03`, `d22_wa04`, `d22_wa05`, `d22_wa08`, `d22_wa09`, `d22_wa13`, `d22_wa20`.
  - Tập gán độc lập lần 2: **5 ảnh OMS** (`d22_wa08`, `d22_wa11`, `d22_wa13`, `d22_wa15`, `d22_wa17`) và **3 ảnh Pose** (`d22_wa08`, `d22_wa13`, `d22_wa20`).
- **Seat map áp dụng**: `zoe_rear_v1` ([config/seat_maps/zoe_rear.json](../../config/seat_maps/zoe_rear.json)) cho camera hàng ghế sau Renault Zoe:
  - `S1` (ghế lái) & `S2` (ghế phụ hàng trước): `not_present` (không quan sát được, tuyệt đối không gán).
  - `S3` (ghế trái ảnh), `S4` (ghế giữa băng sau), `S5` (ghế phải ảnh): `observable` (xác định ghế theo vị trí hông đặt trên bệ ghế).
- **Nguồn & giấy phép dữ liệu**: Dữ liệu ảnh tổng hợp SVIRO Renault Zoe RGB (`capture_kind=synthetic`), phát hành theo giấy phép **CC BY-NC-SA 4.0** (chi tiết tại [data/licenses/SVIRO.md](../../data/licenses/SVIRO.md) và [docs/DATA_USAGE.md](../../docs/DATA_USAGE.md)). Toàn bộ ảnh bài làm và `work_noisy.xml` được giữ cục bộ trên máy theo quy định, không đưa lên fork public.

## Before/after và ca khó

### Kiểm định khởi tạo trên `work_noisy.xml` (Baseline trước khi sửa)

- Trên 10 ảnh prelabel (`19` boxes), checker `oms_lab` và công cụ bonus `src/run_bonus.py audit` phát hiện **3 `ERROR`** và **2 `REVIEW`**:
  - `d22_wa11.jpg` (`865da63d190cf090-b1`): `ERROR` `E_SEAT_LAYOUT` — gán nhầm ghế `S1` (`not_present`).
  - `d22_wa12.jpg` (`aa8c7f45444d6f79-b2`): `ERROR` `E_SCHEMA` — thiếu thuộc tính `belt`.
  - `d22_wa19.jpg` (`d040befb22eec86a-b2`): `ERROR` `E_SCHEMA` — thiếu thuộc tính `belt`.
  - `d22_wa14.jpg` (`16596c5ce08d9d01-b1`, `16596c5ce08d9d01-b2`): `REVIEW` `R_DUP_SEAT` & `B_DUP_OVERLAP_BOX` — hai box `person` cùng ghế `S3` chồng lấn gần như trùng khít (**IoU = 0.97**).

### Kết quả so sánh `before` vs `after`, IAA & thí nghiệm Prelabel

- **Tổng hợp `oms_lab compare` (`exports/before` → `exports/after`)**:
  - Quy mô giữ nguyên đầy đủ phạm vi gói `class-a`: **`20` ảnh OMS / `41` boxes** (`20 person` [`12 adult`, `8 child`; `18 not_fastened`, `2 unknown`], `15 child_seat` [gồm `7` ghế trống], `6 item`; phân bố `25` box ở `S3`, `16` box ở `S5`, `24/41` box `occluded=true`) và **`8` ảnh Pose / `9` skeletons** (`0` box/pose bị sót hoặc thừa).
  - **Starter checker (`before -> after`)**: **`ERROR: 0 -> 0`** (giảm từ `3 ERROR` ở `work_noisy.xml`); `REVIEW: 10 -> 10` với chuyển dịch chất lượng rõ rệt — **`R_CHILD_REVIEW_FLAG` giảm `5 -> 0`** khi toàn bộ `5` ca child ở tập prelabel (`wa13, wa15, wa17, wa18, wa20`) được bật `can_review=true`, nâng `R_PENDING` từ `3 -> 8` (`8/8` ca trẻ em đều được đánh dấu review tường minh), còn lại `2 R_SCOPE` ở `Pose`.
  - **Các chỉnh sửa chính từ `before` sang `after`**:
    - OMS (`wa06–wa09`, `wa12`, `wa13, wa15, wa17, wa18, wa20`): cập nhật `occluded=true` cho `5` box bị cắt mép khung hình/che khuất (`wa06 -b1`, `wa07 -b1`, `wa08 -b3`, `wa09 -b1/-b2`), mở rộng `xtl` `child_seat` `S3` trên `d22_wa09.jpg` (`131.0 -> 68.0`), sửa `belt` `wa12` (`aa8c7f45444d6f79-b1`: `unknown -> not_fastened`), siết cạnh trên `wa18` (`a9386ad6dd959ee4-b1`: `ytl 380.1 -> 385.8`), và bật `can_review=true` trên cả `5` child boxes còn thiếu.
    - Pose (`wa03`, `wa08`, `wa09`): trên `d22_wa09.jpg` (`bfbfd55b1e3ce714-p1`) sửa `id=10` thành `occluded`; Reviewer E chỉnh `d22_wa03.jpg` `S3` (`9a8d59567e9aa209-p1`) kéo `id=7` (`176.53, 305.87 -> 185.0, 408.0`) và `id=9` (`192.52, 388.92 -> 185.0, 445.0`) từ vùng tóc về đúng vai/khuỷu tay trái ảnh; chỉnh `d22_wa08.jpg` `S3` (`2e0451039b057f52-p1`) khớp gối `id=14` (`297.54, 434.43 -> 308.63, 456.06`) và `id=15` (`220.52, 434.43 -> 216.0, 446.0`) sau đối chiếu IAA.
- **Đối chiếu 2 lượt gán độc lập (IAA — `src/run_bonus.py iaa`)**:
  - **OMS (`5` ảnh `wa08, wa11, wa13, wa15, wa17` — `exports/after/oms.xml` vs Người D)**: `14/14` matched (`Box F1 = 1.0`, `Mean IoU = 0.9578`, `Min IoU = 0.856`, `IoU pass rate = 1.0`). Độ đồng thuận thuộc tính: `label = 1.0 (κ=1.0)`, `seat = 1.0 (κ=1.0)`, `age = 1.0 (κ=1.0, n=8)`, `can_review = 1.0 (κ=1.0, n=8)` (tăng từ `0.625 / κ=0.25` ở bản `before`), `belt = 0.875` (`1` khác biệt `MINOR` trên `d22_wa13.jpg` `a227a59d85cedf62-b2`: Lượt 1 `not_fastened` vs Người D `unknown` — Reviewer kiểm tra dây đỏ thả dọc sau ghế và chốt `not_fastened`), `occluded = 0.50` (`7` khác biệt `MINOR` do Người D ít bật `occluded` cho mép khung hình — giữ chuẩn cắt mép thống nhất `occluded=true`). Tổng bất đồng: `CRITICAL=0`, `MAJOR=0`, `MINOR=8` (giảm từ `10`). *(Lưu ý: `belt` và `occluded` có κ=0.0 dù agreement ≥0.50/0.875 do phân bố lệch gần như một lớp trên 5 ảnh đối chiếu.)*
  - **Pose 17 (`3` ảnh `wa08, wa13, wa20` — `exports/after/pose.xml` vs Người D)**: `4/4` matched (`LR swaps = 0`), `State agreement = 0.75`, `Visible PCK@5px = 0.5905`, `Occluded PCK@20px = 0.8421`, `Mean L2 = 7.7 px`. Ghi nhận `3 MAJOR` (`pose_state_disagreement` trên `wa08 S3` `0.7647 vs 1.0`, `wa08 S5` `0.5882 vs 1.0`, `wa20 S5` `0.7059 vs 1.0`) do Người D gắn `visible` cho hầu hết điểm hiện diện thay vì phân biệt điểm bị che (`occluded`); Reviewer giữ quy ước `occluded` của Lượt 1 (`id=12, 13, 14, 15, 16`) và tinh chỉnh tọa độ 2 khớp gối `wa08 S3` cho trùng khớp trực quan hơn.
- **Kết quả thí nghiệm prelabel (`src/run_bonus.py prelabel-study`)**:
  - Tiến trình sửa lỗi trên `10` ảnh `wa11–wa20`: `noisy` (`19` boxes: `3 ERROR`, `1` nhóm `R_DUP_SEAT`) → `before` (`24` boxes: `0 ERROR`, `5 R_CHILD_REVIEW_FLAG`) → `after` (`24` boxes: `0 ERROR`, `5 R_PENDING`).
  - Lượng sửa đo được từ `noisy -> after`: sửa **`1` lỗi layout `S1->S3`** (`wa11`), sửa **`3` nhãn lớp** (`person -> item` trên `wa12, wa16, wa19`), sửa **`1` nhóm tuổi** (`wa15`: `adult -> child`), sửa **`6` nhãn `belt`** (bao gồm `2 E_SCHEMA` thiếu thuộc tính `belt` ở `wa12, wa19`), chỉnh **`5` bbox** (`0` box tụt dưới ngưỡng IoU), thêm **`6` đối tượng bị sót** (`5 person` [`4 child` tại `wa13, wa17, wa18, wa20` + `1 adult` tại `wa11`] và `1 child_seat` tại `wa15`), xóa **`1` box trùng lặp** (`wa14`, `IoU=0.97`). Có `0/10` ảnh prelabel giữ nguyên từ bản gốc.
  - So sánh công sửa `before -> after`: tập prelabel cần sửa `6/10` ảnh (`1` chỉnh bbox, `1` `belt: unknown->not_fastened`, `5` `can_review: false->true`); tập vẽ mới cần sửa `4/10` ảnh (`1` chỉnh bbox, `5` `occluded: false->true`).
  - Giới hạn nghiên cứu: không có XML vàng (ground-truth) trong workspace sinh viên nên không đo được recall tuyệt đối; `belt_adjudicated=false` nên nhãn dây an toàn phải đối chiếu ảnh gốc thủ công; đối tượng bị sót ở cả prelabel và bản cuối không thể tự phát hiện; ngưỡng khớp `association_iou = 0.50` khiến box dịch mạnh hơn bị tách thành cặp xóa+thêm.
- **Các ca khó & Pose scope**:
  - `d22_wa05.jpg` (`ccd364e53932983f-b2`, `S3` `child`, `belt=unknown`, `can_review=true`): ảnh rất tối, trẻ sơ sinh nằm úp mặt vào trong hốc ghế trẻ em `ccd364e53932983f-b1` không thấy điểm đầu/mặt hay vai rõ ràng → xác nhận **`OUT_OF_SCOPE`** cho `pose.xml` (`0` skeleton, sinh cảnh báo `B_POSE_MISSING_PERSON`), đồng thời giữ nguyên box `person` trong `oms.xml`.
  - `d22_wa03.jpg` (`9a8d59567e9aa209-p1`, `S3` `adult`) & `d22_wa09.jpg` (`bfbfd55b1e3ce714-p1`, `S5` `adult`): đều sinh `R_SCOPE` do tư thế cúi/ngả người chỉ thấy `<6` điểm khớp (`wa03 S3`: `5` visible + tai `id=4` occluded; `wa09 S5`: `4` visible + tai `id=5` visible) → đánh giá thuộc vùng biên **`UNCERTAIN_SCOPE`**, giữ skeleton đã căn chỉnh chuẩn (`id=7, 9` trên `wa03`; `id=10=occluded` trên `wa09`) và giữ box `person` tương ứng (`wa09 b1` để `belt=unknown` vì che khuất phần ngực).
  - Các ca prelabel/trùng khó khác (`wa11` `865da63d190cf090-b1` `S1->S3`, `wa14` `16596c5ce08d9d01-b1` xóa box trùng `IoU=0.97`, `wa12`/`wa19` `E_SCHEMA` thiếu `belt`, và `8` ca trẻ `R_PENDING` `wa04, wa05, wa08, wa13, wa15, wa17, wa18, wa20`) đều được ghi nhận đầy đủ tại `qc/review_log.csv`.

## QC và quyết định bàn giao

- **Phiếu QC 4 (8 tiêu chí)**: [qc/qc_form.csv](../../qc/qc_form.csv) — hoàn tất `8/8` mục `yes` kèm bằng chứng định lượng và `annotation_uid`.
- **Nhật ký review**: [qc/review_log.csv](../../qc/review_log.csv) — `21` dòng (`fixed` / `confirmed`), `0` dòng `open`.
- **Độ phủ review log (`src/run_bonus.py audit`)**: **`10/10` (`100.0%`)** ảnh bị flag trên `exports/after/` (`10` starter `REVIEW` + `1` bonus `B_POSE_MISSING_PERSON`), **`0` `undocumented_images`**, **`0` dòng `open`**, **`0` `ERROR`** ở cả starter và bonus.
- **Đề xuất quyết định bàn giao**: **Release** — Đạt đầy đủ các ngưỡng xuất xưởng theo [RUBRIC.md](../../RUBRIC.md): `0 ERROR` trên cả 20 ảnh OMS và 8 ảnh Pose, `0 <meta>` CVAT, độ phủ review log `100%` (`0 open`), toàn bộ `8/8` ca trẻ đã bật và xác nhận `can_review=true`, đối chiếu độc lập OMS đạt `Box F1=1.0`, `Mean IoU=0.9578`, `IoU pass rate=1.0`, Pose `0 LR swaps`, và các ca biên (`d22_wa03.jpg`, `d22_wa05.jpg`, `d22_wa09.jpg`) đều có đối chiếu trực quan từ ảnh gốc trong nhật ký QC.

## Phân công và lệnh chạy lại

- **Bảng thành viên & phân công chi tiết**: xem [TEAM.md](../../TEAM.md) và 5 báo cáo cá nhân trong `report/team/`.
- **Công cụ Bonus (trong `src/`)**: xem kiến trúc, mô tả thí nghiệm và hướng dẫn chi tiết tại [src/README.md](../../src/README.md).

### Lệnh chạy lại kiểm định (từ gốc repo trong `.venv`)

*(Lưu ý: các lệnh dùng `data/images/`, `data/prelabels/work_noisy.xml`, `work/images.jsonl` và bản gán độc lập cục bộ `work/double/{oms,pose}_phuc_d.xml` chỉ chạy tại máy reviewer khi còn thư mục cục bộ theo quy định không đưa dữ liệu đề/work lên GitHub.)*

```powershell
# 1. Kiểm tra môi trường & test nền + bonus
& .\.venv\Scripts\python.exe -m pytest -q
& .\.venv\Scripts\python.exe -m pytest src/tests -q
& .\.venv\Scripts\python.exe -m oms_lab preflight --config config/lab.yaml

# 2. Chuẩn hóa & kiểm định bản prelabel, before, after
& .\.venv\Scripts\python.exe -m oms_lab normalize --input data/prelabels/work_noisy.xml --manifest work/images.jsonl --out work/noisy
& .\.venv\Scripts\python.exe -m oms_lab check --input work/noisy --out reports/noisy --config config/lab.yaml

& .\.venv\Scripts\python.exe -m oms_lab normalize --input exports/before --manifest work/images.jsonl --out work/before
& .\.venv\Scripts\python.exe -m oms_lab check --input work/before --out reports/before --config config/lab.yaml

& .\.venv\Scripts\python.exe -m oms_lab normalize --input exports/after --manifest work/images.jsonl --out work/after
& .\.venv\Scripts\python.exe -m oms_lab check --input work/after --out reports/after --config config/lab.yaml --fail-on-confirmed-errors
& .\.venv\Scripts\python.exe -m oms_lab compare --before reports/before --after reports/after --out reports/compare

# 3. Bộ kiểm định nâng cao & thí nghiệm Bonus (src/)
& .\.venv\Scripts\python.exe src/run_bonus.py iaa --a1 exports/after/oms.xml --a2 work/double/oms_phuc_d.xml --mode oms --manifest work/images.jsonl --images "d22_wa08.jpg,d22_wa11.jpg,d22_wa13.jpg,d22_wa15.jpg,d22_wa17.jpg" --out reports/bonus/final_iaa_oms_after
& .\.venv\Scripts\python.exe src/run_bonus.py iaa --a1 exports/after/pose.xml --a2 work/double/pose_phuc_d.xml --mode pose --manifest work/images.jsonl --images "d22_wa08.jpg,d22_wa13.jpg,d22_wa20.jpg" --out reports/bonus/final_iaa_pose_after
& .\.venv\Scripts\python.exe src/run_bonus.py prelabel-study --noisy data/prelabels/work_noisy.xml --before exports/before/oms.xml --after exports/after/oms.xml --manifest work/images.jsonl --out reports/bonus/final_prelabel_study
& .\.venv\Scripts\python.exe src/run_bonus.py audit --oms exports/after/oms.xml --pose exports/after/pose.xml --manifest work/images.jsonl --review-log qc/review_log.csv --iaa-json reports/bonus/final_iaa_oms_after/iaa.json --out reports/bonus/final_audit --fail-on-errors

# 4. Làm sạch metadata CVAT & xác minh hồ sơ nộp
& .\.venv\Scripts\python.exe -m oms_lab strip-metadata
& .\.venv\Scripts\python.exe -m oms_lab verify-submission
```
