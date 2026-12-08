# Day 22 OMS — Bonus Core Toolkit (`src/`)

Công cụ kiểm định nâng cao và khung thí nghiệm định lượng cho bài lab Day 22 OMS, đóng gói gọn trong `src/` (không chỉnh sửa mã nguồn starter ở `oms_lab/` và không thêm dependency ngoài `requirements.txt`).

## 1. Kiến trúc 5 Core Modules (`src/oms_bonus/`)

Starter `oms_lab` kiểm tra schema/layout cơ bản và tổng hợp số lượng `before/after`, nhưng bỏ trống các kiểm tra liên kết chéo giữa hai task OMS–Pose, đo lường bất đồng hai lượt gán (IAA), đối chiếu độ phủ `review_log.csv`, phân tích định lượng prelabel nhiễu và vẽ overlay QC.

| Module | Vai trò | Khoảng trống của `oms_lab` được giải quyết |
|---|---|---|
| `cross_qa.py` | Kiểm định hình học & liên kết OMS ↔ Pose 17 | Bắt lỗi skeleton quên đổi `seat` (`B_POSE_BOX_MISMATCH`), đảo trái/phải ảnh (`B_POSE_LR_SWAP`), tọa độ `(0,0)` quên `outside=1` (`B_POSE_ZERO_VISIBLE`), thiếu pose trên ảnh `pose_required` (`B_POSE_MISSING_PERSON`, `B_POSE_COUNT_MISMATCH`), lệch dải ghế theo `zoe_rear.json` (`B_SEAT_BAND_HINT`), vẽ đúp box (`B_DUP_OVERLAP_BOX`), thiếu `child_seat` cho trẻ (`B_CHILD_NO_SEAT_HINT`), skeleton ngoài scope (`B_POSE_OUT_OF_SCOPE`), và cảnh báo `<meta>` chưa strip (`B_CVAT_METADATA_PRESENT`). |
| `iaa.py` | Đo đồng thuận 2 bản gán độc lập & diff `before/after` | Tính Box F1, Mean/Min IoU, tỷ lệ đạt ngưỡng IoU theo cạnh ngắn, % đồng thuận và Cohen's κ cho từng thuộc tính; xếp hạng bất đồng `CRITICAL` / `MAJOR` / `MINOR`; đối chiếu Pose 17 bằng `PCK@5/20` đối xứng và phát hiện tự động trường hợp hai người gán bị ngược quy ước trái/phải ảnh. |
| `qc_audit.py` | Kiểm độ phủ `review_log.csv` & gom bằng chứng QC 4 | Đối chiếu mọi cảnh báo `REVIEW`/`ERROR` và bất đồng IAA `CRITICAL`/`MAJOR` với `qc/review_log.csv` để tìm ảnh chưa có giải trình; tổng hợp số liệu và danh sách ảnh cần kiểm mắt người theo đúng 8 câu QC 4 (không tự điền `yes`/`no` hộ reviewer). |
| `prelabel_study.py` | Thí nghiệm định lượng `noisy -> before -> after` | Phân loại lỗi prelabel đã sửa (lỗi layout `S1/S2`, sai ghế, sai `label`/`age`/`belt`, thêm box thiếu, xóa box thừa, chỉnh IoU), cảnh báo ảnh prelabel còn nguyên chưa sửa (`B_PRELABEL_UNCHANGED`), và so sánh khối lượng chỉnh sửa ở giai đoạn review giữa tập prelabel (`w11`–`w20`) với tập vẽ mới (`w01`–`w10`). |
| `visualize.py` | Render ảnh kiểm định bằng Pillow (local-only) | Vẽ dải ghế `S3/S4/S5`, box OMS theo màu CVAT (viền đỏ nếu dính issue), skeleton Pose 17 phân biệt màu chẵn/lẻ (Cyan = phải ảnh, Hồng = trái ảnh, nét đứt = `occluded`), và ảnh diff A1 vs A2. Khóa an toàn từ chối ghi ảnh vào thư mục git tracked (chỉ cho phép `reports/`, `work/` hoặc thư mục ngoài repo). |

---

## 2. Chạy thử ngay trên dữ liệu Demo (không cần chờ gói lớp)

Từ gốc repository, dùng `.venv` đã cài `requirements.txt`:

**PowerShell**
```powershell
& .\.venv\Scripts\python.exe src/run_bonus.py prelabel-study --noisy demo/checkpoints/D2_with_errors.xml --before demo/checkpoints/D2_with_errors.xml --after demo/checkpoints/D3_corrected.xml --manifest data/manifests/images.jsonl --out reports/bonus/demo-study
& .\.venv\Scripts\python.exe src/run_bonus.py audit --oms demo/checkpoints/D3_corrected.xml --manifest data/manifests/images.jsonl --out reports/bonus/demo-audit
& .\.venv\Scripts\python.exe src/run_bonus.py render --oms demo/checkpoints/D3_corrected.xml --manifest data/manifests/images.jsonl --images data/images --out reports/bonus/demo-overlays
```

**macOS / Linux (Bash)**
```bash
.venv/bin/python src/run_bonus.py prelabel-study --noisy demo/checkpoints/D2_with_errors.xml --before demo/checkpoints/D2_with_errors.xml --after demo/checkpoints/D3_corrected.xml --manifest data/manifests/images.jsonl --out reports/bonus/demo-study
.venv/bin/python src/run_bonus.py audit --oms demo/checkpoints/D3_corrected.xml --manifest data/manifests/images.jsonl --out reports/bonus/demo-audit
.venv/bin/python src/run_bonus.py render --oms demo/checkpoints/D3_corrected.xml --manifest data/manifests/images.jsonl --images data/images --out reports/bonus/demo-overlays
```

