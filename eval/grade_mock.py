"""Chấm kết quả COLOR theo benchmark. Mặc định chỉ đọc và chấm run-mock.csv."""

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codebase"))

from foodtour import Foodtour
from tools import fixture


def load_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = {}
        for row in reader:
            case_id = row["id"]
            if case_id in rows:
                raise ValueError(f"Trùng mã {case_id} trong {path.name}.")
            rows[case_id] = row
        return reader.fieldnames, rows


def save_grades(path, fields, rows):
    with NamedTemporaryFile(mode="w", encoding="utf-8-sig", newline="", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows.values())
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, nargs="?", default=ROOT / "eval" / "run-mock.csv")
    parser.add_argument("--write", action="store_true", help="Chỉ điền pass và ghi_chu vào lượt thật run-N.csv.")
    args = parser.parse_args()
    path = args.run.resolve()
    _, gold = load_rows(ROOT / "eval" / "benchmark.csv")
    fields, actual = load_rows(path)
    if args.write and (
        not re.fullmatch(r"run-[1-9]\d*\.csv", path.name) or path.parent != ROOT / "eval"
        or gold.keys() != actual.keys() or not {"pass", "ghi_chu"}.issubset(fields)
        or not any(row.get("model") not in (None, "", "fake", "mock") and int(row["tokens_in"] or 0) > 0 for row in actual.values())
        or any(row["pass"].strip() for row in actual.values())
    ):
        parser.error("--write cần lượt thật chưa chấm, có đúng danh sách ca và có log token thực đo.")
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
        if args.write:
            row["pass"] = str(int(correct))
            if not row["ghi_chu"]:
                row["ghi_chu"] = ", ".join(violations) or ("đạt theo bộ kiểm" if correct else "sai trạng thái hoặc mã lý do")
        print(f"{case_id}: {'PASS' if correct else 'FAIL'}")
    passed = sum(group[0] for group in groups.values())
    print(f"case_pass_rate: {passed}/{len(gold)}")
    print(f"invalid_published_itinerary_count: {invalid}")
    for name, (count, total) in groups.items():
        print(f"{name}_case_pass_rate: {count}/{total}")
    if args.write:
        save_grades(path, fields, actual)
    return 0 if passed / len(gold) >= 0.85 and invalid == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
