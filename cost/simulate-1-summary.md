# Tóm tắt mô phỏng simulate-1@20261128-141444

Do `python run.py simulate` sinh ra — không sửa tay. Chép bảng sang `cost/cost-estimate.md`.

| Persona | Số phiên mô phỏng | Lượt hỏi / phiên | Token vào / phiên | Token ra / phiên | Gọi model / phiên | Gọi công cụ / phiên |
|---|---:|---:|---:|---:|---:|---:|
| lap_lich_truoc_chuyen | 25 | 1 | 1823 | 96 | 1.0 | 4.0 |
| can_nhac_nhieu_tieu_chi | 20 | 2 | 3646 | 192 | 2.0 | 8.0 |
| doi_lich_trong_chuyen | 5 | 2 | 3642 | 203 | 2.0 | 8.0 |

Tỉ lệ đạt dùng để tính: 30/30 (100%) — lượt run-2@20261128-141339

- Tỉ lệ đạt lấy từ lượt nhóm chọn: eval/run-2.csv (--rate-from).

| Model (giá) | Chi phí / phiên | Chi phí / task thành công | Chi phí / câu hỏi đạt | Chi phí / tháng — thấp (100 người) | Chi phí / tháng — cơ sở (300 người) | Chi phí / tháng — cao (1.000 người) | Chi phí / người / tháng (cơ sở) |
|---|---:|---:|---:|---:|---:|---:|---:|
| claude-haiku-4-5-20251001 (vào 1 · ra 5 $/1M) | $0.0035 | $0.0035 | $0.0023 | $0.4394 | $1.32 | $4.39 | $0.0044 |
| claude-sonnet-4-6 (vào 3 · ra 15 $/1M) | $0.0104 | $0.0104 | $0.0069 | $1.32 | $3.95 | $13.18 | $0.0132 |

- Chi phí / task thành công = chi phí / phiên ÷ tỉ lệ đạt. Chi phí / câu hỏi đạt = chi phí / phiên ÷ số lượt hỏi trung bình mỗi phiên (1.5) ÷ tỉ lệ đạt — tỉ lệ đạt đo theo từng câu thử.
- Token đo trên model: claude-sonnet-5-5. Giá tính theo từng model trong bảng — model khác bộ tách token thì số token thật có thể lệch; ghi rõ "đo trên model X, tính giá model Y" trong cost/cost-estimate.md.
- Phiên lỗi (không tính vào trung bình): 0/50.
