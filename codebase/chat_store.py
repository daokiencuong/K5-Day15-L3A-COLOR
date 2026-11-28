"""Supabase Auth and chat storage using the user's own session."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID


class ChatStoreError(RuntimeError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ChatStore:
    def __init__(self, url, key):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise ChatStoreError("SUPABASE_URL phải là URL HTTPS gốc của project.")
        if not key.startswith("sb_publishable_"):
            raise ChatStoreError("Cần SUPABASE_PUBLISHABLE_KEY của project.")
        self.url, self.key = url.rstrip("/"), key
        self.access_token = self.refresh_token = None
        self.opener = build_opener(NoRedirect())

    @classmethod
    def configured(cls):
        url = (os.getenv("SUPABASE_URL") or os.getenv("NEXT_PUBLIC_SUPABASE_URL") or "").strip()
        key = (os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY") or "").strip()
        if not url and not key:
            return None
        if not url or not key:
            raise ChatStoreError("Cần cả SUPABASE_URL và SUPABASE_PUBLISHABLE_KEY để lưu chat.")
        return cls(url, key)

    def request(self, path, data=None, *, auth=True, retry=True, representation=False):
        headers = {"apikey": self.key, "Content-Type": "application/json"}
        if auth:
            headers["Authorization"] = f"Bearer {self.access_token}"
        if representation:
            headers["Prefer"] = "return=representation"
        body = json.dumps(data, ensure_ascii=False).encode() if data is not None else None
        request = Request(self.url + path, data=body, headers=headers)
        try:
            with self.opener.open(request, timeout=15) as response:
                return json.loads(response.read())
        except HTTPError as error:
            if error.code == 401 and auth and retry and self.refresh_token:
                self.authenticate("refresh_token", {"refresh_token": self.refresh_token})
                return self.request(path, data, auth=auth, retry=False, representation=representation)
            messages = {400: "Supabase từ chối yêu cầu. Kiểm tra tài khoản nếu đang đăng nhập.",
                        401: "Supabase từ chối xác thực.", 403: "Tài khoản chưa có quyền với chat này.",
                        404: "Chưa tìm thấy bảng hoặc hàm lưu chat. Kiểm tra migration trong Supabase.",
                        409: "Chat đã thay đổi ở phiên khác hoặc không còn truy cập được."}
            raise ChatStoreError(messages.get(error.code, f"Supabase trả HTTP {error.code}."), error.code) from None
        except (URLError, TimeoutError, ValueError):
            raise ChatStoreError("Không nhận được phản hồi hợp lệ từ Supabase. Mở lại chat để kiểm tra trạng thái đã lưu.") from None

    def authenticate(self, grant_type, credentials):
        session = self.request(f"/auth/v1/token?grant_type={grant_type}", credentials, auth=False)
        if not isinstance(session, dict) or not session.get("access_token") or not session.get("refresh_token"):
            raise ChatStoreError("Supabase không cấp phiên đăng nhập.")
        self.access_token, self.refresh_token = session["access_token"], session["refresh_token"]

    def sign_in(self, email, password):
        self.authenticate("password", {"email": email, "password": password})

    def list_chats(self, *, limit=20, offset=0):
        query = urlencode({"select": "id,title,updated_at", "order": "updated_at.desc,id.desc",
                           "limit": limit, "offset": offset})
        return self.request("/rest/v1/foodtour_chats?" + query)

    def load_chat(self, chat_id, *, missing_ok=False):
        try:
            chat_id = str(UUID(chat_id))
        except (AttributeError, TypeError, ValueError):
            raise ChatStoreError("Mã chat phải là UUID. Dùng /chats để xem mã.") from None
        query = urlencode({"id": "eq." + chat_id, "select": "id,title,revision,trip_state"})
        rows = self.request("/rest/v1/foodtour_chats?" + query)
        if not rows:
            if missing_ok:
                return None
            raise ChatStoreError("Không tìm thấy chat trong tài khoản này.", 404)
        return rows[0]

    def create_chat(self, *, chat_id=None, title="Foodtour Hà Nội"):
        data = {"title": title}
        if chat_id is not None:
            data["id"] = chat_id
        return self.request("/rest/v1/foodtour_chats", data, representation=True)[0]

    def messages(self, chat_id):
        query = urlencode({"chat_id": "eq." + chat_id, "select": "role,content", "order": "id.desc", "limit": 20})
        return list(reversed(self.request("/rest/v1/foodtour_messages?" + query)))

    def save_turn(self, chat, user, assistant, state):
        revision = self.request("/rest/v1/rpc/foodtour_save_turn", {
            "p_chat_id": chat["id"], "p_revision": chat["revision"], "p_user": user,
            "p_assistant": assistant, "p_state": state,
        })
        if type(revision) is not int or revision != chat["revision"] + 1:
            raise ChatStoreError("Supabase không xác nhận được phiên bản đã lưu. Hãy mở lại chat.")
        return revision
