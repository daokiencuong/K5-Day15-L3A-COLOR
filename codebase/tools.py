"""Nguồn dữ liệu và kiểm tra chỉ đọc cho foodtour COLOR."""

import json
from functools import lru_cache
from pathlib import Path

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
def kiem_lich_trinh(tour, query, itinerary):
    """Kiểm lịch · bộ dữ liệu, ràng buộc và đầu ra · danh sách lý do lỗi · chỉ đọc."""
    return tour.validate(query, itinerary)
