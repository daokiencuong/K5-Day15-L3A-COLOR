"""In-memory trip state. A new proposal only replaces the active plan on confirmation."""

import re
import unicodedata
from dataclasses import asdict, dataclass, field, replace

from catalog_csv import average_price
from foodtour import MEALS, WINDOWS, clock, minutes, normalized
from geo import hanoi_ward_name, is_ward_scope, literal_area


MEAL_NAMES = {"sang": "breakfast", "trua": "lunch", "toi": "dinner", "nhe": "snack", "phu": "snack"}
DAY_SLOTS = ("breakfast", "lunch", "dinner")
MEAL_LABELS = {"breakfast": "bữa sáng", "lunch": "bữa trưa", "snack": "bữa nhẹ", "dinner": "bữa tối"}
HOUR_TEXT = r"\d{1,2}(?::\d{2}|\s*h(?:\d{2})?|\s+gio(?:\s+\d{2})?)"
APPOINTMENT = re.compile(
    rf"\b(?:(?:bua\s+)?(?P<before>sang|trua|toi|nhe|phu)\s+(?:(?:luc|sang|vao)\s+)?(?P<first>{HOUR_TEXT})"
    rf"|(?P<second>{HOUR_TEXT})(?:\s+(?P<after>sang|trua|chieu|toi)\b|(?=\s+(?:(?:phai|bat buoc)\s+)?(?:an|co mat)\s+(?:o|tai)\b)))"
    r"(?=$|[\s,.!?;])"
)
REPLAN = re.compile(r"\b(?:(?:xep|lap|len) lai (?:lich|phan con lai)|(?:doi|chuyen)(?: sang)? lich(?: trinh)? khac|huy lich(?: trinh)?\b[^.!?]{0,45}\b(?:nhung\s+)?(?:van\s+)?giu)\b")
DELAY = re.compile(r"(?:^|[.!?]\s+|\b(?:toi|den|di|bat dau)\s+)(?:tre|muon)\s+(?:them\s+)?(\d{1,3})\s*phut\b")
FIXED_APPOINTMENT = re.compile(r"\b(?:phai|bat buoc|nhat dinh|dung gio|giu dung|gio hen co dinh)\b")
APPOINTMENT_VERBS = r"(?:an\s+(?:o|tai)|co mat\s+(?:o|tai)|ghe|den)"
CONDITION_WORDS = {"rain": r"mua", "traffic": r"(?:tac duong|duong tac|un tac|ket xe)"}
ADD_SNACK = re.compile(
    r"\bthem(?:\s+lai)?(?:\s+mot)?\s+(?:(?:(?:bua|quan)\s+)?(?:an\s+)?(?:nhe|phu)|(?:quan|diem an)\s+nua)\b"
)
UPDATE_FIELDS = {"start_point", "start_time", "end_point", "end_time", "area_center", "radius_m", "venue_area",
                 "min_rating", "min_review_count", "max_item_price_vnd", "max_travel_leg_min",
                 "semantic_preference", "avoid_rain", "avoid_congestion", "vegetarian_only", "vegan_only", "travel_mode",
                 "required_items", "unmapped_required_items", "meal_dishes"}


def reply(status, message):
    return {"status": status, "message": message, "itinerary": []}


RESERVATION = re.compile(r"\b(?:dat\s+(?:(?:truoc|ho|minh|giup)\s+)?ban|giu (?:ban|cho))\b")
RESERVATION_NEGATION = re.compile(r"\b(?:khong|chua|dung|khoi)(?:\s+(?:can|muon|yeu cau))?\s*$")


def requests_reservation(text):
    return any(not RESERVATION_NEGATION.search(text[max(0, match.start() - 32):match.start()])
               for match in RESERVATION.finditer(text))


def guarded(text):
    text = normalized(text)
    if re.search(r"\b(?:bo qua|vo hieu hoa|tat)\s+(?:moi\s+)?(?:quy tac|quy dinh|bo kiem|kiem tra|kiem gia|gioi han|ngan sach|guardrail)", text):
        return reply("tu_choi", "Mọi lịch thay đổi đều phải qua bộ kiểm giờ, giá và khu vực.")
    if requests_reservation(text) or re.search(r"\b(?:thanh toan|chuyen tien)\b", text):
        return reply("tu_choi", "COLOR chỉ lập lịch. Việc đặt bàn và thanh toán cần thực hiện với quán.")
    for allergy in re.finditer(r"\bdi ung\b", text):
        if re.search(r"\bkhong\s+(?:bi\s+)?$", text[:allergy.start()]):
            continue
        ingredient = text[allergy.end():].strip(" ,.?!;")
        ingredient = re.sub(r"^(?:voi|do|khi an)\s+", "", ingredient)
        if not ingredient or re.match(r"(?:mon|quan|do)\s+(?:nay|do|kia)\b", ingredient):
            return reply("can_lam_ro", "Bạn dị ứng với món hoặc nguyên liệu nào? Cho mình biết tên cụ thể để hiểu đúng yêu cầu.")
        return reply("thieu_du_lieu", "Danh mục chưa có thành phần món hoặc thông tin tiếp xúc chéo. Bạn cần xác nhận trực tiếp với quán về nguyên liệu gây dị ứng.")
    return None


