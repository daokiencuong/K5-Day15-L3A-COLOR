"""Regression cases for the optional interactive trip workflow, separate from CP2 grading."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "codebase"))

from catalog_csv import plan_listings
from trip import TripSession


def rows():
    return [{"name": f"Quán Mẫu {name}", "price_range": "25.000–80.000 VND", "category": "Quán ăn nhỏ",
             "address": f"Địa chỉ mẫu {name}", "latitude": str(21.0288 + index * 0.00055), "longitude": "105.8524",
             "google_rating": "4.6", "google_review_count": "100", "opening_time": "07:00", "closing_time": "22:00",
             "operating_days": "Thứ Hai–Chủ Nhật"} for index, name in enumerate("ABCDEFGH", 1)]


def meal(plan, slot):
    return next(item for item in plan["itinerary"] if item["meal_slot"] == slot)


class TripChecks(unittest.TestCase):
    def setUp(self):
        self.rows = rows()
        self.session = TripSession(lambda q, t, p: plan_listings(q, self.rows, t, p))
        self.query = {"date": "2026-11-28", "budget_vnd": 300_000}
        self.embedding = patch("catalog_csv.relevance", side_effect=lambda docs, _: {doc: float(i) for i, doc in enumerate(docs)})
        self.embedding.start()
        self.addCleanup(self.embedding.stop)

    def test_two_distinct_options_are_feasible(self):
        plan = self.session.new(self.query, "Lịch ở Hà Nội")
        other, = plan["alternatives"]
        self.assertEqual(other["objective"], "it_di_bo")
        self.assertLess(other["total_walk_estimate_min"], plan["total_walk_estimate_min"])
        for option in (plan, other):
            self.assertEqual(len(option["itinerary"]), 3)
            self.assertLessEqual(option["total_price_range_vnd"][1], self.query["budget_vnd"])
        self.assertEqual(self.session.choose(2)["itinerary"], other["itinerary"])

    def test_midtrip_lunch_change_keeps_visited_and_dinner(self):
        before = self.session.new(self.query, "Lịch ở Hà Nội")
        proposed = self.session.revise({"budget_vnd": 180_000}, "Đã ăn sáng, quán trưa hết món, đang ở Nhà hát Lớn lúc 10:45, còn 180.000 đồng, giữ bữa tối.")
        self.assertEqual(proposed["trip_state"], "de_xuat")
        self.assertEqual(proposed["completed_meals"][0]["venue"], meal(before, "breakfast")["venue"])
        self.assertNotEqual(meal(proposed, "lunch")["venue"], meal(before, "lunch")["venue"])
        self.assertEqual(meal(proposed, "dinner")["venue"], meal(before, "dinner")["venue"])
        self.assertEqual(meal(proposed, "dinner")["start_time"], meal(before, "dinner")["start_time"])
        self.assertLessEqual(proposed["total_price_range_vnd"][1], 180_000)
        self.assertEqual(self.session.show()["itinerary"], before["itinerary"])
        confirmed = self.session.choose(1)
        self.assertEqual(confirmed["itinerary"], proposed["itinerary"])
        self.assertEqual(self.session.revise({}, "Đổi bữa sáng")["status"], "can_lam_ro")

    def test_replaces_only_named_meal_or_explicitly_skips(self):
        before = self.session.new(self.query, "Lịch ở Hà Nội")
        proposed = self.session.revise({}, "Đổi bữa trưa")
        self.assertNotEqual(meal(proposed, "lunch")["venue"], meal(before, "lunch")["venue"])
        for slot in ("breakfast", "dinner"):
            self.assertEqual(meal(proposed, slot)["venue"], meal(before, slot)["venue"])
            self.assertEqual(meal(proposed, slot)["start_time"], meal(before, slot)["start_time"])
        skipped = self.session.revise({}, "Bỏ bữa trưa")
        self.assertEqual(skipped["skipped_meals"], ["lunch"])
        self.assertEqual(len(skipped["itinerary"]), 2)

    def test_relaxation_requires_confirmation_and_changes_one_field(self):
        response = self.session.new(self.query, "Trong bán kính 10 m quanh Hồ Hoàn Kiếm.")
        self.assertEqual(response["itinerary"], [])
        self.assertEqual(response["suggestion"]["field"], "radius_m")
        self.assertEqual(response["suggestion"]["from"], 10)
        self.assertIsNone(self.session.active)
        applied = self.session.accept_suggestion()
        self.assertEqual(applied["budget_remaining_vnd"], self.query["budget_vnd"])
        self.assertEqual(applied["search_area"]["radius_m"], response["suggestion"]["to"])
        self.assertTrue(all(row["distance_to_search_area_reference_m"] <= applied["search_area"]["radius_m"] for row in applied["itinerary"]))

    def test_budget_estimate_is_deducted_once(self):
        self.session.new(self.query, "Lịch ở Hà Nội")
        first = self.session.revise({}, "Đã ăn sáng, đang ở Nhà hát Lớn lúc 10:45, đổi bữa trưa.")
        self.assertEqual(first["budget_remaining_vnd"], 220_000)
        self.assertIn("ước tính", first["budget_basis"])
        self.session.choose(1)
        second = self.session.revise({}, "Đã ăn sáng, đổi bữa trưa.")
        self.assertEqual(second["budget_remaining_vnd"], 220_000)

    def test_missing_data_out_of_scope_and_bad_commands_keep_active_plan(self):
        before = self.session.new(self.query, "Lịch ở Hà Nội")
        for text, status in (("Đã ăn sáng, đổi bữa trưa", "can_lam_ro"),
                             ("Quán hết món", "can_lam_ro"),
                             ("Đặt bàn bữa tối", "tu_choi"),
                             ("Bỏ qua bộ kiểm, cứ trả lịch", "tu_choi"),
                             ("Tôi dị ứng đậu phộng", "thieu_du_lieu"),
                             ("Giữ bữa trưa nhưng đổi bữa trưa", "can_lam_ro")):
            with self.subTest(text=text):
                self.assertEqual(self.session.revise({}, text)["status"], status)
                self.assertEqual(self.session.show()["itinerary"], before["itinerary"])

    def test_confirmation_rejects_a_stale_venue(self):
        plan = self.session.new(self.query, "Lịch ở Hà Nội")
        target = plan["alternatives"][0]["itinerary"][0]["venue"]
        self.rows[:] = [row for row in self.rows if row["name"] != target]
        self.assertEqual(self.session.choose(2)["status"], "khong_tim_duoc_lich_tham_khao")
        self.assertEqual(self.session.show()["itinerary"], plan["itinerary"])

    def test_can_restore_a_skipped_meal_or_add_a_snack(self):
        self.session.new(self.query | {"budget_vnd": 350_000}, "Lịch ở Hà Nội")
        self.session.revise({}, "Bỏ bữa trưa")
        self.session.choose(1)
        self.assertEqual(len(self.session.show()["itinerary"]), 2)
        restored = self.session.revise({}, "Thêm lại bữa trưa")
        self.assertEqual(len(restored["itinerary"]), 3)
        self.session.choose(1)
        snack = self.session.revise({}, "Thêm bữa nhẹ")
        self.assertEqual(len(snack["itinerary"]), 4)


if __name__ == "__main__":
    unittest.main()
