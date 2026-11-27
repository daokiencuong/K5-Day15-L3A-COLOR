"""Workflow dành cho một khách lên lịch ăn một ngày tại Hà Nội."""

import json

from ai import call_model
from foodtour import Foodtour
from tools import kiem_lich_trinh, tra_danh_muc, tra_giao_thong, tra_thoi_tiet
from tracing import note


SYSTEM = (
    "Trích xuất yêu cầu foodtour Hà Nội thành một đối tượng JSON. "
    "Dùng date (YYYY-MM-DD), budget_vnd, start_time, end_time, start_point, "
    "required_items, preferred_items, vegetarian_only, travel_mode (walk hoặc motorbike), "
    "snack (required hoặc optional), max_travel_leg_min, min_rating, min_review_count, "
    "max_item_price_vnd, avoid_rain và avoid_congestion khi người dùng nêu. "
    "Hai danh sách món dùng mã trong danh mục. Nếu chỉ đặt bàn, dùng intent=reserve_table. "
    "Nếu địa điểm ngoài Hà Nội, ghi city. Bỏ trống các khóa còn thiếu."
)


def answer(text: str) -> dict:
    catalog = tra_danh_muc()
    reply = call_model(SYSTEM, text)
    query = json.loads(reply["text"])
    day = query.get("date")
    weather = tra_thoi_tiet(day) if day else None
    traffic = tra_giao_thong(day) if day else None
    tour = Foodtour(catalog, weather_for_date=lambda _: weather, traffic_for_date=lambda _: traffic)
    output = tour.plan(query)
    violations = kiem_lich_trinh(tour, query, output)
    if violations:
        raise ValueError("Lịch không qua bộ kiểm: " + ", ".join(violations))
    note("dừng: " + output["status"])
    return {"output": json.dumps(output, ensure_ascii=False, indent=2)}