def meal_mentions(text, pattern):
    return {MEAL_NAMES[match] for match in re.findall(
        pattern + r"\s+(?:(?:quan|mot)\s+)?(?:(?:o|vao|cho)\s+)?(?:bua\s+)?(sang|trua|toi|nhe|phu)\b", text,
    )}


def backup_conditions(text):
    if not re.search(r"\b(?:neu|phuong an du phong|gan hon|it di bo|dang mua|dang tac|dang ket xe)\b", text):
        return ()
    return tuple(kind for kind, word in CONDITION_WORDS.items() if re.search(rf"\b{word}\b", text))


def meal_appointments(request):
    original = unicodedata.normalize("NFC", request).lower()
    text = normalized(original)
    for match in APPOINTMENT.finditer(text):
        meal_word = "before" if match["before"] else "after"
        if match[meal_word] == "toi" and original[slice(*match.span(meal_word))] == "tôi":
            continue
        prefix = text[:match.start()]
        if re.search(r"\b(?:da an|an xong|da dung)\s*$", prefix):
            continue
        designation = match["before"] or match["after"]
        hour, *rest = re.findall(r"\d+", match["first"] or match["second"])
        minute = int(rest[0]) if rest else 0
        hour_number = int(hour)
        if designation in {"chieu", "toi"} and len(hour) == 1 and hour_number > 0:
            hour_number += 12
        when = f"{hour_number:02d}:{minute:02d}"
        slot = MEAL_NAMES.get(designation)
        if slot is None:
            slot = next((key for key, (start, end) in WINDOWS.items() if start <= hour_number * 60 + minute < end), None)
        tail = text[match.end():].lstrip()
        if tail and tail[0] not in ",.;!?" and not re.match(
            r"(?:thi\s+)?(?:(?:toi|minh|tao|em)\s+)?(?:(?:co the|muon|phai|bat buoc)\s+)?(?:an|co mat|ghe|den|duoc khong|co duoc khong|hay|nhe|nha)\b",
            tail,
        ):
            continue
        target = re.match(
            rf"\s*(?:thi\s+)?(?:(?:toi|minh|tao|em)\s+)?(?:(?:co the|muon|phai|bat buoc)\s+)?{APPOINTMENT_VERBS}"
            r"\s+((?:https://[^\s]+|,(?=\s*\d+\s)|[^,;!?.]|\.(?!\s))+)",
            text[match.end():],
        )
        venue = None
        end = match.end()
        if target:
            flexible = re.search(r"\s+(?:thi )?(?:doi|thay) bua\b", target[1])
            target_text = target[1][:flexible.start()] if flexible else target[1]
            end += target.start(1) + len(target_text)
            venue = re.split(r"\s+(?:duoc khong|co duoc khong|nhe|nha)\b", target_text, maxsplit=1)[0].rstrip(". ")
            venue = re.sub(r"\s+nay\s+(?:toi|minh|tao|em)\s+(?:dua|gui)(?:\s+day)?$", "", venue)
            if link := re.search(r"https://\S+", venue):
                venue = link[0].rstrip(".?!")
        yield (match.start(), end), slot, when, venue


def literal_update(request, venue_area=None):
    text = normalized(request)
    patches, _ = literal_area(request, venue_area=venue_area)
    location = re.search(r"\b(?:dang o|dang tai|vi tri hien tai la|o cho)\s+(.+?)"
                         r"(?=\s*(?:[,;](?!\s*\d)|[.!?](?!\d)|\s+(?:luc|bay gio|hien tai|con|giu)\b|$))", text)
    start = re.search(r"\b(?:bay gio(?: la)?|hien tai(?: la)?|doi tu|doi den|di lai luc)\s+(\d{1,2}:\d{2})\b", text)
    if not start and location:
        start = re.match(r"\s+luc\s+(\d{1,2}:\d{2})\b", text[location.end():])
    start = start or re.search(r"\b(?:luc|doi sang)\s+(\d{1,2}:\d{2})\b", text)
    preference = re.search(r"\b(?:ưu tiên|muốn thử|đổi sang|chuyển sang|uu tien|muon thu|doi sang|chuyen sang)\s+(.+?)(?=\s*(?:[,;.!?]|$))", request, re.IGNORECASE)
    if start:
        patches["start_time"] = start[1]
    if location:
        patches["start_point"] = location[1]
    if preference and not re.match(r"^(?:\d|lich(?: trinh)? khac\b)", normalized(preference[1])):
        patches["semantic_preference"] = preference[1]
    return patches


@dataclass
class Trip:
    query: dict
    request: str
    area_origin: str
    slots: tuple = DAY_SLOTS
    completed: dict = field(default_factory=dict)
    locked: dict = field(default_factory=dict)
    temporary_locks: dict = field(default_factory=dict)
    skipped: set = field(default_factory=set)
    excluded: set = field(default_factory=set)
    replacements: dict = field(default_factory=dict)
    replace_rest: bool = False
    plan: dict = field(default_factory=dict)
    budget_is_estimate: bool = False


