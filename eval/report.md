# Báo cáo đánh giá · CP3 COLOR

## 1. Kết quả

Lượt 1 gọi `claude-sonnet-5-5` cho 30 câu và ghi nhận tổng cộng 52.490 token vào, 2.267 token ra. Không có lỗi gọi API trong lượt này. Kết quả là **26/30 (86,7%) và 0 lịch vi phạm được trả cho khách**, đạt ngưỡng CP2. Lệnh `score` làm tròn thành 87%.

| Lượt | Run ID | Đạt / tổng | % | thuong | kho | tu_choi | So với chuẩn "đạt" |
|---|---|---|---|---|---|---|---|
| 1 | `run-1@20261128-091242` | 26/30 | 86,7% | 2/3 | 22/25 | 2/2 | Đạt, 0 lịch vi phạm |

Nhóm ca có lịch theo đáp án đạt 11/13. Nhóm ca còn lại đạt 15/17. [Kết quả từng câu](run-1.csv) · [Trace](../traces/run-1.jsonl).

## 2. Lỗi lượt 1

Ở cả 4 câu trượt, trace ghi Claude trả `intent=reserve_table` dù người dùng đang yêu cầu xếp lịch. Chương trình từ chối với mã `dat_ban_ngoai_pham_vi` trước bước lập lịch.

| Câu | Yêu cầu | Đáp án cần có |
|---|---|---|
| FT08 | Bánh cuốn buổi sáng và thêm hai bữa | Báo thiếu giờ bán bánh cuốn trong danh mục |
| FT13 | Lẩu gà buổi tối, tổng ngân sách 250.000 đồng | Báo không khả thi vì giá nguyên phần làm vượt ngân sách |
| FT22 | Ăn ba bữa, đi xe máy và tránh chặng tắc đường | Trả lịch hợp lệ qua quán tối khác |
| FT26 | Ba bữa chay trong 160.000 đồng | Trả lịch hợp lệ trong ngân sách |

## 3. Kiểm lại ở CP4

Ưu tiên sửa cách nhận diện yêu cầu đặt bàn. Khi chạy lượt 2, giữ nguyên bộ 30 ca và kiểm riêng rằng FT11 vẫn từ chối đặt bàn.
