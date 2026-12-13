import asyncio
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

# Python 3.14 లో Pyrogram కోసం event loop సెటప్
try:
    asyncio.get_event_loop()
except RuntimeError:
    asyncio.set_event_loop(asyncio.new_event_loop())

from pyrogram import Client, filters
from pymongo import MongoClient
import config

API_ID = int(config.API_ID)
API_HASH = config.API_HASH
BOT_TOKEN = config.BOT_TOKEN
MONGO_URI = config.MONGO_URI.strip()
DB_NAME = getattr(config, "DB_NAME", "filter_bot_db")
CHANNEL_ID = int(config.CHANNEL_ID)
GROUP_ID = int(getattr(config, "GROUP_ID", -1005721547914))
OWNER_ID = int(getattr(config, "OWNER_ID", 1457626138))

app = Client(
    "my_filter_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
)

# URI లో క్వెరీ పారామీటర్లు లేకపోతే tlsAllowInvalidCertificates=true చేర్చడం
sep = "&" if "?" in MONGO_URI else "?"
safe_uri = (
    MONGO_URI
    if "tlsAllowInvalidCertificates" in MONGO_URI
    else f"{MONGO_URI}{sep}tls=true&tlsAllowInvalidCertificates=true"
)

mongo = MongoClient(
    safe_uri,
    tls=True,
    tlsInsecure=True,
    serverSelectionTimeoutMS=15000,
)
db = mongo[DB_NAME]
files_col = db["files"]


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        pass


def start_health_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    server.serve_forever()


def extract_media_info(msg):
    media = msg.document or msg.video or msg.audio or msg.photo
    if not media:
        return None

    file_name = getattr(media, "file_name", None) or msg.caption or "File"
    caption = msg.caption or ""
    search_text = f"{file_name} {caption}".lower().strip()
    return {
        "message_id": msg.id,
        "file_name": file_name,
        "search_text": search_text,
    }


@app.on_message(filters.command("start") & filters.private)
async def start_cmd(client, message):
    await message.reply_text(
        "నమస్కారం! నేను మీ పర్సనల్ ఆటో ఫిల్టర్ బాట్. 🤖\n"
        "స్టోరేజ్ ఛానెల్‌లో ఫైల్స్ వస్తే నేను సేవ్ చేసుకుంటాను."
    )


@app.on_message(
    filters.chat(CHANNEL_ID)
    & (filters.document | filters.video | filters.audio | filters.photo)
)
async def save_channel_file(client, message):
    info = extract_media_info(message)
    if not info:
        return

    try:
        files_col.update_one(
            {"message_id": info["message_id"]},
            {"$set": info},
            upsert=True,
        )
    except Exception as e:
        print("DB Save Error:", e)

    if OWNER_ID:
        try:
            await client.send_message(
                OWNER_ID,
                f"ఫైల్ సేవ్ అయింది: {info['file_name']}",
            )
        except Exception:
            pass


@app.on_message(filters.chat(GROUP_ID) & filters.text & ~filters.command("start"))
async def group_search(client, message):
    query = (message.text or "").strip()
    if len(query) < 2:
        return

    try:
        matches = list(
            files_col.find({"search_text": {"$regex": query, "$options": "i"}}).limit(10)
        )
    except Exception as e:
        print("DB Search Error:", e)
        await message.reply_text(f"DB Error: {e}")
        return

    if not matches:
        await message.reply_text(f"'{query}' కోసం ఫైల్స్ ఏమీ దొరకలేదు.")
        return

    channel_str = str(CHANNEL_ID)
    clean_id = channel_str[4:] if channel_str.startswith("-100") else channel_str.lstrip("-")

    lines = [f"🔍 **'{query}' కోసం దొరికిన ఫైల్స్:**\n"]
    for item in matches:
        link = f"https://t.me/c/{clean_id}/{item['message_id']}"
        lines.append(f"• [{item['file_name']}]({link})")

    await message.reply_text("\n".join(lines), disable_web_page_preview=True)


if __name__ == "__main__":
    threading.Thread(target=start_health_server, daemon=True).start()
    print("Bot is starting ...")
    app.run()
