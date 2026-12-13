import time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, ChatMemberHandler
from . import config, db
from .firebase_service import validate_database_url, connection_check

def is_admin(uid):
    return uid in config.ADMIN_IDS or db.is_admin(uid)

async def admin_only(update):
    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Admin access required.")
        return False
    return True

def admin_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔥 Firebase", callback_data="adm:firebase"),
         InlineKeyboardButton("📱 Devices", callback_data="adm:devices")],
        [InlineKeyboardButton("⭐ Premium Users", callback_data="adm:premium"),
         InlineKeyboardButton("👥 User Management", callback_data="adm:users")],
        [InlineKeyboardButton("📢 Broadcast", callback_data="adm:broadcast"),
         InlineKeyboardButton("🔒 Force Join", callback_data="adm:forcejoin")],
        [InlineKeyboardButton("🛡 Admin Management", callback_data="adm:admins"),
         InlineKeyboardButton("⚙️ Settings", callback_data="adm:settings")],
    ])

async def force_join_ok(context, user_id):
    channel = db.get_setting("force_join", config.FORCE_JOIN_CHANNEL)
    if not channel:
        return True
    try:
        member = await context.bot.get_chat_member(channel, user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception:
        return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    ref = None
    if context.args and context.args[0].startswith("ref_"):
        try: ref = int(context.args[0][4:])
        except ValueError: ref = None
    db.upsert_user(u.id, u.username, ref, int(time.time()))
    row = db.user_row(u.id)
    if row and row["banned"]:
        return await update.message.reply_text("Your account is restricted.")
    if not await force_join_ok(context, u.id):
        channel = db.get_setting("force_join", config.FORCE_JOIN_CHANNEL)
        return await update.message.reply_text(f"Please join {channel} first, then send /start again.")
    if ref and db.add_referral(u.id, ref, int(time.time()), config.REFERRAL_REWARD_SECONDS):
        await context.bot.send_message(ref, "🎉 Referral successful! 1 hour access reward added.")
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Check Status", callback_data="user:status"),
         InlineKeyboardButton("🎁 Referral", callback_data="user:referral")],
        [InlineKeyboardButton("⭐ Premium Status", callback_data="user:premium"),
         InlineKeyboardButton("📜 Activity History", callback_data="user:history")]
    ])
    await update.message.reply_text(
        "🔴 GOJO DEVICE MONITOR\n\nWelcome! Authorized device-health monitoring only.\nNo SMS, OTP, notification, or private-message collection.",
        reply_markup=keyboard
    )

async def user_status(update, context):
    row = db.user_row(update.effective_user.id)
    if row and row["banned"]:
        return await update.effective_message.reply_text("Your account is restricted.")
    await update.effective_message.reply_text("🟢 Bot service: available\n📡 Device monitoring: heartbeat-based.")

async def referral(update, context):
    me = await context.bot.get_me()
    await update.effective_message.reply_text(f"Your referral link:\nhttps://t.me/{me.username}?start=ref_{update.effective_user.id}\nOne successful referral = 1 hour access.")

async def user_history(update, context):
    await update.effective_message.reply_text("Your activity history contains account and device-health events only.")

async def admin(update, context):
    if not await admin_only(update): return
    await update.effective_message.reply_text("🔴 GOJO ADMIN CONTROL CENTER\nChoose a module:", reply_markup=admin_keyboard())

