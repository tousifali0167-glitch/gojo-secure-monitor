import sqlite3
from contextlib import contextmanager
from .config import DATABASE_PATH

@contextmanager
def connect():
    con = sqlite3.connect(DATABASE_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()

def init_db():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          user_id INTEGER PRIMARY KEY, username TEXT, banned INTEGER DEFAULT 0,
          credits INTEGER DEFAULT 0, access_until INTEGER DEFAULT 0,
          referred_by INTEGER, joined_at INTEGER NOT NULL,
          premium_until INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS admins(user_id INTEGER PRIMARY KEY, added_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS devices(
          device_id TEXT PRIMARY KEY, label TEXT NOT NULL, authorized INTEGER DEFAULT 1,
          last_seen INTEGER DEFAULT 0, app_version TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS events(
          id INTEGER PRIMARY KEY AUTOINCREMENT, device_id TEXT, event TEXT,
          created_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS referrals(
          referred_user INTEGER PRIMARY KEY, referrer_user INTEGER NOT NULL,
          created_at INTEGER NOT NULL
        );
        """)
        # Safe migration for databases created by the first release.
        cols = {r["name"] for r in c.execute("PRAGMA table_info(users)")}
        if "premium_until" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN premium_until INTEGER DEFAULT 0")

def get_setting(key, default=""):
    with connect() as c:
        row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

def set_setting(key, value):
    with connect() as c:
        c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))

def bootstrap_admins(ids, now):
    with connect() as c:
        for uid in ids:
            c.execute("INSERT OR IGNORE INTO admins(user_id,added_at) VALUES(?,?)", (uid, now))

def is_admin(uid):
    with connect() as c:
        return c.execute("SELECT 1 FROM admins WHERE user_id=?", (uid,)).fetchone() is not None

def add_admin(uid, now):
    with connect() as c:
        c.execute("INSERT OR IGNORE INTO admins(user_id,added_at) VALUES(?,?)", (uid, now))

def remove_admin(uid):
    with connect() as c:
        c.execute("DELETE FROM admins WHERE user_id=?", (uid,))

def list_admins():
    with connect() as c:
        return [r["user_id"] for r in c.execute("SELECT user_id FROM admins ORDER BY added_at")]

def upsert_user(user_id, username, referrer=None, now=0):
    with connect() as c:
        c.execute("INSERT OR IGNORE INTO users(user_id,username,joined_at,referred_by) VALUES(?,?,?,?)",
                  (user_id, username or "", now, referrer))
        c.execute("UPDATE users SET username=? WHERE user_id=?", (username or "", user_id))

def user_row(user_id):
    with connect() as c:
        return c.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()

def list_user_ids():
    with connect() as c:
        return [r["user_id"] for r in c.execute("SELECT user_id FROM users WHERE banned=0")]

def set_banned(user_id, banned):
    with connect() as c:
        c.execute("UPDATE users SET banned=? WHERE user_id=?", (int(banned), user_id))

def set_premium(user_id, until):
    with connect() as c:
        c.execute("UPDATE users SET premium_until=? WHERE user_id=?", (until, user_id))

def add_device(device_id, label):
    with connect() as c:
        c.execute("INSERT INTO devices(device_id,label,authorized) VALUES(?,?,1) ON CONFLICT(device_id) DO UPDATE SET label=excluded.label,authorized=1",
                  (device_id, label))

def revoke_device(device_id):
    with connect() as c:
        c.execute("UPDATE devices SET authorized=0 WHERE device_id=?", (device_id,))

def device_authorized(device_id):
    with connect() as c:
        r = c.execute("SELECT authorized FROM devices WHERE device_id=?", (device_id,)).fetchone()
        return bool(r and r["authorized"])

def heartbeat(device_id, version, now):
    with connect() as c:
        c.execute("UPDATE devices SET last_seen=?,app_version=? WHERE device_id=? AND authorized=1",
                  (now, version or "", device_id))
        c.execute("INSERT INTO events(device_id,event,created_at) VALUES(?,?,?)",
                  (device_id, "heartbeat", now))

def list_devices():
    with connect() as c:
        return c.execute("SELECT * FROM devices ORDER BY last_seen DESC").fetchall()

def add_referral(referred, referrer, now, reward):
    with connect() as c:
        exists = c.execute("SELECT 1 FROM referrals WHERE referred_user=?", (referred,)).fetchone()
        if exists or referred == referrer:
            return False
        ref = c.execute("SELECT 1 FROM users WHERE user_id=?", (referrer,)).fetchone()
        if not ref:
            return False
        c.execute("INSERT INTO referrals(referred_user,referrer_user,created_at) VALUES(?,?,?)", (referred,referrer,now))
        c.execute("UPDATE users SET access_until=MAX(access_until,?)+? WHERE user_id=?", (now,reward,referrer))
        return True