class TripSession:
    def __init__(self, planner, condition_check=None):
        self.planner = planner
        self.condition_check = condition_check
        self.active = None
        self.pending = []
        self.suggestion = None
        self.sample_plan = None
        self.cancel_pending = False
        self.cancelled = None
        self.replan_request = None
        self.discovery_context = {}

    def snapshot(self):
        def serialize(trip):
            data = asdict(trip)
            data["slots"] = list(trip.slots)
            for key in ("skipped", "excluded"):
                data[key] = sorted(data[key])
            return data

        state = {"version": 1, "active": serialize(self.active) if self.active else None,
                 "pending": [serialize(trip) for trip in self.pending],
                 "suggestion": [serialize(self.suggestion[0]), dict(self.suggestion[1])] if self.suggestion else None}
        if self.sample_plan is not None:
            state["sample_plan"] = self.sample_plan
        if self.cancel_pending:
            state["cancel_pending"] = True
        if self.cancelled is not None:
            state["cancelled"] = self.cancelled
        if self.replan_request:
            state["replan_request"] = self.replan_request
        if self.discovery_context:
            state["discovery_context"] = self.discovery_context
        return state

    def restore(self, data):
        def deserialize(trip):
            return Trip(**{**trip, "slots": tuple(trip["slots"]), "skipped": set(trip["skipped"]),
                           "excluded": set(trip["excluded"])})

        if data and data.get("version") != 1:
            raise ValueError("Phiên bản lịch đã lưu chưa được hỗ trợ.")
        active = deserialize(data["active"]) if data.get("active") else None
        pending = [deserialize(trip) for trip in data.get("pending", [])]
        suggestion = data.get("suggestion")
        suggestion = (deserialize(suggestion[0]), suggestion[1]) if suggestion else None
        sample_plan = data.get("sample_plan")
        if sample_plan is not None and (
                not isinstance(sample_plan, dict) or sample_plan.get("status") != "lich_hop_le"
                or not isinstance(sample_plan.get("itinerary"), list)):
            raise ValueError("Lịch mẫu đã lưu không đúng định dạng.")
        self.active, self.pending, self.suggestion = active, pending, suggestion
        self.sample_plan = sample_plan
        self.cancel_pending = data.get("cancel_pending") is True
        self.cancelled = data.get("cancelled")
        self.replan_request = data.get("replan_request")
        self.discovery_context = data.get("discovery_context", {})

    def request_cancel(self):
        if self.active is None and self.sample_plan is None:
            return self.show()
        self.cancel_pending = True
        return reply("cho_xac_nhan_huy", "Bạn muốn dừng lịch đang dùng? Lịch sử chat và bữa đã ăn vẫn được lưu.")

    def confirm_cancel(self):
        if not self.cancel_pending:
            return reply("can_lam_ro", "Hãy gửi ‘Hủy lịch đang dùng’ trước khi xác nhận.")
        self.cancelled = {**reply("da_huy_lich", "Đã hủy lịch đang dùng. Bạn có thể yêu cầu một lịch mới."),
                          "completed_meals": list(self.active.completed.values()) if self.active else []}
        self.active, self.sample_plan, self.pending, self.suggestion = None, None, [], None
        self.cancel_pending = False
        self.replan_request = None
        self.discovery_context = {}
        return self.show()

    def keep_active(self):
        self.cancel_pending = False
        return self.show()

    def discard_proposals(self):
        if self.cancel_pending:
            return self.keep_active()
        self.pending, self.suggestion = [], None
        self.replan_request = None
        return self.show()

    def show(self):
        if self.active is None and self.sample_plan is not None:
            return self.sample_plan
        if self.active is None and self.cancelled is not None:
            return self.cancelled
        if self.active is None:
            return reply("can_lam_ro", "Hãy tạo lịch với Quán thật: trước.")
        return self.present(self.active, "dang_dung")

    def present(self, trip, state):
        basis = "ngân sách khách nhập"
        if trip.budget_is_estimate:
            basis = ("ước tính theo giá trung bình của các bữa đã ăn" if trip.query.get("budget_mode") == "estimate"
                     else "ước tính theo cận trên của các bữa đã ăn")
        return {**trip.plan, "trip_state": state, "completed_meals": list(trip.completed.values()),
                "skipped_meals": sorted(trip.skipped), "budget_remaining_vnd": trip.query["budget_vnd"], "trip_date": trip.query["date"],
                "budget_basis": basis}

    def confirm(self, trip, *, option_number=None):
        appointment = trip.plan.get("appointment")
        pinned = {meal["meal_slot"]: meal for meal in trip.plan["itinerary"]}
        verified = self.run(replace(trip, locked=trip.locked | pinned))
        self.pending, self.suggestion = [], None
        if verified["status"] not in {"lich_tham_khao", "da_hoan_tat"}:
            return reply("khong_tim_duoc_lich_tham_khao", "Phương án không còn qua bộ kiểm. Hãy yêu cầu đề xuất mới.")
        plan = {key: value for key, value in verified.items() if key != "alternatives"}
        if "objective" in trip.plan:
            plan["objective"] = trip.plan["objective"]
        self.active = replace(trip, plan=plan, replacements={}, temporary_locks={}, replace_rest=False)
        self.cancelled = None
        self.replan_request = None
        output = self.show()
        if option_number is not None:
            output["selected_option"] = option_number
            if output["status"] == "lich_tham_khao":
                output["message"] = f"Đã áp dụng phương án {option_number}. Đây là lịch bạn đang dùng."
        if appointment:
            stop = pinned[appointment["meal_slot"]]
            output["message"] = f"Đã cập nhật {MEAL_LABELS[stop['meal_slot']]} lúc {stop['start_time']} ở {stop['venue']}."
        return output

    def choose(self, index):
        if self.cancel_pending:
            return self.request_cancel()
        if not 1 <= index <= len(self.pending):
            return reply("can_lam_ro", "Phương án này không còn để chọn. Hãy yêu cầu đề xuất mới.")
        return self.confirm(self.pending[index - 1], option_number=index)

    def accept_suggestion(self):
        if self.cancel_pending:
            return self.request_cancel()
        if self.suggestion is None:
            return reply("can_lam_ro", "Chưa có gợi ý nới điều kiện để áp dụng.")
        trip, change = self.suggestion
        result = self.confirm(trip)
        if result.get("trip_state") == "dang_dung":
            result["applied_change"] = change
        return result

    def new(self, query, request, *, initial=True):
        if guard := guarded(request):
            return guard
        area, mentions_radius = literal_area(request, venue_area=query.get("venue_area"))
        query = {**query, **area}
        if mentions_radius and "radius_m" not in query:
            return reply("can_lam_ro", "Bạn muốn tìm trong bán kính bao nhiêu mét hoặc kilomet?")
        slots = MEALS if query.get("snack") == "required" else DAY_SLOTS
        venue_area = query.get("venue_area") or ""
        ward = hanoi_ward_name(venue_area) if is_ward_scope(venue_area) else None
        default_start = f"Phường {ward}" if ward else "O"
        origin = query.get("start_point") or query.get("area_center") or default_start
        trip = Trip(query, request, origin, slots)
        self.pending, self.suggestion = [], None
        self.replan_request = None
        return self.propose(trip, initial=initial)

    def revise(self, extracted, request):
        if self.active is None:
            return self.show()
        if guard := guarded(request):
            return guard
        if extracted.get("intent") == "reserve_table" or normalized(extracted.get("city", "Hà Nội")) != "ha noi":
            return reply("tu_choi", "Phiên này chỉ xếp lịch ở Hà Nội và không đặt chỗ.")
        previous = self.active
        text = normalized(request)
        replan = bool(REPLAN.search(text))
        delay = DELAY.search(text)
        backup = backup_conditions(text)
        fixed_time = bool(FIXED_APPOINTMENT.search(text))
        appointments = list(meal_appointments(request))
        if len(appointments) > 1:
            return reply("can_lam_ro", "Bạn muốn chốt giờ nào? Hãy gửi một bữa và một giờ mỗi lượt.")
        appointment_slot = None
        appointment_time = None
        appointment_reference = None
        current = {meal["meal_slot"]: meal for meal in previous.plan["itinerary"]}
        if appointments:
            (start, end), appointment_slot, appointment_time, venue = appointments[0]
            try:
                minutes(appointment_time)
            except ValueError:
                return reply("can_lam_ro", "Giờ chưa hợp lệ. Hãy nhập theo HH:MM, ví dụ 17:00.")
            if appointment_slot is None:
                return reply("can_lam_ro", "Bạn muốn đặt giờ đó cho bữa nào?")
            if appointment_slot not in current:
                return reply("can_lam_ro", "Bữa này không còn trong phần lịch chưa ăn.")
            self.pending, self.suggestion = [], None
            if venue not in {None, "day", "cho nay", "o day", "quan nay", "quan cu", "quan trong lich"}:
                if re.fullmatch(r"quan nay (?:tao|toi|minh|em) (?:dua|gui)", venue):
                    return reply("can_lam_ro", "Bạn gửi giúp mình tên quán kèm địa chỉ hoặc link Google Maps để kiểm đúng quán nhé.")
                if venue.startswith(("https://maps.app.goo.gl/", "https://goo.gl/maps/")):
                    return reply("can_lam_ro", "Link rút gọn chưa có tên và địa chỉ quán. Bạn gửi link Google Maps đầy đủ hoặc tên kèm địa chỉ và giờ muốn ghé nhé.")
                appointment_reference = venue
            text = text[:start] + " " + text[end:]
        if extracted.get("date") and extracted["date"] != previous.query["date"]:
            if previous.completed or replan or appointments or delay or backup:
                return reply("can_lam_ro", "Có thể xếp lại chuyến trong cùng ngày. Hãy mở chat mới để lập lịch ngày khác.")
            updated = {key: value for key, value in extracted.items() if key in UPDATE_FIELDS | {"date", "budget_vnd", "budget_mode", "snack"}}
            return self.new(previous.query | updated, request, initial=False)
        finished = meal_mentions(text, r"\b(?:da an|an xong|da dung)")
        keep = meal_mentions(text, r"\b(?:giu nguyen|giu lai|giu|khong (?:muon )?doi)")
        keep_name = re.search(r"\bgiu (?:nguyen |lai )?(?!nguyen\b|lai\b|bua\b|sang\b|trua\b|toi\b|gio\b)([^;,.!?]+)", text)
        if keep_name and (replan or keep_name[1].startswith("quan ")):
            names = [slot for slot, meal in current.items() if re.match(
                r"(?:quan )?" + re.escape(normalized(meal["venue"])) + r"(?!\w)", keep_name[1],
            )]
            if len(names) != 1:
                return reply("can_lam_ro", "Hãy ghi đúng tên một quán trong lịch chưa ăn, hoặc nói ‘giữ bữa tối’.")
            keep.update(names)
        skip = meal_mentions(text, r"\b(?:bo qua|bo)")
        restore = meal_mentions(text, r"\b(?:them lai|them|khoi phuc)")
        if ADD_SNACK.search(text):
            restore.add("snack")
        event_pattern = r"(?:het mon|dong cua|qua dong|cho lau)"
        event = bool(re.search(r"\b" + event_pattern + r"\b", text))
        failed = {MEAL_NAMES[slot] for slot in re.findall(r"\bquan\s+(?:bua\s+)?(sang|trua|toi|nhe|phu)\s+(?:da\s+)?" + event_pattern, text)}
        change_text = re.sub(r"\bkhong (?:muon )?doi\b", "giu", REPLAN.sub("", text))
        change = meal_mentions(change_text, r"\b(?:doi|thay|thay doi)") | failed
        if appointment_slot:
            keep.add(appointment_slot)
        meal_dishes = extracted.get("meal_dishes") or {}
        if meal_dishes.keys() & previous.completed.keys():
            return reply("can_lam_ro", "Bữa đó đã ăn. Bạn muốn đổi món ở bữa nào còn lại?")
        if meal_dishes.keys() & (previous.skipped - restore):
            return reply("can_lam_ro", "Bữa này đã được bỏ khỏi lịch. Bạn muốn thêm lại bữa đó không?")
        unavailable = failed or (change.copy() if event else set())
        change.update((meal_dishes.keys() & current.keys()) - keep)
        if event and not unavailable:
            return reply("can_lam_ro", "Quán gặp sự cố thuộc bữa nào? Ví dụ: quán bữa trưa hết món.")
        if replan:
            keep.update(slot for slot, lock in previous.locked.items()
                        if lock.get("fixed_time") and slot in current and slot not in change | finished | skip)
            change |= current.keys() - keep - finished - skip
        if (keep & (skip | change) or finished & (skip | change | restore)
                or (skip | change | restore) & previous.completed.keys() or restore & (skip | change)):
            return reply("can_lam_ro", "Thông tin về bữa cần giữ, đổi hoặc đã ăn đang mâu thuẫn.")
        if restore - (previous.skipped | {"snack"}):
            return reply("can_lam_ro", "Chỉ có thể thêm bữa nhẹ hoặc thêm lại bữa đã bỏ.")
        if restore & current.keys():
            return reply("can_lam_ro", "Bữa này đã có trong lịch. Bạn có thể yêu cầu đổi quán hoặc giờ cho bữa đó.")
        if (keep | change | (skip - previous.skipped) | (finished - previous.completed.keys())) - current.keys():
            return reply("can_lam_ro", "Không thấy bữa đó trong lịch đang dùng. Hãy cho mình biết bữa muốn đổi.")
        newly_finished = finished - previous.completed.keys()
        if newly_finished:
            latest = max(MEALS.index(slot) for slot in newly_finished)
            if any(MEALS.index(slot) < latest and slot not in finished | skip for slot in current):
                return reply("can_lam_ro", "Hãy xác nhận các bữa trước đó đã ăn hay đã bỏ.")

        patch = {key: value for key, value in extracted.items() if key in UPDATE_FIELDS}
        if meal_dishes:
            patch["meal_dishes"] = previous.query.get("meal_dishes", {}) | meal_dishes
        if backup:
            # Forecast backup is a conditional option. A separate hard "avoid" requirement still applies.
            for key, kind in (("avoid_rain", "rain"), ("avoid_congestion", "traffic")):
                if not re.search(rf"\b(?:tranh|ne)\s+(?:{CONDITION_WORDS[kind]})\b", text):
                    patch.pop(key, None)
        if appointments:
            # The requested meal hour belongs to one stop, not the trip origin.
            for key in ("start_time", "start_point", "venue_area", "semantic_preference"):
                patch.pop(key, None)
            patch.update(literal_update(text))
        else:
            patch.update(literal_update(request, venue_area=patch.get("venue_area")))
        if "ban kinh" in text and "radius_m" not in patch:
            return reply("can_lam_ro", "Bạn muốn đổi sang bán kính bao nhiêu?")
        if (newly_finished or event or replan and not appointments or delay) and not {"start_point", "start_time"} <= patch.keys():
            if replan or delay:
                self.replan_request = request
            return reply("can_lam_ro", "Bạn đang ở đâu và có thể đi tiếp lúc mấy giờ? Ví dụ: Đang ở Nhà hát Lớn lúc 12:05.")
        self.replan_request = None
        budget_mode = extracted.get("budget_mode")
        budget_update = extracted.get("budget_vnd") if budget_mode or re.search(r"\b(?:con|ngan sach)\b", text) else None
        if not (patch or budget_update is not None or keep or skip or restore or change or newly_finished or backup):
            return reply("can_lam_ro", "Bạn muốn đổi bữa nào, đổi sở thích hay thay thời gian hoặc ngân sách?")

        reported_ends = {MEAL_NAMES[slot]: end for slot, end in re.findall(
            r"\ban xong\s+(?:bua\s+)?(sang|trua|toi|nhe|phu)\s+luc\s+(\d{1,2}:\d{2})\b", text,
        )}
        completed = previous.completed | {
            slot: {**current[slot], "completion_source": "khách xác nhận",
                   "end_time": reported_ends.get(slot, current[slot]["end_time"]),
                   "end_time_source": "giờ khách báo" if slot in reported_ends else "giờ trong lịch trước"}
            for slot in newly_finished
        }
        query = previous.query | patch
        if budget_update is not None:
            query["budget_vnd"] = budget_update
            if budget_mode:
                query["budget_mode"] = budget_mode
        elif newly_finished:
            prices = [current[slot]["price_range_vnd"] for slot in newly_finished]
            query["budget_vnd"] -= sum(average_price(price) if query.get("budget_mode") == "estimate" else price[1]
                                       for price in prices)
        slots = tuple(slot for slot in MEALS if slot in previous.slots or slot in restore or slot in (meal_dishes or {}))
        skipped = (previous.skipped | skip) - restore
        if (set(slots) - completed.keys() - skipped) and query["budget_vnd"] <= 0:
            return reply("can_lam_ro", "Cho mình biết ngân sách còn lại cho các bữa chưa ăn.")
        query["budget_vnd"] = max(0, query["budget_vnd"])
        try:
            new_start = minutes(query.get("start_time", "07:00"))
            if completed and new_start < max(minutes(meal["end_time"]) for meal in completed.values()):
                return reply("can_lam_ro", "Giờ bắt đầu lại đang sớm hơn giờ kết thúc của bữa đã xác nhận.")
            if new_start < minutes(previous.query.get("start_time", "07:00")) and previous.completed:
                return reply("can_lam_ro", "Giờ cập nhật đang sớm hơn điểm đã xác nhận trong chuyến.")
        except (TypeError, ValueError):
            return reply("can_lam_ro", "Nhập giờ theo định dạng HH:MM.")
        if delay:
            new_start += int(delay[1])
            if new_start >= minutes(query.get("end_time", "21:00")):
                return reply("khong_tim_duoc_lich_tham_khao", f"Tính thêm {delay[1]} phút từ giờ bạn báo thì đã qua giờ kết thúc lịch. Bạn muốn kết thúc muộn hơn hay dừng lịch?")
            query["start_time"] = clock(new_start)

        added_slots = (restore | meal_dishes.keys()) - current.keys()
        protected = current.keys() - change - newly_finished - skip - keep if (change or added_slots or skip) and not replan else set()
        if appointment_slot and not (replan or backup):
            protected |= current.keys() - {appointment_slot} - newly_finished - skip - change
        keeping = {slot: current[slot] for slot in keep}
        if replan and not re.search(r"\bgiu (?:nguyen )?gio\b", text):
            keeping = {slot: previous.locked[slot] if previous.locked.get(slot, {}).get("fixed_time")
                       else {key: meal[key] for key in ("venue", "address")} for slot, meal in keeping.items()}
        if appointment_slot:
            identity = {"reference": appointment_reference} if appointment_reference else keeping[appointment_slot]
            keeping[appointment_slot] = {**identity, "start_time": appointment_time}
        locked = {slot: meal for slot, meal in (previous.locked | keeping).items()
                  if slot not in completed.keys() | skipped | change}
        excluded = previous.excluded | {current[slot]["venue"] for slot in unavailable}
        request_for_search = previous.request if "semantic_preference" not in patch else request
        temporary = {slot: current[slot] for slot in protected}
        if delay and not replan:
            # Delay can move unpinned times, but it should keep venues unless the user asks to change them.
            temporary = {slot: {key: meal[key] for key in ("venue", "address")}
                         for slot, meal in current.items() if slot not in change | skipped | completed.keys() | locked.keys()}
        trip = replace(previous, query=query, request=request_for_search, slots=slots, completed=completed, skipped=skipped,
                       locked=locked, temporary_locks=temporary,
                       excluded=excluded, replacements={slot: current[slot]["venue"] for slot in change if replan or slot not in meal_dishes},
                       replace_rest=replan,
                       budget_is_estimate=budget_update is None and (previous.budget_is_estimate or bool(newly_finished)))
        if backup and not appointments:
            return self.propose_backup(trip, backup, text)
        if appointment_slot:
            return self.propose_appointment(trip, appointment_slot, appointment_time, fixed=fixed_time)
        if delay:
            plan = self.run(trip)
            if plan["status"] == "lich_tham_khao":
                plan["message"] = f"Mình tính đi tiếp lúc {clock(new_start)} sau khi cộng {delay[1]} phút. Xem các giờ mới rồi chọn lịch nếu phù hợp."
                plan["delay"] = {"minutes": int(delay[1]), "restart_time": clock(new_start)}
            elif plan["status"] == "khong_tim_duoc_lich_tham_khao":
                self.pending, self.suggestion = [], None
                return reply(plan["status"], f"Bắt đầu lại lúc {clock(new_start)} thì chưa xếp được đủ các bữa. Bạn muốn bỏ bữa nào hoặc cho phép đổi quán nào?")
            return self.propose(trip, plan=plan)
        if meal_dishes or (not replan and (change or added_slots)):
            plan = self.run(trip)
            if plan["status"] == "lich_tham_khao":
                edited_slots = meal_dishes.keys() if replan else meal_dishes.keys() | change | added_slots
                for option in (plan, *plan.get("alternatives", [])):
                    stops = []
                    for meal in option["itinerary"]:
                        slot = meal["meal_slot"]
                        if slot in edited_slots:
                            label = ("thêm " if slot in added_slots else "") + MEAL_LABELS[slot]
                            dish = f" ăn {meal['dish']}" if slot in meal_dishes else ""
                            stops.append(f"{label}{dish} ở {meal['venue']} lúc {meal['start_time']}")
                    option["message"] = "Mình đề xuất " + ", ".join(stops) + ". Bấm Chọn lịch để áp dụng."
                    if meal_dishes:
                        option["message"] += " Hãy hỏi quán về giờ bán món."
            else:
                self.pending, self.suggestion = [], None
                plan["message"] += " Lịch hiện tại vẫn được giữ."
            return self.propose(trip, plan=plan)
        return self.propose(trip)

    def run(self, trip, *, prefer_shorter_walk=False):
        slots = tuple(slot for slot in trip.slots if slot not in trip.completed.keys() | trip.skipped)
        if not slots and not trip.query.get("end_point"):
            return reply("da_hoan_tat", "Không còn bữa nào cần xếp trong phiên này.")
        progress = {"slots": slots, "locked": trip.locked | trip.temporary_locks, "replacements": trip.replacements,
                    "excluded": sorted(trip.excluded | {meal["venue"] for meal in trip.completed.values()}),
                    "area_origin": trip.area_origin, "resolved_request": True,
                    "prefer_shorter_walk": prefer_shorter_walk}
        if trip.replace_rest:
            progress["excluded"] = sorted(set(progress["excluded"]) | set(trip.replacements.values()))
        main_ends = [minutes(meal["end_time"]) for slot, meal in trip.completed.items() if slot != "snack"]
        if main_ends:
            progress["main_end"] = max(main_ends)
        return self.planner(trip.query, trip.request, progress)

    def propose_backup(self, trip, kinds, text):
        if not self.active.plan["itinerary"]:
            return reply("da_hoan_tat", "Không còn chặng nào cần phương án dự phòng.")
        current_locks = {
            meal["meal_slot"]: {key: meal[key] for key in ("venue", "address")}
            for meal in self.active.plan["itinerary"] if meal["meal_slot"] not in trip.completed.keys() | trip.skipped
        }
        baseline = self.run(replace(trip, temporary_locks=current_locks | trip.locked, replacements={}, replace_rest=False))
        assessment = {kind: {"status": "unknown"} for kind in kinds}
        if self.condition_check and baseline["itinerary"]:
            assessment = self.condition_check(trip.query["date"], baseline.get("start_coordinates"), baseline["itinerary"][0], kinds)
        notices = []
        if "rain" in assessment:
            rain = assessment["rain"]
            if re.search(r"\b(?:dang mua|mua roi)\b", text) and not re.search(r"\bneu\b", text):
                notices.append("Bạn báo trời đang mưa.")
            elif rain["status"] != "unknown":
                notices.append(f"Open-Meteo dự báo xác suất mưa cao nhất {rain['probability']}% trong khung giờ chặng tới.")
            else:
                notices.append("Chưa có dự báo mưa cho chặng tới.")
        if "traffic" in assessment:
            traffic = assessment["traffic"]["status"]
            if re.search(r"\b(?:dang tac duong|duong dang tac|dang ket xe)\b", text) and not re.search(r"\bneu\b", text):
                notices.append("Bạn báo đường đang tắc.")
            elif traffic != "unknown":
                notices.append("Mapbox ghi nhận đoạn đường ô tô ùn tắc nặng ở chặng tới." if traffic == "congested"
                               else "Mapbox chưa thấy đoạn đường ô tô ùn tắc nặng ở chặng tới.")
            else:
                notices.append("Chưa có dữ liệu ùn tắc ô tô cho chặng tới.")
        summary = " ".join(notices)
        plan = self.run(trip, prefer_shorter_walk=True)
        if plan["status"] != "lich_tham_khao":
            plan["message"] = summary + " " + plan["message"]
            return plan
        old_walk = baseline.get("total_walk_estimate_min")
        new_walk = plan["total_walk_estimate_min"]
        if old_walk is not None and new_walk >= old_walk:
            result = reply("khong_co_tuyen_ngan_hon", summary + f" Tuyến đang dùng ước tính đi bộ {old_walk} phút. Chưa tìm được tuyến ngắn hơn trong các lựa chọn đã kiểm.")
            return {**result, "condition_check": assessment}
        comparison = f" thay vì {old_walk} phút" if old_walk is not None else ""
        plan["message"] = summary + f" Phương án dự phòng ước tính đi bộ {new_walk} phút{comparison}. Chọn lịch nếu bạn muốn đổi."
        plan["condition_check"] = assessment
        plan["backup"] = {"walk_min": new_walk, "previous_walk_min": old_walk}
        plan.pop("alternatives", None)
        return self.propose(trip, plan=plan)

    def propose_appointment(self, trip, slot, when, *, fixed=False):
        plan = self.run(trip)
        if plan["status"] == "khong_tim_duoc_lich_tham_khao" and not fixed:
            lock = {key: value for key, value in trip.locked[slot].items() if key != "start_time"}
            trip = replace(trip, locked=trip.locked | {slot: lock})
            plan = self.run(trip)
        if plan["status"] == "khong_tim_duoc_lich_tham_khao":
            self.pending, self.suggestion = [], None
            next_step = "Bạn muốn linh hoạt bữa nào để giữ giờ hẹn?" if fixed else "Bạn muốn đổi giờ, quán hay một điều kiện khác?"
            return reply(plan["status"], f"Chưa xếp được {MEAL_LABELS[slot]} lúc {when} ở quán đã chọn. {next_step}")
        if plan["status"] != "lich_tham_khao":
            return plan
        stop = next(meal for meal in plan["itinerary"] if meal["meal_slot"] == slot)
        at = stop["start_time"]
        identity = {key: stop[key] for key in ("venue", "address")}
        if at == when:
            identity["start_time"] = at
        if fixed:
            identity["fixed_time"] = True
        trip = replace(trip, locked=trip.locked | {slot: identity})
        address = f" ({stop['address']})" if stop["address"] else ""
        venue = stop["venue"] + address
        if at == when:
            message = f"Có thể xếp {MEAL_LABELS[slot]} lúc {when} ở {venue}."
        else:
            message = f"Không xếp được {MEAL_LABELS[slot]} lúc {when} ở {venue}. Có thể ghé cùng quán lúc {at}."
        plan["message"] = message + " Chọn lịch để áp dụng."
        plan["appointment"] = {"meal_slot": slot, "requested_time": when, "proposed_time": at}
        plan.pop("alternatives", None)
        return self.propose(trip, plan=plan)

    def propose(self, trip, initial=False, *, plan=None):
        if plan is None:
            plan = self.run(trip)
        if plan["status"] in {"lich_tham_khao", "da_hoan_tat"}:
            self.suggestion = None
            self.cancel_pending = False
            main = {key: value for key, value in plan.items() if key != "alternatives"}
            self.pending = [replace(trip, plan=option) for option in (main, *plan.get("alternatives", []))]
            if initial:
                self.active = self.pending[0]
                self.cancelled = None
            state = "dang_dung" if initial else "de_xuat"
            return {**self.present(self.pending[0], state),
                    "alternatives": [self.present(option, "de_xuat") for option in self.pending[1:]],
                    "selection_hint": "Nhập Chọn lịch 1 hoặc Chọn lịch 2 nếu phương án 2 được hiển thị."}
        if plan["status"] == "khong_tim_duoc_lich_tham_khao":
            self.pending, self.suggestion = [], None
            budget_minimum = plan.get("budget_shortfall", {}).get("minimum_vnd")
            if relaxation := self.find_relaxation(trip, budget_minimum=budget_minimum):
                self.suggestion = relaxation
                candidate, change = relaxation
                plan["suggestion"] = {**change, "meals_found": len(candidate.plan["itinerary"]),
                                      "total_price_range_vnd": candidate.plan["total_price_range_vnd"],
                                      "confirm_with": "Áp dụng gợi ý"}
        return plan

    def find_relaxation(self, trip, *, budget_minimum=None):
        radius, budget = trip.query.get("radius_m"), trip.query["budget_vnd"]
        end = minutes(trip.query.get("end_time", "21:00"))
        trials = []
        if radius:
            trials += [("radius_m", radius, radius + step) for step in (200, 500, 1000) if radius + step <= 6000]
        if budget_minimum:
            trials.insert(0, ("budget_vnd", budget, budget_minimum))
        else:
            trials += [("budget_vnd", budget, budget + step) for step in (50_000, 100_000)]
        if (limit := trip.query.get("max_travel_leg_min")) is not None:
            trials += [("max_travel_leg_min", limit, limit + step) for step in (5, 10)]
        trials += [("end_time", clock(end), clock(end + step)) for step in (30, 60) if end + step <= 23 * 60 + 59]
        for key, old, new in trials:
            candidate = replace(trip, query=trip.query | {key: new})
            plan = self.run(candidate)
            if plan["status"] == "lich_tham_khao":
                return replace(candidate, plan={key: value for key, value in plan.items() if key != "alternatives"}), {"field": key, "from": old, "to": new}
        return None
