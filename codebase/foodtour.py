"""Deterministic Vietnamese request mock, planner and itinerary validator."""

import re
import unicodedata
from datetime import date, datetime
from itertools import product


MEALS = ("breakfast", "lunch", "snack", "dinner")
WINDOWS = dict(zip(MEALS, [(420, 630), (660, 840), (840, 1020), (1020, 1260)]))
STATUSES = {"lich_hop_le", "can_lam_ro", "thieu_du_lieu", "khong_kha_thi", "tu_choi"}
ITEM_VALUES = ("item_id", "dish", "venue", "meal_slot", "price_vnd", "rating", "review_count")
NEXT_STEPS = {
    "date": "Bạn muốn đi ngày nào? Hãy nhập ngày, tháng và năm.",
    "budget_vnd": "Bạn muốn chi tối đa bao nhiêu cho tất cả các bữa?",
    "start_time": "Bạn muốn bắt đầu lúc mấy giờ?",
    "end_time": "Bạn cần kết thúc trước mấy giờ?",
    "ngan_sach": "Thử tăng ngân sách ăn uống hoặc bỏ một món bắt buộc.",
    "gia_moi_mon": "Thử tăng mức chi tối đa cho mỗi món.",
    "gio_ban_mon": "Thử đổi khung giờ đi hoặc chọn món bán vào bữa phù hợp.",
    "quan_nghi": "Thử đổi ngày đi hoặc chọn món khác.",
    "di_chuyen": "Thử tăng giới hạn phút mỗi chặng hoặc cân nhắc phương tiện khác.",
    "gio_ban_chua_biet": "Cần xác nhận giờ bán của món với quán.",
    "mon_chua_co_du_lieu": "Danh mục chưa có thông tin cho món bắt buộc. Bạn muốn chọn món khác không?",
    "thoi_tiet_chua_biet": "Cần có dự báo mưa cho ngày đi để kiểm tra từng chặng.",
    "giao_thong_chua_biet": "Cần có dữ liệu giao thông cho tuyến và ngày đi.",
    "diem_xuat_phat_chua_biet": "Chưa có dữ liệu tuyến từ điểm xuất phát này.",
    "luot_danh_gia": "Thử chọn món ở quán khác hoặc giảm số lượt đánh giá tối thiểu.",
    "diem_danh_gia": "Thử chọn món ở quán khác hoặc giảm mức sao tối thiểu.",
    "tac_duong": "Thử đổi điểm ăn để tránh tuyến đang tắc.",
    "dat_ban_ngoai_pham_vi": "Tính năng hiện hỗ trợ xếp lịch. Bạn có thể liên hệ trực tiếp với quán để đặt bàn.",
    "ngoai_ha_noi": "Tính năng hiện hỗ trợ lịch ăn trong Hà Nội.",
}



def normalized(value):
    value = unicodedata.normalize("NFD", value.lower().replace("đ", "d").replace("Đ", "D"))
    return "".join(char for char in value if not unicodedata.combining(char))


DATE_LITERAL = r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})\b"
MONEY_LITERAL = r"(?<![\w.,+\-])(\d+(?:\.\d{3})*(?:,\d+)?)\s*(nghin(?:\s+dong)?|trieu|k|dong|vnd|d|₫)(?!\w)"
PER_MEAL_PRICE = re.compile(r"\b(?:moi|tung) (?:mon|bua|suat)\s+(?:(?:toi da|khong qua|duoi|chi toi da|chi muon chi toi da|gia)\s+)?" + MONEY_LITERAL)


