# Bản web COLOR với Google Sign-In

## Thiết lập Supabase

1. Áp dụng migration lưu chat của nhóm trên dự án Supabase. Migration bổ sung các cột còn thiếu nếu dự án đã có hai bảng chat từ trước và tạo hàm `foodtour_save_turn`. [Migration lưu chat](../supabase/migrations/202611280001_foodtour_chat_history.sql)
2. Tạo OAuth client kiểu **Web application** trong Google Auth Platform. Thêm origin `http://localhost:8000` và đăng ký callback Google hiển thị trong Supabase, dạng `https://<project-ref>.supabase.co/auth/v1/callback`. Nếu ứng dụng ở chế độ Testing, thêm các tài khoản demo. [Thiết lập Google provider](https://supabase.com/docs/guides/auth/social-sign-in/auth-google)
3. Trong Supabase, bật Google ở **Authentication → Sign In / Providers** và lưu thông tin OAuth. Thêm `http://localhost:8000/` vào **Authentication → URL Configuration → Redirect URLs**. [Thiết lập URL quay lại](https://supabase.com/docs/guides/auth/redirect-urls)
4. Điền URL và **Publishable key** của cùng một dự án vào `.env`, rồi đặt `FOODTOUR_WEB=1`. Repo cũng đọc hai biến `NEXT_PUBLIC_SUPABASE_URL` và `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` khi để trống tên biến chuẩn. [Mẫu cấu hình](../.env.example)

```dotenv
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
FOODTOUR_WEB=1
```

Bản web và terminal dùng access token của người dùng để gọi Supabase Data API. `SUPABASE_DB_URL` dành cho công cụ quản trị PostgreSQL. Lịch trên dự án Supabase demo cũ thuộc dự án đó. Bản tích hợp đọc các cuộc trò chuyện của tài khoản trong dự án Supabase đã cấu hình.

## Chạy và thử

1. Chạy `python run.py` và mở [http://localhost:8000/](http://localhost:8000/). Có thể mở web bằng `python codebase/app.py --web` hoặc terminal bằng `python codebase/app.py --cli`.
2. Đăng nhập Google. Gửi yêu cầu lập lịch. Nếu có CSV quán thật cục bộ, cấu hình `FOODTOUR_CSV`, cài dependencies và thêm tiền tố `Quán thật:`. [Cấu hình và ví dụ dữ liệu quán thật](cp3.md)
3. Đóng tab, mở lại web và chọn cuộc trò chuyện trong **Lịch của tôi**. Lịch đang dùng và tin nhắn gần đây được tải theo tài khoản.
4. Với lịch quán thật, gửi `Đổi bữa trưa` hoặc `Thêm bữa nhẹ`. Web hiển thị phương án mới cùng lịch đang dùng. Chọn **Chọn lịch 1** hoặc lựa chọn tương ứng để agent kiểm lại và cập nhật. Có thể mở lại chat trong terminal bằng `/chats` và `/open <mã chat>` khi cùng tài khoản Supabase.

Lượt chat lưu hai tin nhắn và trạng thái chuyến đi trong một giao dịch. Khi chỉnh cùng lịch ở hai tab, Supabase kiểm tra phiên bản và yêu cầu mở lại chat nếu tab đang dùng có bản cũ. [Kho lưu chat chung](supabase.md)
