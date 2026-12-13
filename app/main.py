import logging, time
from . import config, db
from .bot import build_application

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

def main():
    if not config.BOT_TOKEN:
        raise SystemExit("Set BOT_TOKEN in .env (never put it in source code).")
    if not config.ADMIN_IDS:
        raise SystemExit("Set at least one bootstrap ADMIN_IDS in .env.")
    db.init_db()
    db.bootstrap_admins(config.ADMIN_IDS, int(time.time()))
    build_application().run_polling(allowed_updates=["message", "callback_query", "chat_member"])

if __name__ == "__main__":
    main()
