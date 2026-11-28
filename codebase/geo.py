"""Coordinate-based search bounds for Hanoi reference itineraries."""

import math
import re
from statistics import mean

from foodtour import normalized


LAKE = ("Hồ Hoàn Kiếm", (21.0288, 105.8524))
OPERA = ("Nhà hát Lớn Hà Nội", (21.0243, 105.8576))
LANDMARKS = {
    "o": LAKE, "ho guom": LAKE, "ho hoan kiem": LAKE,
    "nha hat lon": OPERA, "nha hat lon ha noi": OPERA,
}
COORDINATES = re.compile(r"\(?\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\)?")
AREA_PREFIX = re.compile(r"^(?:quan|huyen|phuong|xa|thi xa|thi tran) ")
# Phụ lục II của Quyết định 19/2025/QĐ-TTg, thành phố Hà Nội.
HANOI_WARDS = (
    "Ba Đình", "Ngọc Hà", "Giảng Võ", "Hoàn Kiếm", "Cửa Nam", "Phú Thượng", "Hồng Hà", "Tây Hồ",
    "Bồ Đề", "Việt Hưng", "Phúc Lợi", "Long Biên", "Nghĩa Đô", "Cầu Giấy", "Yên Hòa",
    "Ô Chợ Dừa", "Láng", "Văn Miếu - Quốc Tử Giám", "Kim Liên", "Đống Đa", "Hai Bà Trưng", "Vĩnh Tuy",
    "Bạch Mai", "Vĩnh Hưng", "Định Công", "Tương Mai", "Lĩnh Nam", "Hoàng Mai", "Hoàng Liệt", "Yên Sở",
    "Phương Liệt", "Khương Đình", "Thanh Xuân", "Từ Liêm", "Thượng Cát", "Đông Ngạc", "Xuân Đỉnh",
    "Tây Tựu", "Phú Diễn", "Xuân Phương", "Tây Mỗ", "Đại Mỗ", "Thanh Liệt", "Kiến Hưng", "Hà Đông",
    "Yên Nghĩa", "Phú Lương", "Sơn Tây", "Tùng Thiện", "Dương Nội", "Chương Mỹ",
)
# District-level names still found in addresses predating the July 2025 reorganization.
HANOI_DISTRICTS = (
    "Ba Đình", "Bắc Từ Liêm", "Cầu Giấy", "Đống Đa", "Hà Đông", "Hai Bà Trưng",
    "Hoàn Kiếm", "Hoàng Mai", "Long Biên", "Nam Từ Liêm", "Tây Hồ", "Thanh Xuân",
    "Ba Vì", "Chương Mỹ", "Đan Phượng", "Đông Anh", "Gia Lâm", "Hoài Đức", "Mê Linh",
    "Mỹ Đức", "Phú Xuyên", "Phúc Thọ", "Quốc Oai", "Sóc Sơn", "Thạch Thất", "Thanh Oai",
    "Thanh Trì", "Thường Tín", "Ứng Hòa", "Sơn Tây",
)
AMBIGUOUS_WARD_LABELS = {
    "ba dinh", "hoan kiem", "tay ho", "long bien", "cau giay", "dong da", "hai ba trung",
    "hoang mai", "thanh xuan", "ha dong", "son tay", "chuong my", "tu liem",
}


def within_catalog_area(point):
    lat, lon = point
    # Coarse city envelope for coordinate validation, including Sơn Tây.
    return 20.4 <= lat <= 21.4 and 105.25 <= lon <= 106.05


def place_key(text):
    return " ".join(re.findall(r"[a-z0-9]+", normalized(text)))


def venue_area_key(name):
    return AREA_PREFIX.sub("", place_key(name))


WARD_NAMES = {place_key(name): name for name in HANOI_WARDS}
DISTRICT_NAMES = {place_key(name): name for name in HANOI_DISTRICTS}
LOCALITY_PATTERN = "|".join(map(re.escape, sorted(WARD_NAMES.keys() | DISTRICT_NAMES.keys(), key=lambda key: (-len(key), key))))


def hanoi_scope(value):
    key = place_key(value)
    name = venue_area_key(key)
    if key.startswith(("xa ", "thi tran ")):
        return None
    if key.startswith("phuong "):
        return f"Phường {WARD_NAMES[name]}" if name in WARD_NAMES else None
    if name in DISTRICT_NAMES:
        district_type = "Thị xã" if name == "son tay" else "Quận" if DISTRICT_NAMES[name] in HANOI_DISTRICTS[:12] else "Huyện"
        return f"{district_type} {DISTRICT_NAMES[name]}"
    if key in WARD_NAMES:
        return f"Phường {WARD_NAMES[key]}"
    return None


def hanoi_ward_name(name):
    name, _, tail = name.partition(",")
    if tail and place_key(tail) not in {"ha noi", "tp ha noi", "thanh pho ha noi"}:
        return None
    key = place_key(name)
    return WARD_NAMES.get(key) or WARD_NAMES.get(key.removeprefix("phuong "))


def is_ward_scope(name):
    key = place_key(name.partition(",")[0])
    return key.startswith("phuong ") or (key in WARD_NAMES and key not in AMBIGUOUS_WARD_LABELS)


def hanoi_address_areas(address):
    parts = [part.strip() for part in (address or "").split(",")]
    for index, part in enumerate(parts):
        if re.fullmatch(r"(?:thanh pho |tp )?ha noi(?: \d+)?", place_key(part)):
            # A detailed address starts with the street. A short address may start with the area itself.
            return parts[1:index] if index > 1 else parts[:index]
    return []


