"""Regression checks for reopening a trip and protecting concurrent changes."""

import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "codebase"))

import app
from catalog_csv import plan_listings
from chat_store import ChatStore, ChatStoreError
from check_trip import rows
from trip import TripSession


CHAT_ID = "00000000-0000-4000-8000-000000000001"


class ChatStorageChecks(unittest.TestCase):
    def test_resume_pending_plan_in_another_session(self):
        catalog = rows()

        def planner(query, text, progress):
            return plan_listings(query, catalog, text, progress)

        with patch("catalog_csv.relevance", side_effect=lambda docs, _: {doc: float(i) for i, doc in enumerate(docs)}):
            old = TripSession(planner)
            old.new({"date": "2026-11-28", "budget_vnd": 300_000}, "Foodtour Hà Nội")
            pending = old.revise({}, "Đổi bữa trưa")
            reopened = TripSession(planner)
            reopened.restore(json.loads(json.dumps(old.snapshot())))
            self.assertEqual(reopened.show(), old.show())
            self.assertEqual(reopened.choose(1)["itinerary"], pending["itinerary"])
            self.assertNotEqual(reopened.show(), old.show())
            old.discard_proposals()
            self.assertEqual(old.choose(1)["status"], "can_lam_ro")

    def test_save_turn_uses_one_rpc_and_checks_revision(self):
        store = ChatStore("https://example.supabase.co", "sb_publishable_test")
        store.request = Mock(return_value=8)
        chat = {"id": CHAT_ID, "revision": 7}
        state = {"version": 1, "pending": []}
        self.assertEqual(store.save_turn(chat, "Xem lịch", "Phản hồi", state), 8)
        store.request.assert_called_once_with("/rest/v1/rpc/foodtour_save_turn", {
            "p_chat_id": CHAT_ID, "p_revision": 7, "p_user": "Xem lịch", "p_assistant": "Phản hồi", "p_state": state,
        })
        store.request.return_value = 9
        with self.assertRaises(ChatStoreError):
            store.save_turn(chat, "Xem lịch", "Phản hồi", state)

    def test_terminal_lists_opens_reads_history_and_does_not_claim_failed_save(self):
        store = Mock()
        store.list_chats.return_value = [{"id": CHAT_ID, "title": "Foodtour", "updated_at": "2026-11-28"}]
        store.load_chat.return_value = {"id": CHAT_ID, "revision": 2, "trip_state": {}}
        store.messages.return_value = [{"role": "assistant", "content": "Lịch đã lưu trước đó"}]
        store.save_turn.side_effect = ChatStoreError("Chat đã thay đổi", 409)
        out = StringIO()
        commands = ["test@example.com", "/chats", f"/open {CHAT_ID}", "/history", "Xem lịch", "", ""]
        with (patch("chat_store.ChatStore.configured", return_value=store), patch("app.getpass", return_value="test-only"),
              patch("builtins.input", side_effect=commands), redirect_stdout(out)):
            self.assertEqual(app.main(), 0)
        self.assertIn("Lịch đã lưu trước đó", out.getvalue())
        self.assertIn("Lượt này chưa được xác nhận lưu", out.getvalue())
        self.assertIn(f"Dùng /open {CHAT_ID}", out.getvalue())
        self.assertNotIn("test-only", out.getvalue())


if __name__ == "__main__":
    unittest.main()
