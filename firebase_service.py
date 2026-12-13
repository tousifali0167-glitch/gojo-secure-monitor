import re
import firebase_admin
from firebase_admin import credentials, db
from . import config, db as storage

_URL_RE = re.compile(r"^https://[a-zA-Z0-9.-]+(?:\.firebasedatabase\.app|\.firebaseio\.com)/?$")

def validate_database_url(url: str) -> bool:
    return bool(_URL_RE.fullmatch(url.strip()))

def active_database_url():
    return storage.get_setting("firebase_url", config.FIREBASE_DATABASE_URL).strip()

def initialize_firebase(url: str | None = None):
    url = (url or active_database_url()).strip()
    if not validate_database_url(url):
        raise ValueError("Invalid Firebase Realtime Database URL.")
    options = {"databaseURL": url.rstrip("/")}
    if not firebase_admin._apps:
        if config.FIREBASE_CREDENTIALS:
            cred = credentials.Certificate(config.FIREBASE_CREDENTIALS)
        else:
            cred = credentials.ApplicationDefault()
        firebase_admin.initialize_app(cred, options)
    else:
        # Firebase Admin SDK app options cannot be changed after initialization.
        current = firebase_admin.get_app().options.get("databaseURL", "")
        if current.rstrip("/") != url.rstrip("/"):
            raise RuntimeError("Firebase URL changed. Restart the bot/API to apply the new database URL.")
    return db.reference("/")

def connection_check(url: str):
    ref = initialize_firebase(url)
    ref.child("_health").get()
    return True

def publish_device_status(device_id, label, status, last_seen, app_version):
    if not active_database_url():
        return
    root = initialize_firebase()
    root.child("devices").child(device_id).update({
        "label": label, "status": status, "last_seen": last_seen,
        "app_version": app_version, "authorized": True
    })
