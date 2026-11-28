# Reflection — Vũ Xuân Trường

> Làm ở guide bước 5.3. Mỗi người một file: chép file này thành `reflection/<ten-khong-dau>.md` (viết thường, không dấu). Hạn: **23:59 Thứ Bảy 28/11**. Mỗi câu 3–6 dòng.

1. Vai trò + phần mình làm (trỏ tới file / commit):
Mình là thành viên phụ trách tìm hiểu nguồn dữ liệu địa điểm, giờ hoạt động và giá tham khảo (TEAMS.md), đồng thời nhận làm front end của bản chạy thử. Mình đã nối nhánh gọi model thật trong `codebase/ai.py` (commit `034810b` trên nhánh `TruongVu`) sau khi hòa giải với phần mock CP2 của nhóm. Phần front end là website gợi ý food tour Hà Nội trong `blendy/` (commit `6daa301`): hero slider, thanh prompt tiếng Việt, Mapbox + ảnh vệ tinh, sidebar lộ trình, chỉ đường Google Maps và vẽ đường từ vị trí người dùng tới điểm đầu. Token Mapbox mình để riêng trong `mapbox-token.js` và đưa vào `.gitignore` theo đúng luật repo.

2. AI hỗ trợ mình thế nào (việc gì, công cụ gì, chỗ nào phải sửa lại output AI):
AI hỗ trợ mình viết nhanh khung HTML/CSS/JS của `tour.html`, parse prompt tiếng Việt (bỏ dấu, nhận khu vực – ngân sách – khung giờ) và sinh script build (`_gen/build_tour.py`) để tái tạo trang sau mỗi lần chỉnh. Mình dùng AI cả ở khâu xử lý ảnh: cắt/chuẩn hóa 4 sheet món ăn từ ảnh thật bằng rembg và script ghép, rồi gỡ lỗi tách nền khi AI cắt mất cái tô, cái khay. Output AI phải sửa khá nhiều ở bản đồ: lúc đầu AI dùng tile Carto bị 429/API KEY REQUIRED, và Mapbox Standard Satellite trắng nền dù token vẫn trả 200 — mình phải tự đổi sang nền ảnh vệ tinh Esri World Imagery ổn định. Ngoài ra mình sửa tay lỗi tọa độ trùng giữa hai quán, swap sai biến cục bộ giữa hai script và handler swipe nhận nhầm cú click thành vuốt.

3. Một câu thử trượt của nhóm và mình học được gì từ nó:
Câu `FT08` trong `eval/benchmark.csv` là ca nhóm lấy từ bài Dân trí: khách muốn thử bánh cuốn ở ngõ Thụy Khuê nhưng dữ liệu chỉ có tên món, không có giờ bán, nên hệ thống phải trả `thieu_du_lieu` (`gio_ban_chua_biet`) thay vì xếp lịch như các ca khác. Mình học được rằng với dữ liệu địa điểm/giá/giờ tham khảo, "thiếu một trường" quan trọng hơn là "sai một quán": agent phải hỏi lại hoặc từ chối một phần, không được bịa giờ mở cửa cho đủ bộ ba bữa. Bài học này mình áp luôn vào front end: lộ trình hiển thị rõ nguồn giờ/giá, và nút chỉ đường để người dùng tự kiểm tra thực tế thay vì tin vào dữ liệu mẫu.
