import json, os, urllib.parse, urllib.request
from pathlib import Path

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL = os.environ["TELEGRAM_CHANNEL_ID"]
ADMIN = str(os.environ["ADMIN_CHAT_ID"])
API = f"https://api.telegram.org/bot{TOKEN}/"
STATE_FILE = Path("data/state.json")

def api(method, params=None):
    data = urllib.parse.urlencode(params or {}).encode()
    req = urllib.request.Request(API + method, data=data)
    with urllib.request.urlopen(req, timeout=30) as r:
        result = json.loads(r.read().decode())
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error: {result}")
    return result["result"]

def send(chat_id, text):
    api("sendMessage", {"chat_id": chat_id, "text": text})

def main():
    state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {"offset": 0, "queue": []}
    updates = api("getUpdates", {
        "offset": state.get("offset", 0),
        "timeout": 0,
        "allowed_updates": json.dumps(["message"])
    })
    for u in updates:
        state["offset"] = max(state.get("offset", 0), u["update_id"] + 1)
        m = u.get("message", {})
        chat = m.get("chat", {})
        chat_id = str(chat.get("id", ""))
        sender = str(m.get("from", {}).get("id", ""))
        if chat.get("type") != "private" or chat_id != ADMIN or sender != ADMIN:
            continue
        text = (m.get("text") or "").strip()
        if not text:
            send(chat_id, "فعلاً فقط پیام متنی پشتیبانی می‌شود.")
        elif text == "/start":
            send(chat_id, "سلام! متن‌هایت را همین‌جا بفرست. هر ۴ ساعت یک متن از صف در کانال منتشر می‌شود.\nدستورها: /status و /queue")
        elif text == "/status":
            send(chat_id, f"تعداد متن‌های منتظر انتشار: {len(state['queue'])}")
        elif text == "/queue":
            preview = "\n".join(f"{i+1}. {x[:70]}" for i, x in enumerate(state["queue"][:10]))
            send(chat_id, "صف انتشار:\n" + (preview or "صف خالی است."))
        elif text.startswith("/"):
            send(chat_id, "دستور ناشناخته است. متن عادی بفرست یا /status و /queue را استفاده کن.")
        else:
            if len(text) > 4096:
                send(chat_id, "متن بیشتر از ۴۰۹۶ کاراکتر است؛ لطفاً کوتاه‌تر ارسال کن.")
            else:
                state["queue"].append(text)
                send(chat_id, f"متن به صف اضافه شد. جایگاه در صف: {len(state['queue'])}")

    if state["queue"]:
        post = state["queue"].pop(0)
        api("sendMessage", {"chat_id": CHANNEL, "text": post, "disable_web_page_preview": "true"})
        print("Published one queued post.")
    else:
        print("Queue empty.")

    STATE_FILE.parent.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n")

if __name__ == "__main__":
    main()
