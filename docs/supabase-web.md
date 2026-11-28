# Thiết lập và kiểm thử web Hà Nội Ăn Gì?

Mỗi thành viên chạy web trên máy mình, đăng nhập bằng tài khoản Google của mình và dùng cùng dự án Supabase của nhóm. Các bước dưới đây kiểm toàn bộ luồng từ Sonnet 5.5 và CSV đến bản đồ, lưu lịch và chỉnh sửa sau khi mở lại.

Nếu dự án Supabase chưa sẵn sàng, người quản trị làm [bước cấu hình dùng chung](#4-cấu-hình-dùng-chung-cho-người-quản-trị) trước.

## 1. Chuẩn bị trên máy cá nhân

- Cài Git và Python. Nhóm đã chạy thử với Python 3.12.
- Lấy bản `saved_list_places_final.csv` của nhóm và lưu trên máy. [Các cột CSV cần có](../data/DATA_CARD.md)
- Lấy **Project URL** và **Publishable key** từ người quản trị Supabase của nhóm. Hai giá trị phải thuộc cùng dự án. Người kiểm thử đăng nhập qua web bằng Google. [Vị trí lấy URL và key trong Supabase](https://supabase.com/docs/guides/getting-started/api-keys)
- Chuẩn bị một Claude API key còn hiệu lực và có quyền gọi `claude-sonnet-5-5`. [Tạo Claude API key](https://platform.claude.com/docs/en/get-api-key) · [Model ID Sonnet 5.5](https://platform.claude.com/docs/en/models/sonnet-5-5/overview)

Lấy bản tích hợp trên nhánh `Quang`. Nếu đã có repo, mở thư mục repo và đồng bộ nhánh này.

```bash
git clone --branch Quang https://github.com/daokiencuong/K5-Day15-L3A-COLOR.git
cd K5-Day15-L3A-COLOR
```

**Windows PowerShell**

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

Nếu PowerShell chưa nhận lệnh `python`, cài Python 3.12 có tùy chọn thêm vào PATH và mở PowerShell mới.

**macOS hoặc Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
```

Mở `.env` ở thư mục có `run.py` và điền các giá trị dưới đây. Giữ API key trong `.env` cục bộ. Git đã bỏ qua file này.

```dotenv
FOODTOUR_WEB=1
FOODTOUR_CSV=C:/Foodtour/data/saved_list_places_final.csv
MODEL_PROVIDER=anthropic
MODEL_NAME=claude-sonnet-5-5
ANTHROPIC_API_KEY=
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_PUBLISHABLE_KEY=
```

Thay đường dẫn CSV bằng đường dẫn tuyệt đối trên máy mình. Với macOS hoặc Linux, ví dụ `/home/ban/foodtour/saved_list_places_final.csv`. Điền publishable key bắt đầu bằng `sb_publishable_`. Web dùng Supabase Auth và Data API với hai giá trị Supabase ở trên. `SUPABASE_DB_URL` dùng cho quản trị PostgreSQL. Google Client Secret được lưu trong cấu hình Google provider của Supabase. [Mẫu cấu hình](../.env.example)

## 2. Chạy web

Windows PowerShell

```powershell
.\.venv\Scripts\python.exe run.py
```

macOS hoặc Linux

```bash
.venv/bin/python run.py
```

Mở [http://localhost:8000/](http://localhost:8000/) và giữ terminal đang chạy. Kiểm tra `hasCatalog` là `true` tại [/api/config](http://localhost:8000/api/config). Lần đầu xếp lịch từ CSV, FastEmbed tải mô hình về máy nên có thể mất thêm thời gian. Sau khi sửa `.env`, dừng server bằng `Ctrl+C` rồi chạy lại.

Bản đồ mặc định dùng OpenStreetMap để hiện ghim và đường nối các quán. Nút **Mở trên Google Maps** mở chỉ đường. Nhóm có thể đặt `MAPBOX_PUBLIC_TOKEN` nếu muốn bật Mapbox Directions ngay trong app. [Mapbox Directions API](https://docs.mapbox.com/api/navigation/directions/)

## 3. Kiểm thử từ đăng nhập đến lưu lịch

1. Bấm **Đăng nhập Google**. Khi web mở lại, kiểm tra có nút **Lịch của tôi** và **Đăng xuất**.
2. Tạo lịch mới và gửi yêu cầu mẫu bên dưới. Kiểm tra nhãn **Khu vực** đúng phường, có ba bữa và ba ghim, với cận trên tiền món trong ngân sách. Web hiện **Đã lưu vào Lịch của tôi**.
3. Đóng tab. Mở lại cùng địa chỉ localhost trong cùng trình duyệt rồi vào **Lịch của tôi** và mở lịch vừa tạo. Kiểm tra các quán, giờ và ghim vẫn khớp.
4. Trong lịch đã mở, gửi **Bỏ bữa trưa**. Kiểm tra app hiện đề xuất mới. Bấm **Chọn lịch 1** hoặc nút chọn của phương án đề xuất. Sau khi áp dụng, lịch còn bữa sáng và bữa tối. Tải lại tab để kiểm tra hai bữa và hai ghim vẫn còn.

```text
Lên lịch ăn 3 bữa ở phường Giảng Võ, Hà Nội, ngày 29/11/2026, ngân sách 450.000 đồng, đi bộ.
```

Có thể thay ngày và thay `phường Giảng Võ` bằng `phường Cửa Nam`, `phường Láng` hoặc tên phường khác. Khung giờ và giá là dữ liệu tham khảo trong CSV. Trên màn hình hẹp, thu gọn khung lịch bằng thanh ngang ở đầu khung để xem rõ bản đồ.

App nhận tên của cả 51 phường Hà Nội. Với yêu cầu theo phường, app giữ phạm vi đã chọn. Nếu chưa có đủ quán đã xác định thuộc phường đó, app báo thiếu dữ liệu. Để kiểm tra số quán có thể dùng theo từng phường, chạy lệnh dưới đây từ thư mục repo và xem `ward_coverage`. Số quán trong mục này được đếm trước khi áp giờ ăn và ngân sách. [Danh mục hành chính theo Quyết định 19/2025/QĐ-TTg](https://vanban.chinhphu.vn/?classid=1&docid=214409&pageid=27160)

```powershell
python -X utf8 codebase/catalog_csv.py "C:/Foodtour/data/saved_list_places_final.csv"
```

Nếu CSV có địa chỉ cũ hoặc chỉ ghi tên quận, nhóm có thể bổ sung cột `ward` với tên phường hiện hành đã xác minh cho từng quán. Ví dụ ghi `Cầu Giấy` hoặc `Phường Cầu Giấy` ở cột này. [Quy tắc đọc CSV](../data/DATA_CARD.md)

Chạy `python -m unittest discover -s tests` để kiểm riêng việc nhận đủ 51 tên phường và giữ các điểm ăn trong phường bằng dữ liệu giả lập.

Để kiểm quyền truy cập, sao chép link lịch rồi mở cửa sổ ẩn danh. Đăng nhập ở trang chủ bằng tài khoản Google thứ hai có quyền thử app, sau đó mở link đã sao chép. **Lịch của tôi** ở tài khoản thứ hai chỉ hiện lịch của tài khoản đó. Khi mở link của tài khoản đầu, web báo không tìm thấy lịch.

Người quản trị có thể xem tài khoản và lần đăng nhập gần nhất ở **Authentication → Users**. Trong **Table Editor**, bảng `foodtour_chats` lưu lịch và phiên bản, còn `foodtour_messages` lưu các lượt chat theo `chat_id`. [Cách lưu chat và chạy terminal](supabase.md)

## 4. Cấu hình dùng chung cho người quản trị

Thực hiện một lần trên dự án Supabase dùng để kiểm thử của nhóm.

1. Trong **SQL Editor**, chạy [migration lưu chat](../supabase/migrations/202611280001_foodtour_chat_history.sql). Migration tạo hoặc cập nhật hai bảng, bật chính sách theo tài khoản và tạo hàm `foodtour_save_turn`.
2. Trong **Google Auth Platform**, điền **Branding**, chọn **Audience** phù hợp với tài khoản Google của nhóm và cấu hình các scope `openid`, `userinfo.email` và `userinfo.profile`. Tạo OAuth client loại **Web application** hoặc dùng client hiện có của nhóm. Thêm `http://localhost:8000` vào **Authorized JavaScript origins**. Ở **Authorized redirect URIs**, dán đúng callback hiển thị trong trang cấu hình Google provider của Supabase, thường là `https://<project-ref>.supabase.co/auth/v1/callback`. [Cấu hình Google Sign-In cho Supabase](https://supabase.com/docs/guides/auth/social-sign-in/auth-google) · [Google Auth Platform](https://support.google.com/cloud/answer/15544987?hl=en)
3. Trong Supabase **Authentication → Sign In / Providers → Google**, bật provider và lưu Client ID cùng Client Secret. Trong **Authentication → URL Configuration → Redirect URLs**, thêm `http://localhost:8000/` để Supabase đưa người dùng về web. [Cấu hình URL quay lại](https://supabase.com/docs/guides/auth/redirect-urls)
4. Từ **Connect** hoặc **Settings → API Keys** của đúng dự án, lấy Project URL và publishable key để nhóm điền ở bước 1. [Tìm API key của dự án](https://supabase.com/docs/guides/getting-started/api-keys)

## 5. Xử lý lỗi thường gặp

| Hiện tượng | Cách kiểm tra |
| --- | --- |
| `Unsupported provider: provider is not enabled` | Kiểm tra app đang trỏ đúng dự án Supabase. Người quản trị bật Google provider ở chính dự án đó. |
| `401` từ Supabase | Kiểm tra cặp URL và publishable key cùng dự án. Khởi động lại web sau khi cập nhật và đăng nhập lại bằng Google. |
| `redirect_uri_mismatch` hoặc đăng nhập xong về nhầm trang | Kiểm tra callback Supabase đã đăng ký trong Google và URL localhost đã được phép trong Supabase. Dùng cùng hostname và cổng ở mọi lần mở. |
| Google báo tài khoản chưa được phép | Người quản trị kiểm tra **Audience** hoặc danh sách **Test users** nếu ứng dụng dùng danh sách tài khoản thử. |
| `hasCatalog: false` hoặc lịch ra từ danh mục mẫu | Kiểm tra tên file, đường dẫn tuyệt đối `FOODTOUR_CSV` và khởi động lại web. Dùng **Lịch mới** để bắt đầu lượt thử với CSV. |
| Agent báo lỗi ở lần gửi đầu | Kiểm tra đã cài `requirements.txt` trong cùng `.venv`, CSV đúng định dạng, môi trường có mạng để tải embedding, và Claude API key còn quyền gọi model. |
| Nền bản đồ báo `403` | Tải lại trang sau khi cập nhật code trên nhánh tích hợp. Kiểm tra ảnh nền và ghim trên đúng web ở localhost. |
| Không lưu được lịch hoặc Supabase báo thiếu bảng/hàm | Nhờ người quản trị kiểm tra migration đã chạy trên đúng dự án ghi trong `.env`. |
| Cổng 8000 đang được dùng hoặc hiện bản cũ | Dừng tiến trình Foodtour cũ rồi chạy lại. Nếu dùng `WEB_PORT` khác, cập nhật URL localhost tương ứng trong phần cấu hình OAuth và mở đúng cổng đó. |

Giao diện chính nằm ở `blendy/tour.html`. Sau khi chỉnh phần HTML hoặc CSS trong bộ sinh giao diện, chạy `python blendy/_gen/build_tour.py` rồi khởi động lại server.

## 6. Đổi lịch giữa chuyến

- `Lúc 5h chiều muốn ăn ở Bún Bò Huế tại 10 Phố Mẫu được không?` Kiểm tên, chi nhánh, giờ, giá và tuyến. Nếu danh mục có nhiều kết quả, gửi tên kèm địa chỉ hoặc link Google Maps đầy đủ có tên hoặc tọa độ quán. Các ví dụ dùng tên và địa chỉ minh họa.
- `17:00 phải có mặt ở quán này, đổi bữa trưa cũng được.` Giữ giờ hẹn và chỉ thay những bữa khách cho phép. Phương án chỉ được áp dụng sau khi chọn.
- `Đã ăn sáng và đã ăn trưa. Đang ở Nhà hát Lớn lúc 16:45. Tao tới trễ 30 phút.` Mốc đi tiếp tính từ 16:45 cộng 30 phút. Nếu hết giờ để giữ đủ các bữa, agent hỏi bữa nào có thể bỏ hoặc đổi.
- **Dự phòng mưa, tắc đường** tìm phương án ít đi bộ hơn và có thể tra chặng tới của lịch đang dùng. Đặt `FOODTOUR_WEATHER_ENABLED=1` để tra xác suất mưa theo giờ từ Open-Meteo. Đặt `MAPBOX_TRAFFIC_TOKEN` để tra ùn tắc ô tô qua Mapbox gần giờ đi. Khi nguồn chưa có kết quả, phản hồi ghi rõ phần dữ liệu thiếu. Thời gian đi bộ vẫn là ước tính từ tọa độ quán. [Open-Meteo](https://open-meteo.com/en/docs) · [Mapbox Directions](https://docs.mapbox.com/api/navigation/directions/)