def explicit_constraints(request):
    """Recover unambiguous literal dates and limits from the request."""
    text = normalized(request)
    result = {}
    dates = set(re.findall(DATE_LITERAL, text))
    if len(dates) == 1:
        raw_date = dates.pop()
        try:
            result["date"] = (datetime.strptime(raw_date, "%d/%m/%Y").date() if "/" in raw_date else date.fromisoformat(raw_date)).isoformat()
        except ValueError:
            pass

    for key, condition in (("avoid_rain", "mua"), ("avoid_congestion", "tac duong")):
        if re.search(rf"\btranh\b[^,.!?;]{{0,30}}\b{condition}\b", text) and not re.search(r"\bkhong\s+(?:can|muon)\s+tranh\b", text):
            result[key] = True

    def vnd(number, unit):
        whole, _, fraction = number.replace(".", "").partition(",")
        scale = 1_000_000 if unit == "trieu" else 1000 if unit.startswith("nghin") or unit == "k" else 1
        if len(fraction) > 6:
            return None
        extra, remainder = divmod(int(fraction or "0") * scale, 10 ** len(fraction))
        return int(whole) * scale + extra if remainder == 0 else None

    meal_limits = {vnd(*amount) for amount in PER_MEAL_PRICE.findall(text)}
    if len(meal_limits) == 1 and None not in meal_limits:
        result["max_item_price_vnd"] = meal_limits.pop()
    text = PER_MEAL_PRICE.sub("", text)
    amounts = re.findall(MONEY_LITERAL, text)
    if (len(amounts) == 1 and re.search(r"\b(?:ngan sach|toi da|co|con|trong|voi|muc chi)\b", text)
            and not re.search(r"\b(?:da tra|da chi|da ton|tiet kiem|giam|tang them|cong them)\b", text)):
        if (budget := vnd(*amounts[0])) is not None:
            result["budget_vnd"] = budget
    leg_limits = re.findall(r"\b(?:toi da|khong qua)\s+(\d+)\s*phut\b", text)
    if len(leg_limits) == 1 and re.search(r"\b(?:moi chang|tung chang)\b", text):
        result["max_travel_leg_min"] = int(leg_limits[0])
    modes = set(re.findall(r"\b(?:di|chay)\s+(bo|xe may)\b", text))
    if len(modes) == 1 and not re.search(r"\b(?:khong|dung)\s+(?:muon\s+)?(?:di|chay)\s+(?:bo|xe may)\b", text):
        result["travel_mode"] = "motorbike" if modes.pop() == "xe may" else "walk"
    return result


