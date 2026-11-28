"""Provider response and missing-data checks for real-catalog backups."""

import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "codebase"))

from conditions import HANOI_TIME, check_conditions


class ConditionChecks(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 28, 17, 15, tzinfo=HANOI_TIME)
        self.source = (21.0243, 105.8576)
        self.stop = {"coordinates": [21.0288, 105.8524], "leg_departure_time": "17:50",
                     "start_time": "18:05", "walk_estimate_min": 15}

    def test_forecast_uses_every_hour_the_leg_crosses(self):
        data = {"hourly": {"time": ["2026-11-28T18:00", "2026-11-28T19:00"],
                           "precipitation_probability": [20, 82]}}
        with patch.dict("os.environ", {"FOODTOUR_WEATHER_ENABLED": "1"}), patch("conditions.get_json", return_value=data):
            result = check_conditions("2026-11-28", self.source, self.stop, ("rain",), self.now)
            self.assertEqual(result["rain"], {"status": "rain_possible", "probability": 82, "source": "Open-Meteo"})
            data["hourly"]["precipitation_probability"][1] = None
            self.assertEqual(check_conditions("2026-11-28", self.source, self.stop, ("rain",), self.now)["rain"],
                             {"status": "unknown"})

    def test_unknown_segments_and_far_future_stay_unknown(self):
        levels = ["low", "unknown"]
        data = {"routes": [{"legs": [{"annotation": {"congestion": levels}}]}]}
        with patch.dict("os.environ", {"MAPBOX_TRAFFIC_TOKEN": "fixture"}), patch("conditions.get_json", return_value=data) as request:
            self.assertEqual(check_conditions("2026-11-29", self.source, self.stop, ("traffic",), self.now)["traffic"],
                             {"status": "unknown"})
            request.assert_not_called()
            self.assertEqual(check_conditions("2026-11-28", self.source, self.stop, ("traffic",), self.now)["traffic"],
                             {"status": "unknown"})
            levels.append("heavy")
            self.assertEqual(check_conditions("2026-11-28", self.source, self.stop, ("traffic",), self.now)["traffic"],
                             {"status": "congested", "source": "Mapbox"})
