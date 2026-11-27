"""Load local restaurant listings and build a clearly labeled reference itinerary."""

import argparse
import csv
import json
import math
import re
from collections import Counter
from datetime import date
from itertools import product
from pathlib import Path

from embeddings import MODEL, relevance
from foodtour import WINDOWS, clock, minutes, normalized


FIELDS = {"name", "price_range", "category", "address", "latitude", "longitude", "google_rating",
          "google_review_count", "opening_time", "closing_time", "operating_days"}
ORIGIN = (21.0288, 105.8524)  # Reference point at Hoan Kiem Lake.
SHORTLIST_SIZE = 12


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not FIELDS.issubset(reader.fieldnames or []):
            raise ValueError("CSV thiếu một hoặc nhiều cột bắt buộc trong data/DATA_CARD.md.")
        return [{key: (value or "").strip() for key, value in row.items() if key in FIELDS} for row in reader]


def as_venue(row):
    if not row["name"] or normalized(row["operating_days"]).replace(" ", "") not in {"thuhai–chunhat", "thuhai-chunhat"}:
        return None
    prices = re.fullmatch(r"([\d.]+)\s*[–-]\s*([\d.]+)\s*VND", row["price_range"], flags=re.IGNORECASE)
    if not prices:
        return None
    try:
        low, high = (int(value.replace(".", "")) for value in prices.groups())
        opening, closing = minutes(row["opening_time"]), minutes(row["closing_time"])
        point = float(row["latitude"]), float(row["longitude"])
        rating, reviews = float(row["google_rating"]), int(row["google_review_count"])
    except ValueError:
        return None
    if not (0 < low <= high and 1 <= rating <= 5 and reviews >= 0
            and 20.8 <= point[0] <= 21.3 and 105.55 <= point[1] <= 106):
        return None
    if closing == 0 and opening > 0:
        closing = 24 * 60
    if closing <= opening:
        return None
    return {"venue": row["name"], "category": row["category"].lstrip("· "), "address": row["address"] or None,
            "point": point, "opening": opening, "closing": closing, "price_range_vnd": [low, high],
            "rating": rating, "review_count": reviews}


def audit(rows):
    windows = Counter((row["opening_time"], row["closing_time"]) for row in rows)
    return {
        "rows": len(rows), "usable_rows": sum(as_venue(row) is not None for row in rows),
        "unique_names": len({row["name"] for row in rows}),
        "missing_address": sum(not row["address"] for row in rows),
        "missing_category": sum(not row["category"] for row in rows),
        "reported_windows": {f"{start}–{end}": count for (start, end), count in sorted(windows.items())},
        "reported_operating_days": dict(Counter(row["operating_days"] for row in rows)),
        "reported_price_ranges": dict(Counter(row["price_range"] for row in rows)),
    }


def walk_minutes(source, destination):
    lat1, lon1, lat2, lon2 = map(math.radians, (*source, *destination))
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    distance_km = 6371 * 2 * math.asin(min(1, math.sqrt(a)))
    return math.ceil(distance_km * 1.3 / 4.5 * 60)


def schedule(slots, venues, query, begins, ends):
    point, available = ORIGIN, begins
    main_end, itinerary = begins - 120, []
    for slot, venue in zip(slots, venues):
        kind_start, kind_end = WINDOWS[slot]
        duration = walk_minutes(point, venue["point"])
        if duration > query.get("max_travel_leg_min", 10**6):
            return None
        meal_start = max(available + duration, kind_start, venue["opening"])
        if slot != "snack":
            meal_start = max(meal_start, main_end + 120)
        finish = meal_start + (20 if slot == "snack" else 30)
        if finish > min(ends, kind_end, venue["closing"]):
            return None
        if slot != "snack":
            main_end = finish
        itinerary.append({
            **{key: venue[key] for key in ("venue", "address", "category", "price_range_vnd", "rating", "review_count")},
            "meal_slot": slot, "start_time": clock(meal_start), "end_time": clock(finish),
            "walk_estimate_min": duration, "leg_departure_time": clock(meal_start - duration),
        })
        point, available = venue["point"], finish
    return itinerary


def document(venue):
    return " | ".join(value for value in (venue["venue"], venue["category"], venue["address"]) if value)


def canonical_preference(preference, listings):
    terms = normalized(preference)
    categories = {venue["category"] for venue in listings}
    cuisine_labels = []
    for label in sorted(categories):
        category = normalized(label)
        if category.startswith("mon an ") and re.search(rf"\b{re.escape(category.removeprefix('mon an '))}\b", terms):
            cuisine_labels.append(label)
    return " | ".join([*cuisine_labels, preference])