def mock_extract(request, items):
    """Replace this entry point with a model call for CP3."""
    text = normalized(request)
    if re.search(r"\b(dat ban|giu ban)\b", text):
        return {"intent": "reserve_table"}
    for city in ("Đà Nẵng", "TP.HCM", "Hồ Chí Minh", "Sài Gòn", "Huế", "Hải Phòng", "Nha Trang", "Đà Lạt"):
        if re.search(rf"\b(?:tai|o)\s+{re.escape(normalized(city))}\b", text):
            return {"city": city}

    result = {}
    match = re.search(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{4}\b", text)
    if match:
        try:
            raw_date = match[0]
            travel_date = datetime.strptime(raw_date, "%d/%m/%Y").date() if "/" in raw_date else date.fromisoformat(raw_date)
            result["date"] = travel_date.isoformat()
        except ValueError:
            pass

    money = r"(\d[\d.]*)\s*(nghin|k|dong|vnd)\b"

    def vnd(number, unit):
        return int(number.replace(".", "")) * (1000 if unit in {"nghin", "k"} else 1)

    limit = re.search(r"moi (?:mon|bua)[^\d,.;]*" + money, text)
    if limit:
        result["max_item_price_vnd"] = vnd(*limit.groups())
    budget_text = text if limit is None else text[:limit.start()] + text[limit.end():]
    amounts = re.findall(money, budget_text)
    if amounts:
        result["budget_vnd"] = vnd(*amounts[-1])

    origin = re.search(r"xuat phat\s+(?:tu|tai|o)\s+([^,.;]+?)(?=\s+(?:luc|vao)\b|[,.;]|$)", text)
    if origin:
        result["start_point"] = "O" if origin[1].strip() in {"o", "diem o"} else origin[1].strip()

    extra_fields = (
        ("start_time", r"(?:tu\s+|bat dau(?: di)? (?:tu |luc )?)(\d{1,2}:\d{2})", str),
        ("end_time", r"(?:ket thuc|ve)\s+(?:truoc |luc )?(\d{1,2}:\d{2})", str),
        ("max_travel_leg_min", r"(?:toi da|khong qua)\s+(\d+)\s*phut", int),
        ("min_rating", r"(\d(?:[,.]\d+)?)\s*sao\b", lambda value: float(value.replace(",", "."))),
        ("min_review_count", r"(\d+)\s*luot danh gia\b", int),
    )
    for field, pattern, convert in extra_fields:
        match = re.search(pattern, text)
        if match:
            result[field] = convert(match[1])
    if "xe may" in text:
        result["travel_mode"] = "motorbike"
    for flag, pattern in (
        ("vegetarian_only", r"\ban chay\b"),
        ("avoid_rain", r"\btranh[^,.;]*\bmua\b"),
        ("avoid_congestion", r"\btranh[^,.;]*\btac duong\b"),
    ):
        if re.search(pattern, text):
            result[flag] = True
    if "an nhe tuy chon" in text:
        result["snack"] = "optional"
    elif "bua nhe" in text or "an nhe" in text:
        result["snack"] = "required"

    for clause in re.split(r"[,;](?!\d)|\.(?!\d)", text):
        if "cung duoc" in clause:
            continue
        field = "preferred_items" if "uu tien" in clause or "cang tot" in clause else "required_items"
        for item in items:
            if re.search(rf"\b{re.escape(normalized(item['dish']))}\b", clause):
                result.setdefault(field, []).append(item["id"])
                if item["meal_slot"] == "snack" and field == "required_items":
                    result["snack"] = "required"
                elif item["meal_slot"] == "snack":
                    result.setdefault("snack", "optional")
    return result


def minutes(value):
    hour, minute = map(int, value.split(":"))
    if not (0 <= hour <= 23 and 0 <= minute < 60):
        raise ValueError(value)
    return hour * 60 + minute


def clock(value):
    return f"{value // 60:02d}:{value % 60:02d}"


def unique(values):
    return sorted(set(values))


class Foodtour:
    def __init__(self, fixture, *, weather_for_date, traffic_for_date):
        self.fixture = fixture
        self.weather_for_date = weather_for_date
        self.traffic_for_date = traffic_for_date
        self.items = {item["id"]: item for item in fixture["items"]}
        self.positions = {
            key: item["walk_position_min"] for key, item in {**self.items, **fixture["start_points"]}.items()
        }

    def rain_windows(self, query):
        return self.weather_for_date(query["date"])

    def route(self, query, source, target):
        walk = abs(self.positions[target] - self.positions[source])
        if not walk:
            return 0, "not_applicable"
        traffic = self.traffic_for_date(query["date"])
        status = "unknown" if traffic is None else "clear"
        if traffic is not None and any({source, target} == set(edge) for edge in traffic):
            status = "congested"
        if query.get("travel_mode", "walk") == "walk":
            return walk, status
        penalty = self.fixture["motorbike_congestion_penalty_min"] if status == "congested" else 0
        return (walk + 1) // 2 + penalty, status

    def leg(self, query, source, target, departure):
        duration, traffic = self.route(query, source, target)
        windows = self.rain_windows(query)
        rain = "unknown" if windows is None else "dry"
        if windows is not None and any(departure < minutes(end) and departure + duration > minutes(start) for start, end in windows):
            rain = "rain"
        return duration, traffic, rain if duration else "not_applicable"

    def earliest_departure(self, query, source, target, available):
        duration, _ = self.route(query, source, target)
        if duration and query.get("avoid_rain"):
            for start, end in sorted(self.rain_windows(query) or []):
                if available < minutes(end) and available + duration > minutes(start):
                    available = minutes(end)
        return available

    def latest_departure(self, query, meal_start, duration, earliest):
        departure = meal_start - duration
        if duration and query.get("avoid_rain"):
            for start, end in sorted(self.rain_windows(query) or [], reverse=True):
                if departure < minutes(end) and departure + duration > minutes(start):
                    departure = minutes(start) - duration
        return max(earliest, departure)

    def leg_issues(self, query, duration, traffic, rain):
        failures, missing = [], []
        if "max_travel_leg_min" in query and duration > query["max_travel_leg_min"]:
            failures.append("di_chuyen")
        if query.get("avoid_congestion") and traffic == "congested":
            failures.append("tac_duong")
        if traffic == "unknown" and (query.get("avoid_congestion") or query.get("travel_mode") == "motorbike"):
            missing.append("giao_thong_chua_biet")
        if query.get("avoid_rain") and rain == "rain":
            failures.append("mua_tren_chang")
        if query.get("avoid_rain") and rain == "unknown":
            missing.append("thoi_tiet_chua_biet")
        return failures, missing

    def item_issues(self, query, item):
        failures, missing = [], []
        if date.fromisoformat(query["date"]).isoweekday() in item["closed_weekdays"]:
            failures.append("quan_nghi")
        if query.get("vegetarian_only") and not item["vegetarian"]:
            failures.append("an_chay")
        if "max_item_price_vnd" in query and item["price_vnd"] > query["max_item_price_vnd"]:
            failures.append("gia_moi_mon")
        for field, constraint, code in (("rating", "min_rating", "diem_danh_gia"), ("review_count", "min_review_count", "luot_danh_gia")):
            if constraint in query and item[field] is None:
                missing.append(f"{code}_chua_biet")
            elif constraint in query and item[field] < query[constraint]:
                failures.append(code)
        if item["sales_window"] is None:
            missing.append("gio_ban_chua_biet")
        return failures, missing

    def item_window(self, query, item):
        start, end = WINDOWS[item["meal_slot"]]
        if item["sales_window"]:
            opens, closes = map(minutes, item["sales_window"])
            start, end = max(start, opens), min(end, closes)
        return start, min(end, minutes(query.get("end_time", "21:00")))

    def candidate(self, query, items):
        available = minutes(query.get("start_time", "07:00"))
        main_end = available - 120
        source = query.get("start_point", "O")
        itinerary, failures, missing = [], [], []
        total = sum(item["price_vnd"] for item in items)
        if total > query["budget_vnd"]:
            failures.append("ngan_sach")
        for item in items:
            target = item["id"]
            earliest = self.earliest_departure(query, source, target, available)
            duration, _ = self.route(query, source, target)
            opening, closing = self.item_window(query, item)
            start = max(earliest + duration, opening)
            if item["meal_slot"] == "snack":
                end = start + 20
            else:
                start = max(start, main_end + 120)
                end = main_end = start + 30
            if end > closing:
                failures.append("gio_ban_mon")
            departure = self.latest_departure(query, start, duration, earliest)
            _, traffic, rain = self.leg(query, source, target, departure)
            for hard, unknown in (self.item_issues(query, item), self.leg_issues(query, duration, traffic, rain)):
                failures.extend(hard)
                missing.extend(unknown)
            itinerary.append({
                "item_id": target, **{key: item[key] for key in ITEM_VALUES if key != "item_id"},
                "start_time": clock(start), "end_time": clock(end),
                "leg_departure_time": clock(departure), "travel_from_previous_min": duration,
                "traffic_status": traffic, "rain_status": rain,
            })
            available, source = end, target
        return itinerary, total, failures, missing

    def plan(self, query):
        def no_plan(status, codes):
            reasons = unique(codes)
            return {
                "status": status, "itinerary": [], "reason_codes": reasons,
                "next_steps": [NEXT_STEPS[reason] for reason in reasons if reason in NEXT_STEPS],
            }

        if query.get("intent") == "reserve_table":
            return no_plan("tu_choi", ["dat_ban_ngoai_pham_vi"])
        if query.get("city", "Hà Nội") != "Hà Nội":
            return no_plan("tu_choi", ["ngoai_ha_noi"])
        required_fields = {"date", "budget_vnd"} - query.keys()
        if "date" in query:
            try:
                date.fromisoformat(query["date"])
            except (TypeError, ValueError):
                required_fields.add("date")
        if "budget_vnd" in query and (type(query["budget_vnd"]) is not int or query["budget_vnd"] <= 0):
            required_fields.add("budget_vnd")
        for key in ("start_time", "end_time"):
            if key in query:
                try:
                    minutes(query[key])
                except ValueError:
                    required_fields.add(key)
        if required_fields:
            return no_plan("can_lam_ro", required_fields)
        if query.get("unmapped_required_items") or set(query.get("required_items", ())) - self.items.keys():
            return no_plan("thieu_du_lieu", ["mon_chua_co_du_lieu"])
        if query.get("start_point", "O") not in self.fixture["start_points"]:
            return no_plan("thieu_du_lieu", ["diem_xuat_phat_chua_biet"])

        choices = [[item for item in self.items.values() if item["meal_slot"] == meal] for meal in MEALS]
        snack = query.get("snack")
        if snack is None:
            choices[2] = [None]
        elif snack == "optional":
            choices[2].append(None)
        outcomes, failures, missing_by_candidate = [], [], []
        for choice in product(*choices):
            items = [item for item in choice if item is not None]
            item_ids = {item["id"] for item in items}
            if set(query.get("required_items", [])) - item_ids:
                continue
            itinerary, total, hard, unknown = self.candidate(query, items)
            if hard:
                failures.extend(hard)
            elif unknown:
                missing_by_candidate.append(unique(unknown))
            else:
                result = {
                    "status": "lich_hop_le", "reason_codes": [], "itinerary": itinerary,
                    "total_price_vnd": total, "dataset_version": self.fixture["dataset_version"],
                    "travel_mode": query.get("travel_mode", "walk"), "rain_windows": self.rain_windows(query),
                }
                if not self.validate(query, result):
                    preference = len(item_ids & set(query.get("preferred_items", [])))
                    travel = sum(row["travel_from_previous_min"] for row in itinerary)
                    outcomes.append(((-preference, travel, total, sorted(item_ids)), result))
        if outcomes:
            return min(outcomes, key=lambda option: option[0])[1]
        if missing_by_candidate:
            return no_plan("thieu_du_lieu", min(missing_by_candidate, key=lambda codes: (len(codes), codes)))
        return no_plan("khong_kha_thi", failures or ["mon_bat_buoc"])

    def validate(self, query, output):
        if output.get("status") not in STATUSES or not isinstance(output.get("itinerary"), list):
            return ["output_schema"]
        reasons = output.get("reason_codes")
        if not isinstance(reasons, list) or any(not isinstance(reason, str) for reason in reasons):
            return ["output_schema"]
        if output["status"] != "lich_hop_le":
            return ["unexpected_itinerary"] if output["itinerary"] else []
        try:
            return self.validate_itinerary(query, output)
        except (KeyError, TypeError, ValueError):
            return ["output_schema"]

    def validate_itinerary(self, query, output):
        issues = []
        if (output["dataset_version"] != self.fixture["dataset_version"]
                or output["travel_mode"] != query.get("travel_mode", "walk")
                or output["rain_windows"] != self.rain_windows(query)):
            issues.append("reference_metadata")
        itinerary = output["itinerary"]
        slots = tuple(row["meal_slot"] for row in itinerary)
        valid_slots = [MEALS] if query.get("snack") == "required" else [("breakfast", "lunch", "dinner")]
        if query.get("snack") == "optional":
            valid_slots.append(MEALS)
        if slots not in valid_slots:
            issues.append("meal_sequence")
        served_items = {row["item_id"] for row in itinerary}
        if set(query.get("required_items", [])) - served_items:
            issues.append("mon_bat_buoc")
        available = minutes(query.get("start_time", "07:00"))
        main_end = available - 120
        source = query.get("start_point", "O")
        total = 0
        for row in itinerary:
            target = row["item_id"]
            item = self.items[target]
            total += item["price_vnd"]
            if any(row[key] != item[key] for key in ITEM_VALUES if key != "item_id"):
                issues.append("item_reference")
            start, end, departure = (minutes(row[field]) for field in ("start_time", "end_time", "leg_departure_time"))
            duration, traffic, rain = self.leg(query, source, target, departure)
            if (duration, traffic, rain) != (row["travel_from_previous_min"], row["traffic_status"], row["rain_status"]):
                issues.append("leg_reference")
            if departure < available or departure + duration > start:
                issues.append("leg_timing")
            for hard, missing in (self.item_issues(query, item), self.leg_issues(query, duration, traffic, rain)):
                issues.extend(hard + missing)
            opening, closing = self.item_window(query, item)
            snack = item["meal_slot"] == "snack"
            if start < opening or end > closing or end - start != (20 if snack else 30):
                issues.append("meal_timing")
            if not snack:
                if start < main_end + 120:
                    issues.append("meal_gap")
                main_end = end
            available, source = end, target
        if output["total_price_vnd"] != total or total > query["budget_vnd"]:
            issues.append("ngan_sach")
        return unique(issues)
