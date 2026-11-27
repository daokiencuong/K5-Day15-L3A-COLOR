"""Regression coverage for the web API with a simulated Supabase HTTPS transport."""

import json
import sys
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "codebase"))

from agent import answer
from webapp import Supabase, make_handler


REQUEST = "Ngày 28/11/2026, ngân sách 200k, đi bộ và ăn phở bò."
REVISED = "Ngày 28/11/2026, ngân sách 250k, đi bộ và ăn phở bò, có bữa nhẹ."
PUBLIC_KEY = "sb_publishable_test"
SECRET_KEY = "sb_secret_test"


class WebApiTest(unittest.TestCase):
    def setUp(self):
        model = patch("ai.MODEL_PROVIDER", "fake")
        model.start()
        self.addCleanup(model.stop)
        self.owner_a, self.owner_b = str(uuid4()), str(uuid4())
        self.accounts = {"token-a": self.owner_a, "new-token-a": self.owner_a, "token-b": self.owner_b}
        self.rows = {}
        self.id = str(uuid4())
        self.path = "/" + self.id
        self.transport = patch("webapp.HTTPSConnection")
        upstream = self.transport.start().return_value
        self.addCleanup(self.transport.stop)
        upstream.request.side_effect = self.request_supabase
        upstream.getresponse.side_effect = lambda: self.upstream_response
        supabase = Supabase("https://project.supabase.co", PUBLIC_KEY, SECRET_KEY)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(supabase, answer))
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request_supabase(self, method, url, body, headers):
        target = urlsplit(url)
        token = headers.get("Authorization", "").removeprefix("Bearer ")
        owner = self.accounts.get(token)
        code = 200
        if target.path == "/auth/v1/user":
            self.assertEqual(headers["apikey"], PUBLIC_KEY)
            data = {"id": owner, "role": "authenticated", "identities": [{"provider": "google"}]}
            code = 200 if owner else 401
        else:
            self.assertEqual(target.path, "/rest/v1/itineraries")
            query = {key: value[0] for key, value in parse_qs(target.query).items()}
            if method == "POST":
                self.assertEqual(headers["apikey"], SECRET_KEY)
                self.assertIn("resolution=ignore-duplicates", headers["Prefer"])
                new = json.loads(body)
                self.assertIn(new["owner_id"], self.accounts.values())
                data = []
                if new["id"] not in self.rows:
                    row = {**new, "pending": None, "version": 1, "updated_at": "2026-11-28T00:00:00Z"}
                    self.rows[new["id"]] = row
                    data = [row]
            else:
                filters = {key: value[3:] for key, value in query.items() if value.startswith("eq.")}
                self.assertIn("owner_id", filters)
                data = [row for row in self.rows.values() if all(str(row[key]) == value for key, value in filters.items())]
                if method == "GET":
                    self.assertEqual(headers["apikey"], PUBLIC_KEY)
                    self.assertEqual(filters["owner_id"], owner)
                else:
                    self.assertEqual(method, "PATCH")
                    self.assertEqual(headers["apikey"], SECRET_KEY)
                    self.assertIn("version", filters)
                    for row in data:
                        row.update(json.loads(body))
            data = [{key: row[key] for key in query["select"].split(",")} for row in data]
        response = json.dumps(data).encode()
        self.upstream_response = SimpleNamespace(status=code, read=lambda: response)

    def call(self, method="GET", path="", body=None, token="token-a"):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        headers = {"Authorization": "Bearer " + token} if token else {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        try:
            connection.request(method, "/api/itineraries" + path, json.dumps(body) if body is not None else None, headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def create(self):
        status, result = self.call("POST", body={"id": self.id, "request": REQUEST, "owner_id": self.owner_b})
        self.assertEqual(status, 201, result)
        return result["itinerary"]

    def test_browser_config_exposes_only_publishable_key(self):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            connection.request("GET", "/api/config")
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {
                "url": "https://project.supabase.co", "publishableKey": PUBLIC_KEY,
            })
        finally:
            connection.close()

    def test_reopen_preview_and_confirm(self):
        original = self.create()
        status, result = self.call(path=self.path, token="new-token-a")
        self.assertEqual((status, result["itinerary"]), (200, original))
        status, result = self.call("POST", self.path + "/preview", {"request": REVISED, "version": 1})
        self.assertEqual(status, 200, result)
        preview = result["itinerary"]
        self.assertEqual(preview["plan"], original["plan"])
        self.assertEqual(preview["pending"]["request_text"], REVISED)
        self.assertEqual(self.call(path=self.path, token="new-token-a")[1]["itinerary"], preview)
        self.assertEqual(self.call("PATCH", self.path, {"version": 1})[0], 409)
        status, result = self.call("PATCH", self.path, {"version": 2, "plan": {"status": "untrusted"}})
        self.assertEqual(status, 200, result)
        self.assertEqual(result["itinerary"]["plan"], preview["pending"]["plan"])
        self.assertIsNone(result["itinerary"]["pending"])
        self.assertEqual(self.call(path=self.path)[1]["itinerary"]["request_text"], REVISED)

    def test_other_account_cannot_read_or_change_itinerary(self):
        self.create()
        self.assertEqual(self.call(token="token-b")[1]["itineraries"], [])
        self.assertEqual(self.call(path=self.path, token="token-b")[0], 404)
        self.assertEqual(self.call("POST", self.path + "/preview", {"version": 1, "request": REVISED}, "token-b")[0], 404)
        self.assertEqual(self.call("PATCH", self.path, {"version": 1}, "token-b")[0], 404)
        self.assertEqual(self.call(token="expired")[0], 401)
        self.assertEqual(self.call(token=None)[0], 401)

    def test_unplannable_requests_and_create_retries(self):
        status, result = self.call("POST", body={"id": self.id, "request": "Tôi muốn đi ăn."})
        self.assertEqual((status, result["plan"]["status"]), (422, "can_lam_ro"))
        self.assertEqual(self.rows, {})
        original = self.create()
        self.assertEqual(self.create(), original)
        status, result = self.call("POST", self.path + "/preview", {"version": 1, "request": "Tôi muốn đi ăn."})
        self.assertEqual((status, result["plan"]["status"]), (422, "can_lam_ro"))
        self.assertEqual(self.call(path=self.path)[1]["itinerary"], original)


if __name__ == "__main__":
    unittest.main()
