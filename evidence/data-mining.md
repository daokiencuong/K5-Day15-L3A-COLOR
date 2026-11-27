# Đào dữ liệu · CP3 COLOR

## 1. Trải nghiệm công khai

Đơn vị phân tích là một tình huống tìm, lên kế hoạch hoặc ghé quán ở Hà Nội từ một người kể. Mẫu thuận tiện gồm 7 tình huống từ các nguồn công khai rà soát ngày 27/11/2026. Ghi `pain=1` khi người kể mô tả một sự cố thực tế như mất thời gian tìm quán, quán đóng, phải đổi lựa chọn vì chờ hoặc không có bàn như dự kiến. Ghi `0` nếu chỉ hỏi gợi ý trước chuyến hoặc kể một trải nghiệm thuận lợi. Ghi `solo` khi nguồn tự xác định đi một mình. Cắt ngắn trích dẫn, bỏ tên, giữ URL.

- **5/7 tình huống** có vướng mắc theo quy tắc trên. Trong 5 tình huống tự xác định là đi một mình, **3/5** có vướng mắc.
- Đây là số đếm của mẫu đã chọn. Một số tình huống được tìm bằng từ khóa về bất tiện, vì vậy tỷ lệ này không ước lượng tần suất của toàn bộ khách du lịch.
- Xem các trích dẫn đã mã hóa ở [public-cases.csv](public-cases.csv) và phần diễn giải ở [summary.md](summary.md).

```powershell
python -c "import csv; r=list(csv.DictReader(open('evidence/public-cases.csv',encoding='utf-8'))); print('all',sum(int(x['pain']) for x in r),len(r)); s=[x for x in r if x['profile']=='solo']; print('solo',sum(int(x['pain']) for x in s),len(s))"
```

## 2. Kiểm tra danh mục quán do nhóm cung cấp

Mẫu số là toàn bộ 228 dòng dữ liệu sau tiêu đề. Đếm các trường trống, cặp giờ mở và đóng, ngày hoạt động khai báo, và khoảng giá. Không gộp danh mục quán vào mẫu số sự cố khách gặp.

| Quan sát trong CSV | Số dòng / tổng | Tỷ lệ |
| --- | ---: | ---: |
| Ghi cùng khung mở 10:00–22:00 | 224/228 | 98,2% |
| Ghi hoạt động cả tuần | 228/228 | 100% |
| Thiếu địa chỉ | 6/228 | 2,6% |
| Thiếu loại quán | 3/228 | 1,3% |
| Khoảng giá 25.000–80.000 đồng | 85/228 | 37,3% |
| Khoảng giá 50.000–150.000 đồng | 135/228 | 59,2% |
| Khoảng giá 150.000–500.000 đồng | 8/228 | 3,5% |

Chạy lại bằng `python codebase/catalog_csv.py <đường-dẫn-CSV>`. Dữ liệu mô tả thông tin niêm yết do nhóm cào. Chưa có thực đơn, giờ bán từng món, nhật ký hành trình hay lịch sử khách bị hụt bữa. Hai dòng ghi giờ đóng `0:00` và hai dòng ghi mở `7:00`, hữu ích để kiểm thao tác chuẩn hóa. Xem [thẻ dữ liệu](../data/DATA_CARD.md).
