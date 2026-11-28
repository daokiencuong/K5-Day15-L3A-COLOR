"""Coordinate-based search bounds for Hanoi reference itineraries."""

import math
import re

from foodtour import normalized


LAKE = ("Hồ Hoàn Kiếm", (21.0288, 105.8524))
OPERA = ("Nhà hát Lớn Hà Nội", (21.0243, 105.8576))
LANDMARKS = {
    "o": LAKE, "ho guom": LAKE, "ho hoan kiem": LAKE,
    "nha hat lon": OPERA, "nha hat lon ha noi": OPERA,
}
COORDINATES = re.compile(r"\(?\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\)?")
AREA_PREFIX = re.compile(r"^(?:quan|huyen|phuong|xa|thi xa|thi tran) ")


def within_catalog_area(point):
    lat, lon = point
    return 20.8 <= lat <= 21.3 and 105.55 <= lon <= 106


def place_key(text):
    return " ".join(re.findall(r"[a-z0-9]+", normalized(text)))


def venue_area_key(name):
    return AREA_PREFIX.sub("", place_key(name))


def address_area(address, area_key):
    """Return the matching area label from a structured Hanoi address."""
    parts = [part.strip() for part in (address or "").split(",")]
    for index, part in enumerate(parts):
        if re.fullmatch(r"(?:thanh pho |tp )?ha noi(?: \d+)?", place_key(part)):
            # A detailed address starts with the street. A short address may start with the area itself.
            areas = parts[1:index] if index > 1 else parts[:index]
            return next((area for area in areas if venue_area_key(area) == area_key), None)
    return None


def resolve_place(name, listings):
    coordinates = COORDINATES.fullmatch(name)
    if coordinates:
        point = tuple(map(float, coordinates.groups()))
        return (name, point) if within_catalog_area(point) else None
    key = place_key(name)
    if key in LANDMARKS:
        return LANDMARKS[key]
    matches = {venue["point"]: venue["venue"] for venue in listings
               if key and key in {place_key(venue["venue"]), place_key(venue["address"] or "")}}
    if len(matches) == 1:
        point, label = matches.popitem()
        return label, point
    return None


def literal_area(request):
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
    area_boundary = r"(?=\s*(?:[,;.!?]|\s+(?:ngay|vao ngay|voi|ngan sach|di bo|xuat phat|uu tien|thoi)\b|$))"
    area = re.search(r"\bkhu vuc\s+(?:(?:sang|thanh)\s+)?(.+?)" + area_boundary, text)
    if area and not re.search(
        r"\b(?:quanh|tu|den|xuat phat|dang o|dang tai)(?:\s+(?:o|tai|trong))?\s*$", text[:area.start()]
    ):
        name = area[1].strip()
        if venue_area_key(name) not in {"", "ha noi", "thanh pho ha noi"}:
            fields["venue_area"] = name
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
