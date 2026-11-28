"""Serve the team's browser interface and Supabase-backed foodtour chat."""

import base64
import hashlib
import json
import logging
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from catalog_csv import nearby_listings, read_csv
from chat_store import ChatStore, ChatStoreError
from geo import HANOI_DISTRICTS, HANOI_WARDS, hanoi_scope, hanoi_ward_name, within_catalog_area
from tools import tra_dieu_kien_chang
from trip import TripSession

MAX_REQUEST_LENGTH = 4000
MAX_BODY_BYTES = 32768
PAGE_SIZE = 20
STATIC = {
    "/tour.js": ("tour.js", "text/javascript"),
    "/tour-map.js": ("tour-map.js", "text/javascript"),
    "/nearby.js": ("nearby.js", "text/javascript"),
}
WEB_DIR = Path(__file__).resolve().parents[1] / "blendy"
ASSETS = re.compile(r"/(?:favicon\.svg|sheets/[A-Za-z0-9_-]+\.png|_fonts/[A-Za-z0-9_,-]+\.woff2)")


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def uuid_text(value):
    try:
        return str(UUID(value))
    except (ValueError, AttributeError, TypeError) as error:
        raise ApiError(400, "Mã cuộc trò chuyện không hợp lệ.") from error


def has_catalog():
    catalog = os.getenv("FOODTOUR_CSV", "").strip()
    return bool(catalog) and Path(catalog).is_file()


def restore_trip(chat, planner):
    trip = TripSession(planner, tra_dieu_kien_chang)
    if chat is not None:
        try:
            trip.restore(chat["trip_state"])
        except (KeyError, ValueError, TypeError, AttributeError, IndexError) as error:
            raise ApiError(422, "Không đọc được trạng thái chuyến đi đã lưu.") from error
    return trip


def latest_sample(messages):
    for message in reversed(messages):
        if message["role"] == "assistant":
            try:
                plan = json.loads(message["content"])
            except (TypeError, ValueError):
                continue
            if isinstance(plan, dict) and plan.get("status") == "lich_hop_le":
                return plan
    return None


def chat_view(chat, trip, messages):
    active = None
    if trip.active is not None or trip.sample_plan is not None:
        active = trip.show()
    elif not trip.cancelled:
        active = latest_sample(messages)
    return {
        "id": chat["id"], "title": chat["title"], "revision": chat["revision"], "messages": messages,
        "active": active,
        "options": [
            {"number": index, "plan": trip.present(candidate, "de_xuat")}
            for index, candidate in enumerate(trip.pending, start=1) if candidate != trip.active
        ],
        "suggestion": trip.suggestion[1] if trip.suggestion else None,
        "cancel_pending": trip.cancel_pending,
    }


def mapbox_config():
    path = WEB_DIR / "mapbox-token.js"
    token = os.getenv("MAPBOX_PUBLIC_TOKEN", "").strip()
    if not token and path.is_file():
        match = re.search(r'''\bMAPBOX_TOKEN_LOCAL\s*=\s*["'](pk\.[A-Za-z0-9_.-]+)["']''',
                          path.read_text(encoding="utf-8"))
        token = match[1] if match else ""
    if not re.fullmatch(r"pk\.[A-Za-z0-9_.-]+", token):
        token = ""
    return ("window.MAPBOX_TOKEN_LOCAL = " + json.dumps(token) + ";").encode()


