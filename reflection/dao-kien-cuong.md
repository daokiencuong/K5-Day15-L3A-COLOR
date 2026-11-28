# Reflection cá nhân — Đào Kiên Cường

## Vai trò và đóng góp

Với vai trò đội trưởng, tôi phụ trách thu thập dữ liệu và hỗ trợ hoàn thiện giao diện của sản phẩm Hà Nội Ăn Gì?. Danh mục quán cho nhánh chạy với dữ liệu địa phương có hơn 500 quán, gồm tên, khoảng giá, loại quán, địa chỉ, tọa độ, điểm đánh giá, giờ mở cửa và ngày hoạt động.

## Sử dụng AI trong quá trình thực hiện

Nhóm dùng Claude để trích xuất ngày đi, món ăn, ngân sách và các ràng buộc từ yêu cầu của khách. Codex hỗ trợ rà kết quả benchmark, trace và tài liệu trình bày ở CP4. Tôi đối chiếu số liệu với CSV và trace; không xem thông tin thiếu nguồn xác minh trong danh mục là dữ kiện chắc chắn, và ghi rõ thời gian di chuyển là ước tính khi được tính từ khoảng cách.

## Bài học từ kết quả đánh giá

Ở lượt đánh giá đầu, câu FT08 bị trượt vì Claude hiểu yêu cầu xếp lịch ăn sáng, trưa và tối thành yêu cầu đặt bàn (`reserve_table`), nên chương trình từ chối trước khi lập lịch. Nhóm bổ sung cách nhận diện ý định lập lịch và kiểm tra lại câu gốc; ở lượt hai, FT08 đạt và tổng kết quả tăng từ 26/30 lên 30/30, không có lịch vi phạm ở cả hai lượt. Qua trường hợp này, tôi thấy cần đánh giá cả bước hiểu yêu cầu lẫn kết quả cuối cùng: chỉ một nhầm lẫn về ý định cũng có thể khiến toàn bộ luồng xử lý đi sai hướng.
