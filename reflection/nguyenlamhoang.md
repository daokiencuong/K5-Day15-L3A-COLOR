# Reflection — Nguyễn Lâm Hoàng

## 1. Vai trò và phần mình làm

- Mình phụ trách backend và agent của COLOR. Luồng mình làm dùng Claude để trích xuất yêu cầu, rồi dùng Python để xếp và kiểm tra lịch theo giờ, ngân sách và tọa độ quán. [Agent](../codebase/agent.py) · [Bộ lập lịch](../codebase/catalog_csv.py)
- Mình làm phần lưu chat và trạng thái lịch trong Supabase để người dùng có thể mở lại lịch và các phương án đang chờ chọn. [Commit `545b5a4`](https://github.com/daokiencuong/K5-Day15-L3A-COLOR/commit/545b5a4)
- Sau CP4, mình bổ sung đổi riêng từng bữa và thêm bữa nhẹ. Các quán và giờ của những bữa còn lại được giữ khi kiểm lại tuyến đi và ngân sách. [Commit `002cca5`](https://github.com/daokiencuong/K5-Day15-L3A-COLOR/commit/002cca5)

## 2. AI hỗ trợ mình thế nào

- Mình chủ động thiết kế luồng và chốt cách xử lý khi đổi hoặc thêm bữa.
- Codex hỗ trợ rà lỗi, sửa mã và chạy kiểm thử.
- Mình yêu cầu giữ các bữa còn lại và kiểm lại ngân sách trước khi đưa đề xuất. [Kiểm thử web](../tests/test_webapp.py)

## 3. Một câu thử trượt và điều mình học được

- FT26 yêu cầu xếp ba bữa chay trong 160.000 đồng. Ở lượt 1, Claude gắn nhầm `reserve_table`, khiến chương trình từ chối ngay với mã `dat_ban_ngoai_pham_vi`. [Kết quả lượt 1](../eval/run-1.csv)
- Mình sửa bước xử lý ý định để đối chiếu nhãn đặt bàn với lời khách. Ở lượt 2, FT26 trả lịch ba bữa chay với tổng 150.000 đồng và FT11 vẫn được từ chối vì có yêu cầu đặt bàn. [Commit `6e84603`](https://github.com/daokiencuong/K5-Day15-L3A-COLOR/commit/6e84603) · [Báo cáo đánh giá](../eval/report.md)
- Mình học được rằng một bộ kiểm lịch tốt cần đi cùng bước kiểm ý định. Lịch đúng giờ và đúng giá sẽ chẳng giúp được khách nếu yêu cầu hợp lệ đã bị chặn trước bước lập lịch.
