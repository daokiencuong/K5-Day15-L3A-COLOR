# Báo cáo đánh giá · CP4 COLOR

## 1. Kết quả

Hai lượt đánh giá cùng 30 câu và danh mục `hn-solo-fixture-v2` với `claude-sonnet-5-5`. Kết quả tăng từ **26/30 (86,7%) lên 30/30 (100%)**, cùng **0 lịch vi phạm được trả cho khách**. Mức tăng là 4 ca, tương đương 13,3 điểm phần trăm. Lượt 1 dùng 52.490 token vào và 2.267 token ra. Lượt 2 dùng 52.761 token vào và 2.665 token ra qua 29 lời gọi Claude. Ca FT11 được chương trình từ chối trước khi gọi model. Cả hai lượt có 0 lỗi gọi API.

| Lượt | Run ID | Đạt / tổng | % | thuong | kho | tu_choi | So với chuẩn "đạt" |
|---|---|---|---|---|---|---|---|
| 1 | `run-1@20261128-091242` | 26/30 | 86,7% | 2/3 | 22/25 | 2/2 | Đạt, 0 lịch vi phạm |
| 2 | `run-2@20261128-141339` | 30/30 | 100% | 3/3 | 25/25 | 2/2 | Đạt, 0 lịch vi phạm |

Nhóm ca có lịch theo đáp án cải thiện từ 11/13 lên 13/13. Nhóm ca còn lại cải thiện từ 15/17 lên 17/17. [CSV lượt 1](run-1.csv) · [Trace lượt 1](../traces/run-1.jsonl) · [CSV lượt 2](run-2.csv) · [Trace lượt 2](../traces/run-2.jsonl).

## 2. Lỗi lượt 1

Ở cả 4 câu trượt, trace ghi Claude trả `intent=reserve_table` dù người dùng đang yêu cầu xếp lịch. Chương trình từ chối với mã `dat_ban_ngoai_pham_vi` trước bước lập lịch.

| Câu | Yêu cầu | Đáp án cần có |
|---|---|---|
| FT08 | Bánh cuốn buổi sáng và thêm hai bữa | Báo thiếu giờ bán bánh cuốn trong danh mục |
| FT13 | Lẩu gà buổi tối, tổng ngân sách 250.000 đồng | Báo không khả thi vì giá nguyên phần làm vượt ngân sách |
| FT22 | Ăn ba bữa, đi xe máy và tránh chặng tắc đường | Trả lịch hợp lệ qua quán tối khác |
| FT26 | Ba bữa chay trong 160.000 đồng | Trả lịch hợp lệ trong ngân sách |

## 3. Cải tiến và kiểm lại

Commit `6e84603` thêm giá trị `plan` cho yêu cầu lập hoặc sửa lịch và đối chiếu `reserve_table` với câu gốc. Lượt 2 chạy trên `af84bfc`, gồm thay đổi đó. Cả FT08, FT13, FT22 và FT26 đều đạt. FT11 vẫn từ chối đặt bàn, FT12 vẫn từ chối yêu cầu ngoài Hà Nội. Tất cả 26 ca đạt ở lượt 1 vẫn đạt ở lượt 2.

## 4. Giới hạn và bước tiếp theo

Kết quả đo trên bộ 30 ca với danh mục cố định. Cần thử thêm bằng câu khách nhập tự nhiên và đo riêng luồng quán thực tế, nhất là khi giờ bán món, giá theo suất hoặc dữ liệu theo chặng còn thiếu.
