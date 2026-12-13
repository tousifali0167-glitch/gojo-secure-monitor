import os
from dotenv import load_dotenv

load_dotenv()

def _csv_ints(value: str) -> set[int]:
    result = set()
    for item in value.split(","):
        item = item.strip()
        if item:
            result.add(int(item))
    return result

BOT_TOKEN = os.getenv("BOT_TOKEN", "9215479937:AAHL3w5hyx_Gn4HMXqq1BAni0E-ALCPhkqY").strip()
ADMIN_IDS = _csv_ints(os.getenv("ADMIN_IDS", "7473106671"))
DATABASE_PATH = os.getenv("DATABASE_PATH", "gojo.sqlite3")
FIREBASE_DATABASE_URL = os.getenv("FIREBASE_DATABASE_URL", "").strip()
FIREBASE_CREDENTIALS = os.getenv("FIREBASE_CREDENTIALS", "").strip()
API_SECRET = os.getenv("API_SECRET", "").strip()
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8080"))
HEARTBEAT_TIMEOUT_SECONDS = int(os.getenv("HEARTBEAT_TIMEOUT_SECONDS", "180"))
REFERRAL_REWARD_SECONDS = int(os.getenv("REFERRAL_REWARD_SECONDS", "3600"))
FORCE_JOIN_CHANNEL = os.getenv("FORCE_JOIN_CHANNEL", "").strip()