async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    data = q.data or ""
    if data.startswith("adm:") and not is_admin(uid):
        return await q.edit_message_text("⛔ Admin access required.")
    if data == "adm:firebase":
        return await q.edit_message_text(
            "🔥 FIREBASE MANAGEMENT\n"
            "/firebase_set <database-url> — validate and save URL\n"
            "/firebase_status — test connection\n\n"
            "Changing the URL after SDK initialization requires a service restart.",
            reply_markup=admin_keyboard())
    if data == "adm:devices":
        now = int(time.time())
        rows = db.list_devices()
        lines = []
        for d in rows:
            online = d["authorized"] and now - d["last_seen"] <= config.HEARTBEAT_TIMEOUT_SECONDS
            lines.append(f"{'🟢' if online else '🔴'} {d['device_id']} — {d['label']} — {'ONLINE' if online else 'OFFLINE'}")
        return await q.edit_message_text("📱 DEVICES\n" + ("\n".join(lines) if lines else "No registered devices.") +
            "\n\n/device_add <id> <label>\n/device_revoke <id>", reply_markup=admin_keyboard())
    if data == "adm:premium":
        return await q.edit_message_text(
            "⭐ PREMIUM MANAGEMENT\n"
            "/premium_add <telegram_user_id> <days>\n"
            "/premium_remove <telegram_user_id>\n"
            "/premium_check <telegram_user_id>\n\n"
            "Premium access is stored with an expiry timestamp.", reply_markup=admin_keyboard())
    if data == "adm:users":
        return await q.edit_message_text("👥 USER MANAGEMENT\n/ban <user_id>\n/unban <user_id>\n/broadcast <message>", reply_markup=admin_keyboard())
    if data == "adm:broadcast":
        return await q.edit_message_text("📢 Send: /broadcast your message", reply_markup=admin_keyboard())
    if data == "adm:forcejoin":
        return await q.edit_message_text("🔒 /forcejoin <@channel>\n/forcejoin_off\nBot must be an administrator in the channel.", reply_markup=admin_keyboard())
    if data == "adm:admins":
        return await q.edit_message_text("🛡 ADMIN MANAGEMENT\n/add_admin <user_id>\n/remove_admin <user_id>\n/admins\n\nKeep at least one trusted bootstrap admin.", reply_markup=admin_keyboard())
    if data == "adm:settings":
        return await q.edit_message_text("⚙️ SETTINGS\nBrand style: Crimson text/emoji theme.\nTelegram does not expose custom inline-button background colours to bots.", reply_markup=admin_keyboard())
    if data == "user:status":
        return await q.edit_message_text("🟢 Bot service: available\n📡 Device health: heartbeat-based.")
    if data == "user:referral":
        me = await context.bot.get_me()
        return await q.edit_message_text(f"Referral link:\nhttps://t.me/{me.username}?start=ref_{uid}")
    if data == "user:premium":
        row = db.user_row(uid)
        until = row["premium_until"] if row else 0
        status = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(until)) if until > int(time.time()) else "Not active"
        return await q.edit_message_text(f"⭐ Premium expiry: {status}")
    if data == "user:history":
        return await q.edit_message_text("📜 Only account and device-health activity is recorded.")

async def firebase_set(update, context):
    if not await admin_only(update): return
    if len(context.args) != 1 or not validate_database_url(context.args[0]):
        return await update.message.reply_text("Usage: /firebase_set https://YOUR_DB.REGION.firebasedatabase.app/")
    try:
        connection_check(context.args[0])
        db.set_setting("firebase_url", context.args[0])
        await update.message.reply_text("✅ Firebase URL validated and saved. Restart bot/API to apply if Firebase SDK was already initialized.")
    except Exception as e:
        await update.message.reply_text(f"Firebase check failed: {type(e).__name__}. Verify service credentials and database rules.")

async def firebase_status(update, context):
    if not await admin_only(update): return
    from .firebase_service import active_database_url
    url = active_database_url()
    if not url: return await update.message.reply_text("Firebase URL is not configured.")
    try:
        connection_check(url)
        await update.message.reply_text("🟢 Firebase connection successful.")
    except Exception as e:
        await update.message.reply_text(f"🔴 Firebase unavailable: {type(e).__name__}")

async def device_add_cmd(update, context):
    if not await admin_only(update): return
    if len(context.args) < 2: return await update.message.reply_text("Usage: /device_add <device_id> <label>")
    db.add_device(context.args[0], " ".join(context.args[1:]))
    await update.message.reply_text(f"Authorized device: {context.args[0]}")

async def device_revoke_cmd(update, context):
    if not await admin_only(update): return
    if len(context.args) != 1: return await update.message.reply_text("Usage: /device_revoke <device_id>")
    db.revoke_device(context.args[0])
    await update.message.reply_text("Device authorization revoked.")

async def devices_cmd(update, context):
    if not await admin_only(update): return
    now = int(time.time())
    rows = db.list_devices()
    lines = [f"{'🟢' if d['authorized'] and now-d['last_seen'] <= config.HEARTBEAT_TIMEOUT_SECONDS else '🔴'} {d['device_id']} — {d['label']}" for d in rows]
    await update.message.reply_text("\n".join(lines) if lines else "No devices registered.")

async def ban_cmd(update, context):
    if not await admin_only(update): return
    if len(context.args) != 1: return await update.message.reply_text("Usage: /ban <user_id>")
    db.set_banned(int(context.args[0]), True)
    await update.message.reply_text("User banned.")

