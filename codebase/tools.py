"""Nguồn dữ liệu và kiểm tra chỉ đọc cho foodtour COLOR."""

import json
import os
from functools import lru_cache
from pathlib import Path

from catalog_csv import nearby_listings, plan_listings, read_csv
from conditions import check_conditions
from tracing import tool


@lru_cache(maxsize=1)
def fixture():
    path = Path(__file__).resolve().parents[1] / "data" / "hn-solo-fixture-v2.json"
    return json.loads(path.read_text(encoding="utf-8"))


@tool
def tra_danh_muc():
    """Tra danh mục · phiên bản cố định · món, giờ bán, giá, đánh giá, vị trí · chỉ đọc."""
    data = fixture()
    return {key: data[key] for key in ("dataset_version", "items", "start_points", "motorbike_congestion_penalty_min")}


@tool
def tra_thoi_tiet(day):
    """Tra dự báo mock · ngày ISO tại Hà Nội · khung giờ mưa hoặc None · chỉ đọc."""
    return fixture()["weather_by_date"].get(day)


@tool
def tra_giao_thong(day):
    """Tra giao thông mock · ngày ISO tại Hà Nội · tuyến tắc hoặc None · chỉ đọc."""
    return fixture()["traffic_by_date"].get(day)


@tool
def tra_dieu_kien_chang(day, source, stop, kinds):
    """Tra điều kiện chặng tới · ngày, tọa độ, điểm đến và loại điều kiện · trạng thái có nguồn · chỉ đọc qua HTTPS."""
    return check_conditions(day, source, stop, kinds)


@tool
def kiem_lich_trinh(tour, query, itinerary):
    """Kiểm lịch · bộ dữ liệu, ràng buộc và đầu ra · danh sách lý do lỗi · chỉ đọc."""
    return tour.validate(query, itinerary)


@tool
def lap_lich_quan_tham_khao(query, request, progress=None):
    """Xếp quán thực tế · ràng buộc, mô tả và CSV cục bộ · lịch tham khảo · chỉ đọc."""
    path = os.environ.get("FOODTOUR_CSV", "").strip()
    if not path or not Path(path).is_file():
        return {"status": "thieu_du_lieu", "itinerary": [], "message": "Danh mục quán hiện chưa sẵn sàng. Bạn thử lại sau nhé."}
    return plan_listings(query, read_csv(path), request, progress)


@tool
def tim_quan_theo_khu_vuc(keyword="", area=None, origin=None, meal_slot=None):
    """Tìm quán · từ khóa, khu vực hoặc điểm xuất phát, tùy chọn lọc theo bữa · quán có tọa độ · chỉ đọc."""
    path = os.environ.get("FOODTOUR_CSV", "").strip()
    if not path or not Path(path).is_file():
        return None
    if origin:
        return nearby_listings(read_csv(path), origin, 2000, keyword, resolve_venue=not meal_slot, meal_slot=meal_slot)
    scope = {"ward": area} if area and area.startswith("Phường ") else {"district": area}
    return nearby_listings(read_csv(path), None, None, "", meal_slot=meal_slot, dish=keyword, **scope)
