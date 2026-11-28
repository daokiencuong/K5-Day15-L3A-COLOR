# Khai báo dùng AI

Trong sản phẩm, Claude Sonnet 5.5 trích xuất ràng buộc từ câu khách nhập. Python xếp lịch, kiểm các ràng buộc và chấm đầu ra theo chuẩn đã chốt.

Trong CP4, Codex hỗ trợ chạy và kiểm kết quả hai lượt đánh giá, tổng hợp mô phỏng 50 phiên, cập nhật spec và dựng slide HTML/PDF. Số liệu lấy từ CSV, trace và các nguồn có dẫn link trong hồ sơ. [Báo cáo đánh giá](../eval/report.md) · [Chi phí](../cost/cost-estimate.md).

Sau CP4, Codex hỗ trợ tái hiện các câu nhập bị hiểu sai trong luồng đổi lịch, sửa mã và viết kiểm thử hồi quy. Codex cũng hỗ trợ soạn reflection của Nguyễn Lâm Hoàng bằng cách đối chiếu lịch sử commit và kết quả thật của FT26. [Kiểm thử web](../tests/test_webapp.py) · [Reflection](../reflection/nguyen-lam-hoang.md).

README của nhóm có mục "Dùng AI vào việc gì" (2–3 dòng, bắt buộc). Ghi chi tiết vào bảng dưới đây.

> Luật của đề: dùng AI để làm bài thoải mái, nhưng **ai không giải thích được phần có tên mình thì phần đó nhận 0 điểm**. Khai thiếu không bị trừ; giấu mới bị.

| Việc | Công cụ AI | AI làm gì | Người kiểm/sửa gì | Ai phụ trách |
|---|---|---|---|---|
| Code bản chạy thử | | | | |
| Prompt / thiết kế lời gọi mô hình | | | | |
| Đào data (viết script đếm, gợi ý nhãn) | | | Kiểm tay __ dòng, khớp __ | |
| Rà câu hỏi phỏng vấn / khảo sát | | Chỉ rà câu dẫn dắt | | |
| Viết câu thử (benchmark) | | | Mỗi câu thử có `source`; câu thử AI viết được ghi rõ | |
| Sinh data `synthetic` (nếu có) | | | Seed __ · kiểm tay __ dòng | |
| Chấm cột `pass` bằng LLM (nếu có) | | | Kiểm tra thủ công __ câu thử, khớp __/__ | |
| Slide, văn bản | | | | |

**Không dùng AI để:** tạo người được phỏng vấn, trích dẫn, câu trả lời khảo sát; sửa kết quả các lượt đã chạy (`eval/run-*.csv`, `cost/simulate-*.csv`, `traces/`).
