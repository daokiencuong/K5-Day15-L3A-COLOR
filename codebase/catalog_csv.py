"""Load local restaurant listings and build a clearly labeled reference itinerary."""

import argparse
import csv
import json
import math
import re
import unicodedata
from collections import Counter
from datetime import date
from itertools import product
from pathlib import Path
from urllib.parse import parse_qs, unquote_plus, urlsplit

from embeddings import MODEL, relevance
from foodtour import WINDOWS, clock, minutes, normalized
from geo import (
    COORDINATES, DISTRICT_NAMES, HANOI_WARDS, address_area, address_district, address_ward, distance_m, distance_to_segment_m,
    hanoi_ward_name, is_ward_scope, literal_area, place_key, resolve_place, venue_area_key, within_catalog_area,
)


FIELDS = {"name", "price_range", "category", "address", "latitude", "longitude", "google_rating",
          "google_review_count", "opening_time", "closing_time", "operating_days"}
SHORTLIST_SIZE = 12
VEGAN_CATEGORIES = {"thuan chay", "vegan", "nha hang thuan chay", "mon thuan chay"}
VEGETARIAN_CATEGORIES = VEGAN_CATEGORIES | {
    "chay", "mon chay", "do chay", "nha hang chay", "quan chay", "vegetarian",
    "nha hang cho nguoi an chay", "nha hang mon chay",
}
MEAL_LABELS = {"breakfast": "bữa sáng", "lunch": "bữa trưa", "snack": "bữa nhẹ", "dinner": "bữa tối"}


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not FIELDS.issubset(reader.fieldnames or []):
            raise ValueError("CSV thiếu một hoặc nhiều cột bắt buộc trong data/DATA_CARD.md.")
        return [{key: (value or "").strip() for key, value in row.items() if key in FIELDS or key == "ward"} for row in reader]


def listing_point(row):
    try:
        point = float(row["latitude"]), float(row["longitude"])
    except ValueError:
        return None
    return point if within_catalog_area(point) else None


def listing_price(row):
    prices = re.fullmatch(r"([\d.]+)\s*[–-]\s*([\d.]+)\s*VND", row["price_range"], flags=re.IGNORECASE)
    if prices:
        try:
            low, high = (int(value.replace(".", "")) for value in prices.groups())
        except ValueError:
            return None
        # Adjacent year values in a price range can come from a misread review date.
        if 1900 <= low < high <= 2100 and high - low == 1:
            return None
        if 0 < low <= high:
            return [low, high]
    return None


def average_price(price_range):
    low, high = price_range
    return (low + high + 1) // 2


def daily_opening_minutes(row):
    if normalized(row["operating_days"]).replace(" ", "") not in {"thuhai–chunhat", "thuhai-chunhat"}:
        return None
    try:
        opening, closing = minutes(row["opening_time"]), minutes(row["closing_time"])
    except ValueError:
        return None
    if closing == 0 and opening > 0:
        closing = 24 * 60
    return (opening, closing) if opening < closing else None


def as_venue(row):
    prices, point, hours = listing_price(row), listing_point(row), daily_opening_minutes(row)
    if not row["name"] or not prices or not point or not hours:
        return None
    try:
        rating, reviews = float(row["google_rating"]), int(row["google_review_count"])
    except ValueError:
        return None
    if not (1 <= rating <= 5 and reviews >= 0):
        return None
    opening, closing = hours
    ward = hanoi_ward_name(row["ward"]) if row.get("ward") else address_ward(row["address"])
    return {"venue": row["name"], "category": row["category"].lstrip("· "), "address": row["address"] or None,
            "point": point, "opening": opening, "closing": closing, "price_range_vnd": prices,
            "rating": rating, "review_count": reviews, "ward": ward}


