"""Web demo for authenticated foodtour planning and revision."""

import json
import logging
import os
import re
from datetime import datetime, timezone
from http.client import HTTPException, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from uuid import UUID


SUPABASE_SETTINGS = ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_SECRET_KEY")
TABLE_PATH = "/rest/v1/itineraries"
DETAIL_FIELDS = "id,request_text,plan,pending,version,updated_at"
LIST_FIELDS = "id,request_text,updated_at"
MAX_REQUEST_LENGTH = 4000
MAX_BODY_BYTES = 32768
STATIC = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}
WEB_DIR = Path(__file__).with_name("web")


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Supabase:
    def __init__(self, url, publishable_key, secret_key):
        origin = urlsplit(url.rstrip("/"))
        if (
            origin.scheme != "https"
            or not re.fullmatch(r"[a-zA-Z0-9.-]+(?::[0-9]+)?", origin.netloc)
            or origin.path or origin.query or origin.fragment
        ):
            raise ValueError("SUPABASE_URL phải là địa chỉ HTTPS của dự án Supabase.")
        if not publishable_key.startswith("sb_publishable_") or not secret_key.startswith("sb_secret_"):
            raise ValueError("Dùng Publishable key và Secret key trong Supabase Settings → API Keys.")
        self.host = origin.netloc
        self.url = "https://" + self.host
        self.publishable_key = publishable_key
        self.secret_key = secret_key

    def _request(self, method, path, *, token=None, params=None, data=None, prefer=None):
        # Send the secret only on server-owned writes. Reads use the user's RLS context.
        headers = {"apikey": self.publishable_key if token else self.secret_key, "Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if data is not None:
            headers["Content-Type"] = "application/json"
        if prefer:
            headers["Prefer"] = prefer
        if params:
            path += "?" + urlencode(params)
        connection = HTTPSConnection(self.host, timeout=15)
        try:
            connection.request(method, path, body=json.dumps(data) if data is not None else None, headers=headers)
            response = connection.getresponse()
            if response.status in (401, 403) and path == "/auth/v1/user":
                raise ApiError(401, "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.")
            if not 200 <= response.status < 300:
                logging.warning("Supabase trả mã HTTP %s cho %s", response.status, method)
                raise ApiError(502, "Supabase chưa xử lý được yêu cầu. Hãy thử lại.")
            return json.loads(response.read())
        except (OSError, HTTPException, ValueError) as error:
            raise ApiError(502, "Chưa kết nối được Supabase. Hãy thử lại.") from error
        finally:
            connection.close()

    def owner(self, token):
        user = self._request("GET", "/auth/v1/user", token=token)
        if user.get("role") != "authenticated" or not any(
            identity.get("provider") == "google" for identity in user.get("identities") or []
        ):
            raise ApiError(403, "Hãy đăng nhập bằng tài khoản Google.")
        return str(UUID(user["id"]))

    def list(self, token, owner_id, offset):
        return self._request("GET", TABLE_PATH, token=token, params={
            "owner_id": f"eq.{owner_id}", "select": LIST_FIELDS, "order": "updated_at.desc,id",
            "limit": 26, "offset": offset,
        })

    def get(self, token, owner_id, itinerary_id):
        rows = self._request("GET", TABLE_PATH, token=token, params={
            "owner_id": f"eq.{owner_id}", "id": f"eq.{itinerary_id}", "select": DETAIL_FIELDS,
        })
        if not rows:
            raise ApiError(404, "Không tìm thấy lịch này.")
        return rows[0]

    def create(self, token, owner_id, itinerary_id, request, plan):
        rows = self._request("POST", TABLE_PATH, params={"on_conflict": "id", "select": DETAIL_FIELDS}, data={
            "id": itinerary_id, "owner_id": owner_id, "request_text": request, "plan": plan,
        }, prefer="resolution=ignore-duplicates,return=representation")
        if rows:
            return rows[0]
        existing = self.get(token, owner_id, itinerary_id)
        if existing["request_text"] != request:
            raise ApiError(409, "Mã lịch đã được dùng. Hãy mở lại danh sách lịch.")
        return existing

    def update(self, owner_id, itinerary_id, version, changes):
        rows = self._request("PATCH", TABLE_PATH, params={
            "owner_id": f"eq.{owner_id}", "id": f"eq.{itinerary_id}", "version": f"eq.{version}",
            "select": DETAIL_FIELDS,
        }, data={
            **changes, "version": version + 1, "updated_at": datetime.now(timezone.utc).isoformat(),
        }, prefer="return=representation")
        if not rows:
            raise ApiError(409, "Lịch đã thay đổi. Hãy mở lại lịch để tải phiên bản mới nhất.")
        return rows[0]


def uuid_text(value):
    try:
        return str(UUID(value))
    except (ValueError, AttributeError, TypeError) as error:
        raise ApiError(400, "Mã lịch không hợp lệ.") from error


def make_handler(supabase, answer):
    content_security_policy = (
        "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; "
        f"connect-src 'self' {supabase.url}; "
        "base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'"
    )

    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def log_request(self, code="-", size="-"):
            # OAuth authorization codes can appear in the callback query string.
            pass

        def send(self, status, body, content_type):
            self.send_response(status)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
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
                if self.command == "GET" and path in STATIC:
                    filename, content_type = STATIC[path]
                    self.send(200, (WEB_DIR / filename).read_bytes(), content_type)
                    return
                if self.command == "GET" and path == "/api/config":
                    self.send_json(200, {"url": supabase.url, "publishableKey": supabase.publishable_key})
                    return
                self.send_json(*self.itineraries(path))
            except ApiError as error:
                self.send_json(error.status, {"error": str(error)})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as error:
                logging.error("Lỗi bản web (%s)", type(error).__name__)
                self.send_json(500, {"error": "Chưa xử lý được yêu cầu. Hãy thử lại."})

        def itineraries(self, path):
            route = re.fullmatch(r"/api/itineraries(?:/([^/]+)(/preview)?)?", path)
            if not route:
                raise ApiError(404, "Không tìm thấy trang.")
            raw_id, preview = route.groups()
            method = self.command
            allowed = ("GET", "POST") if raw_id is None else ("POST",) if preview else ("GET", "PATCH")
            if method not in allowed:
                raise ApiError(405, "Thao tác này chưa được hỗ trợ.")
            scheme, _, token = self.headers.get("Authorization", "").partition(" ")
            if scheme.lower() != "bearer" or not re.fullmatch(r"[A-Za-z0-9_.-]{1,8192}", token):
                raise ApiError(401, "Hãy đăng nhập để sử dụng lịch của bạn.")
            owner_id = supabase.owner(token)
            itinerary_id = uuid_text(raw_id) if raw_id is not None else None
            if method == "GET":
                if itinerary_id:
                    return 200, {"itinerary": supabase.get(token, owner_id, itinerary_id)}
                query = urlsplit(self.path).query
                offset = re.fullmatch(r"(?:offset=([0-9]{1,7}))?", query)
                if not offset:
                    raise ApiError(400, "Vị trí danh sách không hợp lệ.")
                start = int(offset[1] or 0)
                rows = supabase.list(token, owner_id, start)
                return 200, {"itineraries": rows[:25], "nextOffset": start + 25 if len(rows) > 25 else None}

            body = self.json_body()
            if itinerary_id:
                current = supabase.get(token, owner_id, itinerary_id)
                version = body.get("version")
                if type(version) is not int or version != current["version"]:
                    raise ApiError(409, "Lịch đã thay đổi. Hãy mở lại lịch để tải phiên bản mới nhất.")
                if method == "PATCH":
                    pending = current["pending"]
                    if not pending:
                        raise ApiError(409, "Hãy tạo bản xem trước rồi xác nhận lưu.")
                    changes = {**pending, "pending": None}
                    return 200, {"itinerary": supabase.update(owner_id, itinerary_id, version, changes)}
            else:
                itinerary_id = uuid_text(body.get("id"))

            request = body.get("request")
            if not isinstance(request, str) or not 0 < len(request.strip()) <= MAX_REQUEST_LENGTH or "\0" in request:
                raise ApiError(400, f"Hãy nhập yêu cầu từ 1 đến {MAX_REQUEST_LENGTH} ký tự.")
            request = request.strip()
            plan = json.loads(answer(request)["output"])
            if plan["status"] != "lich_hop_le":
                return 422, {"plan": plan}
            if preview:
                changes = {"pending": {"request_text": request, "plan": plan}}
                row = supabase.update(owner_id, itinerary_id, version, changes)
                return 200, {"itinerary": row}
            return 201, {"itinerary": supabase.create(token, owner_id, itinerary_id, request, plan)}

        do_GET = do_POST = do_PATCH = dispatch

    return Handler


def serve(answer):
    values = [os.environ.get(name, "").strip() for name in SUPABASE_SETTINGS]
    missing = [name for name, value in zip(SUPABASE_SETTINGS, values) if not value]
    if missing:
        print("Thiếu cấu hình: " + ", ".join(missing) + ". Xem docs/supabase-web.md.")
        return 2
    try:
        supabase = Supabase(*values)
        host = os.environ.get("WEB_HOST", "127.0.0.1")
        port = int(os.environ.get("WEB_PORT", "8000"))
        with ThreadingHTTPServer((host, port), make_handler(supabase, answer)) as server:
            address = "localhost" if host in ("0.0.0.0", "127.0.0.1") else host
            print(f"Mở http://{address}:{server.server_port}/ để lên lịch foodtour.", flush=True)
            server.serve_forever()
    except (OSError, ValueError) as error:
        print(f"Không mở được bản web. {error}")
        return 2
    except KeyboardInterrupt:
        return 0
    return 0
