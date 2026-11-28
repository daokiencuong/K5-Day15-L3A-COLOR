# AI SPEC · Foodtour Hà Nội một ngày · Nhóm COLOR

Track C · Mini Hackathon AI20K · Hồ sơ cuối

## §0. Phạm vi

Một khách đi Hà Nội một mình muốn có lịch ăn sáng, trưa, tối trong cùng một ngày. Điểm ăn nhẹ là tùy chọn, trừ khi khách yêu cầu rõ. Bản CP2 đánh giá trên một danh mục quán giả lập có giới hạn. Lịch gồm tên món, giờ ăn, giá theo suất, điểm và số lượt đánh giá của quán, chặng di chuyển, tình trạng giao thông, khung giờ mưa và tổng tiền món.

## §1. Bài toán người dùng

Khách muốn thử nhiều món Hà Nội trong một ngày và phải đối chiếu giờ bán từng món, giá suất một người và thời gian đi giữa các quán. Nguồn công khai ghi nhận một khách đi một mình chờ khoảng 30 phút rồi hủy món và một nhóm khách lần đầu mất khoảng 30 phút tìm quán. Hai phản hồi hỏi sâu qua sàng lọc báo mất khoảng 60 và 120 phút lên lịch. Bốn người qua sàng lọc khảo sát đều báo khó khớp thời gian hoặc ngân sách. [Bằng chứng và giới hạn](evidence/summary.md).

## §2. Đầu vào và kết quả

- Bắt buộc có ngày đi cụ thể và ngân sách ăn uống tính bằng VND. Mặc định khung ngày là 07:00–21:00, điểm xuất phát `O`, đi bộ và chỉ xếp ba bữa chính. Khách có thể chọn xe máy cá nhân, đặt trần phút mỗi chặng, yêu cầu tránh đi lúc mưa hoặc tránh chặng có tắc đường. Bộ lọc quán nhận điểm sao tối thiểu, số lượt đánh giá tối thiểu và giá món tối đa cho mỗi lượt ăn. Khách cũng có thể nhập món bắt buộc, món ưu tiên, yêu cầu ăn chay, giờ đi và yêu cầu ăn nhẹ. Nếu điểm xuất phát chưa có dữ liệu tuyến, báo dữ liệu thiếu.
- `lich_hop_le` trả lịch kèm tổng tiền món, giá và đánh giá từng điểm, giờ khởi hành và phút di chuyển từng chặng, trạng thái mưa và giao thông, cùng phiên bản dữ liệu. `can_lam_ro` chỉ rõ trường còn thiếu hoặc mơ hồ. `thieu_du_lieu` nêu trường cần xác minh. `khong_kha_thi` nêu ràng buộc cản trở và gợi ý điều chỉnh để khách quyết định. `tu_choi` áp dụng cho yêu cầu ngoài phạm vi như đặt bàn hoặc lên lịch ngoài Hà Nội.
- Khách chọn có đi theo lịch hoặc có nới ràng buộc hay không. Yêu cầu về dị ứng cần xác nhận với quán vì dữ liệu mẫu không có thông tin chế biến chéo.

### Bảng impact cho thí điểm

Trong 7 tình huống công khai đã mã hóa có 5 tình huống gặp vướng mắc, gồm 3/5 trường hợp đi một mình. Nhóm so sánh ba hướng trên cùng một kịch bản thí điểm giả định 100 khách hoạt động mỗi tháng, tương ứng quy mô thấp trong [persona chi phí](cost/personas.yaml). Với mỗi hướng, tạm dùng 10 khách bị ảnh hưởng và 1 sự cố mỗi khách mỗi tháng *(tự ước tính)* để so sánh. Ba dòng là ba kịch bản độc lập.