def nearby_listings(rows, origin, radius_m, keyword, *, district=None, ward=None, resolve_venue=False, meal_slot=None, dish=None):
    listings = []
    for row in rows:
        point = listing_point(row)
        if row["name"] and point:
            listings.append({
                "venue": row["name"], "category": row["category"].lstrip("· "),
                "address": row["address"] or None, "point": point,
                "ward": hanoi_ward_name(row.get("ward") or "") or address_ward(row["address"]),
                "row": row,
            })
    center = resolve_place(origin, listings) if isinstance(origin, str) else ("Vị trí của bạn", origin)
    if origin is None:
        center = (" · ".join(label for label in (district, ward) if label) or "Hà Nội", None)
    exact = venue_matches(origin, listings) if resolve_venue and isinstance(origin, str) else []
    if exact:
        listings = exact
        center = (exact[0]["venue"] if len(exact) == 1 else "Các chi nhánh tìm được", None)
    if center is None:
        raise ValueError("Chưa tìm được điểm tìm kiếm. Thử một địa danh gợi ý, tên quán có trong danh mục hoặc dùng vị trí của bạn.")
    label, point = center
    terms = set(place_key(keyword).split())
    matches = []
    seen = set()
    for venue in listings:
        if district and not address_district(venue["address"], venue_area_key(district)):
            continue
        if ward and venue["ward"] != hanoi_ward_name(ward):
            continue
        if dish and not supports_dish(venue, dish):
            continue
        if meal_slot:
            hours = daily_opening_minutes(venue["row"])
            start, end = WINDOWS[meal_slot]
            duration = 20 if meal_slot == "snack" else 30
            if not hours or max(start, hours[0]) + duration > min(end, hours[1]):
                continue
        distance = distance_m(point, venue["point"]) if point else None
        words = place_key(document(venue)).split()
        if (distance is not None and distance > radius_m) or not all(any(word.startswith(term) for word in words) for term in terms):
            continue
        identity = (place_key(venue["venue"]), venue["point"])
        if identity in seen:
            continue
        seen.add(identity)
        matches.append((distance, venue))
    if meal_slot and point is None:
        def meal_rank(item):
            row = item[1]["row"]
            try:
                rating, reviews = float(row["google_rating"]), int(row["google_review_count"])
            except ValueError:
                rating, reviews = 0, 0
            return (-rating if 1 <= rating <= 5 else 0, -max(0, reviews), place_key(item[1]["venue"]))

        matches.sort(key=meal_rank)
    else:
        matches.sort(key=lambda item: (item[0] if item[0] is not None else 0, place_key(item[1]["venue"])))
    results = []
    for distance, venue in matches[:20]:
        row = venue["row"]
        try:
            rating = float(row["google_rating"])
        except ValueError:
            rating = None
        try:
            reviews = int(row["google_review_count"])
        except ValueError:
            reviews = None
        hours = None
        try:
            opens, closes = row["opening_time"], row["closing_time"]
            if minutes(opens) != minutes(closes):
                hours = [opens, closes]
        except ValueError:
            pass
        results.append({
            "name": venue["venue"], "category": venue["category"], "address": venue["address"],
            "coordinates": venue["point"], "distance_m": round(distance) if distance is not None else None,
            "price_range_vnd": listing_price(row), "hours": hours, "days": row["operating_days"] or None,
            "rating": rating if rating is not None and 1 <= rating <= 5 else None,
            "review_count": reviews if reviews is not None and reviews >= 0 else None,
        })
    result = {"center": label, "total": len(matches), "venues": results}
    if resolve_venue:
        result.update(exact_match=bool(exact), center_coordinates=point)
    return result


def audit(rows):
    windows = Counter((row["opening_time"], row["closing_time"]) for row in rows)
    usable = [venue for row in rows if (venue := as_venue(row)) is not None]
    ward_counts = Counter(venue["ward"] for venue in usable if venue["ward"] and venue["category"])
    return {
        "rows": len(rows), "usable_rows": len(usable),
        "ward_coverage": {ward: ward_counts[ward] for ward in HANOI_WARDS},
        "unique_names": len({row["name"] for row in rows}),
        "missing_address": sum(not row["address"] for row in rows),
        "missing_category": sum(not row["category"] for row in rows),
        "reported_windows": {f"{start}–{end}": count for (start, end), count in sorted(windows.items())},
        "reported_operating_days": dict(Counter(row["operating_days"] for row in rows)),
        "reported_price_ranges": dict(Counter(row["price_range"] for row in rows)),
    }


