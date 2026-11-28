"""Read-only forecasts for the next leg of a real-catalog itinerary."""

import json
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import urlopen


HANOI_TIME = timezone(timedelta(hours=7))


def get_json(url, params):
    try:
        with urlopen(url + "?" + urlencode(params), timeout=4) as response:
            return json.loads(response.read())
    except (OSError, ValueError):
        return {}


def rain_for_leg(source, target, departure, arrival, now):
    unknown = {"status": "unknown"}
    if os.environ.get("FOODTOUR_WEATHER_ENABLED") != "1" or not now.date() <= departure.date() <= now.date() + timedelta(days=14):
        return unknown
    lat, lon = ((a + b) / 2 for a, b in zip(source, target))
    first_hour_end = departure.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    last_hour_end = max(first_hour_end, (arrival + timedelta(minutes=59)).replace(minute=0, second=0, microsecond=0))
    labels = []
    hour_end = first_hour_end
    while hour_end <= last_hour_end:
        labels.append(hour_end.strftime("%Y-%m-%dT%H:%M"))
        hour_end += timedelta(hours=1)
    data = get_json("https://api.open-meteo.com/v1/forecast", {
        "latitude": lat, "longitude": lon, "timezone": "Asia/Bangkok",
        "hourly": "precipitation_probability", "start_date": departure.date().isoformat(),
        "end_date": last_hour_end.date().isoformat(),
    })
    try:
        values = dict(zip(data["hourly"]["time"], data["hourly"]["precipitation_probability"], strict=True))
        probabilities = [values[label] for label in labels]
        if not all(type(value) in (float, int) and 0 <= value <= 100 for value in probabilities):
            return unknown
    except (KeyError, TypeError, ValueError):
        return unknown
    probability = round(max(probabilities))
    return {"status": "rain_possible" if probability >= 60 else "lower_rain_probability",
            "probability": probability, "source": "Open-Meteo"}


def traffic_for_leg(source, target, departure, now):
    token = (os.environ.get("MAPBOX_TRAFFIC_TOKEN") or os.environ.get("MAPBOX_PUBLIC_TOKEN", "")).strip()
    if not token or abs(departure - now) > timedelta(hours=1):
        return {"status": "unknown"}
    points = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in (source, target))
    data = get_json(f"https://api.mapbox.com/directions/v5/mapbox/driving-traffic/{points}", {
        "access_token": token, "annotations": "congestion", "overview": "full",
    })
    try:
        segments = data["routes"][0]["legs"][0]["annotation"]["congestion"]
        if isinstance(segments, list) and any(level in ("heavy", "severe") for level in segments):
            return {"status": "congested", "source": "Mapbox"}
        if isinstance(segments, list) and segments and all(level in ("low", "moderate") for level in segments):
            return {"status": "no_heavy_congestion", "source": "Mapbox"}
    except (KeyError, IndexError, TypeError):
        pass
    return {"status": "unknown"}


def check_conditions(day, source, stop, kinds, now=None):
    result = {kind: {"status": "unknown"} for kind in kinds}
    if not source or not stop.get("coordinates") or not stop.get("walk_estimate_min"):
        return result
    departure = datetime.fromisoformat(f"{day}T{stop['leg_departure_time']}").replace(tzinfo=HANOI_TIME)
    arrival = datetime.fromisoformat(f"{day}T{stop['start_time']}").replace(tzinfo=HANOI_TIME)
    now = now or datetime.now(HANOI_TIME)
    if arrival <= now:
        return result
    if "rain" in kinds:
        result["rain"] = rain_for_leg(source, stop["coordinates"], max(departure, now), arrival, now)
    if "traffic" in kinds:
        result["traffic"] = traffic_for_leg(source, stop["coordinates"], departure, now)
    return result