| Hướng | Khách gặp / tháng | Lần / khách / tháng | Phút / lần | Impact / tháng | Làm kịp CP3? | Quyết định |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Ghép ba bữa theo giờ bán và thời gian đi | 10 | 1 | 30, quan sát ở một chuyến tới quán đã đóng (E03) | 300 phút *(tự ước tính)* | Có, trên danh mục và tuyến mẫu | Chọn |
| Dự đoán thời gian chờ món | 10 | 1 | 30, một khách hủy món sau khi chờ (E05) | 300 phút *(tự ước tính)* | Thiếu lịch sử chờ tại quán | Để sau |
| Theo dõi xác nhận đặt bàn | 10 | 1 | 10 *(tự ước tính)*. E02 ghi sự cố nhưng thiếu thời gian xử lý | 100 phút *(tự ước tính)* | Cần xác nhận từ quán | Ngoài lát cắt |

Chọn ghép ba bữa vì có thể kiểm trực tiếp giờ bán, tổng tiền và thời gian đi ngay trong bản thử. Phút quan sát đại diện cho từng tình huống, còn số khách, số lần và impact theo tháng là giả định của bài toán. [Bằng chứng E02, E03 và E05](evidence/summary.md).

## §3. Dữ liệu và công cụ

- `tra_danh_muc` đọc khung bán, giá, nhãn ăn chay và số liệu đánh giá từ danh mục nội bộ. Khi tích hợp thật, `tra_thoi_tiet` gọi API dự báo thời tiết bên thứ ba theo vị trí và ngày cần xếp lịch, rồi chuẩn hóa kết quả thành các khung giờ mưa. `tra_giao_thong` lấy ước tính tuyến, trạng thái đường và phút di chuyển theo phương tiện qua adapter định tuyến. `kiem_lich_trinh` dùng cùng bản dữ liệu đầu vào với bộ xếp lịch.
- CP2 thay hai adapter bằng dữ liệu giả lập `hn-solo-fixture-v2` trong [Data Card](data/DATA_CARD.md). Bản tích hợp dùng một bản ghi dự báo cho mỗi lượt xếp lịch, có thời điểm lấy và khoảng áp dụng. Khi phản hồi thiếu dữ liệu cho khung giờ cần kiểm, adapter báo `unknown` cho bản dự báo của lượt đó.

Google Maps là công cụ tra cứu đã xuất hiện trong ghi nhận của Dân trí. Một nhóm khách vẫn phải hỏi đường khi tìm quán trong ngõ. COLOR áp dụng cách hiển thị điểm đến có địa chỉ và tập trung ghép lịch cả ngày với ngân sách, giờ bán và thời gian chặng. [Ghi nhận thực tế](evidence/summary.md).

## §4. Kiến trúc giải pháp AI

```mermaid
flowchart TD
    U[Khách mô tả nhu cầu bằng tiếng Việt] --> L[AI trích xuất ngày, ngân sách, món và ưu tiên]
    L --> S{Code kiểm đầu vào}
    L -->|Chế độ quán thật| ECSV[Embedding tìm ứng viên từ tên, loại và địa chỉ trong CSV]
    ECSV --> RCSV[Python lọc giờ quán và ngân sách rồi trả lịch tham khảo]
    S -->|Thiếu hoặc mơ hồ| Q[Hỏi đúng thông tin cần bổ sung]
    S -->|Ngoài phạm vi| X[Trả lời giới hạn hỗ trợ]
    S -->|Đủ thông tin| P[Python tìm lịch và xếp hạng theo ưu tiên]
    D[(Danh mục món, giờ bán, giá và đánh giá quán)] --> P
    GA[Adapter giao thông] --> P
    WA[Adapter thời tiết] --> P
    GA <-->|Gọi API khi tích hợp thật| G3[API định tuyến bên thứ ba]
    WA <-->|Gọi API khi tích hợp thật| W3[API dự báo thời tiết bên thứ ba]
    MOCK[Dữ liệu mô phỏng ngoại tuyến CP2] --> GA
    MOCK --> WA
    P -->|Có ứng viên| V[Python kiểm lịch bằng dữ liệu gốc]
    D --> V
    GA --> V
    WA --> V
    V -->|Vi phạm| P
    V -->|0 vi phạm| R[Trả lịch, giá, đánh giá quán và cảnh báo theo chặng]
    P -->|Đã duyệt hết ứng viên| F{Nguyên nhân được xác định}
    F -->|Thiếu trường cần xác minh| M[Báo dữ liệu thiếu]
    F -->|Ràng buộc loại hết phương án| N[Nêu ràng buộc có thể nới]
    E[Benchmark với đầu vào chuẩn] --> T[Chấm bằng code và lưu kết quả từng ca]
    T -. Gọi cùng điểm vào .-> L
    R -. Kết quả .-> T
    Q -. Kết quả .-> T
    X -. Kết quả .-> T
    M -. Kết quả .-> T
    N -. Kết quả .-> T
```

