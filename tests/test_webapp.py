"""Regression checks for Google sessions using the shared chat store and trip workflow."""

import copy
import csv
import json
import sys
import threading
import unittest
from datetime import date
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "codebase"), str(ROOT / "eval")]

from agent import answer
from catalog_csv import plan_listings
from chat_store import ChatStore, ChatStoreError
from check_trip import rows
from geo import HANOI_WARDS
from webapp import make_handler


REQUEST = "Quán thật: Ngày 28/11/2026, xếp ba bữa ở Hà Nội, đi bộ và ngân sách 350.000 đồng."
PUBLIC_KEY = "sb_publishable_test"
PROJECT_URL = "https://project.supabase.co"


class WebChatChecks(unittest.TestCase):
    def setUp(self):
        owner_a, owner_b = str(uuid4()), str(uuid4())
        self.accounts = {"token-a": owner_a, "renewed-a": owner_a, "token-b": owner_b}
        self.chats = {}
        self.messages = {}
        self.chat_id = str(uuid4())
        self.path = "/" + self.chat_id
        self.patch(patch.dict("os.environ", {"MODEL_PROVIDER": "fake", "FOODTOUR_CSV": ""}))
        self.patch(patch("catalog_csv.relevance", side_effect=lambda documents, _: {
            document: float(index) for index, document in enumerate(documents)
        }))

        def supabase_request(store, path, data=None, **options):
            self.assertEqual((store.url, store.key), (PROJECT_URL, PUBLIC_KEY))
            return self.request_supabase(store.access_token, path, data, options)

        self.patch(patch.object(ChatStore, "request", new=supabase_request))
        self.catalog = rows()

        def planner(query, request, progress):
            return plan_listings(query, self.catalog, request, progress)

        project = ChatStore(PROJECT_URL, PUBLIC_KEY)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(project, answer, planner))
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def patch(self, context):
        context.start()
        self.addCleanup(context.stop)

    def request_supabase(self, token, path, data, options):
        owner = self.accounts.get(token)
        if not owner:
            raise ChatStoreError("Phiên đăng nhập hết hạn.", 401)
        target = urlsplit(path)
        query = {key: values[0] for key, values in parse_qs(target.query).items()}
        if target.path == "/auth/v1/user":
            return {"id": owner}
        if target.path == "/rest/v1/foodtour_chats":
            if data is not None:
                self.assertTrue(options["representation"])
                self.assertEqual(set(data), {"id", "title"})
                if data["id"] in self.chats:
                    raise ChatStoreError("Mã chat đã tồn tại.", 409)
                row = {**data, "user_id": owner, "revision": 0, "trip_state": {}, "updated_at": "2026-11-28T00:00:00Z"}
                self.chats[row["id"]] = row
                self.messages[row["id"]] = []
                return [copy.deepcopy(row)]
            visible = [row for row in self.chats.values() if row["user_id"] == owner]
            if "id" in query:
                visible = [row for row in visible if "eq." + row["id"] == query["id"]]
            else:
                offset = int(query["offset"])
                visible = visible[offset:offset + int(query["limit"])]
            return [{key: copy.deepcopy(row[key]) for key in query["select"].split(",")} for row in visible]
        if target.path == "/rest/v1/foodtour_messages":
            chat_id = query["chat_id"].removeprefix("eq.")
            if self.chats.get(chat_id, {}).get("user_id") != owner:
                return []
            return copy.deepcopy(list(reversed(self.messages[chat_id][-20:])))
        self.assertEqual(target.path, "/rest/v1/rpc/foodtour_save_turn")
        row = self.chats[data["p_chat_id"]]
        if row["user_id"] != owner or row["revision"] != data["p_revision"]:
            raise ChatStoreError("Chat đã thay đổi.", 409)
        self.messages[row["id"]].extend([
            {"role": "user", "content": data["p_user"]},
            {"role": "assistant", "content": data["p_assistant"]},
        ])
        row["revision"] += 1
        row["trip_state"] = copy.deepcopy(data["p_state"])
        return row["revision"]

    def call(self, method="GET", path="", body=None, token="token-a", base="/api/chats"):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        headers = {"Authorization": "Bearer " + token} if token else {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        try:
            connection.request(method, base + path, json.dumps(body) if body is not None else None, headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def create(self, request=REQUEST):
        return self.call("POST", body={"id": self.chat_id, "request": request, "user_id": self.accounts["token-b"]})

    def turn(self, revision, request, token="token-a"):
        return self.call("POST", self.path + "/turns", {"revision": revision, "request": request}, token)

    def test_reopen_real_trip_and_confirm_revision(self):
        status, result = self.create()
        self.assertEqual(status, 201, result)
        original = result["chat"]
        self.assertEqual(original["active"]["status"], "lich_tham_khao")
        self.assertTrue(all(len(meal["coordinates"]) == 2 for meal in original["active"]["itinerary"]))
        self.assertEqual(self.call(path=self.path, token="renewed-a")[1]["chat"], original)
        status, result = self.turn(1, "Đổi bữa trưa", "renewed-a")
        self.assertEqual(status, 200, result)
        preview = result["chat"]
        self.assertEqual(preview["active"], original["active"])
        proposed = preview["options"][0]["plan"]["itinerary"]
        self.assertNotEqual(proposed, original["active"]["itinerary"])
        self.assertEqual(self.call(path=self.path)[1]["chat"], preview)
        self.assertEqual(self.turn(1, "Chọn lịch 1")[0], 409)
        status, result = self.turn(2, "Chọn lịch 1")
        self.assertEqual(status, 200, result)
        saved = self.call(path=self.path)[1]["chat"]
        self.assertEqual((saved["revision"], saved["active"]["itinerary"], saved["options"]), (3, proposed, []))
        self.assertEqual([row["role"] for row in saved["messages"]], ["user", "assistant"] * 3)

    def test_choosing_second_option_confirms_which_itinerary_is_active(self):
        status, result = self.create()
        self.assertEqual(status, 201, result)
        original = result["chat"]
        option = next(item["plan"] for item in original["options"] if item["number"] == 2)
        self.assertNotIn("CSV", original["active"]["message"])
        status, result = self.turn(1, "Chọn lịch 2")
        self.assertEqual(status, 200, result)
        saved = result["chat"]
        response = json.loads(saved["messages"][-1]["content"])
        self.assertEqual(response["selected_option"], 2)
        self.assertEqual(response["message"], "Đã áp dụng phương án 2. Đây là lịch bạn đang dùng.")
        self.assertEqual(saved["active"]["itinerary"], option["itinerary"])

    def test_other_account_cannot_read_or_change_chat(self):
        self.assertEqual(self.create()[0], 201)
        self.assertEqual(self.call(token="token-b")[1]["chats"], [])
        self.assertEqual(self.call(path=self.path, token="token-b")[0], 404)
        self.assertEqual(self.turn(1, "Đổi bữa trưa", "token-b")[0], 404)
        self.assertEqual(self.call(token="expired")[0], 401)
        self.assertEqual(self.call(token=None)[0], 401)

    def test_replan_pins_named_venue_across_turns_and_reopens(self):
        original = self.create()[1]["chat"]["active"]
        before = {meal["meal_slot"]: meal for meal in original["itinerary"]}
        venue = before["dinner"]["venue"]
        status, result = self.turn(1, f"Đã ăn sáng. Tôi muốn đổi sang lịch khác nhưng vẫn giữ {venue}.")
        self.assertEqual(status, 200, result)
        asked = result["chat"]
        self.assertEqual(json.loads(asked["messages"][-1]["content"])["status"], "can_lam_ro")
        self.assertEqual(asked["active"], original)
        self.assertEqual(self.call(path=self.path)[1]["chat"], asked)
        status, result = self.turn(2, "Đang ở Nhà hát Lớn lúc 12:05, còn 200.000 đồng.")
        self.assertEqual(status, 200, result)
        preview = result["chat"]
        self.assertEqual(preview["active"], original)
        self.assertTrue(preview["options"], preview["messages"][-1]["content"])
        proposed = preview["options"][0]["plan"]
        after = {meal["meal_slot"]: meal for meal in proposed["itinerary"]}
        self.assertEqual(proposed["completed_meals"][0]["venue"], before["breakfast"]["venue"])
        self.assertNotEqual(after["lunch"]["venue"], before["lunch"]["venue"])
        self.assertEqual(after["dinner"]["venue"], venue)
        self.assertEqual(after["dinner"]["address"], before["dinner"]["address"])
        self.assertEqual(proposed["budget_remaining_vnd"], 200_000)
        self.assertEqual(self.call(path=self.path)[1]["chat"], preview)
        self.assertEqual(self.turn(3, "Chọn lịch 1")[1]["chat"]["active"]["itinerary"], proposed["itinerary"])

    def test_cancelling_active_trip_requires_confirmation_and_preserves_history(self):
        original = self.create()[1]["chat"]
        requested = self.turn(1, "Hủy lịch đang dùng")[1]["chat"]
        self.assertTrue(requested["cancel_pending"])
        self.assertEqual(requested["active"], original["active"])
        self.assertEqual(self.call(path=self.path)[1]["chat"], requested)
        kept = self.turn(2, "Không hủy lịch")[1]["chat"]
        self.assertFalse(kept["cancel_pending"])
        self.assertEqual(kept["active"], original["active"])
        self.assertEqual(self.turn(3, "Hủy lịch")[0], 200)
        cancelled = self.turn(4, "Xác nhận hủy lịch")[1]["chat"]
        self.assertIsNone(cancelled["active"])
        self.assertFalse(cancelled["cancel_pending"])
        self.assertEqual(cancelled["options"], [])
        self.assertEqual(len(cancelled["messages"]), 10)
        self.assertEqual(self.call(path=self.path)[1]["chat"], cancelled)
        self.assertIsNone(self.turn(5, "Chọn lịch 1")[1]["chat"]["active"])
        self.assertIsNotNone(self.turn(6, REQUEST)[1]["chat"]["active"])

    def test_cancelled_sample_does_not_reappear_from_history(self):
        sample = "Lập lịch ăn ngày 28/11/2026, ngân sách 200k, đi bộ và ăn phở bò."
        self.assertEqual(self.create(sample)[1]["chat"]["active"]["status"], "lich_hop_le")
        self.assertEqual(self.turn(1, "Hủy lịch")[0], 200)
        self.assertEqual(self.turn(2, "Xác nhận hủy lịch")[0], 200)
        reopened = self.call(path=self.path)[1]["chat"]
        self.assertIsNone(reopened["active"])
        self.assertIn("da_huy_lich", reopened["messages"][-1]["content"])

    def test_appointment_at_current_venue_is_previewed_and_applied(self):
        original = self.create()[1]["chat"]["active"]
        with patch("agent.call_model", side_effect=AssertionError("A specified stop and hour need no extraction call")):
            _, result = self.turn(1, "Tối 5h tôi ăn ở chỗ này được không?")
        record = result["chat"]
        self.assertEqual(record["active"], original)
        self.assertIn("lúc 17:00", json.loads(record["messages"][-1]["content"])["message"])
        _, result = self.turn(2, "Đổi bữa tối sang 5h15")
        record = result["chat"]
        self.assertTrue(record["options"], record["messages"][-1])
        proposed = record["options"][0]["plan"]["itinerary"]
        self.assertEqual((proposed[-1]["venue"], proposed[-1]["start_time"]), (original["itinerary"][-1]["venue"], "17:15"))
        self.assertEqual(proposed[:-1], original["itinerary"][:-1])
        self.assertEqual(self.call(path=self.path)[1]["chat"], record)
        self.assertEqual(self.turn(3, "Chọn lịch 1")[1]["chat"]["active"]["itinerary"], proposed)

    def test_appointment_after_closing_proposes_a_checked_hour_at_same_venue(self):
        for row in self.catalog:
            row["closing_time"] = "18:00"
        original = self.create()[1]["chat"]["active"]
        venue = original["itinerary"][-1]["venue"]
        _, result = self.turn(1, f"Bữa tối lúc 17:45 ăn ở {venue} được không?")
        record = result["chat"]
        self.assertEqual(record["active"], original)
        self.assertIn("Không xếp được bữa tối lúc 17:45", json.loads(record["messages"][-1]["content"])["message"])
        fallback = record["options"][0]["plan"]["itinerary"][-1]
        self.assertEqual(fallback["venue"], venue)
        self.assertLessEqual(fallback["end_time"], "18:00")

    def test_appointment_checks_current_position_and_budget(self):
        original = self.create()[1]["chat"]["active"]
        progress = "Đã ăn sáng, đã ăn trưa, đang ở Nhà hát Lớn lúc 16:59."
        _, result = self.turn(1, progress + " Tối 5h ăn ở chỗ này được không?")
        record = result["chat"]
        self.assertEqual(record["active"], original)
        proposal = record["options"][0]["plan"]
        self.assertGreater(proposal["itinerary"][-1]["start_time"], "17:00")
        self.assertEqual(proposal["itinerary"][-1]["venue"], original["itinerary"][-1]["venue"])
        self.assertEqual(len(proposal["completed_meals"]), 2)
        _, result = self.turn(2, progress + " Còn 50.000 đồng. Tối 6h ăn ở chỗ này được không?")
        record = result["chat"]
        self.assertEqual(record["active"], original)
        self.assertEqual(json.loads(record["messages"][-1]["content"])["status"], "khong_tim_duoc_lich_tham_khao")
        self.assertEqual(record["options"], [])

    def test_appointment_clarifies_ambiguous_or_invalid_hours_and_unknown_venue(self):
        original = self.create()[1]["chat"]["active"]
        for revision, request in enumerate((
            "Bữa tối lúc 25:10",
            "Tối 5h hay 6h tối",
            "Tối 5h ăn ở Quán Khác được không?",
        ), start=1):
            with self.subTest(request=request):
                _, result = self.turn(revision, request)
                record = result["chat"]
                self.assertEqual(record["active"], original)
                self.assertEqual(json.loads(record["messages"][-1]["content"])["status"], "can_lam_ro")
        _, result = self.turn(4, "Tối 5h xem bóng đá ở đâu?")
        self.assertEqual(json.loads(result["chat"]["messages"][-1]["content"])["status"], "tu_choi")

    def test_named_bun_bo_at_five_replaces_dinner_only_after_confirmation(self):
        original = self.create()[1]["chat"]["active"]
        self.catalog.append({**self.catalog[0], "name": "Bún Bò Huế", "address": "10 Phố Mẫu", "opening_time": "17:00"})
        utterance = "Lúc 5h chiều thì tao muốn ăn ở quán bún bò Huế này tao đưa có được không?"
        with patch("agent.call_model", side_effect=AssertionError("Explicit request needs no extraction")):
            record = self.turn(1, utterance)[1]["chat"]
        self.assertEqual(record["active"], original)
        self.assertTrue(record["options"], record["messages"][-1]["content"])
        plan = record["options"][0]["plan"]
        stop = plan["itinerary"][-1]
        self.assertEqual((stop["venue"], stop["address"], stop["start_time"]), ("Bún Bò Huế", "10 Phố Mẫu", "17:00"))
        self.assertEqual(plan["itinerary"][:-1], original["itinerary"][:-1])
        self.assertEqual(self.turn(2, "Chọn lịch 1")[1]["chat"]["active"]["itinerary"], plan["itinerary"])

    def test_named_appointment_asks_for_branch_and_can_read_full_google_maps_link(self):
        self.create()
        self.catalog.extend({**row, "name": "Bún Bò Huế"} for row in self.catalog[:2])
        record = self.turn(1, "5h chiều ăn ở Bún Bò Huế được không?")[1]["chat"]
        message = json.loads(record["messages"][-1]["content"])["message"]
        self.assertIn("nhiều quán trùng tên", message)
        link = "https://www.google.com/maps/search/?api=1&query=Bun+Bo+Hue%2CDia+chi+mau+A"
        record = self.turn(2, f"5h chiều ăn ở quán này {link} được không?")[1]["chat"]
        self.assertTrue(record["options"], record["messages"][-1]["content"])
        self.assertEqual(record["options"][0]["plan"]["itinerary"][-1]["address"], self.catalog[0]["address"])
        record = self.turn(3, "5h chiều ăn ở quán này https://maps.app.goo.gl/example được không?")[1]["chat"]
        self.assertIn("Link rút gọn", json.loads(record["messages"][-1]["content"])["message"])

    def test_fixed_appointment_allows_named_meal_to_change_but_never_moves_anchor(self):
        original = self.create()[1]["chat"]["active"]
        self.catalog.append({**self.catalog[0], "name": "Bún Bò Huế", "address": "10 Phố Mẫu", "opening_time": "17:00"})
        record = self.turn(1, "17:00 phải có mặt ở Bún Bò Huế, đổi bữa trưa cũng được.")[1]["chat"]
        self.assertTrue(record["options"], record["messages"][-1]["content"])
        changed = record["options"][0]["plan"]["itinerary"]
        self.assertEqual(changed[-1]["start_time"], "17:00")
        self.assertEqual(changed[-1]["venue"], "Bún Bò Huế")
        self.assertEqual(changed[0], original["itinerary"][0])
        self.assertNotEqual(changed[1]["venue"], original["itinerary"][1]["venue"])
        record = self.turn(2, "20:50 phải có mặt ở Bún Bò Huế, đổi bữa trưa cũng được.")[1]["chat"]
        self.assertEqual(record["active"], original)
        self.assertEqual(record["options"], [])
        self.turn(3, "17:00 phải có mặt ở Bún Bò Huế, đổi bữa trưa cũng được.")
        confirmed = self.turn(4, "Chọn lịch 1")[1]["chat"]["active"]
        record = self.turn(5, "Xếp lại phần còn lại. Đang ở Hồ Hoàn Kiếm lúc 07:00.")[1]["chat"]
        self.assertTrue(record["options"], record["messages"][-1]["content"])
        dinner = record["options"][0]["plan"]["itinerary"][-1]
        self.assertEqual((dinner["venue"], dinner["start_time"]),
                         (confirmed["itinerary"][-1]["venue"], confirmed["itinerary"][-1]["start_time"]))

    def test_delay_asks_for_context_then_rechecks_remaining_meals(self):
        original = self.create()[1]["chat"]["active"]
        record = self.turn(1, "Đã ăn sáng, đã ăn trưa. Tao tới trễ 30 phút.")[1]["chat"]
        self.assertEqual(json.loads(record["messages"][-1]["content"])["status"], "can_lam_ro")
        record = self.turn(2, "Đang ở Nhà hát Lớn lúc 16:45.")[1]["chat"]
        self.assertEqual(record["active"], original)
        self.assertTrue(record["options"], record["messages"][-1]["content"])
        plan = record["options"][0]["plan"]
        self.assertEqual(plan["delay"], {"minutes": 30, "restart_time": "17:15"})
        self.assertEqual(len(plan["completed_meals"]), 2)
        self.assertGreater(plan["itinerary"][0]["start_time"], "17:15")
        self.assertEqual(plan["itinerary"][0]["venue"], original["itinerary"][-1]["venue"])

    def test_backup_reports_provider_results_and_selects_shorter_walk(self):
        original = self.create()[1]["chat"]["active"]
        with patch("webapp.tra_dieu_kien_chang", return_value={
            "rain": {"status": "rain_possible", "probability": 80, "source": "Open-Meteo"},
            "traffic": {"status": "congested", "source": "Mapbox"},
        }) as source:
            record = self.turn(1, "Phương án dự phòng nếu mưa hoặc tắc đường")[1]["chat"]
        source.assert_called_once()
        self.assertEqual(record["active"], original)
        plan = record["options"][0]["plan"]
        self.assertIn("80%", plan["message"])
        self.assertIn("Mapbox", plan["message"])
        self.assertLess(plan["backup"]["walk_min"], plan["backup"]["previous_walk_min"])
        self.assertEqual(self.turn(2, "Chọn lịch 1")[1]["chat"]["active"]["itinerary"], plan["itinerary"])
        with patch("webapp.tra_dieu_kien_chang", return_value={"rain": {"status": "unknown"}}):
            record = self.turn(3, "Nếu mưa thì cho phương án gần hơn.")[1]["chat"]
        result = json.loads(record["messages"][-1]["content"])
        self.assertEqual(result["status"], "khong_co_tuyen_ngan_hon")
        self.assertIn("Chưa có dự báo", result["message"])

    def test_backup_without_provider_clearly_labels_the_estimate(self):
        self.create()
        with patch("webapp.tra_dieu_kien_chang", return_value={
            "rain": {"status": "unknown"}, "traffic": {"status": "unknown"},
        }):
            record = self.turn(1, "Nếu mưa hoặc đường tắc thì cho tao phương án gần hơn.")[1]["chat"]
        self.assertTrue(record["options"], record["messages"][-1]["content"])
        plan = record["options"][0]["plan"]
        self.assertIn("Chưa có dự báo mưa", plan["message"])
        self.assertIn("Chưa có dữ liệu ùn tắc", plan["message"])
        self.assertEqual(plan["condition_check"]["traffic"]["status"], "unknown")

    def test_web_defaults_are_visible_and_can_be_changed(self):
        with patch("webapp.has_catalog", return_value=True):
            status, result = self.create("Tạo cho tôi một lịch trình foodtour")
            self.assertEqual(status, 201, result)
            chat = result["chat"]
            self.assertEqual(chat["active"]["status"], "lich_tham_khao")
            self.assertEqual(chat["active"]["budget_remaining_vnd"], 500_000)
            notice = json.loads(chat["messages"][-1]["content"])["assumption_notice"]
            self.assertIn("ngày hôm nay", notice)
            self.assertIn("500.000 đồng", notice)
            with patch("agent.call_model", side_effect=AssertionError("Lệnh đổi ngân sách rõ ràng không cần gọi model")):
                changed = self.turn(1, "Ngân sách 300.000 đồng")[1]["chat"]
            self.assertEqual(changed["active"]["budget_remaining_vnd"], 500_000)
            self.assertEqual(changed["options"][0]["plan"]["budget_remaining_vnd"], 300_000)
            selected = self.turn(2, "Chọn lịch 1")[1]["chat"]
            self.assertEqual(selected["active"]["budget_remaining_vnd"], 300_000)
            with patch("agent.call_model", side_effect=AssertionError("Lệnh đổi ngày rõ ràng không cần gọi model")):
                moved = self.turn(3, "Đổi ngày sang 31/12/2026")[1]["chat"]
            self.assertEqual(moved["options"][0]["plan"]["trip_date"], "2026-12-31")

    def test_web_only_defaults_the_unspecified_field(self):
        with patch("webapp.has_catalog", return_value=True):
            status, result = self.create("Xếp lịch foodtour ở Hà Nội ngày 31/12/2026.")
        self.assertEqual(status, 201, result)
        chat = result["chat"]
        self.assertEqual(chat["active"]["trip_date"], "2026-12-31")
        notice = json.loads(chat["messages"][-1]["content"])["assumption_notice"]
        self.assertNotIn("ngày hôm nay", notice)
        self.assertIn("500.000 đồng", notice)

    def test_relative_date_and_per_meal_cap_keep_separate_defaults(self):
        extracted = {"date": "2020-01-01", "budget_vnd": 100000, "max_item_price_vnd": 100000}
        with (patch("webapp.has_catalog", return_value=True), patch("agent.hanoi_today", return_value=date(2026, 12, 31)),
              patch("agent.call_model", return_value={"text": json.dumps(extracted)})):
            status, result = self.create("Xếp lịch foodtour ngày mai, mỗi bữa tối đa 100.000 đồng.")
            self.assertEqual(status, 201, result)
            chat = result["chat"]
            self.assertEqual(chat["active"]["trip_date"], "2027-01-01")
            self.assertEqual(chat["active"]["budget_remaining_vnd"], 500_000)
            self.assertTrue(all(meal["price_range_vnd"][1] <= 100_000 for meal in chat["active"]["itinerary"]))
            notice = json.loads(chat["messages"][-1]["content"])["assumption_notice"]
            self.assertNotIn("ngày hôm nay", notice)

    def test_invalid_date_does_not_discard_pending_option(self):
        self.assertEqual(self.create()[0], 201)
        status, proposed = self.turn(1, "Ngân sách 0,3 triệu")
        self.assertEqual(status, 200, proposed)
        self.assertEqual(proposed["chat"]["options"][0]["plan"]["budget_remaining_vnd"], 300_000)
        status, invalid = self.turn(2, "Đổi ngày sang 31/02/2027")
        self.assertEqual(status, 200, invalid)
        self.assertEqual(json.loads(invalid["chat"]["messages"][-1]["content"])["status"], "can_lam_ro")
        self.assertEqual(invalid["chat"]["options"], proposed["chat"]["options"])
        status, invalid_budget = self.turn(3, "Ngân sách 0 đồng")
        self.assertEqual(status, 200, invalid_budget)
        self.assertEqual(json.loads(invalid_budget["chat"]["messages"][-1]["content"])["status"], "can_lam_ro")
        self.assertEqual(invalid_budget["chat"]["options"], proposed["chat"]["options"])
        status, chosen = self.turn(4, "Chọn lịch 1")
        self.assertEqual(status, 200, chosen)
        self.assertEqual(chosen["chat"]["active"]["budget_remaining_vnd"], 300_000)

    def test_turn_response_does_not_read_history_after_commit(self):
        self.assertEqual(self.create()[0], 201)
        original = self.request_supabase

        def fail_after_commit(token, path, data, options):
            if path.startswith("/rest/v1/foodtour_messages?") and self.chats[self.chat_id]["revision"] == 2:
                raise ChatStoreError("Không tải được lịch sử.", 503)
            return original(token, path, data, options)

        with patch.object(self, "request_supabase", side_effect=fail_after_commit):
            status, result = self.turn(1, "Xem lịch")
        self.assertEqual(status, 200, result)
        self.assertEqual(result["chat"]["revision"], 2)
        self.assertEqual(len(result["chat"]["messages"]), 4)

    def test_open_chat_rereads_when_turn_is_saved_while_reading_history(self):
        self.assertEqual(self.create()[0], 201)
        original = self.request_supabase

        def concurrent_turn(token, path, data, options):
            if path.startswith("/rest/v1/foodtour_messages?") and self.chats[self.chat_id]["revision"] == 1:
                self.chats[self.chat_id]["revision"] = 2
                self.messages[self.chat_id] += [{"role": "user", "content": "Xem lịch"},
                                               {"role": "assistant", "content": "Lịch đã cập nhật"}]
            return original(token, path, data, options)

        with patch.object(self, "request_supabase", side_effect=concurrent_turn):
            status, result = self.call(path=self.path)
        self.assertEqual(status, 200, result)
        self.assertEqual(result["chat"]["revision"], 2)
        self.assertEqual(result["chat"]["messages"][-1]["content"], "Lịch đã cập nhật")

    def test_agent_ignores_reservation_invented_by_model(self):
        extracted = {"date": "2026-11-28", "budget_vnd": 350000, "intent": "reserve_table"}
        with patch("agent.call_model", return_value={"text": json.dumps(extracted)}) as model:
            status, result = self.create("Quán thật: Xếp ba bữa ăn ở Hà Nội, không cần đặt bàn.")
            self.assertEqual(status, 201, result)
            self.assertEqual(result["chat"]["active"]["status"], "lich_tham_khao")
            model.reset_mock()
            status, result = self.turn(1, "Đổi lịch: Giữ bàn giúp mình ở quán tối.")
            self.assertEqual(status, 200, result)
            self.assertEqual(json.loads(result["chat"]["messages"][-1]["content"])["status"], "tu_choi")
            model.assert_not_called()

    def test_agent_recovers_literal_budget_and_travel_limits(self):
        extracted = {"date": "2026-11-30", "budget_vnd": 900000, "travel_mode": "walk", "max_travel_leg_min": 30,
                     "start_time": "sáng", "end_time": "tối"}
        text = ("Ngày 29/11/2026 mình đi xe máy, trưa ăn cơm chay, tối ăn miến chay và xếp đủ ba bữa ở Hà Nội. "
                "Ngân sách 250.000 đồng, mỗi chặng tối đa 12 phút.")
        extracted["required_items"] = ["COM", "MIE"]
        with patch("agent.call_model", return_value={"text": json.dumps(extracted)}):
            result = json.loads(answer(text)["output"])
        self.assertEqual(result["status"], "khong_kha_thi")
        self.assertIn("di_chuyen", result["reason_codes"])

    def test_agent_keeps_three_meals_when_model_invents_a_snack(self):
        extracted = {"date": "2026-11-28", "budget_vnd": 350000, "snack": "required"}
        with patch("agent.call_model", return_value={"text": json.dumps(extracted)}):
            result = json.loads(answer("Xếp ba bữa ở Hà Nội ngày 28/11/2026 trong 350.000 đồng.")["output"])
        self.assertEqual(result["status"], "lich_hop_le")
        self.assertEqual([meal["meal_slot"] for meal in result["itinerary"]], ["breakfast", "lunch", "dinner"])

    def test_venue_area_filters_all_options_and_survives_reopening(self):
        for venue in self.catalog[:4]:
            venue["address"] += ", Cầu Giấy, Hà Nội"
        for venue in self.catalog[4:]:
            venue["address"] = "2 P. Cầu Giấy, Láng, Hà Nội"

        request = "Quán thật: Lên lịch ăn ba bữa khu vực Cầu Giấy, ngày 28/11/2026, ngân sách 350.000 đồng."
        status, result = self.create(request)
        self.assertEqual(status, 201, result)
        original = result["chat"]
        self.assertEqual(original["active"]["search_area"]["venue_area"], "Cầu Giấy")
        self.assertTrue(original["options"])
        self.assertEqual(self.call(path=self.path)[1]["chat"], original)

        status, result = self.turn(1, "Đổi bữa trưa")
        self.assertEqual(status, 200, result)
        self.assertTrue(result["chat"]["options"])
        plans = [original["active"], *(option["plan"] for option in original["options"] + result["chat"]["options"])]
        for plan in plans:
            with self.subTest(plan=plan["objective"]):
                self.assertEqual(len(plan["itinerary"]), 3)
                self.assertTrue(all(leg["address"].endswith(", Cầu Giấy, Hà Nội") for leg in plan["itinerary"]))

    def test_full_request_in_existing_chat_uses_csv_and_confirms_replacement(self):
        for venue in self.catalog[:4]:
            venue["address"] += ", Hà Đông, Hà Nội"
        for venue in self.catalog[4:]:
            venue["ward"] = "Giảng Võ"
        with patch("webapp.has_catalog", return_value=True):
            status, result = self.create(
                "Lập lịch ăn khu vực Hà Đông ngày 28/11/2026, ngân sách 400k, đi bộ."
            )
        self.assertEqual(status, 201, result)
        original = result["chat"]["active"]
        self.assertEqual(original["search_area"]["venue_area"], "Hà Đông")

        with patch("agent.call_model", return_value={"text": json.dumps({
            "date": "2026-11-28", "venue_area": "Phú Diễn", "budget_vnd": 200_000,
        })}):
            status, result = self.turn(1, "Lập lịch ăn ở Phú Diễn ngày 28/11/2026, ngân sách 200k, đi bộ.")
        self.assertEqual(status, 200, result)
        unavailable = result["chat"]
        reply = json.loads(unavailable["messages"][-1]["content"])
        self.assertEqual(reply["status"], "thieu_du_lieu")
        self.assertEqual(reply["search_area"]["venue_area"], "Phường Phú Diễn")
        self.assertEqual(unavailable["active"], original)
        self.assertEqual(unavailable["options"], [])

        with patch("agent.call_model", return_value={"text": json.dumps({
            "date": "2026-11-28", "venue_area": "Giảng Võ", "budget_vnd": 300_000,
        })}):
            status, result = self.turn(2, "Lập lịch ăn ở Giảng Võ ngày 28/11/2026, ngân sách 300k, đi bộ.")
        self.assertEqual(status, 200, result)
        proposal = result["chat"]
        self.assertEqual(proposal["active"], original)
        self.assertEqual(proposal["options"][0]["plan"]["search_area"]["venue_area"], "Phường Giảng Võ")
        self.assertEqual(self.call(path=self.path)[1]["chat"], proposal)

        status, result = self.turn(3, "Chọn lịch 1")
        self.assertEqual(status, 200, result)
        confirmed = self.call(path=self.path)[1]["chat"]
        self.assertEqual(confirmed["active"]["search_area"]["venue_area"], "Phường Giảng Võ")
        self.assertEqual(confirmed["active"]["itinerary"], proposal["options"][0]["plan"]["itinerary"])
        self.assertEqual(confirmed["active"]["budget_remaining_vnd"], 300_000)

    def test_unknown_venue_area_reports_missing_data(self):
        status, result = self.create("Quán thật: Lên lịch ăn ba bữa khu vực Cầu Giấy, ngày 28/11/2026, ngân sách 350.000 đồng.")
        self.assertEqual(status, 201, result)
        self.assertIsNone(result["chat"]["active"])
        response = json.loads(result["chat"]["messages"][-1]["content"])
        self.assertEqual(response["status"], "thieu_du_lieu")
        self.assertEqual(response["itinerary"], [])

    def test_can_create_itinerary_in_each_hanoi_ward(self):
        self.assertEqual(len(set(HANOI_WARDS)), 51)
        sample = rows()
        for ward in HANOI_WARDS:
            with self.subTest(ward=ward):
                self.chat_id = str(uuid4())
                candidates = [
                    {**venue, "ward": ward, "latitude": "21.1", "longitude": "105.50"}
                    for venue in sample[:3]
                ]
                self.catalog = candidates + sample[3:]
                request = (
                    f"Quán thật: Lên lịch ăn ba bữa ở phường {ward}, "
                    "ngày 28/11/2026, ngân sách 350.000 đồng."
                )
                status, response = self.create(request)
                self.assertEqual(status, 201, response)
                plan = response["chat"]["active"]
                self.assertIsNotNone(plan, response["chat"]["messages"][-1]["content"])
                self.assertEqual(plan["search_area"], {"kind": "ward", "venue_area": f"Phường {ward}"})
                self.assertEqual({meal["venue"] for meal in plan["itinerary"]}, {row["name"] for row in candidates})
                self.assertTrue(plan["start_point"].endswith(ward))

    def test_ward_requires_verified_data_for_ambiguous_legacy_addresses(self):
        for venue in self.catalog:
            venue["address"] += ", Cầu Giấy, Hà Nội"
        status, response = self.create(
            "Quán thật: Lên lịch ăn ba bữa ở phường Cầu Giấy, ngày 28/11/2026, ngân sách 350.000 đồng."
        )
        self.assertEqual(status, 201, response)
        self.assertIsNone(response["chat"]["active"])
        result = json.loads(response["chat"]["messages"][-1]["content"])
        self.assertEqual(result["search_area"]["venue_area"], "Phường Cầu Giấy")
        self.assertEqual(result["status"], "thieu_du_lieu")
        self.assertEqual(result["itinerary"], [])

    def test_model_default_radius_does_not_override_ward_request(self):
        for venue in self.catalog:
            venue["address"] += ", Cửa Nam, Hà Nội"
        model_result = {"date": "2026-11-28", "budget_vnd": 350_000, "venue_area": "Cửa Nam", "radius_m": 0}
        self.patch(patch("agent.call_model", return_value={"text": json.dumps(model_result)}))
        request = "Quán thật: Lên lịch ăn ba bữa ở phường Cửa Nam, ngày 28/11/2026, ngân sách 350.000 đồng."
        status, response = self.create(request)
        self.assertEqual(status, 201, response)
        self.assertEqual(response["chat"]["active"]["search_area"]["venue_area"], "Phường Cửa Nam")

        self.chat_id = str(uuid4())
        status, response = self.create(request + " Bán kính 0 m.")
        self.assertEqual(status, 201, response)
        result = json.loads(response["chat"]["messages"][-1]["content"])
        self.assertEqual(result["status"], "can_lam_ro")

    def test_creation_retry_and_sample_plan_persistence(self):
        sample = "Lập lịch ăn ngày 28/11/2026, ngân sách 200k, đi bộ và ăn phở bò."
        status, result = self.create(sample)
        self.assertEqual(status, 201, result)
        original = result["chat"]
        self.assertEqual(original["active"]["status"], "lich_hop_le")
        self.assertEqual(self.create(sample), (200, result))
        for revision in range(1, 12):
            self.assertEqual(self.turn(revision, "Kể cho tôi chuyện cổ tích")[0], 200)
        reopened = self.call(path=self.path)[1]["chat"]
        self.assertEqual(reopened["active"], original["active"])
        self.assertNotEqual(reopened["messages"], original["messages"])

    def test_config_contains_only_public_connection_settings(self):
        self.assertEqual(self.call(base="/api/config"), (200, {
            "url": PROJECT_URL, "publishableKey": PUBLIC_KEY, "hasCatalog": False,
        }))

    def test_nearby_search_filters_radius_and_keyword_without_login(self):
        url = "/api/venues/nearby"
        close = {**self.catalog[0], "name": "Bún chả gần", "google_rating": "", "opening_time": ""}
        far = {**close, "name": "Bún chả xa", "latitude": "21.06"}
        with TemporaryDirectory() as folder:
            catalog = Path(folder) / "restaurants.csv"
            with catalog.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=close.keys())
                writer.writeheader()
                writer.writerows([far, close, close, self.catalog[1]])
            with patch.dict("os.environ", {"FOODTOUR_CSV": str(catalog)}):
                body = {"origin": "Ho Guom", "radius_m": 1000, "keyword": "bun ch"}
                status, result = self.call("POST", body=body, token=None, base=url)
                self.assertEqual(status, 200, result)
                self.assertEqual(result["total"], 1)
                venue, = result["venues"]
                self.assertEqual(venue["name"], close["name"])
                self.assertLessEqual(venue["distance_m"], body["radius_m"])
                self.assertEqual(venue["coordinates"], [float(close["latitude"]), float(close["longitude"])])
                self.assertIsNone(venue["rating"])
                self.assertIsNone(venue["hours"])
                status, result = self.call("POST", body={**body, "origin": venue["coordinates"]}, token=None, base=url)
                self.assertEqual((status, result["venues"][0]["distance_m"]), (200, 0))
                self.assertEqual(self.call("POST", body={**body, "origin": "Điểm không rõ"}, token=None, base=url)[0], 400)

    def test_nearby_search_reports_invalid_radius_or_missing_catalog(self):
        url = "/api/venues/nearby"
        self.assertEqual(self.call("POST", body={"radius_m": 15000}, token=None, base=url)[0], 400)
        self.assertEqual(self.call("POST", body={"origin": [0, 0]}, token=None, base=url)[0], 400)
        self.assertEqual(self.call("POST", body={}, token=None, base=url)[0], 503)

    def test_area_filters_distinguish_legacy_district_and_current_ward(self):
        status, areas = self.call(token=None, base="/api/venues/areas")
        self.assertEqual(status, 200)
        self.assertEqual((len(areas["districts"]), len(areas["wards"])), (30, 51))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "places.csv"
            data = [
                {**self.catalog[0], "name": "Phở mẫu", "address": "10 Phố Mẫu, Quận Cầu Giấy, Hà Nội"},
                {**self.catalog[1], "name": "Cơm tấm mẫu", "address": "20 Phố Mẫu, Phường Lĩnh Nam, Hà Nội"},
                {**self.catalog[2], "name": "Quán khác", "address": "30 Phố Mẫu, Phường Cầu Giấy, Hà Nội"},
            ]
            with path.open("w", encoding="utf-8", newline="") as streamline:
                writer = csv.DictWriter(streamline, fieldnames=data[0].keys())
                writer.writeheader()
                writer.writerows(data)
            with patch.dict("os.environ", {"FOODTOUR_CSV": str(path)}):
                result = self.call("POST", body={"mode": "area", "district": "Quận Cầu Giấy"},
                                   token=None, base="/api/venues/nearby")[1]
                self.assertEqual([(v["name"], v["distance_m"]) for v in result["venues"]], [("Phở mẫu", None)])
                response = self.create("phở cầu giấy")[1]["chat"]
                self.assertEqual(json.loads(response["messages"][-1]["content"])["status"], "da_tim_quan")
                response = self.turn(1, "cơm tấm linh nam")[1]["chat"]
                self.assertIn("Cơm tấm mẫu", json.loads(response["messages"][-1]["content"])["message"])
                for venue in self.catalog:
                    venue["address"] += ", Phường Lĩnh Nam, Hà Nội"
                response = self.turn(2, "lên lịch")[1]["chat"]
                self.assertEqual(response["active"]["search_area"]["venue_area"], "Phường Lĩnh Nam")
                found = json.loads(self.turn(3, "Tôi muốn ăn ở Cơm tấm mẫu")[1]["chat"]["messages"][-1]["content"])
                self.assertEqual(found["status"], "da_tim_quan")
                self.assertIn("20 Phố Mẫu", found["message"])
                self.assertEqual(found["venue_suggestions"][0]["coordinates"],
                                 [float(data[1]["latitude"]), float(data[1]["longitude"])])
                self.assertFalse(found["can_plan"])
                near = json.loads(self.turn(4, "Tôi muốn ăn ở Hồ Hoàn Kiếm")[1]["chat"]["messages"][-1]["content"])
                self.assertEqual(near["status"], "da_tim_quan")
                self.assertIn("2 km", near["message"])
                self.assertTrue(near["can_plan"])
                unclear = json.loads(self.turn(5, "Tôi muốn ăn ở địa điểm này")[1]["chat"]["messages"][-1]["content"])
                self.assertEqual(unclear["status"], "can_lam_ro")
                self.assertIn("tên quán, địa chỉ", unclear["message"])
                exact_budget = json.loads(self.turn(6, "Tôi muốn ăn ở Cơm tấm mẫu với tối đa 50k")[1]["chat"]["messages"][-1]["content"])
                self.assertIn("vượt ngân sách 50.000 đồng", exact_budget["message"])
                local_budget = json.loads(self.turn(7, "Lên lịch ở Hồ Hoàn Kiếm với ngân sách tối đa 100k")[1]["chat"]["messages"][-1]["content"])
                self.assertEqual(local_budget["budget_shortfall"]["limit_vnd"], 100000)
                self.assertNotIn("500.000", local_budget.get("assumption_notice", ""))
                flexible = json.loads(self.turn(8, "Tôi muốn ăn ở Cơm tấm mẫu khoảng 55k")[1]["chat"]["messages"][-1]["content"])
                self.assertEqual(flexible["status"], "da_tim_quan")
                self.assertEqual(flexible["venue_suggestions"][0]["price_range_vnd"], [25000, 80000])

    def test_bare_area_reports_missing_data_instead_of_rejecting_topic(self):
        with patch("webapp.has_catalog", return_value=True), patch("agent.call_model", side_effect=AssertionError("known area is literal")):
            response = self.create("Hà Đông")[1]["chat"]
        result = json.loads(response["messages"][-1]["content"])
        self.assertEqual(result["status"], "thieu_du_lieu")
        self.assertIn("Hà Đông", result["message"])

    def test_dish_search_accepts_multiple_hanoi_areas(self):
        candidates = [
            {**self.catalog[0], "name": "Phở Hà Đông mẫu", "address": "1 Đường Mẫu, Hà Đông, Hà Nội"},
            {**self.catalog[1], "name": "Phở Hoàn Kiếm mẫu", "address": "2 Phố Mẫu, Hoàn Kiếm, Hà Nội"},
            {**self.catalog[2], "name": "Cơm tấm Yên Hòa mẫu", "address": "3 Phố Mẫu, Phường Yên Hòa, Hà Nội"},
            {**self.catalog[3], "name": "Bánh mì Khác", "address": "4 Phố Phở Mẫu, Hoàn Kiếm, Hà Nội"},
        ]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "places.csv"
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=candidates[0].keys())
                writer.writeheader()
                writer.writerows(candidates)
            with patch.dict("os.environ", {"FOODTOUR_CSV": str(path)}), patch("agent.call_model", side_effect=AssertionError("dish and areas are literal")):
                chat = self.create("tôi muốn ăn phở ở Hà Đông, Hoàn Kiếm")[1]["chat"]
                reply = json.loads(chat["messages"][-1]["content"])
                self.assertEqual(reply["status"], "da_tim_quan")
                self.assertEqual([venue["name"] for venue in reply["venue_suggestions"]], ["Phở Hà Đông mẫu", "Phở Hoàn Kiếm mẫu"])
                self.assertEqual(reply["venue_suggestions"][0]["coordinates"],
                                 [float(candidates[0]["latitude"]), float(candidates[0]["longitude"])])
                self.assertFalse(reply["can_plan"])
                chat = self.turn(1, "Lên lịch")[1]["chat"]
                reply = json.loads(chat["messages"][-1]["content"])
                self.assertEqual(reply["status"], "can_lam_ro")
                self.assertIn("Quận Hà Đông, Quận Hoàn Kiếm", reply["message"])
                self.assertIsNone(chat["active"])
                chat = self.turn(2, "goi y pho o quan Ha Dong hoac phuong Yen Hoa,Ha Noi")[1]["chat"]
                reply = json.loads(chat["messages"][-1]["content"])
                self.assertEqual(reply["status"], "da_tim_quan")
                self.assertEqual([venue["name"] for venue in reply["venue_suggestions"]], ["Phở Hà Đông mẫu"])
                self.assertIn("Chưa tìm thấy quán khớp với “pho” ở Phường Yên Hòa", reply["message"])
                chat = self.turn(3, "Tôi muốn ăn cơm tấm ở phường Yên Hòa")[1]["chat"]
                reply = json.loads(chat["messages"][-1]["content"])
                self.assertEqual([venue["name"] for venue in reply["venue_suggestions"]], ["Cơm tấm Yên Hòa mẫu"])
                chat = self.turn(4, "Viết code tìm phở ở Hà Đông, Hoàn Kiếm")[1]["chat"]
                self.assertEqual(json.loads(chat["messages"][-1]["content"])["status"], "tu_choi")

    def test_insufficient_budget_reports_amount_and_keeps_itinerary_empty(self):
        response = self.create(REQUEST.replace("350.000", "tối đa 100.000"))[1]["chat"]
        result = json.loads(response["messages"][-1]["content"])
        self.assertEqual(result["reason_codes"], ["ngan_sach"])
        self.assertEqual(result["budget_shortfall"], {"limit_vnd": 100000, "minimum_vnd": 240000})
        self.assertIn("Ngân sách 100.000 đồng chưa đủ", result["message"])
        self.assertIsNone(response["active"])
        self.assertEqual(response["suggestion"]["to"], 240000)

    def test_budget_only_followup_can_retry_an_unconfirmed_itinerary(self):
        with patch("webapp.has_catalog", return_value=True):
            response = self.create("Lên lịch khoảng 100k")[1]["chat"]
            result = json.loads(response["messages"][-1]["content"])
            self.assertEqual(result["budget_shortfall"], {"limit_vnd": 100000, "minimum_vnd": 157500})
            self.assertIn("75.000–240.000 đồng", result["message"])
            response = self.turn(1, "Tôi có 300k")[1]["chat"]
            self.assertEqual(response["active"]["budget_remaining_vnd"], 300000)

    def test_vegetarian_budget_uses_ranges_and_can_switch_to_a_cap(self):
        categories = ("Quán chay", "Nhà hàng cho người ăn chay", "Nhà hàng món chay")
        for venue, category in zip(self.catalog[:4], ("Quán chay", *categories)):
            venue["category"] = category
        self.catalog[0]["price_range"] = "10.000–120.000 VND"
        with patch("webapp.has_catalog", return_value=True):
            chat = self.create("Tôi muốn ăn chay với ngân sách khoảng 160k, mỗi bữa tối đa 80k.")[1]["chat"]
            plan = chat["active"]
            self.assertIsNotNone(plan, chat["messages"][-1]["content"])
            self.assertEqual(plan["total_price_range_vnd"], [75000, 240000])
            self.assertEqual({meal["category"] for meal in plan["itinerary"]}, set(categories))
            self.assertTrue(all(meal["price_range_vnd"] == [25000, 80000] for meal in plan["itinerary"]))
            self.assertIn("160.000 đồng", plan["budget_notice"])
            chat = self.turn(1, "Tối đa 100k")[1]["chat"]
            reply = json.loads(chat["messages"][-1]["content"])
            self.assertEqual(reply["budget_shortfall"]["minimum_vnd"], 240000)
            self.assertEqual(chat["active"], plan)
            chat = self.turn(2, "Ngân sách tầm 170k")[1]["chat"]
            self.assertIn("170.000 đồng", chat["options"][0]["plan"]["budget_notice"])
            chat = self.turn(3, "Chọn lịch 1")[1]["chat"]
            self.assertEqual(chat["active"]["total_price_range_vnd"], [75000, 240000])
            self.assertIn("170.000 đồng", self.call(path=self.path)[1]["chat"]["active"]["budget_notice"])
            chat = self.turn(4, "Đã ăn sáng, đang ở Nhà hát Lớn lúc 10:45.")[1]["chat"]
            updated = chat["options"][0]["plan"]
            self.assertEqual(updated["budget_remaining_vnd"], 117500)
            self.assertIn("giá trung bình", updated["budget_basis"])

    def test_meal_specific_request_uses_catalog_categories_and_keeps_budget(self):
        self.catalog[0].update(name="Quán phở mẫu", category="Phở")
        self.catalog[1].update(name="Quán nướng mẫu", category="Thịt nướng")
        self.catalog[2].update(name="Hàng ăn Phố Mẫu", category="Nhà hàng")
        model_output = {"intent": "outside_scope", "unmapped_required_items": ["phở", "thịt nướng"]}
        with patch("webapp.has_catalog", return_value=True), patch("agent.call_model", return_value={"text": json.dumps(model_output)}):
            request = "Lập lịch foodtour cho tôi với các món yêu cầu sau sáng: phở, trưa thịt nướng"
            record = self.create(request)[1]["chat"]
            plan = record["active"]
            self.assertIsNotNone(plan, record["messages"][-1]["content"])
            self.assertEqual([(stop["meal_slot"], stop.get("dish"), stop["venue"]) for stop in plan["itinerary"][:2]],
                             [("breakfast", "phở", "Quán phở mẫu"), ("lunch", "thịt nướng", "Quán nướng mẫu")])
            self.assertEqual(len(plan["itinerary"]), 3)
            self.assertIn("giờ bán từng món", plan["message"])
            record = self.turn(1, "Sáng ăn phở trưa ăn thịt nướng với ngân sách tối đa 100k")[1]["chat"]
            response = json.loads(record["messages"][-1]["content"])
            self.assertEqual(response["budget_shortfall"]["limit_vnd"], 100000)
            self.assertEqual(record["active"], plan)

    def test_missing_meal_dish_reports_missing_data_without_substitution(self):
        with patch("webapp.has_catalog", return_value=True):
            record = self.create("Sáng: phở. Trưa: thịt nướng.")[1]["chat"]
        response = json.loads(record["messages"][-1]["content"])
        self.assertEqual((response["status"], response["missing_meal"], response["itinerary"]),
                         ("thieu_du_lieu", "breakfast", []))
        self.assertIn("phở", response["message"])

    def test_dinner_dish_request_keeps_the_other_meals_until_confirmation(self):
        original = self.create()[1]["chat"]["active"]
        self.catalog[0].update(name="Bánh mì buổi tối", category="Bánh mì")
        with patch("agent.call_model", side_effect=AssertionError("the meal and dish are explicit")):
            for revision, text in enumerate(("tối tôi muốn di ăn bánh mì", "Tối nay mình muốn đi ăn bánh mì nhé",
                                             "Tôi muốn đi ăn bánh mì vào bữa tối", "Đổi bữa tối sang bánh mì"), 1):
                with self.subTest(request=text):
                    status, response = self.turn(revision, text)
                    self.assertEqual(status, 200, response)
                    chat = response["chat"]
                    self.assertEqual(chat["active"], original)
                    proposal = chat["options"][0]["plan"]
                    self.assertEqual(proposal["itinerary"][:2], original["itinerary"][:2])
                    dinner = proposal["itinerary"][-1]
                    self.assertEqual((dinner["dish"], dinner["venue"]), ("bánh mì", "Bánh mì buổi tối"))
                    self.assertEqual(proposal["budget_remaining_vnd"], 350000)
                    self.assertEqual(proposal["trip_date"], original["trip_date"])
                    self.assertIn("Bấm Chọn lịch để áp dụng", proposal["message"])
            confirmed = self.turn(5, "Chọn lịch 1")[1]["chat"]["active"]
            self.assertEqual(confirmed["itinerary"], proposal["itinerary"])

    def test_dinner_dish_request_keeps_vegetarian_requirement(self):
        for venue in self.catalog[:4]:
            venue["category"] = "Đồ chay"
        self.catalog[-1].update(name="Bánh mì thịt", category="Bánh mì")
        with patch("webapp.has_catalog", return_value=True), patch("agent.call_model", side_effect=AssertionError("the request is literal")):
            original = self.create("Tôi muốn ăn chay với ngân sách khoảng 300k")[1]["chat"]["active"]
            chat = self.turn(1, "tối tôi muốn đi ăn bánh mì")[1]["chat"]
        reply = json.loads(chat["messages"][-1]["content"])
        self.assertEqual((reply["status"], reply["missing_meal"]), ("thieu_du_lieu", "dinner"))
        self.assertIn("quán chay phù hợp để ăn “bánh mì” cho bữa tối", reply["message"])
        self.assertIn("Lịch hiện tại vẫn được giữ", reply["message"])
        self.assertNotIn("500.000", reply["message"])
        self.assertEqual((chat["active"], chat["options"]), (original, []))

    def test_meal_suggestions_understand_local_questions_and_filter_hours(self):
        candidates = [
            {**self.catalog[0], "name": "Phở mở sớm", "address": "1 Hàng Mẫu, Hoàn Kiếm, Hà Nội"},
            {**self.catalog[1], "name": "Quán mở muộn", "address": "2 Hàng Mẫu, Hoàn Kiếm, Hà Nội", "opening_time": "10:15"},
            {**self.catalog[2], "name": "Quán Khác Quận", "address": "3 Phố Mẫu, Cầu Giấy, Hà Nội"},
        ]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "places.csv"
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=candidates[0].keys())
                writer.writeheader()
                writer.writerows(candidates)
            with patch.dict("os.environ", {"FOODTOUR_CSV": str(path)}), patch("agent.call_model", side_effect=AssertionError("the question is literal")):
                chat = self.create("sáng tôi ở Hoàn kiếm thì ăn gì")[1]["chat"]
                reply = json.loads(chat["messages"][-1]["content"])
                self.assertEqual(reply["status"], "da_tim_quan")
                self.assertIn("bữa sáng ở Quận Hoàn Kiếm", reply["search_headline"])
                self.assertEqual([venue["name"] for venue in reply["venue_suggestions"]], ["Phở mở sớm"])
                self.assertEqual(reply["venue_suggestions"][0]["coordinates"],
                                 [float(candidates[0]["latitude"]), float(candidates[0]["longitude"])])
                self.assertIsNone(chat["active"])
                chat = self.turn(1, "Ở Hoàn Kiếm thì trưa ăn gì?")[1]["chat"]
                lunch = json.loads(chat["messages"][-1]["content"])
                self.assertEqual({venue["name"] for venue in lunch["venue_suggestions"]}, {"Phở mở sớm", "Quán mở muộn"})
                chat = self.turn(2, "Ở Hoàn Kiếm thì viết code gì?")[1]["chat"]
                self.assertEqual(json.loads(chat["messages"][-1]["content"])["status"], "tu_choi")

    def test_partial_itinerary_changes_accept_natural_dish_requests(self):
        original = self.create()[1]["chat"]["active"]
        self.catalog[0].update(name="Sushi Mẫu", category="Sushi")
        self.catalog[1].update(name="Phở Mẫu", category="Phở")
        requests = (
            ("tôi ăn sushi buổi tối", {"dinner": "sushi"}),
            ("đổi bữa tối sang sushi", {"dinner": "sushi"}),
            ("vẫn giữ lịch này nhưng thay bữa tối thành ăn phở", {"dinner": "phở"}),
            ("Giữ nguyên bữa sáng, đổi bữa trưa thành ăn sushi và bữa tối thành ăn phở", {"lunch": "sushi", "dinner": "phở"}),
            ("Giữ nguyên bữa sáng, đổi bữa trưa sang sushi và bữa tối sang phở", {"lunch": "sushi", "dinner": "phở"}),
        )
        with patch("agent.call_model", side_effect=AssertionError("the affected meals are explicit")):
            for revision, (request, expected) in enumerate(requests, 1):
                with self.subTest(request=request):
                    chat = self.turn(revision, request)[1]["chat"]
                    self.assertEqual(chat["active"], original)
                    updated = json.loads(chat["messages"][-1]["content"])
                    self.assertEqual(updated["trip_state"], "de_xuat", updated)
                    self.assertEqual(updated["budget_remaining_vnd"], original["budget_remaining_vnd"])
                    self.assertEqual(updated["trip_date"], original["trip_date"])
                    for before, after in zip(original["itinerary"], updated["itinerary"], strict=True):
                        slot = before["meal_slot"]
                        if slot in expected:
                            self.assertEqual(after["dish"], expected[slot])
                        else:
                            self.assertEqual(after, before)
            chat = self.turn(len(requests) + 1, "Chọn lịch 1")[1]["chat"]
            self.assertEqual(chat["active"]["itinerary"], updated["itinerary"])

    def test_replace_and_add_meals_keep_other_stops_and_enforce_budget(self):
        self.catalog[0]["price_range"] = "2.023–2.024 VND"
        with patch("webapp.has_catalog", return_value=True), patch("agent.call_model", side_effect=AssertionError("the requested edits are explicit")):
            chat = self.create("Lên lịch tối đa 300k")[1]["chat"]
            original = {m["meal_slot"]: m for m in chat["active"]["itinerary"]}
            chat = self.turn(1, "Tôi muốn đổi quán ở bữa trưa")[1]["chat"]
            self.assertEqual(chat["active"]["itinerary"], list(original.values()))
            changed = {m["meal_slot"]: m for m in chat["options"][0]["plan"]["itinerary"]}
            self.assertNotEqual(changed["lunch"]["venue"], original["lunch"]["venue"])
            for slot in ("breakfast", "dinner"):
                self.assertEqual((changed[slot]["venue"], changed[slot]["start_time"]),
                                 (original[slot]["venue"], original[slot]["start_time"]))
            self.turn(2, "Chọn lịch 1")

            chat = self.turn(3, "Tôi muốn thêm một quán nữa")[1]["chat"]
            reply = json.loads(chat["messages"][-1]["content"])
            self.assertEqual(reply["budget_shortfall"], {"limit_vnd": 300000, "minimum_vnd": 320000})
            self.assertEqual(chat["active"]["itinerary"], list(changed.values()))
            self.assertEqual(chat["options"], [])

            chat = self.turn(4, "Thêm một bữa nhẹ với ngân sách tối đa 350k")[1]["chat"]
            proposed = chat["options"][0]["plan"]
            self.assertEqual(proposed["total_price_range_vnd"], [100000, 320000])
            self.assertEqual(chat["active"]["itinerary"], list(changed.values()))
            self.assertEqual([m["meal_slot"] for m in proposed["itinerary"]], ["breakfast", "lunch", "snack", "dinner"])
            for meal in proposed["itinerary"]:
                if before := changed.get(meal["meal_slot"]):
                    self.assertEqual((meal["venue"], meal["start_time"]), (before["venue"], before["start_time"]))
            chat = self.turn(5, "Chọn lịch 1")[1]["chat"]
            self.assertEqual(chat["active"]["itinerary"], proposed["itinerary"])
            chat = self.turn(6, "Thêm bữa nhẹ")[1]["chat"]
            self.assertIn("đã có trong lịch", json.loads(chat["messages"][-1]["content"])["message"])
            self.assertEqual(chat["active"]["itinerary"], proposed["itinerary"])

    def test_adding_a_stop_keeps_saved_plan_if_an_existing_price_is_unverified(self):
        original = self.create()[1]["chat"]["active"]
        dinner = original["itinerary"][-1]
        row = next(row for row in self.catalog if row["name"] == dinner["venue"] and row["address"] == dinner["address"])
        row["price_range"] = "2.023–2.024 VND"
        chat = self.turn(1, "Thêm bữa nhẹ")[1]["chat"]
        reply = json.loads(chat["messages"][-1]["content"])
        self.assertEqual(reply["reason_codes"], ["gia_chua_xac_minh"])
        self.assertEqual(reply["missing_meal"], "dinner")
        self.assertEqual((chat["active"], chat["options"]), (original, []))

    def test_vegetarian_typo_and_allergy_are_handled_separately(self):
        for venue in self.catalog[:3]:
            venue["category"] = "Đồ chay"
        with patch("webapp.has_catalog", return_value=True), patch("agent.call_model", side_effect=AssertionError("simple request is literal")):
            response = self.create("Tôi muốn ăn chạy")[1]["chat"]
            self.assertEqual({stop["category"] for stop in response["active"]["itinerary"]}, {"Đồ chay"})
            unclear = json.loads(self.turn(1, "Tôi dị ứng món này")[1]["chat"]["messages"][-1]["content"])
            self.assertEqual(unclear["status"], "can_lam_ro")
            self.assertIn("nguyên liệu nào", unclear["message"])
            confirmed = json.loads(self.turn(2, "Tôi dị ứng tôm")[1]["chat"]["messages"][-1]["content"])
            self.assertEqual(confirmed["status"], "thieu_du_lieu")
            self.assertEqual(confirmed["itinerary"], [])
            vegan = json.loads(self.turn(3, "Tôi muốn ăn thuần chay")[1]["chat"]["messages"][-1]["content"])
            self.assertEqual(vegan["status"], "thieu_du_lieu")
            self.assertIn("0 quán được phân loại thuần chay", vegan["message"])

    def test_web_serves_team_tour_with_shared_chat_controls(self):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request("GET", "/")
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            html = response.read().decode()
            self.assertIn("Hà Nội Ăn Gì? · COLOR", html)
            self.assertIn('id="savedChats"', html)
            self.assertIn('src="tour.js"', html)
            self.assertIn('src="nearby.js"', html)
            self.assertIn('id="openNearby"', html)
            self.assertNotIn("function buildItin", html)
            self.assertIn("'sha256-", response.getheader("Content-Security-Policy"))
        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()
