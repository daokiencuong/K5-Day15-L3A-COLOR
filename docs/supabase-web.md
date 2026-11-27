# Chạy Foodtour Hà Nội với Google và Supabase

## Thiết lập dự án

1. Mở **SQL Editor** trong dự án Supabase và chạy nội dung [migration tạo bảng lịch](../supabase/migrations/20261128000000_foodtour_itineraries.sql) một lần. Dự án cần bật Data API cho schema `public`.
2. Tạo OAuth client kiểu **Web application** trong Google Auth Platform. Thêm `http://localhost:8000` vào **Authorized JavaScript origins**. Ở **Authorized redirect URIs**, dán URL callback hiển thị trong trang cấu hình Google provider của Supabase, có dạng `https://<project-ref>.supabase.co/auth/v1/callback`. Nếu đồng ý truy cập đang ở chế độ Testing, thêm các tài khoản demo vào **Test users**. [Cấu hình Google provider](https://supabase.com/docs/guides/auth/social-sign-in/auth-google)
3. Bật Google ở **Authentication → Sign In / Providers** trên Supabase, rồi điền Google Client ID và Client Secret. Ở **Authentication → URL Configuration**, đặt **Site URL** và thêm `http://localhost:8000/` vào **Redirect URLs**. Khi triển khai, thêm URL HTTPS chính xác của app vào các cấu hình tương ứng. [Cấu hình URL trả về](https://supabase.com/docs/guides/auth/redirect-urls)
4. Nếu chưa có `.env`, chép `.env.example` sang `.env`. Điền địa chỉ dự án cùng **Publishable key** và **Secret key** của Supabase. Google Client Secret nằm trong cấu hình provider của Supabase. Key bí mật Supabase chỉ nằm ở backend. [Các loại API key của Supabase](https://supabase.com/docs/guides/getting-started/api-keys)

```dotenv
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
SUPABASE_SECRET_KEY=sb_secret_...
```

Chạy `python run.py`, rồi mở [http://localhost:8000/](http://localhost:8000/). Các lệnh đánh giá tiếp tục gọi agent trực tiếp. Bản web dùng SDK Supabase JS từ CDN và dùng cấu hình model đang có của repo. Có thể để `MODEL_PROVIDER=fake` khi demo riêng luồng đăng nhập và lưu lịch.

## Thử luồng người dùng

1. Đăng nhập bằng Google và tạo lịch với *Ngày 28/11/2026, ngân sách 200k, đi bộ và ăn phở bò*. Chờ giao diện báo lịch đã lưu.
2. Đóng tab, mở lại địa chỉ trên và chọn lịch trong **Lịch của tôi**. Nếu ứng dụng yêu cầu đăng nhập lại, dùng cùng tài khoản Google.
3. Sửa yêu cầu thành ngân sách 250k và bấm **Xem trước bản sửa**. Mở lại lịch để kiểm tra cả lịch hiện tại và bản xem trước. Chọn **Lưu bản xem trước** rồi tải lại để kiểm tra lịch đã cập nhật.
4. Đăng xuất và dùng tài khoản Google thứ hai. Danh sách chỉ hiển thị lịch của tài khoản đang đăng nhập.

## Quyền sở hữu và lưu lịch

Supabase Auth xác minh phiên qua Google. Backend lấy UUID người dùng từ Supabase Auth cho mỗi yêu cầu. Lịch được đọc bằng access token của người dùng và chính sách Row Level Security kiểm tra `owner_id`. Backend chỉ ghi kết quả `lich_hop_le` đã qua bộ kiểm lịch và ràng buộc mọi truy vấn theo chủ sở hữu. Khi ghi bản xem trước hoặc xác nhận, điều kiện `version` ngăn một tab cũ ghi đè thay đổi từ tab khác. [Chính sách RLS của Supabase](https://supabase.com/docs/guides/database/postgres/row-level-security)
