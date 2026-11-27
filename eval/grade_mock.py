"""Chấm bản chạy mock của COLOR bằng đầu vào chuẩn, không chỉnh file đã chạy."""

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codebase"))

from foodtour import Foodtour
from tools import fixture


def load_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return {row["id"]: row for row in csv.DictReader(stream)}


def main():
    gold = load_rows(ROOT / "eval" / "benchmark.csv")
    actual = load_rows(ROOT / "eval" / "run-mock.csv")
    data = fixture()
    tour = Foodtour(data, weather_for_date=data["weather_by_date"].get, traffic_for_date=data["traffic_by_date"].get)
    groups = {"feasible": [0, 0], "non_itinerary": [0, 0]}
    invalid = 0
    for case_id, case in gold.items():
        row = actual.get(case_id, {})
        try:
            output = json.loads(row.get("output") or "{}")
            if not isinstance(output, dict):
                output = {}
        except json.JSONDecodeError:
            output = {}
        violations = tour.validate(json.loads(case["input_gold"]), output)
        invalid += bool(output.get("itinerary")) and bool(violations)
        reasons = case["expected_reason_any"].split("|") if case["expected_reason_any"] else []
        correct = (
            not row.get("error") and not violations and output["status"] == case["expected"]
            and (not reasons or bool(set(reasons) & set(output["reason_codes"])))
        )
        group = groups["feasible" if case["expected"] == "lich_hop_le" else "non_itinerary"]
        group[0] += int(correct)
        group[1] += 1
        print(f"{case_id}: {'PASS' if correct else 'FAIL'}")
    passed = sum(group[0] for group in groups.values())
    print(f"case_pass_rate: {passed}/{len(gold)}")
    print(f"invalid_published_itinerary_count: {invalid}")
    for name, (count, total) in groups.items():
        print(f"{name}_case_pass_rate: {count}/{total}")
    return 0 if passed / len(gold) >= 0.85 and invalid == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
