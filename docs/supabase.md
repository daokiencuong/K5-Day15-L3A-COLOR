# Lưu và mở lại lịch sử COLOR

## Thiết lập một lần cho project

1. Trong Supabase Dashboard, mở SQL Editor của project COLOR và chạy [migration lưu chat](../supabase/migrations/202611280001_foodtour_chat_history.sql). Migration cũng dùng được nếu hai bảng đã được tạo bằng bản SQL ban đầu.
2. Trong **Authentication → Users**, kiểm tra có tài khoản email/mật khẩu cho người thử. Lúc chạy terminal, nhập mật khẩu của tài khoản Auth. Mật khẩu database dùng riêng cho công cụ quản lý PostgreSQL.
3. Điền `SUPABASE_URL` và `SUPABASE_PUBLISHABLE_KEY` trong `.env` của repo. Terminal cũng đọc `NEXT_PUBLIC_SUPABASE_URL` và `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` nếu bạn đang dùng tên biến của Next.js. Terminal không dùng `SUPABASE_DB_URL` để đọc và ghi lịch sử.
4. Chạy `python codebase/app.py --cli` từ thư mục COLOR. Terminal gọi Data API qua HTTPS. Nếu hai biến API đều trống, terminal chạy cục bộ. Bản web cũng dùng kho chat này. [Thiết lập bản web](supabase-web.md)

## Dùng trong terminal

- `/new` bắt đầu chat mới. Chat được tạo lúc gửi tin đầu tiên đã xử lý.
- `/chats` liệt kê tối đa 20 chat gần nhất của tài khoản đang đăng nhập.
- `/open <mã chat>` mở lại chat và khôi phục lịch đang dùng, đề xuất, điều kiện đang chờ xác nhận và bữa đã ăn.
- `/history` hiển thị tối đa 20 tin gần nhất của chat đang mở. Các tin cũ hơn vẫn nằm trong database.
- `Giữ lịch cũ` hoặc `Hủy đề xuất` bỏ phương án đang chờ và giữ lịch đang dùng. Có thể tiếp tục bằng `Ngân sách còn 200.000 đồng` hoặc `Ưu tiên món Hàn` khi đã có lịch.

Mỗi lượt lưu hai tin nhắn và trạng thái bằng một giao dịch. Khi chat đã đổi ở cửa sổ khác, terminal yêu cầu mở lại chat trước khi gửi lại. Lịch sử lưu để đọc lại. Agent dùng trạng thái chuyến đi đã cấu trúc để tiếp tục công việc.

## Kiểm trên Supabase

Tạo lịch với `Quán thật:`, yêu cầu đổi bữa và thoát trước khi chọn đề xuất. Mở lại terminal, đăng nhập cùng tài khoản, dùng `/chats` rồi `/open <mã chat>`. `Xem lịch` phải hiện lịch cũ và `Chọn lịch 1` phải áp dụng được đề xuất sau khi kiểm lại. Mở cùng mã bằng tài khoản thứ hai phải báo không tìm thấy. Để kiểm lịch sử, dùng `/history` sau khi mở chat.

Kiểm luồng cục bộ bằng `python eval/check_chat_storage.py`. Xem thêm [Supabase Auth](https://supabase.com/docs/guides/auth/architecture) và [quyền truy cập qua Data API](https://supabase.com/docs/guides/api/creating-routes).