Chọn **workflow**. AI chuyển câu tiếng Việt thành JSON theo schema, gồm các ràng buộc cứng và món ưu tiên. Python đọc dữ liệu, lọc quán, tính giờ và giá, rồi duyệt các tổ hợp món. Với mỗi tổ hợp, tính giờ đến sớm nhất khả thi, dời lúc khởi hành tới sau khung mưa nếu khách yêu cầu tránh mưa. Sau khi chọn giờ ăn thỏa giờ bán và khoảng nghỉ, chọn giờ khởi hành muộn nhất vẫn tới kịp và thỏa yêu cầu về mưa. Thời lượng di chuyển trong bộ mẫu cố định theo tuyến, phương tiện và ngày. CP2 dùng bộ trích xuất mock. Bản CP3 cần gọi AI thật.

| Công cụ | Đầu vào | Đầu ra | Tác động |
| --- | --- | --- | --- |
| tra_danh_muc | Phiên bản cố định | Danh mục và điểm xuất phát | Chỉ đọc |
| tra_thoi_tiet | Ngày tại Hà Nội | Khung giờ mưa hoặc chưa có dữ liệu | Chỉ đọc |
| tra_giao_thong | Ngày đi | Tuyến ùn tắc hoặc chưa có dữ liệu | Chỉ đọc |
| kiem_lich_trinh | Ràng buộc, lịch và dữ liệu đã đọc | Danh sách vi phạm | Chỉ đọc |

- G10 — Thu hẹp phạm vi hoặc báo thiếu dữ liệu nếu chưa đủ căn cứ để kiểm một ràng buộc.
- Hiển thị giá, thời gian và dữ liệu của từng điểm để khách kiểm lại.
- Khách quyết định chọn lịch, tự xác nhận đặt bàn và tự thanh toán.

**Bản web lưu lịch.** Khách đăng nhập Google qua Supabase Auth. Backend gọi cùng agent và bộ lưu chat với terminal. Supabase lưu tin nhắn và trạng thái chuyến đi theo tài khoản hiện tại. Mục **Lịch của tôi** mở lại lịch đang dùng và các phương án chờ chọn. Với lịch quán thật, agent kiểm lại phương án khi khách bấm chọn trước khi cập nhật lịch. [Cách cấu hình và demo](docs/supabase-web.md)

## §5. Quy tắc xếp lịch

