# Thẻ dữ liệu foodtour Hà Nội

## Phiên bản và mục đích

`hn-solo-fixture-v2` dùng để kiểm thử lịch ăn sáng, trưa, tối cho một khách. Múi giờ `Asia/Bangkok`, tiền tệ VND. Tên quán, giờ, giá, vị trí, rating, lượt đánh giá, mưa và tắc đường đều là dữ liệu giả lập. Tên món là tên món ăn thông dụng. Các khung mưa và tuyến ùn tắc ở đây là phản hồi mô phỏng cho hai adapter, dùng để chạy CP2 ngoại tuyến và lặp lại kết quả. Nhóm cần thu thập riêng bằng chứng người dùng và impact.

## Lược đồ

| Trường | Diễn giải |
| --- | --- |
| `id`, `venue`, `dish`, `meal_slot` | Mã duy nhất, tên quán giả, món và loại bữa `breakfast`, `lunch`, `snack` hoặc `dinner` |
| `price_vnd`, `price_basis` | Giá phải trả để mua món, theo suất một người `single` hoặc theo phần nguyên `whole_portion` |
| `vegetarian` | Nhãn ăn chay của món trong dữ liệu giả lập |
| `sales_window`, `closed_weekdays` | Khoảng giờ bán thông thường, danh sách ngày nghỉ theo ISO 1–7. `null` ở `sales_window` nghĩa là chưa biết giờ bán, còn ngày nghỉ đã ghi được áp dụng trước giờ bán |
| `walk_position_min` | Vị trí tương đối trên tuyến giả lập, tính bằng phút đi bộ từ đầu tuyến |
| `rating`, `review_count` | Điểm trung bình giả lập trên thang 1–5 và số lượt đánh giá của quán. `null` nghĩa là chưa biết |
| `weather_by_date` | Mỗi ngày có dữ liệu ánh xạ tới danh sách khung mưa `[bắt đầu, kết thúc)`. `[]` là không mưa trong ngày theo bộ mẫu. Ngày vắng mặt là chưa biết |
| `traffic_by_date` | Mỗi ngày có dữ liệu ánh xạ tới danh sách cặp điểm bị tắc cả ngày, theo cả hai chiều. Tuyến còn lại trong ngày đã phủ được ghi `clear`. Ngày vắng mặt là chưa biết |

## Danh mục dùng cho benchmark

