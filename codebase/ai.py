"""Nối model — chỗ DUY NHẤT trong bản chạy thử gọi model AI. NHÓM VIẾT phần gọi model thật.

Hợp đồng (giữ nguyên để khung đo được token):
    call_model(system: str, user: str) -> dict với 4 khoá
        "text":       str   chữ model trả về
        "model":      str   tên model đã gọi (để tra giá ở bảng giá model)
        "tokens_in":  int   số token vào, lấy từ trường usage trong phản hồi API — KHÔNG ước lượng
        "tokens_out": int   số token ra, gồm cả token suy luận / suy nghĩ nếu API tính riêng
    @model_call (từ tracing.py) tự ghi mỗi lần gọi vào trace; agent.py gọi call_model bao nhiêu lần
    cũng được, khung tự cộng token.
    Lỗi gọi model (hết lượt, sai key, mất mạng): cứ để exception bay ra — khung ghi lỗi vào cột error.

MODEL_PROVIDER=anthropic gọi Claude Messages API. Chế độ fake giữ đường chạy ngoại tuyến.
"""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from foodtour import mock_extract
from tools import fixture
from tracing import model_call

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_env(path=os.path.join(ROOT, ".env")):
    """Đọc file .env (KEY=VALUE mỗi dòng) vào biến môi trường, không ghi đè biến đã có. Khung — không cần sửa."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()
ANTHROPIC_MODEL = "claude-haiku-4-5-20251001"
ANTHROPIC_MESSAGES = "https://api.anthropic.com/v1/messages"
EXTRACTION_FIELDS = {
    "visit": {
        **{key: {"type": "string"} for key in ("date", "start_time", "end_time", "start_point", "end_point", "area_center", "city")},
        "venue_area": {"type": "string"},
        "radius_m": {"type": "integer"},
    },
    "food": {
        "semantic_preference": {"type": "string"},
        **{key: {"type": "array", "items": {"type": "string"}} for key in ("required_items", "preferred_items", "unmapped_required_items")},
        "vegetarian_only": {"type": "boolean"},
        "snack": {"type": "string", "enum": ["required", "optional"]},
    },
    "limits": {
        **{key: {"type": "integer"} for key in ("budget_vnd", "max_travel_leg_min", "min_review_count", "max_item_price_vnd")},
        "min_rating": {"type": "number"},
    },
    "context": {
        "intent": {"type": "string", "enum": ["plan", "reserve_table", "outside_scope"]},
        "travel_mode": {"type": "string", "enum": ["walk", "motorbike"]},
        "avoid_rain": {"type": "boolean"},
        "avoid_congestion": {"type": "boolean"},
    },
}
# Keep optional fields in small groups so Anthropic can compile the output grammar.
EXTRACTION_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": list(EXTRACTION_FIELDS),
    "properties": {
        name: {"type": "object", "additionalProperties": False, "properties": fields}
        for name, fields in EXTRACTION_FIELDS.items()
    },
}


def call_anthropic(system, user, model, key):
    if not key:
        raise RuntimeError("Thiếu ANTHROPIC_API_KEY hoặc API_KEY trong cấu hình cục bộ.")
    payload = {
        "model": model,
        "max_tokens": 512,
        "system": system,
        "messages": [{"role": "user", "content": user}],
        "output_config": {"format": {"type": "json_schema", "schema": EXTRACTION_SCHEMA}},
    }
    if model == "claude-sonnet-5-5":
        # Extraction needs only the structured response and uses no tools.
        payload["thinking"] = {"type": "between_tools"}
        payload["output_config"]["effort"] = "low"
    else:
        payload["temperature"] = 0
    request = Request(ANTHROPIC_MESSAGES, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), headers={
        "content-type": "application/json",
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
    }, method="POST")
    try:
        with urlopen(request, timeout=45) as reply:
            response = json.load(reply)
    except HTTPError as error:
        raise RuntimeError(f"Anthropic Messages API trả HTTP {error.code}.") from None
    except (URLError, TimeoutError):
        raise RuntimeError("Không kết nối được Anthropic Messages API trong thời gian chờ.") from None
    if response.get("stop_reason") != "end_turn":
        raise RuntimeError("Claude chưa trả về trích xuất hoàn chỉnh.")
    text = "".join(block["text"] for block in response["content"] if block["type"] == "text")
    groups = json.loads(text)
    if not isinstance(groups, dict) or groups.keys() != EXTRACTION_FIELDS.keys() or not all(
        isinstance(group, dict) for group in groups.values()
    ):
        raise ValueError("Kết quả trích xuất không đúng cấu trúc JSON.")
    extracted = {key: value for group in groups.values() for key, value in group.items()}
    usage = response["usage"]
    return {"text": json.dumps(extracted, ensure_ascii=False), "model": response["model"],
            "tokens_in": usage["input_tokens"], "tokens_out": usage["output_tokens"]}


@model_call
def call_model(system: str, user: str) -> dict:
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    provider = (os.environ.get("MODEL_PROVIDER") or ("anthropic" if key else "fake")).strip().lower()
    if provider == "fake":
        parsed = mock_extract(user, fixture()["items"])
        return {"text": json.dumps(parsed, ensure_ascii=False), "model": "fake", "tokens_in": 0, "tokens_out": 0}
    if provider == "anthropic":
        model = os.environ.get("MODEL_NAME", "").strip() or ANTHROPIC_MODEL
        return call_anthropic(system, user, model, key or os.environ.get("API_KEY", "").strip())
    raise NotImplementedError(f"Chưa hỗ trợ MODEL_PROVIDER={provider}.")
