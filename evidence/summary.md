# Bằng chứng người dùng · CP3 COLOR

Nhóm rà 7 tình huống công khai, trong đó 5 tình huống có vướng mắc. Có 3/5 trường hợp tự xác định là đi một mình gặp vướng mắc trong mẫu. Mẫu thuận tiện được chọn theo chủ đề nên các tỷ lệ này chỉ mô tả mẫu. [Cách chọn mẫu và đếm lại](data-mining.md) · [Bảng trích dẫn gốc](public-cases.csv).

| Mã | Trích dẫn ngắn | Điều quan sát được |
| --- | --- | --- |
| E01 | “30 phút tìm kiếm trên Google Maps, hai lần hỏi đường” | Nhóm khách mất thời gian tìm quán trong ngõ. [Dân trí](https://dantri.com.vn/du-lich/toat-mo-hoi-tim-quan-banh-cuon-gia-15000-dong-trong-ngo-sau-o-ha-noi-20260922134946172.htm) |
| E02 | “I arrived and my booking wasn’t in the diary” | Khách đi một mình phải xuất trình xác nhận trước khi có bàn. [Tripadvisor](https://www.tripadvisor.in/Restaurant_Review-g293924-d17631911-Reviews-or30-Tam_Vi-Hanoi.html) |
| E03 | “It takes about 30 minutes” | Nhóm khách đi khoảng 30 phút rồi thấy quán bún chả đóng dịp Tết. [Nhật ký chuyến đi](https://www.simandel.com/2026-hanoi-vietnam) |
| E04 | “the line was too long” | Khách đi một mình đổi điểm ăn phở khi thấy hàng chờ dài. [Vlog chuyến đi](https://www.youtube.com/watch?v=sOiO-VoLukU) |
| E05 | “After about half hour third item still not arrived.” | Khách đi một mình hủy món sau khi chờ khoảng 30 phút. [Tripadvisor](https://www.tripadvisor.ca/Restaurant_Review-g293924-d7041161-Reviews-or30-Banh_Xeo_Zon_Pancake-Hanoi.html) |

Danh mục 228 quán giúp kiểm mức độ đầy đủ của dữ liệu lập lịch. Số dòng mang khung giờ 10:00–22:00 là 224/228. Danh mục không ghi lịch bán theo món hoặc thời gian chờ lịch sử. [Kiểm tra danh mục quán](data-mining.md#2-kiểm-tra-danh-mục-quán-do-nhóm-cung-cấp).

## Ghi nhận ban đầu

Đọc nguồn công khai ngày 27/11/2026. Chọn những bài mô tả việc tìm quán hoặc điều chỉnh bữa ăn trong một chuyến đi Hà Nội cụ thể.

- Dân trí ghi nhận một nhóm **4 khách lần đầu đến Hà Nội** mất khoảng **30 phút** và phải hỏi đường **hai lần** mới tìm thấy quán bánh cuốn trong ngõ ở Thụy Khuê. Đây là thời gian tìm tới quán trong một chuyến của nhóm khách. Chi tiết món ăn sáng được dùng để xây dựng đầu vào `FT08`. [Ghi nhận tại quán bánh cuốn của Dân trí](https://dantri.com.vn/du-lich/toat-mo-hoi-tim-quan-banh-cuon-gia-15000-dong-trong-ngo-sau-o-ha-noi-20260922134946172.htm)
- Một khách đánh dấu chuyến đi là **Solo** trong review tháng 7/2018 kể đã hủy món thứ ba sau khi chờ khoảng **30 phút**. Một review **Solo** khác, “Great find!”, kể đã gặp quán đóng cửa vào tối hôm trước rồi tìm được một quán còn mở. [Hai review công khai trên Tripadvisor](https://www.tripadvisor.ca/Restaurant_Review-g293924-d7041161-Reviews-or30-Banh_Xeo_Zon_Pancake-Hanoi.html)
- Một người chuẩn bị đi Hà Nội một mình lần đầu hỏi gợi ý chỗ ăn và chưa có lịch cụ thể. Nhu cầu này được dùng để xây dựng `FT09`, trong đó hệ thống hỏi ngân sách trước khi xếp lịch. [Câu hỏi công khai trên r/hanoi](https://www.reddit.com/r/hanoi/comments/1n8qa7p/for_the_first_time_travelling_to_hanoi_solo_later/)

Các ghi nhận trên là ví dụ ban đầu về thời gian tìm quán, chờ món và nhu cầu chuẩn bị lịch ăn. Mẫu tự chọn nhỏ, có cả khách đi theo nhóm, và review về thời gian chờ đã được đăng từ năm 2018. Nhóm chưa có số đo tần suất gặp vấn đề hoặc thời gian trung bình của khách đi một mình.

## Nguồn đã đọc

- VietnamNet ghi nhận một quán chay Hà Nội phục vụ phở vào thứ Hai và thứ Ba, bún bò Huế từ thứ Tư đến Chủ nhật. Bài viết cũng ghi giá nhóm món chính khoảng 25.000–40.000 đồng một bát. Ví dụ này cho thấy lịch ăn cần phân biệt giờ mở quán với ngày bán món. [Bài ghi nhận của VietnamNet](https://vietnamnet.vn/khach-tay-khach-ta-xep-hang-tu-phuc-vu-do-chay-trong-can-nha-co-o-ha-noi-2467480.html)
- Dân trí mô tả hành trình ăn một ngày ở Hà Nội với nhiều điểm, giờ mở và giá tham khảo. Bài lưu ý quán đông cuối tuần và khách nên đi sớm để giảm thời gian chờ. [Bài ghi nhận của Dân trí](https://dantri.com.vn/du-lich/food-tour-ha-noi-voi-500000-dong-an-du-mon-ngon-dac-san-pho-co-20250405110934570.htm)

## Phản hồi do nhóm thu thập

Đối chiếu mục Câu trả lời của hai Google Form do nhóm cung cấp sáng 28/11/2026. Chỉ công bố số tổng hợp và nội dung đã ẩn danh.

| Nguồn | Nhận được | Qua câu sàng lọc | Kết quả quan sát |
| --- | ---: | ---: | --- |
| Form hỏi sâu về chuyến đầu | 3 | 2/3 tự chọn hoặc xếp chỗ ăn | Hai phản hồi hợp lệ báo mất khoảng 60 và 120 phút lên lịch. Một ca có mô tả đủ chi tiết. Người trả lời đã đổi quán sau khi đọc thêm review, và kể một bữa khác phải chờ khoảng 15 phút rồi bỏ điểm cà phê tiếp theo. Cùng người đó báo chỉnh lịch 2 lần trong 30 ngày qua, 1 lần có sự cố phải đổi quán. |
| Form khảo sát | 5 | 4/5 ở ngoài nhóm và từng tự chọn hoặc xếp chỗ ăn | Cả 5 chọn từng gặp khó để khớp thời gian hoặc ngân sách, nên cả 4 phản hồi qua sàng lọc đều chọn Có. |

Một lời kể từ form hỏi sâu: “so sánh giờ mở cửa và đánh giá rồi chuyển sang một quán ít đông hơn”. Đây là bằng chứng bổ sung về việc đổi quán khi lên lịch. Form hỏi sâu có 2 phản hồi qua sàng lọc, khảo sát có 4. Nhóm dùng 7 tình huống công khai và 5 trích dẫn làm nguồn chính của CP3. Mẫu nhỏ và được chọn theo chủ đề nên tần suất theo tháng vẫn cần đo thêm.