[Tệp JSON](hn-solo-fixture-v2.json) là nguồn chuẩn của bộ mẫu CP2. Hai đầu một chặng có thể là mã món hoặc điểm `O`. Số phút đi bộ là trị tuyệt đối của hiệu `walk_position_min`. Với chặng có di chuyển bằng xe máy, dùng một nửa số phút đi bộ làm tròn lên, rồi cộng `motorbike_congestion_penalty_min` nếu cặp điểm bị tắc. Mỗi món được bán theo khung ghi trong dữ liệu vào mọi ngày trừ ngày nghỉ đã khai báo. Khung giờ của từng bữa và khoảng nghỉ nằm trong [spec.md §5](../spec.md#5-quy-tắc-xếp-lịch).


## Kiểm tra và giới hạn

- 9 bản ghi món, mỗi mã duy nhất. `PAS` nghỉ thứ Hai. `CUO` thiếu giờ bán. `LAU` có giá nguyên phần. Ba tình huống này dùng để kiểm logic xử lý ngày nghỉ, thông tin thiếu và giá cho khách đi một mình.
- Bộ mẫu không có địa chỉ, trạng thái còn món, dữ liệu dị ứng hoặc thời gian chờ. Nếu hỏi các thông tin này, hệ thống phải báo dữ liệu thiếu hoặc đề nghị khách xác nhận với quán. Mọi giao diện demo cần ghi rõ dữ liệu giả lập.
- Nếu bổ sung dữ liệu thật, lưu nguồn và thời điểm lấy số liệu. Giờ mở cửa và giờ bán món cần xác minh riêng. Dự báo mưa và ước tính giao thông cần lưu thời điểm cập nhật và khoảng thời gian áp dụng. Không đưa thông tin cá nhân vào dữ liệu mẫu.
- Dùng `hn-solo-fixture-v2` cho các lượt đánh giá dựa trên bộ này. Rating và số lượt đánh giá là số liệu tổng hợp giả lập. Bộ này chưa có nội dung review để chấm các tiêu chí như sạch sẽ hoặc phục vụ.

## Danh mục quán địa phương cho bản chạy thử CP3

| Mục | Mô tả |
| --- | --- |
| Nguồn | `data_200.csv` do nhóm cung cấp ngày 27/11/2026. Các cột rating và lượt đánh giá tự khai là Google. Bản xuất chưa kèm URL từng trang hoặc thời điểm thu thập cụ thể. |
| Quy mô | 228 dòng, 228 tên phân biệt. 6 dòng thiếu địa chỉ, 3 dòng thiếu loại quán. |
| Cột đầu vào | `name`, `price_range`, `category`, `address`, `latitude`, `longitude`, `google_rating`, `google_review_count`, `opening_time`, `closing_time`, `operating_days`. `image` được bỏ qua. |
| Xử lý | Đọc UTF-8, chuẩn hóa loại quán và giá, kiểm giới hạn tọa độ, giờ, rating và lượt đánh giá. `00:00` ở cột đóng cửa tính là cuối ngày. Dòng thiếu loại quán nằm ngoài lịch tham khảo. |
| Cách dùng | Đặt `FOODTOUR_CSV` bằng đường dẫn cục bộ. Nhập `Quán thật:` trước yêu cầu trong terminal. Các lượt benchmark dùng bộ cố định ở trên. |
| Giới hạn | 224/228 dòng ghi cùng khung 10:00–22:00, 228/228 dòng ghi mở cả tuần. Đây là thông tin trên bản xuất, cần kiểm với quán. Giá là khoảng tham khảo, không ghi đơn vị suất. Dùng cận trên để so với ngân sách tham khảo. |

Embedding chạy cục bộ trên tên, loại và địa chỉ quán. Python lấy tối đa 12 ứng viên mỗi bữa từ nhóm gần nghĩa nhất và nhóm có cận trên giá thấp, sau khi lọc giờ, rating, số lượt review và trần giá. Lịch tham khảo phải nằm dưới tổng ngân sách theo cận trên. Phút đi bộ được ước tính từ khoảng cách đường chim bay nhân 1,3, với giả định tốc độ 4,5 km/giờ. CSV không có văn bản review, tuyến đi, tình trạng mưa, tắc đường, thực đơn hoặc giờ bán món. CSV, URL ảnh và cache mô hình nằm ngoài Git. Kiểm lại số dòng và mức độ đầy đủ bằng `python codebase/catalog_csv.py <đường-dẫn-CSV>`.

Khi khách đặt bán kính, Python loại quán ngoài vùng theo tọa độ trước bước xếp hạng. Với điểm A và B, dùng khoảng cách xấp xỉ đến đoạn thẳng A–B trong hệ tọa độ phẳng địa phương. Điểm đến cuối cũng được tính vào thời lượng ước tính cả ngày. Địa điểm nhập theo tên được đối chiếu với mốc đã biết hoặc danh mục quán. Không tự suy ra tọa độ cho địa chỉ thiếu hoặc mơ hồ.

Yêu cầu dạng `phường <tên>` dùng danh mục 51 phường Hà Nội. Có thể thêm cột tùy chọn `ward` gồm tên phường hiện hành đã xác minh để chuẩn hóa địa chỉ cũ. Khi ô trống, app đọc thành phần địa chỉ ngay trước `Hà Nội` nếu xác định được phường. Tên trùng với quận cũ, như `Cầu Giấy`, cần nhãn phường rõ ràng hoặc cột `ward`. Nếu khách chưa nhập điểm xuất phát, thời gian đi bộ được ước tính từ tâm tọa độ các quán trong phường. Lệnh kiểm CSV báo số quán đủ dữ liệu ở từng phường trong `ward_coverage`.
