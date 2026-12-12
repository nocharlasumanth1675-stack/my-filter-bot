import os

API_ID = int(os.environ.get("API_ID", "0"))
API_HASH = os.environ.get("API_HASH", "")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
MONGO_URI = os.environ.get("MONGO_URI", "")

DB_NAME = os.environ.get("DB_NAME", "my_filter_bot_db")
CHANNEL_ID = int(os.environ.get("CHANNEL_ID", "-1005765795515"))
GROUP_ID = int(os.environ.get("GROUP_ID", "-1005721547914"))
OWNER_ID = int(os.environ.get("OWNER_ID", "1457626138"))