---

## 3. Lệnh chạy trên bộ ảnh bài làm của lớp (`work/images.jsonl`)

Sau khi chạy `python -m oms_lab install-pack --pack "../class-a-student"` (hoặc `class-b-student`) và có các bản export:

**1) Kiểm định chéo OMS + Pose 17, độ phủ `review_log.csv` và bằng chứng QC 4**
```powershell
& .\.venv\Scripts\python.exe src/run_bonus.py audit `
  --oms exports/after/oms.xml `
  --pose exports/after/pose.xml `
  --manifest work/images.jsonl `
  --review-log qc/review_log.csv `
  --out reports/bonus/audit `
  --fail-on-errors
```

**2) Đo độ đồng thuận 2 lượt gán độc lập (IAA)**
```powershell
# OMS (5 ảnh: w08, w11, w13, w15, w17 — bỏ tiền tố ca hoặc dùng tên file thực tế d22_waXX.jpg)
& .\.venv\Scripts\python.exe src/run_bonus.py iaa `
  --a1 work/double/oms_a1.xml `
  --a2 work/double/oms_a2.xml `
  --mode oms `
  --manifest work/images.jsonl `
  --out reports/bonus/iaa-oms

# Pose 17 (3 ảnh: w08, w13, w20)
& .\.venv\Scripts\python.exe src/run_bonus.py iaa `
  --a1 work/double/pose_a1.xml `
  --a2 work/double/pose_a2.xml `
  --mode pose `
  --manifest work/images.jsonl `
  --out reports/bonus/iaa-pose
```

**3) Thí nghiệm định lượng prelabel nhiễu (`work_noisy.xml` → `before` → `after`)**
```powershell
& .\.venv\Scripts\python.exe src/run_bonus.py prelabel-study `
  --noisy data/prelabels/work_noisy.xml `
  --before exports/before/oms.xml `
  --after exports/after/oms.xml `
  --manifest work/images.jsonl `
  --out reports/bonus/prelabel
```

**4) Xuất ảnh overlay kiểm tra trực quan (chỉ lưu local trong `reports/`, không commit)**
```powershell
# Overlay QA (box + pose + dải ghế)
& .\.venv\Scripts\python.exe src/run_bonus.py render `
  --oms exports/after/oms.xml `
  --pose exports/after/pose.xml `
  --manifest work/images.jsonl `
  --images data/images `
  --out reports/bonus/overlays

# Overlay so sánh before vs after
& .\.venv\Scripts\python.exe src/run_bonus.py render `
  --oms exports/before/oms.xml `
  --compare-oms exports/after/oms.xml `
  --manifest work/images.jsonl `
  --images data/images `
  --out reports/bonus/diff-overlays
```

---

## 4. Kiểm thử tự động (Tests)

Chạy toàn bộ test của starter và phần bonus:

```powershell
& .\.venv\Scripts\python.exe -m pytest -q
& .\.venv\Scripts\python.exe -m pytest src/tests -q
```

---

## 5. Khung phương pháp thí nghiệm & giới hạn (dùng cho `report/team/group_report.md`)

1. **Cách thực hiện**:
   - Chạy `prelabel-study` để tách định lượng nhóm 10 ảnh sửa từ `work_noisy.xml` (`w11`–`w20`) và nhóm 10 ảnh vẽ từ đầu (`w01`–`w10`), ghi nhận số lỗi giảm theo từng mốc (`noisy` → `before` → `after`).
   - Chạy `iaa` trên tập gán độc lập (5 OMS, 3 Pose) trước bước reviewer chốt bản cuối.
2. **Cách reviewer đối chiếu kết quả với ảnh gốc**:
   - Đọc `reports/bonus/audit/audit.md` và `reports/bonus/iaa-oms/iaa.md` để lọc toàn bộ ca `ERROR`, `CRITICAL`, `B_POSE_BOX_MISMATCH`, `B_POSE_LR_SWAP`, `B_SEAT_BAND_HINT` và `B_PRELABEL_UNCHANGED`.
   - Mở ảnh gốc (hoặc overlay trong `reports/bonus/overlays/` đối chiếu cạnh ảnh gốc trong CVAT) để kiểm tra bằng mắt người trước khi cập nhật `exports/after/*.xml` và ghi kết quả vào `qc/review_log.csv`.
3. **Giới hạn quan sát được**:
   - Trong workspace học viên không có file gold ẩn nên `prelabel-study` và `iaa` đo lường mức độ nhất quán/sửa đổi nội bộ chứ chưa đo được recall tuyệt đối trước gold.
   - Các đối tượng bị bỏ sót ở cả prelabel lẫn lượt gán đầu/cuối, hoặc nhãn `belt` trên ảnh bị che, vẫn bắt buộc phải kiểm tra bằng mắt người trên ảnh gốc.
   - Khớp cặp box dùng ngưỡng `association_iou = 0.50`: các box bị dịch chuyển quá mạnh (IoU < 0.50) sẽ được ghi nhận là một cặp xóa + thêm mới thay vì di chuyển box.
