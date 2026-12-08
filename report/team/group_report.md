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

### Kết quả so sánh `before` vs `after`, IAA & thí nghiệm Prelabel *(Cần điền sau CP3)*

- **Tổng hợp `oms_lab compare` (`exports/before` → `exports/after`)**: `[Cần điền số ảnh, số box, số pose, ERROR/REVIEW before -> after]`.
- **Đối chiếu 2 lượt gán độc lập (IAA — `src/run_bonus.py iaa`)**:
  - OMS (5 ảnh `wa08, wa11, wa13, wa15, wa17`): `[Box F1, Mean IoU, Cohen's κ theo seat/age/belt, các bất đồng CRITICAL/MAJOR và cách Reviewer chốt]`.
  - Pose 17 (3 ảnh `wa08, wa13, wa20`): `[State agreement, PCK@5/20, kiểm tra đảo trái/phải và cách xử lý]`.
- **Kết quả thí nghiệm prelabel (`src/run_bonus.py prelabel-study`)**: `[Số lỗi đã sửa từ work_noisy.xml -> after, so sánh với 10 ảnh vẽ mới và giới hạn quan sát được]`.
- **Các ca khó & Pose scope**: `[Liệt kê tên ảnh, annotation_uid, ca R_CHILD_REVIEW_FLAG / R_DUP_SEAT / R_BELT_OCC / UNCERTAIN_SCOPE hoặc OUT_OF_SCOPE kèm bằng chứng]`.

## QC và quyết định bàn giao

- **Phiếu QC 4 (8 tiêu chí)**: [qc/qc_form.csv](../../qc/qc_form.csv)
- **Nhật ký review**: [qc/review_log.csv](../../qc/review_log.csv)
- **Độ phủ review log (`src/run_bonus.py audit`)**: `[Cần điền sau CP3]`
- **Đề xuất quyết định bàn giao**: `[Release / Hold / Rework — Cần điền sau CP3 kèm căn cứ từ ảnh gốc, IAA, phiếu QC 4 và ngưỡng rubric]`.

## Phân công và lệnh chạy lại

- **Bảng thành viên & phân công chi tiết**: xem [TEAM.md](../../TEAM.md) và 5 báo cáo cá nhân trong `report/team/`.
- **Công cụ Bonus (trong `src/`)**: xem kiến trúc, mô tả thí nghiệm và hướng dẫn chi tiết tại [src/README.md](../../src/README.md).

### Lệnh chạy lại kiểm định (từ gốc repo trong `.venv`)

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
& .\.venv\Scripts\python.exe -m oms_lab check --input work/after --out reports/after --config config/lab.yaml
& .\.venv\Scripts\python.exe -m oms_lab compare --before reports/before --after reports/after --out reports/compare

# 3. Bộ kiểm định nâng cao & thí nghiệm Bonus (src/)
& .\.venv\Scripts\python.exe src/run_bonus.py iaa --a1 work/double/oms_before.xml --a2 work/double/oms_d.xml --mode oms --manifest work/images.jsonl --out reports/bonus/iaa-oms
& .\.venv\Scripts\python.exe src/run_bonus.py iaa --a1 work/double/pose_before.xml --a2 work/double/pose_d.xml --mode pose --manifest work/images.jsonl --out reports/bonus/iaa-pose
& .\.venv\Scripts\python.exe src/run_bonus.py prelabel-study --noisy data/prelabels/work_noisy.xml --before exports/before/oms.xml --after exports/after/oms.xml --manifest work/images.jsonl --out reports/bonus/prelabel
& .\.venv\Scripts\python.exe src/run_bonus.py audit --oms exports/after/oms.xml --pose exports/after/pose.xml --manifest work/images.jsonl --review-log qc/review_log.csv --out reports/bonus/audit --fail-on-errors

# 4. Làm sạch metadata CVAT & xác minh hồ sơ nộp
& .\.venv\Scripts\python.exe -m oms_lab strip-metadata
& .\.venv\Scripts\python.exe -m oms_lab verify-submission
```