async def unban_cmd(update, context):
    if not await admin_only(update): return
    if len(context.args) != 1: return await update.message.reply_text("Usage: /unban <user_id>")
    db.set_banned(int(context.args[0]), False)
    await update.message.reply_text("User unbanned.")

async def premium_add(update, context):
    if not await admin_only(update): return
    if len(context.args) != 2: return await update.message.reply_text("Usage: /premium_add <user_id> <days>")
    user_id, days = int(context.args[0]), int(context.args[1])
    if days < 1 or days > 3650: return await update.message.reply_text("Days must be between 1 and 3650.")
    row = db.user_row(user_id)
    if not row: return await update.message.reply_text("User must start the bot first.")
    until = max(int(time.time()), row["premium_until"]) + days * 86400
    db.set_premium(user_id, until)
    await update.message.reply_text(f"⭐ Premium activated for {user_id} until {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(until))}.")

async def premium_remove(update, context):
    if not await admin_only(update): return
    if len(context.args) != 1: return await update.message.reply_text("Usage: /premium_remove <user_id>")
    db.set_premium(int(context.args[0]), 0)
    await update.message.reply_text("Premium removed.")

async def premium_check(update, context):
    if not await admin_only(update): return
    if len(context.args) != 1: return await update.message.reply_text("Usage: /premium_check <user_id>")
    row = db.user_row(int(context.args[0]))
    if not row: return await update.message.reply_text("User not found.")
    await update.message.reply_text(f"Premium until: {row['premium_until']} (Unix timestamp)")

async def add_admin_cmd(update, context):
    if not await admin_only(update): return
    if len(context.args) != 1: return await update.message.reply_text("Usage: /add_admin <user_id>")
    db.add_admin(int(context.args[0]), int(time.time()))
    await update.message.reply_text("Admin added.")

async def remove_admin_cmd(update, context):
    if not await admin_only(update): return
    if len(context.args) != 1: return await update.message.reply_text("Usage: /remove_admin <user_id>")
    target = int(context.args[0])
    if target in config.ADMIN_IDS: return await update.message.reply_text("Bootstrap admins cannot be removed through the bot.")
    if target == update.effective_user.id: return await update.message.reply_text("You cannot remove yourself.")
    db.remove_admin(target)
    await update.message.reply_text("Admin removed.")

async def admins_cmd(update, context):
    if not await admin_only(update): return
    await update.message.reply_text("Admins: " + ", ".join(map(str, db.list_admins())))

async def broadcast(update, context):
    if not await admin_only(update): return
    message = " ".join(context.args).strip()
    if not message: return await update.message.reply_text("Usage: /broadcast <message>")
    sent = 0
    for uid in db.list_user_ids():
        try:
            await context.bot.send_message(uid, message)
            sent += 1
        except Exception:
            pass
    await update.message.reply_text(f"Broadcast delivered to {sent} users.")

async def forcejoin(update, context):
    if not await admin_only(update): return
    if len(context.args) != 1: return await update.message.reply_text("Usage: /forcejoin <@channel>")
    db.set_setting("force_join", context.args[0])
    await update.message.reply_text("Force-join requirement saved.")

async def forcejoin_off(update, context):
    if not await admin_only(update): return
    db.set_setting("force_join", "")
    await update.message.reply_text("Force join disabled.")

async def welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.chat_member and update.chat_member.new_chat_member.status in ("member", "administrator"):
        member = update.chat_member.new_chat_member.user
        await context.bot.send_message(update.effective_chat.id, f"Welcome, {member.first_name}!")

def build_application():
    app = Application.builder().token(config.BOT_TOKEN).build()
    handlers = {
        "start": start, "status": user_status, "referral": referral, "history": user_history,
        "admin": admin, "firebase_set": firebase_set, "firebase_status": firebase_status,
        "device_add": device_add_cmd, "device_revoke": device_revoke_cmd, "devices": devices_cmd,
        "ban": ban_cmd, "unban": unban_cmd, "broadcast": broadcast,
        "forcejoin": forcejoin, "forcejoin_off": forcejoin_off,
        "premium_add": premium_add, "premium_remove": premium_remove, "premium_check": premium_check,
        "add_admin": add_admin_cmd, "remove_admin": remove_admin_cmd, "admins": admins_cmd
    }
    for name, fn in handlers.items():
        app.add_handler(CommandHandler(name, fn))
    app.add_handler(CallbackQueryHandler(callback_router))
    app.add_handler(ChatMemberHandler(welcome, ChatMemberHandler.CHAT_MEMBER))
    return app