def make_handler(project, answer, planner):
    page = (WEB_DIR / "tour.html").read_text(encoding="utf-8")
    # The generated hero contains an inline script. Authorize the exact bytes served.
    scripts = re.findall(r"<script>(.*?)</script>", page, flags=re.DOTALL)
    hashes = " ".join(f"'sha256-{base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()}'"
                      for script in scripts)
    content_security_policy = (
        f"default-src 'self'; script-src 'self' https://cdn.jsdelivr.net https://unpkg.com https://api.mapbox.com {hashes}; "
        "style-src 'self' 'unsafe-inline' https://unpkg.com https://api.mapbox.com; "
        "font-src 'self' data:; worker-src 'self' blob:; "
        "img-src 'self' data: blob: https://unpkg.com https://tile.openstreetmap.org https://server.arcgisonline.com; "
        f"connect-src 'self' {project.url} https://api.mapbox.com https://server.arcgisonline.com; "
        "base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'"
    )

    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def log_request(self, code="-", size="-"):
            # OAuth authorization codes can appear in the callback query string.
            pass

        def send(self, status, body, content_type):
            self.send_response(status)
            if content_type.startswith("text/") or content_type == "application/json":
                content_type += "; charset=utf-8"
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", content_security_policy)
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, status, result):
            self.send(status, json.dumps(result, ensure_ascii=False).encode("utf-8"), "application/json")

        def json_body(self):
            if self.headers.get_content_type() != "application/json":
                raise ApiError(415, "Yêu cầu cần có định dạng JSON.")
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= MAX_BODY_BYTES:
                    raise ApiError(400, "Dữ liệu gửi lên trống hoặc quá dài.")
                result = json.loads(self.rfile.read(size))
                if not isinstance(result, dict):
                    raise ValueError()
                return result
            except ValueError as error:
                raise ApiError(400, "Dữ liệu gửi lên không hợp lệ.") from error

        def dispatch(self):
            try:
                path = urlsplit(self.path).path
                if self.command == "GET" and path in ("/", "/tour.html"):
                    self.send(200, page.encode(), "text/html")
                    return
                if self.command == "GET" and path == "/mapbox-token.js":
                    self.send(200, mapbox_config(), "text/javascript")
                    return
                if self.command == "GET" and path in STATIC:
                    filename, content_type = STATIC[path]
                    self.send(200, (WEB_DIR / filename).read_bytes(), content_type)
                    return
                if self.command == "GET" and ASSETS.fullmatch(path):
                    asset = WEB_DIR / path[1:]
                    if not asset.is_file():
                        raise ApiError(404, "Không tìm thấy tài nguyên.")
                    content_type = "image/svg+xml" if path.endswith(".svg") else "image/png" if path.endswith(".png") else "font/woff2"
                    self.send(200, asset.read_bytes(), content_type)
                    return
                if self.command == "GET" and path == "/api/config":
                    self.send_json(200, {"url": project.url, "publishableKey": project.key,
                                         "hasCatalog": has_catalog()})
                    return
                if self.command == "GET" and path == "/api/venues/areas":
                    self.send_json(200, {
                        "districts": sorted(map(hanoi_scope, HANOI_DISTRICTS)),
                        "wards": sorted(HANOI_WARDS),
                    })
                    return
                if path == "/api/venues/nearby":
                    if self.command != "POST":
                        raise ApiError(405, "Dùng thao tác tìm quán trên giao diện.")
                    self.send_json(200, self.search_venues(self.json_body()))
                    return
                self.send_json(*self.chats(path))
            except ApiError as error:
                self.send_json(error.status, {"error": str(error)})
            except ChatStoreError as error:
                status = error.status if error.status in (400, 401, 403, 404, 409) else 502
                self.send_json(status, {"error": str(error)})
            except ConnectionError:
                pass
            except Exception as error:
                logging.error("Lỗi bản web (%s)", type(error).__name__)
                self.send_json(500, {"error": "Chưa xử lý được yêu cầu. Hãy thử lại."})

        def search_venues(self, body):
            keyword, radius = body.get("keyword", ""), body.get("radius_m", 2000)
            if not isinstance(keyword, str) or len(keyword) > 100:
                raise ApiError(400, "Từ khóa tìm quán tối đa 100 ký tự.")
            mode = body.get("mode", "radius")
            district = ward = None
            if mode == "area":
                origin = radius = None
                district_value, ward_value = body.get("district", ""), body.get("ward", "")
                if not isinstance(district_value, str) or not isinstance(ward_value, str):
                    raise ApiError(400, "Chọn quận hoặc phường ở Hà Nội.")
                if district_value:
                    district = hanoi_scope(district_value)
                    if not district or district.startswith("Phường "):
                        raise ApiError(400, "Chọn quận, huyện hoặc thị xã trong danh sách.")
                if ward_value:
                    ward_name = hanoi_ward_name(ward_value)
                    if not ward_name:
                        raise ApiError(400, "Chọn phường trong danh sách.")
                    ward = f"Phường {ward_name}"
            elif mode == "radius":
                if type(radius) is not int or not 250 <= radius <= 10000:
                    raise ApiError(400, "Chọn bán kính từ 250 m đến 10 km.")
                origin = body.get("origin", "Hồ Hoàn Kiếm")
                if isinstance(origin, list):
                    if (len(origin) != 2 or any(type(value) not in (int, float) for value in origin)
                            or not within_catalog_area(origin)):
                        raise ApiError(400, "Vị trí này nằm ngoài vùng dữ liệu Hà Nội. Chọn một điểm tìm khác.")
                elif not isinstance(origin, str) or not 0 < len(origin.strip()) <= 160:
                    raise ApiError(400, "Nhập một điểm tìm kiếm ở Hà Nội hoặc dùng vị trí của bạn.")
            else:
                raise ApiError(400, "Chọn cách tìm theo khu vực hoặc bán kính.")
            if not has_catalog():
                raise ApiError(503, "Danh mục quán hiện chưa sẵn sàng. Bạn thử lại sau nhé.")
            try:
                rows = read_csv(Path(os.environ["FOODTOUR_CSV"].strip()))
            except (OSError, ValueError) as error:
                raise ApiError(503, "Chưa đọc được danh mục quán. Bạn thử lại sau nhé.") from error
            try:
                return nearby_listings(rows, origin, radius, keyword, district=district, ward=ward)
            except ValueError as error:
                raise ApiError(400, str(error)) from error

        def chats(self, path):
            route = re.fullmatch(r"/api/chats(?:/([^/]+)(/turns)?)?", path)
            if not route:
                raise ApiError(404, "Không tìm thấy trang.")
            raw_id, turns = route.groups()
            if raw_id is not None and self.command != ("POST" if turns else "GET"):
                raise ApiError(405, "Thao tác này chưa được hỗ trợ.")
            scheme, _, token = self.headers.get("Authorization", "").partition(" ")
            if scheme.lower() != "bearer" or not re.fullmatch(r"[A-Za-z0-9_.-]{1,8192}", token):
                raise ApiError(401, "Hãy đăng nhập để sử dụng lịch của bạn.")
            store = ChatStore(project.url, project.key)
            store.access_token = token
            # Validate the browser's session before using the Data API and matching RLS.
            if not store.request("/auth/v1/user").get("id"):
                raise ApiError(401, "Phiên đăng nhập không hợp lệ.")
            chat_id = uuid_text(raw_id) if raw_id is not None else None
            if self.command == "GET":
                if chat_id:
                    return 200, {"chat": self.open_chat(store, chat_id)}
                query = urlsplit(self.path).query
                offset = re.fullmatch(r"(?:offset=([0-9]{1,7}))?", query)
                if not offset:
                    raise ApiError(400, "Vị trí danh sách không hợp lệ.")
                start = int(offset[1] or 0)
                rows = store.list_chats(limit=PAGE_SIZE + 1, offset=start)
                return 200, {"chats": rows[:PAGE_SIZE],
                             "nextOffset": start + PAGE_SIZE if len(rows) > PAGE_SIZE else None}
            return self.save_turn(store, chat_id, self.json_body())

        def open_chat(self, store, chat_id):
            chat = store.load_chat(chat_id)
            for _ in range(2):
                messages = store.messages(chat_id)
                current = store.load_chat(chat_id)
                if current["revision"] == chat["revision"]:
                    return chat_view(chat, restore_trip(chat, planner), messages)
                chat = current
            raise ApiError(409, "Chat đang thay đổi. Hãy mở lại để tải lịch mới nhất.")

        def save_turn(self, store, chat_id, body):
            request = body.get("request")
            if not isinstance(request, str) or not 0 < len(request.strip()) <= MAX_REQUEST_LENGTH or "\0" in request:
                raise ApiError(400, f"Hãy nhập yêu cầu từ 1 đến {MAX_REQUEST_LENGTH} ký tự.")
            request = request.strip()
            creating = chat_id is None
            if creating:
                chat_id = uuid_text(body.get("id"))
            chat = store.load_chat(chat_id, missing_ok=creating)
            if not creating and (type(body.get("revision")) is not int or body["revision"] != chat["revision"]):
                raise ApiError(409, "Chat đã thay đổi. Hãy mở lại để tải lịch mới nhất.")
            if creating and chat and chat["revision"] > 0:
                return 200, {"chat": self.open_chat(store, chat_id)}

            trip = restore_trip(chat, planner)
            output = answer(request, trip=trip, use_catalog=trip.active is not None or has_catalog(), interactive=True)["output"]
            if chat is None:
                try:
                    chat = store.create_chat(chat_id=chat_id, title=request[:84])
                except ChatStoreError as error:
                    if error.status != 409:
                        raise
                    chat = store.load_chat(chat_id)
                    if chat["revision"] > 0:
                        return 200, {"chat": self.open_chat(store, chat_id)}
            try:
                history = store.messages(chat_id)
                revision = store.save_turn(chat, request, output, trip.snapshot())
            except ChatStoreError as error:
                if creating and error.status == 409:
                    return 200, {"chat": self.open_chat(store, chat_id)}
                raise
            saved = {**chat, "revision": revision}
            messages = history + [{"role": "user", "content": request}, {"role": "assistant", "content": output}]
            return (201 if creating else 200), {"chat": chat_view(saved, trip, messages[-20:])}

        do_GET = do_POST = dispatch

    return Handler


def serve(answer, planner):
    try:
        project = ChatStore.configured()
        if project is None:
            raise ValueError("Cần Supabase URL và publishable key để chạy bản web. Xem docs/supabase-web.md.")
        host = os.environ.get("WEB_HOST", "127.0.0.1")
        port = int(os.environ.get("WEB_PORT", "8000"))
        with ThreadingHTTPServer((host, port), make_handler(project, answer, planner)) as server:
            address = "localhost" if host in ("0.0.0.0", "127.0.0.1") else host
            print(f"Mở http://{address}:{server.server_port}/ để lên lịch foodtour.", flush=True)
            server.serve_forever()
    except (ChatStoreError, OSError, ValueError) as error:
        print(f"Không mở được bản web. {error}")
        return 2
    except KeyboardInterrupt:
        return 0
    return 0
