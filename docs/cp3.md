# Chạy và nộp CP3 · COLOR

| Hạng mục | Tình trạng |
| --- | --- |
| Bằng chứng vấn đề người dùng | [7 tình huống công khai, 5 trích dẫn có vướng mắc](../evidence/summary.md) · [Link GitHub để nộp form](https://github.com/daokiencuong/K5-Day15-L3A-COLOR/blob/main/evidence/summary.md). Hai form bổ sung có 3 phản hồi hỏi sâu và 5 phản hồi khảo sát, trong đó lần lượt 2 và 4 qua sàng lọc. |
| Benchmark | 30 ca gồm 25 ca khó, 2 ca từ chối và 10 ca gắn nguồn người dùng hoặc dữ liệu thật. |
| Spec và thẻ dữ liệu | [Spec §0–§7 và bảng impact](../spec.md) cùng [Data Card](../data/DATA_CARD.md). |
| Lượt 1 model thật và run ID | `run-1@20261128-091242`, `claude-sonnet-5-5`, 26/30 (86,7%), 0 lịch vi phạm. [Kết quả](../eval/run-1.csv) · [Báo cáo](../eval/report.md). |
| Video 30 giây và link cho BTC | [Video demo trên Google Drive](https://drive.google.com/file/d/1Ybq5dYuIefStmGW4xqGBCsw5ogdRLEVJ/view?usp=sharing). Mở thử bằng cửa sổ ẩn danh trước khi nộp để xác nhận quyền xem. Ca tránh mưa đã chạy được bằng Claude thật. |
| Mô phỏng thử chi phí CP3 | `simulate-try@20261128-095223`: 10 phiên, seed 42, Claude Sonnet 5.5, 0/10 phiên lỗi; dùng tỉ lệ 26/30 của lượt 1. Đây là smoke run CP3, chưa phải mô phỏng 50 phiên CP4. |

## Nội dung điền form CP3

**Link evidence/summary.md**

https://github.com/daokiencuong/K5-Day15-L3A-COLOR/blob/main/evidence/summary.md

**Link video demo 30 giây**

https://drive.google.com/file/d/1Ybq5dYuIefStmGW4xqGBCsw5ogdRLEVJ/view?usp=sharing

Trước khi nộp, mở link Drive bằng cửa sổ ẩn danh để xác nhận chế độ “Bất kỳ ai có đường liên kết đều có thể xem”.

**Kết quả lượt 1 và phần chưa xong**

26/30 câu đạt (86,7%) trên benchmark 30 câu gồm 25 ca khó và 2 ca từ chối; Run ID `run-1@20261128-091242`; có 0 lịch vi phạm. Còn 4 ca trượt (FT08, FT13, FT22, FT26), đều do model nhầm yêu cầu xếp lịch thành đặt bàn. Chưa có lượt 2. Mẫu hỏi sâu có 2/3 phản hồi qua sàng lọc và khảo sát có 4/5; cả hai thấp hơn ngưỡng nhóm dự kiến ban đầu (3 phỏng vấn, 20 khảo sát), nên bằng chứng người dùng còn hạn chế.

## Chạy terminal

Điền `ANTHROPIC_API_KEY` vào `.env` cục bộ hoặc biến môi trường. `.env.example` có mẫu cấu hình. Chọn `MODEL_PROVIDER=fake` nếu cần chạy offline. Giữ `.env` ngoài Git.

```powershell
python run.py check
python run.py
```

Để thử danh mục quán cào, chạy `python -m pip install -r requirements.txt`, đặt `FOODTOUR_CSV` bằng đường dẫn CSV, rồi nhập `Quán thật: Ngày 28/11/2026 đi bộ ở Hà Nội, xếp ba bữa trong 350.000 đồng, ưu tiên quán món Hàn.` Lần đầu FastEmbed tải MiniLM đa ngôn ngữ. Tên quán, loại quán và địa chỉ được nhúng cục bộ rồi so độ tương đồng cosine với yêu cầu. Python lọc giờ, giá, rating và số lượt review khi lập lịch. Nhập yêu cầu thông thường để chạy danh mục benchmark. [Mô hình FastEmbed hỗ trợ](https://qdrant.github.io/fastembed/examples/Supported_Models/).

Ví dụ lọc địa lý trong chế độ `Quán thật:`

- `Ngày 28/11/2026, xếp ba bữa ở Hà Nội với 350.000 đồng trong bán kính 1,5 km quanh Hồ Hoàn Kiếm.` Khoảng cách tính từ tâm theo đường chim bay.
- `Ngày 28/11/2026, xếp ba bữa ở Hà Nội với 350.000 đồng, từ Hồ Hoàn Kiếm đến Nhà hát Lớn, trong bán kính 600 m.` Mỗi quán phải cách đoạn thẳng A–B tối đa 600 m. Lịch cộng cả chặng cuối đến B. Khoảng cách này chỉ là xấp xỉ theo tọa độ, chưa dùng tuyến đường thực tế.

Có thể dùng điểm mốc có sẵn, tên hoặc địa chỉ trùng trong CSV, hoặc nhập tọa độ `vĩ độ, kinh độ`. Hệ thống hỏi lại nếu chưa tìm được điểm. Mốc Nhà hát Lớn lấy từ [Kho dữ liệu Văn hóa số Quốc gia](https://cdt.gov.vn/data/nha-hat-lon-ha-noi).

## Đổi lịch giữa chuyến

Nhập trong **cùng một phiên** `python run.py`:

```text
Quán thật: Ngày 28/11/2026 ở Hà Nội, đi bộ và xếp ba bữa trong 400.000 đồng, ưu tiên món Hàn.
Đổi lịch: Đã ăn sáng, quán trưa hết món, đang ở Nhà hát Lớn lúc 12:05, còn 240.000 đồng, giữ bữa tối.
Xem lịch
Chọn lịch 1
```

- Lần tạo đầu hiển thị lịch mặc định sát sở thích. Khi có một lịch khác qua bộ kiểm, terminal hiển thị lựa chọn thứ hai. Nhãn `it_di_bo` chỉ xuất hiện nếu tổng phút đi thực sự thấp hơn lịch mặc định.
- Khi đổi giữa chuyến, ghi bữa đã ăn, giờ và vị trí hiện tại. Có thể ghi `ăn xong bữa sáng lúc 10:30` nếu giờ thực tế khác giờ trên lịch. Khi đổi một bữa cụ thể, hệ thống giữ quán và giờ của các bữa còn lại, trừ bữa bạn chủ động bỏ hoặc đã ăn.
- `Xem lịch` xem phương án đang dùng. `Chọn lịch 1` và `Chọn lịch 2` kiểm lại phương án được chọn trên CSV rồi mới áp dụng. Có thể nói `Bỏ bữa trưa`, `Thêm lại bữa trưa`, `Thêm bữa nhẹ` hoặc nhập sở thích mới cho phần còn lại.
- Khi không tìm được lịch, hệ thống thử nới đúng một điều kiện, như cộng 200 m vào bán kính hoặc tăng giới hạn phút mỗi chặng. Chỉ hiện gợi ý khi lần thử thực sự xếp được lịch. Nhập `Áp dụng gợi ý` để kiểm lại và xác nhận.
- Sự cố như quán hết món hoặc đóng cửa do khách báo. Bộ lập lịch loại quán đó trong phiên. Khi chưa biết đang ở đâu, giờ nào, hoặc dữ liệu thời tiết hay dị ứng cần xác minh, hệ thống báo thiếu hoặc hỏi lại.

Lịch đang dùng và bản đề xuất được giữ trong bộ nhớ của phiên terminal. Kiểm 8 tình huống riêng bằng `python eval/check_trip.py -v`. Bộ 30 ca chấm chính giữ nguyên.

## Đo lượt 1

```powershell
python run.py eval --try
python run.py eval
python eval/grade_mock.py eval/run-1.csv --write
python run.py score eval/run-1.csv
python run.py simulate --try
```

Ở lệnh đầu, kiểm tên model và token thực đo. Lượt 1 đã chấm, có thể kiểm lại bằng `python run.py score eval/run-1.csv`. Khi chấm lượt mới, truyền đúng tên file khung in ra. Bộ chấm chỉ điền `pass` và `ghi_chu` vào lượt thật chưa chấm. Ghi run ID, x/N, số lịch vi phạm và các lỗi vào [báo cáo](../eval/report.md). Chuẩn CP2 là ≥85% và 0 lịch vi phạm. Với 30 ca, tối thiểu 26 ca đạt.

Chạy `python eval/check_safety.py` để kiểm hai tình huống chống lệnh chèn và bảy câu ngoài phạm vi. Câu ngoài phạm vi rõ ràng bị từ chối trước khi gọi model, kể cả khi kèm tiền tố `Quán thật:` hoặc `Đổi lịch:`. Nếu câu qua vòng lọc ban đầu, Claude vẫn có thể trả `outside_scope` và hệ thống sẽ dừng trước bước lập lịch. Các ca kiểm này nằm ngoài bộ benchmark.

## Video 30 giây

- 0–5 giây. Mở `python run.py` rồi nhập một yêu cầu đi bộ tránh mưa.
- 5–20 giây. Hiện giờ xuất phát, lịch ba bữa, tiền và trạng thái từng chặng trên terminal.
- 20–30 giây. Hiện tên Claude, số lần gọi model và token thực đo. Nếu dùng danh mục cố định, ghi rõ dữ liệu quán, tuyến và thời tiết là mock.

Khi có video, đặt YouTube không công khai hoặc Google Drive cho bất kỳ ai có link theo hướng dẫn nộp, rồi mở thử bằng cửa sổ ẩn danh. Chỉ quay terminal của ứng dụng.