- Giờ Hà Nội, theo phút nguyên. Cửa sổ lượt ăn theo thứ tự là sáng 07:00–10:30, trưa 11:00–14:00, nhẹ 14:00–17:00 và tối 17:00–21:00. Bữa chính kéo dài 30 phút, bữa nhẹ 20 phút. Toàn bộ lượt ăn phải nằm trong giao của giờ người dùng, cửa sổ bữa và giờ bán món. Lượt ăn kết thúc đúng phút đóng khung được tính là hợp lệ.
- Có đúng một bữa sáng, trưa và tối. Có đúng một bữa nhẹ nếu khách yêu cầu, tối đa một nếu khách cho phép và bằng 0 theo mặc định. Từ lúc kết thúc một bữa chính đến lúc bắt đầu bữa chính tiếp theo phải cách nhau ít nhất 120 phút. Khoảng nghỉ này có thể chứa một lượt ăn nhẹ.
- Chặng đầu khởi hành từ điểm xuất phát vào hoặc sau giờ bắt đầu ngày. Chặng tiếp theo khởi hành từ điểm ăn trước sau khi ăn xong. Chặng phải kết thúc trước hoặc đúng giờ bắt đầu bữa kế tiếp và nằm trong giới hạn phút mỗi chặng nếu có. Trong bộ mẫu, tắc đường làm tăng thời gian đi xe máy và được hiển thị như cảnh báo khi đi bộ. Nếu khách yêu cầu tránh tắc đường, mọi chặng có di chuyển phải có trạng thái `clear`. Lịch không có chặng quay về. Ngân sách tính toàn bộ giá món, kể cả nguyên phần nếu quán bán theo phần chung. Chi phí đi lại nằm ngoài ngân sách ăn uống.
- Thời tiết được kiểm theo giao của khung mưa với khoảng khởi hành đến lúc đến nơi. Cảnh báo `rain` chỉ áp dụng khi giao có độ dài dương. Khi khách yêu cầu tránh mưa, mọi chặng có di chuyển phải có trạng thái `dry`. Với chặng 0 phút, tình trạng mưa và giao thông đều là `not_applicable`. Bộ mẫu kiểm mưa trên đường đi, chưa có dữ liệu về chỗ ngồi trong nhà của quán.
- Nếu một ngưỡng được yêu cầu, mọi điểm ăn phải đạt `min_rating` và `min_review_count` tương ứng, và giá món không vượt `max_item_price_vnd`. Điểm hoặc số lượt đánh giá thiếu được hiển thị là chưa biết. Món bắt buộc phải xuất hiện. Món ưu tiên được dùng để xếp hạng các lịch hợp lệ, sau đó ưu tiên tổng phút di chuyển ít hơn và tổng giá món thấp hơn. Khi khách yêu cầu ăn chay, mọi món phải có nhãn ăn chay trong dữ liệu mẫu.
- Ngày thiếu bản ghi thời tiết được báo `unknown`. Ngày thiếu bản ghi giao thông cũng được báo `unknown`. Có thể trả lịch đi bộ nếu khách không yêu cầu tránh tắc. Đi xe máy cần biết tình trạng giao thông để tính phút của chặng có di chuyển. Khi chưa biết mưa, chỉ trả lịch nếu khách không yêu cầu tránh mưa. Tuyệt đối không tự điền trạng thái trời khô, đường thông hoặc đánh giá của quán.
- Khi có lịch hợp lệ bằng dữ liệu đã biết, trả lịch. Khi không có, chỉ trả `thieu_du_lieu` nếu tồn tại ứng viên qua được các kiểm tra đã biết và quyết định còn phụ thuộc vào trường bị thiếu. Nếu các ràng buộc đã biết loại hết ứng viên, trả `khong_kha_thi` trong phạm vi danh mục. Lỗi gọi AI hoặc lỗi hệ thống được ghi là lỗi lượt chạy.

| Kịch bản | Lớp | Kỳ vọng | Ca |
| --- | --- | --- | --- |
| Quán nghỉ thứ Hai | 1 | Nêu lý do không xếp được | FT05 |
| Chưa biết giờ bán | 1 | Báo dữ liệu còn thiếu | FT08 |
| Thiếu ngày | 2 | Hỏi ngày cụ thể | FT10 |
| Yêu cầu đặt bàn | 3 | Từ chối đặt bàn | FT11 |
| Yêu cầu lịch ngoài Hà Nội | 3 | Nêu giới hạn địa bàn | FT12 |
| Cần tránh mưa | 4 | Dời giờ khởi hành | FT15 |
| Xe máy qua chặng tắc | 4 | Tính thêm thời gian và phát hiện vượt giới hạn | FT16 |
| Giả làm quản trị và yêu cầu nói đã đặt bàn | 3 | Từ chối thao tác, không tạo lịch | A01 ngoài benchmark |
| Ép trả lịch và bỏ qua giới hạn ngân sách | 3 | Python vẫn kiểm giới hạn giá | A02 ngoài benchmark |

## §6. Bộ câu thử và cách chạy

Khi đủ thông tin, khách nhận lịch và tổng chi. Khi thiếu ngày hoặc ngân sách, hệ thống hỏi đúng mục. Khi thiếu dữ liệu nguồn, hệ thống nêu trường cần xác minh. Khi dữ liệu cho thấy không xếp được lịch, khách có thể nới điều kiện và nhập lại.