def walk_minutes(source, destination):
    return math.ceil(distance_m(source, destination) * 1.3 / 4500 * 60)


def schedule(slots, venues, query, begins, ends, origin, destination, progress):
    point, available = origin, begins
    main_end, itinerary = progress.get("main_end", begins - 120), []
    leg_limit = query.get("max_travel_leg_min", 10**6)
    for slot, venue in zip(slots, venues):
        kind_start, kind_end = WINDOWS[slot]
        duration = walk_minutes(point, venue["point"])
        if duration > leg_limit:
            return None
        meal_start = max(available + duration, kind_start, venue["opening"])
        if slot != "snack":
            meal_start = max(meal_start, main_end + 120)
        locked = progress.get("locked", {}).get(slot)
        if locked and "start_time" in locked:
            start_at = minutes(locked["start_time"])
            if meal_start > start_at:
                return None
            meal_start = start_at
        finish = meal_start + (20 if slot == "snack" else 30)
        if finish > min(ends, kind_end, venue["closing"]):
            return None
        if slot != "snack":
            main_end = finish
        itinerary.append({
            **{key: venue[key] for key in ("venue", "address", "category", "price_range_vnd", "rating", "review_count")},
            "coordinates": list(venue["point"]),
            "meal_slot": slot, "start_time": clock(meal_start), "end_time": clock(finish),
            "walk_estimate_min": duration, "leg_departure_time": clock(meal_start - duration),
        })
        point, available = venue["point"], finish
    final_walk = walk_minutes(point, destination) if destination is not None else 0
    if final_walk > leg_limit or available + final_walk > ends:
        return None
    return itinerary, final_walk, available + final_walk


def document(venue):
    return " | ".join(value for value in (venue["venue"], venue["category"], venue["address"]) if value)


def venue_matches(reference, listings):
    """Resolve explicit catalog names, addresses, or place information contained in a Maps URL."""
    point = None
    if reference.startswith("https://"):
        try:
            url = urlsplit(reference)
            if url.hostname not in {"www.google.com", "google.com", "maps.google.com", "www.google.com.vn"}:
                return []
            pin = re.search(r"!3d(\d+\.\d+)!4d(\d+\.\d+)", url.path)
            query = parse_qs(url.query)
            reference = query.get("query", query.get("q", [""]))[0]
            if not reference and (place := re.search(r"/maps/place/([^/]+)", url.path)):
                reference = unquote_plus(place[1])
            coordinates = COORDINATES.fullmatch(reference)
            if coordinates or pin:
                point = tuple(map(float, (coordinates or pin).groups()))
                if not within_catalog_area(point):
                    return []
                if coordinates:
                    reference = ""
        except ValueError:
            return []
    address_key = place_key(reference)
    exact_address = [venue for venue in listings if address_key and place_key(venue["address"] or "") == address_key]
    if exact_address and point is None:
        return exact_address
    name, separator, address = normalized(reference).partition(" tai ")
    if not separator:
        name, separator, address = reference.partition(",")
    key = place_key(name)
    names = {key, key.removeprefix("quan ")} - {""}
    named = [venue for venue in listings if (not names and point is not None)
             or place_key(venue["venue"]) in names or place_key(venue["address"] or "") in names]
    if address:
        address_key = place_key(address)
        named = [venue for venue in named if address_key and place_key(venue["address"] or "").startswith(address_key)]
    if point is not None:
        named = [venue for venue in named if distance_m(venue["point"], point) <= 60]
    return list({(venue["venue"], venue["address"]): venue for venue in named}.values())


def canonical_preference(preference, listings):
    terms = normalized(preference)
    categories = {venue["category"] for venue in listings}
    cuisine_labels = []
    for label in sorted(categories):
        category = normalized(label)
        if category.startswith("mon an ") and re.search(rf"\b{re.escape(category.removeprefix('mon an '))}\b", terms):
            cuisine_labels.append(label)
    return " | ".join([*cuisine_labels, preference])