def address_area(address, area_key):
    """Return the matching area label from a structured Hanoi address."""
    return next((area for area in hanoi_address_areas(address) if venue_area_key(area) == area_key), None)


def address_ward(address):
    areas = hanoi_address_areas(address)
    for area in reversed(areas):
        if place_key(area).startswith("phuong "):
            return hanoi_ward_name(area)
    if areas and place_key(areas[-1]) not in AMBIGUOUS_WARD_LABELS:
        return hanoi_ward_name(areas[-1])
    return None


def address_district(address, district):
    return next((area for area in hanoi_address_areas(address)
                 if not place_key(area).startswith(("phuong ", "xa ")) and venue_area_key(area) == district), None)


def resolve_place(name, listings):
    coordinates = COORDINATES.fullmatch(name)
    if coordinates:
        point = tuple(map(float, coordinates.groups()))
        return (name, point) if within_catalog_area(point) else None
    key = place_key(name)
    if key in LANDMARKS:
        return LANDMARKS[key]
    if key.startswith("phuong ") and (ward := hanoi_ward_name(name)):
        points = [venue["point"] for venue in listings if venue.get("ward") == ward and venue.get("category")]
        if points:
            latitudes, longitudes = zip(*points)
            return f"Tâm tọa độ các quán tại phường {ward}", (mean(latitudes), mean(longitudes))
    matches = {venue["point"]: venue["venue"] for venue in listings
               if key and key in {place_key(venue["venue"]), place_key(venue["address"] or "")}}
    if len(matches) == 1:
        point, label = matches.popitem()
        return label, point
    return None


def literal_area(request, *, venue_area=None):
    """Read measurements and explicit Vietnamese location phrases in offline mode."""
    text = normalized(request)
    fields = {}
    mentions_radius = bool(re.search(r"\bban kinh\b", text))
    radius = re.search(r"\bban kinh\s*(-?\d+(?:[.,]\d+)?)\s*(km|m)\b", text)
    if radius:
        value, unit = radius.groups()
        if unit == "m" and re.fullmatch(r"-?\d+\.\d{3}", value):
            value = value.replace(".", "")
        fields["radius_m"] = round(float(value.replace(",", ".")) * (1000 if unit == "km" else 1))
    boundary = r"(?=\s*(?:[,;](?!\s*\d)|[.!?](?!\d)|\s+(?:ban kinh|trong ban kinh|voi ngan sach|ngan sach|uu tien)\b|$))"
    first_point = r"(?:[a-z][^;]*?|\(?\s*\d+\.\d+\s*,\s*\d+\.\d+\s*\)?)"
    route = re.search(rf"\btu\s+({first_point})\s+(?:den|toi)\s+(.+?)" + boundary, text)
    if route and not re.fullmatch(r"(?:buoi\s+)?(?:sang|trua|chieu|toi|khuya|bay gio)", route[1].strip()):
        fields["start_point"], fields["end_point"] = (value.strip() for value in route.groups())
    if radius:
        center = re.search(r"\b(?:quanh|tam la|tinh tu)\s+(.+?)" + boundary, text[radius.end():])
        if center:
            fields["area_center"] = center[1].strip()
    area_boundary = r"(?=\s*(?:[,;.!?]|\s+(?:ngay|vao ngay|voi|ngan sach|di bo|xuat phat|uu tien|thoi|ban kinh)\b|$))"
    scopes = r"\b(?:khu vuc\s+(?:(?:sang|thanh)\s+)?|(?=phuong\s+(?!an\b)|quan\s+(?:" + LOCALITY_PATTERN + r")\b|huyen\s+|thi xa\s+))(.+?)"
    for area in re.finditer(scopes + area_boundary, text):
        before = text[:area.start()]
        if re.search(
            r"\b(?:tu|den|qua|ngoai|xuat phat|dang o|dang tai|(?:toi|minh|em)\s+(?:o|tai))"
            r"(?:\s+(?:o|tai|trong))?\s*$", before
        ):
            continue
        name = area[1].strip()
        key = place_key(name)
        ward = hanoi_ward_name(name) if key.startswith("phuong ") else None
        if re.search(r"\bquanh\s*$", before) and (mentions_radius or not ward):
            continue
        if scope := hanoi_scope(name):
            # Preserve familiar unqualified district labels in explicit "khu vực" requests.
            fields["venue_area"] = name if not key.startswith(("phuong ", "quan ", "huyen ", "thi xa ")) and not ward and venue_area else scope
            break
        if not venue_area and venue_area_key(name) not in {"", "ha noi", "thanh pho ha noi"}:
            fields["venue_area"] = name
            break
    return fields, mentions_radius


def distance_m(source, destination):
    lat1, lon1, lat2, lon2 = map(math.radians, (*source, *destination))
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 12_742_000 * math.asin(min(1, math.sqrt(a)))


def distance_to_segment_m(point, start, end):
    """Distance to the straight segment in a local metric projection."""
    scale = math.pi * 6_371_000 / 180
    longitude_scale = scale * math.cos(math.radians((start[0] + end[0]) / 2))
    x = (point[1] - start[1]) * longitude_scale
    y = (point[0] - start[0]) * scale
    dx = (end[1] - start[1]) * longitude_scale
    dy = (end[0] - start[0]) * scale
    squared_length = dx * dx + dy * dy
    if not squared_length:
        return distance_m(point, start)
    fraction = min(1, max(0, (x * dx + y * dy) / squared_length))
    return math.hypot(x - fraction * dx, y - fraction * dy)
