# Reflection · Nguyễn Tuấn Quang

## 1. Vai trò và phần mình làm

Trong dự án Hà Nội Ăn Gì?, tôi phụ trách backend và agent. Tôi tích hợp giao diện với luồng chat và hỗ trợ lập lịch theo phường ở Hà Nội.
Một thay đổi cụ thể là giữ danh mục quán thật trong cùng cuộc chat khi khách chuyển khu vực. Nhờ vậy yêu cầu tiếp nối vẫn tra nguồn quán mà khách đang dùng.
Tôi cũng tổng hợp bằng chứng người dùng và kết quả lượt đánh giá đầu để hoàn thiện hồ sơ CP3. [Lập lịch theo phường](https://github.com/daokiencuong/K5-Day15-L3A-COLOR/commit/9df1e1a) · [Giữ danh mục khi đổi khu vực](https://github.com/daokiencuong/K5-Day15-L3A-COLOR/commit/2ba4208) · [Hồ sơ CP3](https://github.com/daokiencuong/K5-Day15-L3A-COLOR/commit/2eae529).

## 2. AI hỗ trợ mình thế nào

Tôi dùng Codex để rà tài liệu, chạy benchmark và tổng hợp kết quả từ CSV và trace.
Trong sản phẩm, Claude trích xuất ngày, món, ngân sách và ý định từ câu khách nhập. Python dùng các trường này để kiểm điều kiện trước khi trả lịch.
Với câu trượt, tôi có thể so kết quả trích xuất trong trace với đầu ra cuối để xác định lỗi nằm ở bước nhận ý định hay bước lập lịch. [Khai báo AI](../docs/ai-usage.md) · [Trace lượt 1](../traces/run-1.jsonl).

## 3. Một câu thử trượt và bài học

Ở FT26, khách yêu cầu ba bữa chay trong 160.000 đồng. Claude gắn nhầm `reserve_table`, khiến lượt 1 từ chối ngay trước bước lập lịch.
Sau khi hệ thống đối chiếu ý định đặt bàn với câu gốc, lượt 2 trả được lịch ba bữa chay giá 150.000 đồng.
Bài học của tôi là một nhãn do model trích xuất cần được kiểm bằng câu gốc trước khi dùng để từ chối yêu cầu. Khi sửa, cần thử lại cả câu từng bị từ chối nhầm và câu thực sự yêu cầu đặt bàn. [Báo cáo đánh giá](../eval/report.md) · [CSV lượt 2](../eval/run-2.csv).
