import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL_ID = os.environ["TELEGRAM_CHANNEL_ID"]
ADMIN_CHAT_ID = str(os.environ["ADMIN_CHAT_ID"])
API = f"https://api.telegram.org/bot{TOKEN}/"
STATE_FILE = Path("data/state.json")


def call_api(method, params=None):
    body = urllib.parse.urlencode(params or {}).encode("utf-8")
    request = urllib.request.Request(API + method, data=body)
    with urllib.request.urlopen(request, timeout=40) as response:
        result = json.loads(response.read().decode("utf-8"))
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error ({method}): {result}")
    return result["result"]


def admin_reply(text):
    call_api("sendMessage", {"chat_id": ADMIN_CHAT_ID, "text": text})


def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"offset": 0, "queue": []}


def save_state(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")


def handle_message(message, state):
    chat = message.get("chat", {})
    sender = str(message.get("from", {}).get("id", ""))
    chat_id = str(chat.get("id", ""))

    if chat.get("type") != "private" or chat_id != ADMIN_CHAT_ID or sender != ADMIN_CHAT_ID:
        return

    text = (message.get("text") or "").strip()
    caption = (message.get("caption") or "").strip()

    if text in ("/start", "/help"):
        admin_reply("سلام! متن یا عکس همراه کپشن را بفرست. هر ساعت یک مورد از صف در کانال منتشر می‌شود.\\nدستورها: /status و /queue")
        return
    if text == "/status":
        admin_reply(f"تعداد موارد منتظر انتشار: {len(state['queue'])}")
        return
    if text == "/queue":
        lines = []
        for i, item in enumerate(state["queue"][:10], 1):
            preview = item.get("caption", "عکس بدون کپشن") if item["type"] == "photo" else item.get("text", "")
            lines.append(f"{i}. [{'عکس' if item['type'] == 'photo' else 'متن'}] {preview.replace(chr(10), ' ')[:65]}")
        admin_reply("صف انتشار:\\n" + ("\\n".join(lines) if lines else "صف خالی است."))
        return
    if text.startswith("/"):
        admin_reply("دستور ناشناخته است. از /status یا /queue استفاده کن.")
        return

    photos = message.get("photo") or []
    if photos:
        if len(caption) > 1024:
            admin_reply("کپشن عکس بیشتر از محدودیت ۱۰۲۴ کاراکتری تلگرام است. عکس را با کپشن کوتاه‌تر دوباره بفرست.")
            return
        state["queue"].append({"type": "photo", "file_id": photos[-1]["file_id"], "caption": caption})
        admin_reply(f"عکس به صف اضافه شد. جایگاه در صف: {len(state['queue'])}")
        return

    if text:
        if len(text) > 4096:
            admin_reply("متن بیشتر از محدودیت ۴۰۹۶ کاراکتری تلگرام است. لطفاً کوتاه‌تر ارسال کن.")
            return
        state["queue"].append({"type": "text", "text": text})
        admin_reply(f"متن به صف اضافه شد. جایگاه در صف: {len(state['queue'])}")
        return

    admin_reply("فقط متن یا عکس ارسالی به‌صورت Photo همراه کپشن پشتیبانی می‌شود.")


def main():
    state = load_state()
    updates = call_api("getUpdates", {
        "offset": state.get("offset", 0),
        "timeout": 0,
        "allowed_updates": json.dumps(["message"])
    })
    for update in updates:
        state["offset"] = max(state.get("offset", 0), update["update_id"] + 1)
        message = update.get("message")
        if message:
            handle_message(message, state)

    if state["queue"]:
        item = state["queue"][0]
        if item["type"] == "photo":
            params = {"chat_id": CHANNEL_ID, "photo": item["file_id"]}
            if item.get("caption"):
                params["caption"] = item["caption"]
            call_api("sendPhoto", params)
        else:
            call_api("sendMessage", {
                "chat_id": CHANNEL_ID,
                "text": item["text"],
                "disable_web_page_preview": "true"
            })
        state["queue"].pop(0)
        print("Published one queued item.")
    else:
        print("Queue empty.")

    save_state(state)


if __name__ == "__main__":
    main()