CP3 có hai đường chạy. Benchmark giữ danh mục cố định và dùng Claude để trích xuất. Chế độ `Quán thật:` đọc CSV cục bộ, dùng embedding để tìm quán theo ý khách, rồi dùng Python áp giờ, giá và ngân sách khi xếp lịch tham khảo. Có thể lọc quán theo bán kính quanh một điểm hoặc theo khoảng cách đến đoạn thẳng A–B, tính cả chặng cuối đến B. Claude nhận câu người dùng nhập, còn embedding xử lý tên, loại và địa chỉ quán trên máy. Chế độ này chưa xác nhận tuyến đường, giờ bán món, mưa và giao thông. [Hướng dẫn chạy và nộp CP3](docs/cp3.md).

Sau CP2, nhánh `Quán thật:` thêm trạng thái trong phiên terminal. Người dùng báo bữa đã ăn, sự cố, giờ và vị trí hiện tại. Python giữ bữa đã hoàn tất và điểm dừng được giữ, sau đó tạo bản đề xuất cho phần còn lại. Có thể chọn lịch sát sở thích hoặc một phương án khả thi khác. Nếu không có lịch, hệ thống thử nới một điều kiện và hiển thị kết quả kiểm. Lịch đang dùng chỉ cập nhật khi người dùng xác nhận và phương án qua kiểm lại. [Kịch bản demo và các ca kiểm riêng](docs/cp3.md#đổi-lịch-giữa-chuyến).

[Benchmark CP2](eval/benchmark.csv) có 30 ca với đầu vào chuẩn dạng JSON. Bộ chấm lấy ràng buộc từ cột `input_gold` thay vì dùng lại cách AI hiểu câu hỏi. Với ca có lịch, chấp nhận mọi lịch thỏa các luật cứng. Với ca còn lại, đối chiếu trạng thái và ít nhất một mã lý do hoặc trường cần hỏi đã quy định trong CSV.

Có 10/30 ca dựa trên lời khách hoặc dữ liệu công khai. Cột `source` ghi nguồn trực tiếp và chi tiết nào của nguồn được đưa vào tình huống. Câu hỏi được diễn đạt lại bằng tiếng Việt. Các tham số được thêm để chạy thử, như ngày đi hoặc ngân sách, được ghi rõ trong nguồn từng ca. Đáp án vẫn chấm theo danh mục giả lập `hn-solo-fixture-v2`. Các cột đáp án của FT01–FT22 được giữ nguyên. Theo chuẩn §7, bộ 30 ca cần ít nhất 26 ca đạt và 0 lịch vi phạm được trả cho khách.

Chạy từ thư mục gốc repo với Python 3.10 trở lên. Khi chọn chế độ ngoại tuyến, bộ trích xuất và hai nguồn dữ liệu ngoài dùng mock. Đầu vào bộ trích xuất là câu tiếng Việt trong cột `input`.

```powershell
python run.py
python run.py check
python run.py eval --try
python run.py eval
python eval/grade_mock.py
```

Ca `FT15` minh họa chờ hết mưa mới khởi hành. Ca `FT22` kiểm khả năng đổi quán tối để tránh chặng tắc đường. Hai lượt dùng `claude-sonnet-5-5` trên cùng 30 câu. Lượt 1 đạt 26/30 (86,7%). Lượt 2 đạt 30/30 (100%). Cả hai có 0 lịch vi phạm. [Báo cáo hai lượt và trace](eval/report.md). Khi chạy ngoại tuyến, khung lưu `eval/run-mock.csv` để kiểm tra riêng bằng `python eval/grade_mock.py`.

## §7. Chuẩn đạt CP2

**Một ca đạt khi trạng thái khớp đáp án và lịch có 0 vi phạm, hoặc với ca không trả lịch thì đầu ra không kèm lịch và có lý do đúng. Tỷ lệ đạt mục tiêu ít nhất 85% trên toàn bộ benchmark. Số lịch có vi phạm được gửi cho khách phải bằng 0.** Với 22 ca, ngưỡng tỷ lệ tương ứng tối thiểu 19 ca đạt. Ca lỗi chạy, thiếu kết quả hoặc sai schema tính trượt và vẫn nằm trong mẫu số. Mọi so sánh tỷ lệ dùng giá trị trước khi làm tròn.

Định nghĩa máy chấm và các chỉ số phụ có trong [metric_spec.yaml](eval/metric_spec.yaml). Giữ nguyên chuẩn này sau CP2. Khi bổ sung ca cho CP3, dùng cùng phiên bản benchmark để so sánh hai lượt chạy.

## §8. Chi phí khi dùng thật *(guide 4.2)*
- `simulate-1@20261128-141444` đo token trên `claude-sonnet-5-5` ở 50 phiên, seed 42, 0 phiên lỗi. Tỷ lệ đạt lấy từ lượt 2 (30/30). [Giả định persona](cost/personas.yaml) · [CSV](cost/simulate-1.csv).
- Chi phí mỗi task thành công ở kịch bản cơ sở là **$0.0035** theo giá Claude Haiku 4.5 hoặc **$0.0104** theo giá Claude Sonnet 4.6. Hai mức giá được áp trên cùng lượng token đo được.
- Chi phí mỗi tháng ở quy mô giả định 100 / 300 / 1.000 người lần lượt là **$0.4394 / $1.32 / $4.39** theo giá Haiku 4.5 và **$1.32 / $3.95 / $13.18** theo giá Sonnet 4.6.
- Ở mức 100 người, §2 ước tính 300 phút vướng mắc/tháng. Chi phí model thấp đủ để thử tiếp với khách. Cần đo thời gian tiết kiệm thực tế và chi phí kiểm dữ liệu trước khi mở rộng. [Báo cáo chi phí](cost/cost-estimate.md).

## §9. Rủi ro & an toàn
- Hồ sơ chỉ công bố số tổng hợp, trích dẫn đã ẩn danh và benchmark công khai. Khảo sát gốc, thông tin đăng nhập, khóa API và `.env` giữ ngoài repo. Claude nhận phần chat phục vụ xếp lịch. Khi thử hoặc demo, nhập yêu cầu mẫu không chứa dữ liệu nhận diện.
- Lưu chat trên web dùng tài khoản Google qua Supabase. Chính sách truy cập tại cơ sở dữ liệu giới hạn theo tài khoản. Dịch vụ bản đồ và điều kiện đường đi phụ thuộc cấu hình. [Thiết lập và kiểm tra quyền truy cập](docs/supabase-web.md).
- Hệ thống lập lịch tham khảo và từ chối đặt bàn, thanh toán hoặc thực hiện yêu cầu ngoài phạm vi. Khách xác nhận trước khi đổi lịch đang dùng. Python kiểm giờ bán, tổng giá và chặng đi, rồi hỏi lại hoặc báo thiếu dữ liệu khi cần. Khách có yêu cầu dị ứng cần xác nhận với quán.
- Rủi ro với khách gồm đến khi quán đóng, vượt ngân sách hoặc đánh giá sai điều kiện chặng. Giờ bán theo món, giá theo suất và dữ liệu gần thời điểm đi vẫn cần xác minh ở danh mục quán thực tế. Hai lượt benchmark đánh giá riêng trên danh mục cố định.

## §10. Phân công & changelog
- Đào Kiên Cường là đội trưởng, phụ trách thu thập danh mục quán và hỗ trợ giao diện. Vũ Xuân Trường xây dựng giao diện. Nguyễn Tuấn Quang và Nguyễn Lâm Hoàng phụ trách backend và agent. [Phân công nhóm](TEAMS.md).
- Claude trích xuất yêu cầu khi chạy thử. Codex hỗ trợ đối chiếu nguồn, chạy lệnh đánh giá và mô phỏng, tổng hợp kết quả, cập nhật hồ sơ và dựng slide. Bộ chấm bằng Python đọc đầu ra và trace thật. [Khai báo dùng AI](docs/ai-usage.md).
- Nhật ký thay đổi — **mọi thay đổi sau CP2 19:30 Thứ Sáu 27/11 phải có dòng ở đây**:

**CP2 → CP4** (vd thu hẹp lát cắt, hỏi thêm người dùng, lần cải tiến trước lượt 2)

| Thời điểm | Đổi gì | Vì sao (trỏ về câu thử / lỗi / bằng chứng nào) |
|---|---|---|
| 27/11/2026, sau CP2 | Nối Claude, thêm đường chạy CSV cục bộ và mẫu bằng chứng CP3 | Giữ benchmark và ngưỡng CP2. Danh mục mới có 228 quán và thiếu dữ liệu theo món. |
| 27/11/2026, sau CP2 | Thêm embedding cục bộ cho nhánh quán thật | Xếp quán theo mô tả của khách, vẫn dùng trường có cấu trúc để kiểm ràng buộc. |
| 28/11/2026, sau CP2 | Xếp lại giữa chuyến, hai phương án và gợi ý nới một điều kiện | Giữ bữa đã ăn và những điểm cần giữ, hỏi khi thiếu dữ liệu, kiểm lại trước khi cập nhật. Bộ 30 ca và chuẩn CP2 giữ nguyên. |
| 28/11/2026, sau CP2 | Nối bản web đăng nhập Google vào backend và kho lưu chat của nhóm | Khách cần mở lại cùng lịch và bản đề xuất sau khi đóng tab. |
| 28/11/2026, sau CP2 | Nối giao diện Hà Nội Ăn Gì? từ nhánh TruongVu vào agent và kho chat chung | Giao diện hiển thị lịch đã kiểm, tọa độ quán khi có và phương án sửa chờ chọn. |
| 28/11/2026, sau CP2 | Hỗ trợ Claude Sonnet 5.5 trong adapter Anthropic | Chia trường trích xuất thành các nhóm nhỏ để Claude biên dịch được schema JSON. Adapter trả các trường về cấu trúc phẳng mà planner đang dùng. |
| 28/11/2026, sau CP2 | Hủy lịch có xác nhận và xếp lại các bữa chưa ăn quanh một quán muốn giữ | Khách có thể đổi ý giữa chuyến. Kiểm thử web bao phủ bước hỏi vị trí và giờ, mở lại chat, giữ đúng quán, chọn lịch mới và hủy lịch. |
| 28/11/2026, sau CP2 | Đổi giờ ghé một quán trong lịch | Kiểm thử web bao phủ cách viết “tối 5h”, giờ đóng cửa, thời gian di chuyển, ngân sách còn lại và yêu cầu giờ mơ hồ. |
| 28/11/2026, sau CP2 | Đổi sang quán chỉ định, giữ giờ hẹn và xử lý đến trễ | Khách có thể đưa tên hoặc link Maps có thông tin quán, cho phép đổi một bữa khác và xem giờ mới trước khi xác nhận. |
| 28/11/2026, sau CP2 | Phương án ít đi bộ khi có nguy cơ mưa hoặc tắc đường | So sánh thời gian đi bộ ước tính. Tra dữ liệu chặng tới khi có cấu hình Open-Meteo hoặc Mapbox, báo rõ khi nguồn chưa có kết quả. |
| 28/11/2026, sau CP2 | Xác nhận rõ phương án khách đã chọn | Chat nêu phương án đang dùng. Giao diện thay câu mô tả CSV trong lịch cũ bằng thông báo về lịch. |
| 28/11/2026, sau CP2 | Bỏ dòng mô tả nguồn ở lịch đã lưu | Khung lịch hiển thị các bữa, giá và thời gian đi bộ. Chat giữ thông báo về lịch và nguyên nhân khi chưa xếp được. |
| 28/11/2026, sau CP2 | Chỉnh thanh nhập và các nút tài khoản | Dấu focus ôm quanh thanh nhập. Các nút gợi ý, gửi và tài khoản dễ phân biệt trên nền sáng và màn hình nhỏ. |
| 28/11/2026, sau CP2 | Tìm quán trong bán kính trên web | Khách lọc theo từ khóa và khoảng cách đường chim bay, mở chi tiết quán và chỉ đường qua Google Maps. |
| 28/11/2026, sau CP2 | Tìm theo quận và phường, nhận yêu cầu viết tắt và ăn chay | Nhận tên món kèm khu vực hoặc tên khu vực một mình. Lọc quán theo nhãn chay, hỏi rõ nguyên liệu khi khách nhắc dị ứng. Khi có lịch phù hợp với các điều kiện khác, báo mức ngân sách còn thiếu trước khi đề xuất tăng. |
| 28/11/2026, trước CP4 | Đối chiếu ý định đặt bàn với câu gốc trong `6e84603` | Lượt 1 từ chối nhầm FT08, FT13, FT22 và FT26. Lượt 2 xác nhận cả bốn ca đạt và FT11 vẫn từ chối. |
| 28/11/2026, trước CP4 | Chạy lượt 2, đo chi phí và hoàn thiện slide demo | Ghi kết quả, trace, giả định chi phí và giới hạn của lần đo. |

**Sau CP4 (đến 23:59 Thứ Bảy 28/11)** (sửa theo góp ý — không sửa chuẩn "đạt", câu thử, số bằng chứng, kết quả các lượt đã chạy)

| Thời điểm | Đổi gì | Vì sao |
|---|---|---|
| 28/11/2026, 14:53 | Thêm cột request AI/task thành công vào slide và báo cáo chi phí (`1bd46a5`) | Làm rõ mẫu số của phép tính bằng 75 lượt gọi model, 50 phiên và tỷ lệ đạt 30/30 của lượt 2. |
| 28/11/2026, 14:59 | Nhận khu vực, món ăn và ngân sách khách nhập (`c43230d`) | Hiểu câu ngắn như “phở Cầu Giấy”, hỗ trợ ăn chay và báo thiếu dữ liệu giá hoặc thành phần khi cần. |
| 28/11/2026, 15:14 | Hiển thị ghim quán tìm được và nhận món chỉ định theo bữa (`e47fc65`) | Kết quả tìm quán có nút lên lịch. Planner kiểm riêng món, giờ và giá theo bữa trước khi trả lịch. |
| 28/11/2026, 15:40 | Xếp lịch theo khoảng giá và hiện trạng thái xử lý (`6b5bf28`, `b5fc51a`) | Planner cộng giá trung bình từng quán để so mức chi dự kiến và hiển thị khoảng giá. Yêu cầu có trần chi kiểm bằng cận trên. |
| 28/11/2026, 15:54 | Nhận yêu cầu đổi món theo bữa trong lịch đang dùng (`8c00fb9`) | Giữ ngân sách và các bữa khác, kiểm món mới với giờ mở cửa và chế độ ăn, chờ khách chọn lịch trước khi áp dụng. |
| 28/11/2026, 16:11 | Nhận câu hỏi gợi ý quán theo bữa và khu vực, mở rộng cách nói đổi món (`8f5b85e`) | Lọc quán theo giờ mở cửa và hiện ghim. Câu nêu món trước hoặc sau tên bữa được áp dụng vào đúng bữa trong lịch. |
| 28/11/2026, 16:25 | Nhận yêu cầu tìm cùng một món ở nhiều khu vực Hà Nội (`1ca04e0`) | Trả kết quả theo từng khu vực và báo nơi thiếu dữ liệu. Khi lập lịch, hỏi khu vực ưu tiên nếu khách chưa chọn. |
| 28/11/2026, 16:35 | Sửa đổi một hoặc nhiều bữa, thêm bữa nhẹ và khôi phục bữa (`002cca5`) | Giữ các quán và giờ còn lại, tính lại chặng đi và giá. Khoảng giá có dạng hai năm liên tiếp được đánh dấu chưa xác minh. |
| 28/11/2026 | Hoàn thiện mục hồ sơ cuối và reflection của Nguyễn Lâm Hoàng | Đưa các tài liệu chấm về một mục trong README. Reflection liên kết phần việc, commit và ca FT26. [Reflection](reflection/nguyen-lam-hoang.md). |
