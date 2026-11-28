# Hồ sơ đánh giá · COLOR

## 1. Dataset → xử lý

Benchmark dùng danh mục cố định `hn-solo-fixture-v2` gồm 9 món, với giá, giờ bán, tuyến đi bộ và thời tiết giả lập. Khi chấm, bộ kiểm đối chiếu lịch với danh mục gốc và ràng buộc viết riêng trong cột `input_gold`. [Data Card](../data/DATA_CARD.md).

## 2. Bộ câu thử dựng ra sao

- [Benchmark](benchmark.csv) có 30 câu gồm 3 thường, 25 khó và 2 từ chối. Nguồn gồm 5 câu từ lời người dùng, 5 từ dữ liệu công khai và 20 tự viết. Hai ca chống chèn lệnh được kiểm riêng bằng `python eval/check_safety.py`.
- Độ phủ gồm dữ liệu giờ bán (FT05, FT08), thông tin đầu vào thiếu (FT09, FT10), giới hạn phạm vi (FT11, FT12), và lịch chịu ràng buộc về giá, mưa hoặc giao thông (FT13, FT15, FT16).

## 3. Metric và cách chấm

| Metric (`eval/metric_spec.yaml`) | Cách chấm | Ngưỡng |
|---|---|---|
| `case_pass_rate` | Bộ kiểm xác nhận trạng thái, mã lý do hoặc lịch hợp lệ | ≥85% |
| `invalid_published_itinerary_count` | Kiểm lại từng lịch đã trả theo dữ liệu gốc và `input_gold` | 0 |
| `feasible_case_pass_rate` | Tách nhóm ca có lịch hợp lệ theo đáp án | 85%, mốc tham chiếu |
| `non_itinerary_case_pass_rate` | Tách nhóm ca cần hỏi lại, từ chối, thiếu dữ liệu hoặc vô nghiệm | 85%, mốc tham chiếu |

Chuẩn chung giữ theo [spec §7](../spec.md#7-chuẩn-đạt-cp2). Kết quả lượt 1 được chấm bằng code, chưa ghi kết quả chấm đối chiếu bởi người thứ hai.

## 4. Lệnh

`python run.py eval` tạo CSV và trace cho lượt mới. Với lượt thật chưa chấm, chạy `python eval/grade_mock.py eval/run-N.csv --write`. Đọc lại lượt 1 bằng `python run.py score eval/run-1.csv`.

## 5. Đã chạy gì

| Lượt | Run ID | Model | Cấu hình (prompt / công cụ / thay đổi) | Đạt / tổng | % | Đạt chuẩn? |
|---|---|---|---|---|---|---|
| 1 | `run-1@20261128-091242` | `claude-sonnet-5-5` | Model thật, danh mục cố định | 26/30 | 86,7% | Đạt, 0 lịch vi phạm |

## 6. Lỗi chính

Cả 4 câu trượt đều do model gắn nhầm yêu cầu xếp lịch thành đặt bàn. [Báo cáo, kết quả và trace](report.md).