def plan_listings(query, rows, request):
    def result(status, message, **fields):
        return {"status": status, "message": message, "data_source": "local_restaurant_csv", "itinerary": [], **fields}

    if query.get("intent") == "reserve_table" or normalized(query.get("city", "Hà Nội")) != "ha noi":
        return result("tu_choi", "Chế độ này hỗ trợ lập lịch tham khảo ở Hà Nội.")
    try:
        date.fromisoformat(query["date"])
        budget = query["budget_vnd"]
        begins, ends = minutes(query.get("start_time", "07:00")), minutes(query.get("end_time", "21:00"))
        if type(budget) is not int or budget <= 0 or begins >= ends:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return result("can_lam_ro", "Cần ngày đi, ngân sách dương và khung giờ hợp lệ.")
    if query.get("unmapped_required_items") or query.get("required_items") or query.get("vegetarian_only"):
        return result("thieu_du_lieu", "CSV chưa có thực đơn, giờ bán từng món hoặc xác nhận suất ăn chay.")
    if query.get("avoid_rain") or query.get("avoid_congestion") or query.get("travel_mode", "walk") != "walk":
        return result("thieu_du_lieu", "Chế độ quán thật chưa có dự báo mưa và giao thông theo tuyến.")
    if normalized(query.get("start_point", "O")) not in {"o", "ho guom", "ho hoan kiem"}:
        return result("thieu_du_lieu", "Chế độ này mới dùng điểm xuất phát tham chiếu ở Hồ Hoàn Kiếm.")

    slots = ("breakfast", "lunch", "snack", "dinner") if query.get("snack") == "required" else ("breakfast", "lunch", "dinner")
    listings = [venue for row in rows if (venue := as_venue(row)) is not None and venue["category"]]
    venues = [venue for venue in listings if venue["rating"] >= query.get("min_rating", 1)
              and venue["review_count"] >= query.get("min_review_count", 0)
              and venue["price_range_vnd"][1] <= query.get("max_item_price_vnd", budget)]
    preference = query.get("semantic_preference") or re.split(r"\b(?:ưu tiên|thích|muốn thử)\s+", request, maxsplit=1, flags=re.IGNORECASE)[-1]
    preference = canonical_preference(preference, listings)
    similarities = relevance([document(venue) for venue in listings], preference) if venues else {}
    candidates = []
    for slot in slots:
        start, end = WINDOWS[slot]
        duration = 20 if slot == "snack" else 30
        possible = [venue for venue in venues if max(start, begins, venue["opening"]) + duration <= min(end, ends, venue["closing"])]
        by_price = sorted(possible, key=lambda v: (v["price_range_vnd"][1], walk_minutes(ORIGIN, v["point"]), -v["review_count"], v["venue"]))
        by_relevance = sorted(possible, key=lambda v: -similarities[document(v)])
        shortlist = {document(venue): venue for venue in by_relevance[:SHORTLIST_SIZE // 2] + by_price[:SHORTLIST_SIZE]}
        candidates.append(list(shortlist.values())[:SHORTLIST_SIZE])

    best = None
    for selection in product(*candidates):
        if len({venue["venue"] for venue in selection}) != len(slots):
            continue
        upper = sum(venue["price_range_vnd"][1] for venue in selection)
        if upper > budget:
            continue
        itinerary = schedule(slots, selection, query, begins, ends)
        if itinerary:
            relevance_total = sum(similarities[document(venue)] for venue in selection)
            score = (-relevance_total, sum(leg["walk_estimate_min"] for leg in itinerary), upper)
            if best is None or score < best[0]:
                best = score, itinerary
    if best is None:
        return result("khong_tim_duoc_lich_tham_khao", "Danh sách rút gọn chưa có lịch phù hợp với dữ liệu và ngân sách hiện tại.")
    (_, walk, upper), itinerary = best
    lower = sum(item["price_range_vnd"][0] for item in itinerary)
    return result("lich_tham_khao", "Giờ mở quán và khoảng giá lấy từ CSV. Hãy xác nhận giờ bán món và giá suất với quán.",
                  itinerary=itinerary, total_price_range_vnd=[lower, upper], total_walk_estimate_min=walk,
                  start_point="Hồ Hoàn Kiếm", weather_status="unknown", traffic_status="unknown",
                  embedding_model=MODEL)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Đếm chất lượng dữ liệu quán CSV, không in thông tin từng quán.")
    parser.add_argument("csv_path")
    args = parser.parse_args()
    print(json.dumps(audit(read_csv(args.csv_path)), indent=2))
