# Báo cáo cá nhân Day 22 OMS — Nguyễn Thế Phách (2A202603045)

## Phần việc phụ trách

Phụ trách sửa nhãn OMS có sẵn và hỗ trợ thiết lập task CVAT cho nhóm BFTS, lớp K5 L2 ca sáng (`class-a`). Xử lý 10 ảnh từ `d22_wa11.jpg` đến `d22_wa20.jpg` trong hai job `wa11`–`wa15` và `wa16`–`wa20`. Dùng `work_noisy.xml` làm nhãn ban đầu cho ba lớp `person`, `child_seat` và `item`. [Phân công nhóm](../../TEAM.md)

### Cách thực hiện

1. Mở từng ảnh gốc trong CVAT, nhìn toàn bộ hàng ghế sau rồi mới so với các box có sẵn. Rà người, ghế trẻ và đồ vật nhìn thấy trong ảnh để phát hiện đối tượng bị bỏ sót, nhất là trẻ nằm thấp trong ghế sơ sinh.
2. Kiểm tra lớp và đường bao của từng box. Thêm box khi thiếu đối tượng, xóa box dư khi cùng một đối tượng bị khoanh hai lần và chỉnh box ôm phần nhìn thấy. Bật `occluded` khi đối tượng chỉ hiện một phần trong ảnh.
3. Điền `seat` theo vị trí ngồi. Với người, dựa vào vị trí hông trên ghế. Hàng ghế sau có `S3` bên trái ảnh, `S4` ở giữa và `S5` bên phải ảnh. Với mỗi box `person`, kiểm tra thêm `age`, `belt` và `can_review`. Bật `can_review` cho box trẻ. Khi hình ảnh thiếu căn cứ để xác định tình trạng dây, dùng `belt=unknown`. [Hướng dẫn gán nhãn](../../docs/GUIDELINE.md)
4. Lưu hai job và mở lại XML sau khi xuất. Kiểm tra tên ảnh, kích thước và các thuộc tính dễ bị bỏ sót khi sửa nhãn.

## Đóng góp và kiểm chéo

### Các chỉnh sửa theo ảnh

| Ảnh | Vấn đề trong nhãn ban đầu | Cách xử lý |
|---|---|---|
| `wa11` | Người bên trái mang mã `S1` và người bên phải chưa có box. | Đổi người bên trái sang `S3`. Thêm box `person` ở `S5` cho người bên phải. |
| `wa12` | Thùng carton bên phải được gán thành `person`. Box người bên trái thiếu `belt`. | Đổi lớp thùng carton sang `item` ở `S5` và điền `belt` cho người ở `S3`. |
| `wa13` | Vùng ghế sơ sinh bên trái đã có nhãn ghế, còn thiếu box riêng cho trẻ. | Vẽ box quanh phần cơ thể nhìn thấy của trẻ ở `S3`, đặt `age=child` và bật `can_review`. |
| `wa14` | Hai box gần trùng nhau quanh cùng một người ở `S3`. | Xóa box dư và giữ một box cho người ở ghế trái. |
| `wa15` | Người ở `S5` mang nhãn `adult` dù đang ngồi trên ghế trẻ. Ghế của trẻ chưa có box riêng. | Sửa nhóm tuổi thành `child`, bật `can_review` và bổ sung box `child_seat` ở `S5`. |
| `wa16` | Vùng tối ở ghế trái có box `person`. | Rà vùng tối, nhận ra túi có quai và đổi lớp sang `item` ở `S3`. |
| `wa17` | Cả hai ghế trẻ đã có box, còn trẻ trên ghế xanh bên trái chưa được gán. | Thêm box `person` cho trẻ ở `S3`, giữ box riêng cho cả hai ghế trẻ. |
| `wa18` | Đã gán ghế trẻ ở hai bên, còn thiếu box trẻ nằm thấp trong ghế sơ sinh bên trái. | Thêm box `person` cho trẻ ở `S3` và giữ nhãn hai ghế. |
| `wa19` | Ba lô ở ghế trái bị gán thành `person`. Người bên phải thiếu `belt`. | Đổi ba lô sang `item` ở `S3` và điền `belt` cho người ở `S5`. |
| `wa20` | Đã có hai box ghế trẻ, còn thiếu box cho trẻ ở bên phải. | Thêm box `person` cho trẻ ở `S5`, giữ cả box ghế trống bên trái. |

### Ca cần kiểm kỹ

`wa13` và `wa18` dễ bỏ sót trẻ vì thân người nằm thấp, lọt trong vùng ghế sơ sinh. Rà phần đầu, tay và thân nhìn thấy để xác định box riêng cho trẻ. Gán cùng mã `S3` cho trẻ và ghế tương ứng, sau đó kiểm tra cờ `can_review` trên box `person`. Qua hai ảnh này, bổ sung bước kiểm tra từng box `child_seat` để xác định ghế đang trống hay có trẻ cần gán riêng.

### Phối hợp kiểm chéo

Đối chiếu lại hai job với ảnh gốc và manifest trước khi bàn giao. Bốn ảnh trong phạm vi kiểm chéo với lượt gán độc lập của Phúc gồm `wa11`, `wa13`, `wa15` và `wa17`. Khi Hòa so sánh hai lượt, dùng tên ảnh và mã ghế để tìm đúng box. Tập trung vào các điểm dễ bất đồng như việc có đủ hai người ở `wa11`, có box riêng cho trẻ ở `wa13` và `wa17`, và có cả box trẻ lẫn box ghế ở `wa15`. Kết quả chốt giữa hai lượt gán (bao gồm chốt `belt=not_fastened` cho trẻ `a227a59d85cedf62-b2` ở `wa13` và xác nhận `5/5` ca trẻ `can_review=true`) đã được Reviewer ghi nhận đầy đủ tại [review log của nhóm](../../qc/review_log.csv).

## Bằng chứng

Hai bản xuất cá nhân dùng định dạng **CVAT for images 1.1**. Kết quả kiểm tra dưới đây lấy từ `annotations.xml` bên trong hai tệp ZIP.

| Tệp xuất | Phạm vi | `person` | `child_seat` | `item` | Tổng box |
|---|---|---:|---:|---:|---:|
| `OMS_Phach_wa11-wa15 (2).zip` | `wa11`–`wa15` | 7 | 2 | 2 | 11 |
| `OMS_Phach_wa16-wa20 (2).zip` | `wa16`–`wa20` | 4 | 7 | 2 | 13 |
| **Tổng** | **10 ảnh** | **11** | **9** | **4** | **24** |

- Tên tệp và kích thước **960 × 640 px** của cả 10 ảnh khớp [manifest của gói lớp](../../qc/pack_manifest.jsonl).
- Cả **11/11 box `person`** có giá trị `belt` hợp lệ về định dạng. Việc xác nhận giá trị có khớp với tình trạng dây trên ảnh vẫn dựa vào đối chiếu trực tiếp.
- Cả **5/5 box trẻ** ở `wa13`, `wa15`, `wa17`, `wa18` và `wa20` có `age=child` và `can_review=true` trong hai bản xuất mới nhất.
- So với prelabel có 19 box trên cùng 10 ảnh, bản sửa có 24 box. Chênh lệch đến từ việc thêm người và ghế còn thiếu ở một số ảnh, đồng thời bỏ một box trùng ở `wa14`.
