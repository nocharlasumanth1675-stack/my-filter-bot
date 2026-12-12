import asyncio
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

# Python 3.14 లో Pyrogram ఇంపోర్ట్ చేసే ముందే event loop సెట్ చేయాలి
try:
    asyncio.get_event_loop()
except RuntimeError:
    asyncio.set_event_loop(asyncio.new_event_loop())

from pyrogram import Client, filters
from pymongo import MongoClient
from config import (
    API_ID,
    API_HASH,
    BOT_TOKEN,
    MONGO_URI,
    DB_NAME,
    CHANNEL_ID,
    GROUP_ID,
    OWNER_ID,
)

app = Client(
    "my_filter_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
)

mongo = MongoClient(MONGO_URI)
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
    media = (
        msg.document
        or msg.video
        or msg.audio
        or msg.photo
    )
    if not media:
        return None

    file_name = getattr(media, "file_name", None) or (msg.caption or "file").strip()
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


@app.on_message(filters.chat(CHANNEL_ID) & (filters.document | filters.video | filters.audio | filters.photo))
async def index_channel_file(client, message):
    info = extract_media_info(message)
    if not info:
        return

    files_col.update_one(
        {"message_id": info["message_id"]},
        {"$set": info},
        upsert=True,
    )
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
    query = (message.text or "").strip().lower()
    if len(query) < 2:
        return

    matches = list(
        files_col.find(
            {"search_text": {"$regex": query, "$options": "i"}}
        ).limit(10)
    )
    if not matches:
        return

    lines = [f"🔍 **'{message.text.strip()}' కోసం దొరికిన ఫైల్స్:**\n"]
    for item in matches:
        link = f"https://t.me/c/{str(CHANNEL_ID).replace('-100', '')}/{item['message_id']}"
        lines.append(f"• [{item['file_name']}]({link})")

    await message.reply_text("\n".join(lines), disable_web_page_preview=True)


threading.Thread(target=start_health_server, daemon=True).start()
print("Bot is starting...")
app.run()