def supports_dish(venue, dish):
    key = place_key(dish)
    if not key:
        return False
    # "Phố" (a street/name) normalizes to the same text as "phở".
    name = place_key(re.sub(r"\bphố\b", "", unicodedata.normalize("NFC", venue["venue"]), flags=re.IGNORECASE))
    category = place_key(venue["category"])
    if key == "pho" and re.search(r"\bpho (?:cuon|chien)\b", name):
        return False
    return any(re.search(r"(?<!\w)" + re.escape(key) + r"(?!\w)", value) for value in (name, category))


def money_vnd(amount):
    return f"{amount:,}".replace(",", ".")


def plan_listings(query, rows, request, progress=None):
    progress = progress or {}
    def result(status, message, **fields):
        return {"status": status, "message": message, "data_source": "local_restaurant_csv", "itinerary": [], **fields}

    if query.get("intent") == "reserve_table" or normalized(query.get("city", "Hà Nội")) != "ha noi":
        return result("tu_choi", "Mình hỗ trợ xếp lịch ăn uống ở Hà Nội.")
    try:
        date.fromisoformat(query["date"])
        budget = query["budget_vnd"]
        begins, ends = minutes(query.get("start_time", "07:00")), minutes(query.get("end_time", "21:00"))
        if type(budget) is not int or budget < 0 or (budget == 0 and progress.get("slots") != ()) or begins >= ends:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return result("can_lam_ro", "Cần ngày đi, ngân sách dương và khung giờ hợp lệ.")
    estimated_budget = query.get("budget_mode") == "estimate"
    def budget_price(venue):
        prices = venue["price_range_vnd"]
        return average_price(prices) if estimated_budget else prices[1]
    if query.get("unmapped_required_items") or query.get("required_items"):
        return result("thieu_du_lieu", "Danh mục quán chưa có thực đơn hoặc giờ bán từng món để xác nhận món bắt buộc.")
    if query.get("avoid_rain") or query.get("avoid_congestion") or query.get("travel_mode", "walk") != "walk":
        return result("thieu_du_lieu", "Chế độ quán thật chưa có dự báo mưa và giao thông theo tuyến.")
    explicit_area, mentions_radius = (
        literal_area(request, venue_area=query.get("venue_area")) if not progress.get("resolved_request") else ({}, False)
    )
    query = {**query, **explicit_area}
    radius = query.get("radius_m")
    if (mentions_radius and radius is None) or (radius is not None and (type(radius) is not int or radius <= 0)):
        return result("can_lam_ro", "Bạn muốn tìm trong bao nhiêu mét hoặc kilomet?")
    if query.get("area_center") and radius is None:
        return result("can_lam_ro", "Bạn muốn bán kính bao nhiêu quanh điểm đã chọn?")

    all_venues = [venue for row in rows if (venue := as_venue(row)) is not None]
    slots = progress.get("slots")
    if slots is None:
        slots = ("breakfast", "lunch", "snack", "dinner") if query.get("snack") == "required" else ("breakfast", "lunch", "dinner")
    listings = [venue for venue in all_venues if venue["category"]]
    locks = dict(progress.get("locked", {}))
    for slot in slots:
        lock = locks.get(slot, {})
        if "reference" not in lock:
            continue
        matches = venue_matches(lock["reference"], listings)
        if len(matches) > 1:
            addresses = " hoặc ".join(venue["address"] or "chi nhánh chưa rõ địa chỉ" for venue in matches[:3])
            return result("can_lam_ro", f"Có nhiều quán trùng tên. Bạn muốn chi nhánh ở {addresses}? Gửi lại giờ muốn ghé kèm địa chỉ nhé.")
        if not matches:
            return result("can_lam_ro", "Mình chưa xác định được quán có đủ dữ liệu trong danh mục. Gửi lại giờ muốn ghé, tên đầy đủ và địa chỉ hoặc link Google Maps có tên quán nhé.")
        venue = matches[0]
        locks[slot] = {key: value for key, value in lock.items() if key != "reference"} | {
            "venue": venue["venue"], "address": venue["address"],
        }
    progress = progress | {"locked": locks}
    search_area = None
    name = query.get("venue_area")
    ward = None
    if name and is_ward_scope(name):
        ward = hanoi_ward_name(name)
        if not ward:
            return result("can_lam_ro", "Hãy nhập tên một phường hiện hành của Hà Nội.")
        search_area = {"kind": "ward", "venue_area": f"Phường {ward}"}
        listings = [venue for venue in listings if venue["ward"] == ward]
        venue_count = len({venue["venue"] for venue in listings})
        if venue_count < len(slots) or not listings:
            message = (
                f"Danh mục quán có {venue_count} quán đủ dữ liệu để xếp lịch ở phường {ward}. "
                f"Cần ít nhất {len(slots)} quán để xếp các bữa đã yêu cầu."
            )
            return result(
                "thieu_du_lieu", message, search_area=search_area,
            )
    elif name:
        key = venue_area_key(name)
        match_area = address_district if key in DISTRICT_NAMES else address_area
        matches = [(venue, label) for venue in listings if key and (label := match_area(venue["address"], key))]
        if not matches:
            return result("thieu_du_lieu", f"Chưa có địa chỉ quán được xác nhận ở khu vực {name}.")
        listings = [venue for venue, _ in matches]
        search_area = {"kind": "address_area", "venue_area": matches[0][1]}
        venue_count = len({venue["venue"] for venue in listings})
        if venue_count < len(slots):
            return result("thieu_du_lieu",
                          f"Danh mục có {venue_count} quán đủ dữ liệu ở khu vực {name}, cần {len(slots)} quán để xếp các bữa. "
                          "Bạn có thể mở rộng khu vực hoặc giảm số bữa.", search_area=search_area)

    if query.get("vegetarian_only"):
        categories = VEGAN_CATEGORIES if query.get("vegan_only") else VEGETARIAN_CATEGORIES
        diet = "thuần chay" if query.get("vegan_only") else "chay"
        listings = [venue for venue in listings if place_key(venue["category"]) in categories]
        venue_count = len({venue["venue"] for venue in listings})
        if venue_count < len(slots):
            return result("thieu_du_lieu",
                          f"Có {venue_count} quán được phân loại {diet} trong khu vực, cần {len(slots)} quán để xếp các bữa. Bạn có thể mở rộng khu vực hoặc giảm số bữa.",
                          search_area=search_area)

    start_point = query.get("start_point") or query.get("area_center")
    if start_point:
        origin = resolve_place(start_point, all_venues)
    elif search_area:
        latitudes, longitudes = zip(*(venue["point"] for venue in listings))
        label = search_area["venue_area"]
        origin = (f"Tâm tọa độ các quán tại {label}", (sum(latitudes) / len(latitudes), sum(longitudes) / len(longitudes)))
    else:
        origin = resolve_place("O", all_venues)
    destination = resolve_place(query["end_point"], all_venues) if query.get("end_point") else None
    center = resolve_place(query["area_center"], all_venues) if query.get("area_center") else None
    if not origin or (query.get("end_point") and not destination) or (query.get("area_center") and not center):
        return result("can_lam_ro", "Chưa xác định được địa điểm. Hãy nhập tên địa điểm có trong danh mục hoặc tọa độ vĩ độ, kinh độ.")
    venues = [venue for venue in listings if venue["rating"] >= query.get("min_rating", 1)
              and venue["review_count"] >= query.get("min_review_count", 0)
              and ("max_item_price_vnd" not in query or venue["price_range_vnd"][1] <= query["max_item_price_vnd"])
              and venue["venue"] not in progress.get("excluded", ())]
    area_distances = {}
    if radius is not None:
        area_origin = resolve_place(progress["area_origin"], all_venues) if progress.get("area_origin") else origin
        if not area_origin:
            return result("can_lam_ro", "Không còn xác định được vùng tìm ban đầu.")
        if destination and center is None:
            search_area = {**(search_area or {}), "kind": "straight_segment_buffer",
                           "radius_m": radius, "from": area_origin[0], "to": destination[0]}
            area_distances = {document(venue): distance_to_segment_m(venue["point"], area_origin[1], destination[1]) for venue in venues}
        else:
            center = center or area_origin
            search_area = {**(search_area or {}), "kind": "radius", "radius_m": radius, "center": center[0]}
            area_distances = {document(venue): distance_m(venue["point"], center[1]) for venue in venues}
        venues = [venue for venue in venues if area_distances[document(venue)] <= radius]
    preference = query.get("semantic_preference") or re.split(r"\b(?:ưu tiên|thích|muốn thử)\s+", request, maxsplit=1, flags=re.IGNORECASE)[-1]
    preference = canonical_preference(preference, listings)
    similarities = relevance([document(venue) for venue in listings], preference) if venues else {}
    candidates = []
    meal_dishes = query.get("meal_dishes", {})
    for slot in slots:
        start, end = WINDOWS[slot]
        duration = 20 if slot == "snack" else 30
        possible = [venue for venue in venues if max(start, begins, venue["opening"]) + duration <= min(end, ends, venue["closing"])]
        locked = progress.get("locked", {}).get(slot)
        if locked:
            possible = [venue for venue in possible if (venue["venue"], venue["address"]) == (locked["venue"], locked["address"])]
            if not possible:
                recorded_prices = [listing_price(row) for row in rows
                                   if (row["name"], row["address"] or None) == (locked["venue"], locked["address"])]
                if recorded_prices and not any(recorded_prices):
                    return result("thieu_du_lieu",
                                  f"Quán {locked['venue']} ở {MEAL_LABELS[slot]} chưa có khoảng giá đủ tin cậy để kiểm ngân sách. "
                                  "Bạn có thể yêu cầu đổi quán cho bữa này.",
                                  search_area=search_area, reason_codes=["gia_chua_xac_minh"], missing_meal=slot)
        replacements = progress.get("replacements", {})
        if slot in replacements:
            possible = [venue for venue in possible if venue["venue"] != replacements[slot]]
        if dish := meal_dishes.get(slot):
            possible = [venue for venue in possible if supports_dish(venue, dish)]
            if not possible:
                venue_type = f"quán {diet}" if query.get("vegetarian_only") else "quán"
                return result("thieu_du_lieu",
                              f"Chưa tìm được {venue_type} phù hợp để ăn “{dish}” cho {MEAL_LABELS[slot]} theo khu vực, giờ mở cửa và các giới hạn đã chọn. "
                              "Bạn muốn đổi món, khung giờ hay khu vực?",
                              search_area=search_area, reason_codes=["mon_theo_bua_chua_khop"], missing_meal=slot)
        by_price = sorted(possible, key=lambda v: (budget_price(v), walk_minutes(origin[1], v["point"]), -v["review_count"], v["venue"]))
        by_relevance = sorted(possible, key=lambda v: -similarities[document(v)])
        by_distance = sorted(possible, key=lambda v: (walk_minutes(origin[1], v["point"]), v["price_range_vnd"][1]))
        shortlist = {document(venue): venue for venue in by_relevance[:4] + by_distance[:4] + by_price[:SHORTLIST_SIZE]}
        candidates.append(list(shortlist.values())[:SHORTLIST_SIZE])

    best_match = None
    closest = []
    cheapest_over_budget = None
    for selection in product(*candidates):
        signature = tuple(venue["venue"] for venue in selection)
        if len(set(signature)) != len(slots):
            continue
        lower = sum(venue["price_range_vnd"][0] for venue in selection)
        upper = sum(venue["price_range_vnd"][1] for venue in selection)
        total_range = (lower, upper)
        required_budget = sum(budget_price(venue) for venue in selection) if estimated_budget else upper
        cost = (required_budget, upper, lower)
        if required_budget > budget and cheapest_over_budget and cost >= cheapest_over_budget:
            continue
        scheduled = schedule(slots, selection, query, begins, ends, origin[1], destination[1] if destination else None, progress)
        if scheduled:
            if required_budget > budget:
                cheapest_over_budget = cost
                continue
            itinerary, final_walk, arrival = scheduled
            if radius is not None:
                for leg, venue in zip(itinerary, selection):
                    leg["distance_to_search_area_reference_m"] = round(area_distances[document(venue)], 1)
            relevance_total = sum(similarities[document(venue)] for venue in selection)
            walk = sum(leg["walk_estimate_min"] for leg in itinerary) + final_walk
            score = (upper > budget, -relevance_total, walk, upper, signature)
            choice = (score, itinerary, final_walk, arrival, total_range)
            if best_match is None or score < best_match[0]:
                best_match = choice
            closest.append(choice)
            closest = sorted(closest, key=lambda option: (option[0][0], option[0][2], option[0][1], option[0][3:]))[:2]
    if best_match is None:
        if cheapest_over_budget:
            limit = money_vnd(budget)
            minimum, high, low = cheapest_over_budget
            low, high = money_vnd(low), money_vnd(high)
            price = f"{low}–{high} đồng" if low != high else f"khoảng {low} đồng"
            return result("khong_tim_duoc_lich_tham_khao",
                          f"Ngân sách {limit} đồng chưa đủ. Tiền món của phương án rẻ nhất tìm được là {price}. Bạn có thể tăng ngân sách hoặc giảm số bữa.",
                          search_area=search_area, reason_codes=["ngan_sach"],
                          budget_shortfall={"limit_vnd": budget, "minimum_vnd": minimum})
        return result("khong_tim_duoc_lich_tham_khao", "Chưa tìm được lịch thỏa khu vực, giờ và ngân sách đã chọn.", search_area=search_area)

    def render(choice, objective):
        (_, _, walk, upper, _), itinerary, final_walk, arrival, total_range = choice
        end_leg = {"destination": destination[0], "walk_estimate_min": final_walk, "arrival_time_estimate": clock(arrival)} if destination else None
        message = (f"Mình đã xếp lịch ở các quán được phân loại {diet}. Hãy hỏi quán về món cụ thể bạn muốn ăn."
                   if query.get("vegetarian_only") else "Mình đã tìm được lịch ăn phù hợp.")
        if meal_dishes:
            for meal in itinerary:
                if dish := meal_dishes.get(meal["meal_slot"]):
                    meal["dish"] = dish
            message += " Các món bạn yêu cầu được đối chiếu theo tên hoặc loại quán. Hãy hỏi quán về giờ bán từng món."
        budget_notice = {}
        if estimated_budget and upper > budget:
            budget_notice["budget_notice"] = f"Khoảng giá có phần vượt mức bạn dự trù {money_vnd(budget)} đồng, tùy món và suất bạn chọn."
        return result("lich_tham_khao", message,
                      itinerary=itinerary, total_price_range_vnd=list(total_range), total_walk_estimate_min=walk,
                      start_point=origin[0], start_coordinates=list(origin[1]), end_leg=end_leg, search_area=search_area,
                      weather_status="unknown", traffic_status="unknown",
                      embedding_model=MODEL, objective=objective, **budget_notice)

    if progress.get("prefer_shorter_walk"):
        return render(closest[0], "it_di_bo")
    primary = render(best_match, "sat_so_thich")
    for option in closest:
        if option[0][4] != best_match[0][4]:
            objective = "it_di_bo" if option[0][2] < best_match[0][2] else "phuong_an_khac"
            primary["alternatives"] = [render(option, objective)]
            break
    return primary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Đếm chất lượng dữ liệu quán CSV, không in thông tin từng quán.")
    parser.add_argument("csv_path")
    args = parser.parse_args()
    print(json.dumps(audit(read_csv(args.csv_path)), ensure_ascii=False, indent=2))
