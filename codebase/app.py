"""Khung chạy bản chạy thử tối thiểu (dòng lệnh): gõ đầu vào → answer() trong agent.py → in kết quả.

Chạy bằng: python run.py   (macOS/Linux có thể là python3, Windows có thể là py)
Nhóm thay bằng giao diện của mình (web, bot…) nhưng giữ `python run.py` là lệnh duy nhất
để chạy bản chạy thử (sửa hàm run_app() trong run.py nếu cần).
"""
import os
import sys
from getpass import getpass

for _stream in (sys.stdout, sys.stderr, sys.stdin):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _where(e):
    """File (trong codebase/) gây lỗi khi nạp: SyntaxError có e.filename, lỗi khác lấy khung cuối của traceback."""
    import traceback
    path = getattr(e, "filename", None) or (traceback.extract_tb(e.__traceback__)[-1].filename if e.__traceback__ else "")
    if not path:
        return "codebase/"
    p = os.path.abspath(path)
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.relpath(p, base).replace(os.sep, "/") if p.startswith(base) else path

def main(args=None) -> int:
    if args not in (None, [], ["--cli"], ["--web"]):
        print("Cách chạy: python codebase/app.py [--cli | --web]")
        return 2
    try:
        import tracing
        from agent import TripSession, answer, lap_lich_quan_tham_khao
        from chat_store import ChatStore, ChatStoreError
        from tools import tra_dieu_kien_chang
    except Exception as e:  # lỗi cú pháp, thiếu thư viện… trong codebase/
        print("Không nạp được codebase/ — lỗi ở %s: %s: %s" % (_where(e), type(e).__name__, e))
        print("Sửa lỗi rồi chạy lại. Cách nối model: docs/connect-model.md")
        return 1
    if args == ["--web"] or (args == [] and os.getenv("FOODTOUR_WEB") == "1"):
        from webapp import serve
        return serve(answer, lap_lich_quan_tham_khao)

    trip = TripSession(lap_lich_quan_tham_khao, tra_dieu_kien_chang)
    chat = None
    try:
        store = ChatStore.configured()
        if store:
            email = input("Email Supabase Auth: ").strip()
            store.sign_in(email, getpass("Mật khẩu tài khoản Supabase Auth: "))
            print("Lưu chat đã bật. Dùng /chats, /open <mã chat>, /new hoặc /history.")
        else:
            print("Phiên cục bộ. Cấu hình Supabase URL và publishable key để lưu chat.")
    except (EOFError, KeyboardInterrupt):
        return 0
    except ChatStoreError as error:
        print(f"[Supabase] {error}")
        return 1

    print("Bản chạy thử — gõ đầu vào rồi Enter. Thoát: Ctrl+C (hoặc Enter 2 lần với dòng trống).")
    blank = 0
    while True:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not text:
            blank += 1
            if blank >= 2:
                return 0
            continue
        blank = 0
        if text.startswith("/"):
            if not store:
                print("Các lệnh lịch sử cần bật Supabase.")
                continue
            command, _, argument = text.partition(" ")
            try:
                if command == "/chats":
                    chats = store.list_chats()
                    for row in chats:
                        print(f"{row['id']} · {row['title']} · {row['updated_at']}")
                    if not chats:
                        print("Chưa có chat đã lưu.")
                elif command == "/open":
                    selected = store.load_chat(argument.strip())
                    trip.restore(selected["trip_state"])
                    chat = selected
                    print(f"Đã mở chat {chat['id']}. Dùng /history hoặc Xem lịch.")
                elif command == "/new":
                    trip, chat = TripSession(lap_lich_quan_tham_khao, tra_dieu_kien_chang), None
                    print("Đã bắt đầu chat mới. Chat sẽ được tạo khi bạn gửi tin nhắn.")
                elif command == "/history":
                    if chat is None:
                        print("Chưa mở chat nào.")
                    else:
                        history = store.messages(chat["id"])
                        for row in history:
                            print(f"{row['role']}: {row['content']}")
                        if not history:
                            print("Chat chưa có tin nhắn.")
                else:
                    print("Lệnh hỗ trợ: /chats, /open <mã chat>, /new, /history.")
            except ChatStoreError as error:
                print(f"[Supabase] {error}")
            except (ValueError, KeyError, TypeError, IndexError):
                print("[Supabase] Không đọc được trạng thái của chat này.")
            continue
        if len(text) > 4000:
            print("Vui lòng rút gọn yêu cầu còn tối đa 4.000 ký tự.")
            continue
        previous = trip.snapshot()
        tracing.begin("app")
        try:
            result = answer(text, trip=trip)
            if store:
                if chat is None:
                    chat = store.create_chat()
                    print(f"Mã chat: {chat['id']}")
                chat["revision"] = store.save_turn(chat, text, result["output"], trip.snapshot())
        except ChatStoreError as error:
            tracing.end()
            trip.restore(previous)
            print(f"[Supabase] {error} Lượt này chưa được xác nhận lưu.")
            if chat:
                print(f"Dùng /open {chat['id']} trước khi gửi lại.")
                chat = None
                trip.restore({})
            continue
        except NotImplementedError as e:
            tracing.end()
            trip.restore(previous)
            print("Chưa nối model: %s" % e)
            return 1
        except Exception as e:  # lỗi gọi model: báo rồi cho hỏi tiếp
            tracing.end()
            trip.restore(previous)
            print("[lỗi] %s: %s" % (type(e).__name__, e))
            continue
        s, _ = tracing.end()
        print(result.get("output", "") if isinstance(result, dict) else result)
        print("   (model: %s · gọi model %d lần · công cụ %d lần · token vào %d / ra %d)"
              % (", ".join(s["models"]) or "—", s["model_calls"], s["tool_calls"], s["tokens_in"], s["tokens_out"]))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
