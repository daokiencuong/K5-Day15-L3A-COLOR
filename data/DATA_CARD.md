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
