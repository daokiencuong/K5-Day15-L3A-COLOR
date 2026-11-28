# Chi phí khi dùng thật · CP4 COLOR

## 1. Đầu vào

- [Giả định thí điểm](personas.yaml) có ba nhóm: lập lịch trước chuyến (50%, 1 phiên/tháng, 1 lượt/phiên), cân nhắc nhiều tiêu chí (30%, 1 phiên/tháng, 2 lượt/phiên) và đổi lịch trong chuyến (20%, 2 phiên/tháng, 2 lượt/phiên). Quy mô thấp **100**, cơ sở **300**, cao **1.000** người dùng/tháng. Các tỉ lệ, tần suất và quy mô đều là tự ước tính.
- Dùng tỷ lệ đạt thực đo **30/30 (100%)** của [lượt 2](../eval/run-2.csv), `run-2@20261128-141339`. Con số này chỉ mô tả 30 ca đã chấm.
- Đo token bằng `claude-sonnet-5-5`. Tính theo giá Claude Haiku 4.5 ($1 vào, $5 ra) và Claude Sonnet 4.6 ($3 vào, $15 ra), tính trên một triệu token. Đây là hai kịch bản đơn giá trên cùng lượng token. Kết quả thực tế còn phụ thuộc cách tách token và chất lượng của từng model. [Bảng giá Anthropic, đối chiếu 28/11/2026](https://platform.claude.com/docs/en/about-claude/pricing).

## 2. Kết quả mô phỏng

**50 phiên, seed 42, 0 phiên lỗi**. Mã chạy `simulate-1@20261128-141444`. Mẫu gồm 25 phiên lập trước chuyến, 20 phiên nhiều tiêu chí và 5 phiên đổi lịch. [CSV](simulate-1.csv) · [Tóm tắt máy sinh](simulate-1-summary.md) · [Trace](../traces/simulate-1.jsonl).

| Mức giá model | Request AI/task thành công | USD/phiên | USD/task thành công | USD/tháng, 100 người | USD/tháng, 300 người | USD/tháng, 1.000 người | USD/người/tháng, cơ sở |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Haiku 4.5 | 1,5 | $0.0035 | $0.0035 | $0.4394 | $1.32 | $4.39 | $0.0044 |
| Claude Sonnet 4.6 | 1,5 | $0.0104 | $0.0104 | $1.32 | $3.95 | $13.18 | $0.0132 |

Mỗi task tương ứng một phiên xếp lịch. Request AI là lượt gọi model. Tổng `model_calls` trong CSV là 75. Chia 75 cho số task thành công ước tính `50 × (30/30)` cho ra **1,5 request AI/task thành công**. Hai mức giá áp lên cùng lượt mô phỏng nên cùng dùng số request này.

Chi phí mỗi task thành công bằng chi phí trung bình mỗi phiên chia cho tỷ lệ đạt lượt 2. Mô phỏng chọn câu từ benchmark và gọi từng lượt hỏi độc lập. Bảng chỉ tính tiền token theo bảng giá, chưa tính hạ tầng, lưu trữ, định tuyến và xác minh danh mục.

## 3. So với impact

Ở mức 100 người, [§2 của spec](../spec.md#bảng-impact-cho-thí-điểm) ước tính 300 phút vướng mắc mỗi tháng, tương đương 3 phút bình quân trên một người hoạt động. Tiền model cùng quy mô là $0.4394/tháng theo giá Haiku 4.5 hoặc $1.32 theo giá Sonnet 4.6. Chi phí model cho phép tiếp tục thử trên nhóm nhỏ. Cần đo số phút thực sự tiết kiệm trên chuyến đi và chi phí xác minh quán trước khi mở rộng.
