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

## Phần đang xác minh

Các nguồn bổ sung làm rõ bối cảnh giờ bán, giá và việc chờ. Bước tiếp theo là hỏi khách đúng đối tượng để đo mức phổ biến và tác động của từng vấn đề.

Nguồn tiếp theo là phỏng vấn ngắn hoặc review công khai có ghi trải nghiệm tự lên lịch ăn nhiều điểm. Chỉ ghi nhận ca kể lại một chuyến cụ thể. Với mỗi ca, ghi điều người dùng dự định, điều buộc họ đổi kế hoạch, số phút hoặc số tiền phát sinh nếu họ nhớ, và câu dẫn nguyên văn. Đếm số người gặp vấn đề trên tổng số người được hỏi, phân biệt các lý do như hụt giờ bán, chặng đi lâu, mưa hoặc giá lệch dự kiến.

Câu hỏi mở đầu cho người dùng là “Lần gần nhất bạn đi Hà Nội một mình và dự định ăn ở nhiều điểm, bữa nào đã phải thay đổi? Điều gì xảy ra và bạn mất thêm bao nhiêu phút hoặc tiền?”
