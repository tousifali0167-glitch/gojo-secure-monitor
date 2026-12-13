# GOJO Secure Device Monitor

A Telegram administration bot for **authorized Android device health monitoring** using Firebase Realtime Database.

## Security boundary
This project monitors device identity, authorization, online/offline heartbeat, and administrative activity. It does **not** collect SMS, verification codes, OTPs, notifications, phone numbers, or private messages. Do not add such collection features.

## Features
- Admin-managed Firebase Realtime Database URL
- Firebase URL format validation and connection test
- Device online/offline status based on heartbeat timestamps
- Device registration/authorization/revocation
- Telegram user registration, ban/unban, broadcast
- Referral rewards (one successful referral grants one hour)
- Optional force-join channel check
- Group welcome messages for new members
- Admin-only controls and audit log
- SQLite storage for bot users/configuration

## Requirements
- Python 3.11+
- A Telegram bot token from BotFather
- Firebase Realtime Database with restricted rules
- VPS for the Telegram bot; Android devices send authenticated heartbeat requests to the API

## Quick start (VPS)
```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set BOT_TOKEN, ADMIN_IDS, API_SECRET, etc.
python -m app.main
```

Run the heartbeat API separately:
```bash
uvicorn app.api:app --host 0.0.0.0 --port 8080
```
Put it behind HTTPS using Caddy/Nginx. Do not expose port 8080 directly to the public internet without TLS and firewall controls.

## Firebase setup
1. Create a Firebase project and a Realtime Database.
2. Copy the database URL from Firebase Console.
3. Set `FIREBASE_DATABASE_URL` in `.env`, or use `/firebase_set` in the bot as an admin.
4. Configure database rules so only authenticated service identities can read/write. Never use public read/write rules.
5. For production, use a Firebase service-account JSON file stored outside the repository and set `FIREBASE_CREDENTIALS=/secure/path/service-account.json`.
6. The sample JSON supplied in chat is placeholder configuration, not a real credential.

## Android device integration
A trusted Android companion app should:
- Be installed only on devices whose owner/admin has authorized monitoring.
- Generate a unique random device ID.
- Send `POST /heartbeat` with `X-API-Key: <API_SECRET>` and JSON:
  `{"device_id":"device_001","label":"QA handset","app_version":"1.0.0"}`
- Send a heartbeat every 60 seconds while the monitoring service is active.
- Never read SMS, notifications, OTPs, contacts, or other private content.

The API accepts device IDs only after an admin registers them with `/device_add`.

## Bot commands
User:
- `/start` — register and show status
- `/status` — service status
- `/referral` — personal referral link
- `/history` — own recent device-health events (no message content)

Admin (IDs in `ADMIN_IDS`):
- `/admin` — admin menu
- `/firebase_set <database-url>` — set and validate Firebase URL
- `/firebase_status` — check Firebase connection
- `/device_add <device_id> <label>` — register device
- `/device_revoke <device_id>` — revoke device
- `/devices` — list device health
- `/ban <telegram_user_id>` / `/unban <telegram_user_id>`
- `/broadcast <message>` — broadcast to registered users
- `/forcejoin <@channel_or_-100id>` — enable force join
- `/forcejoin_off` — disable force join

## Android + VPS deployment
The bot and API run on the VPS. Android is a client that calls the HTTPS heartbeat endpoint. For a production Android app, use Kotlin + WorkManager or a foreground service appropriate to your use case and Android version. Obtain clear user consent and display an ongoing monitoring notice where required.

## Important production checklist
- Use HTTPS and rotate `API_SECRET`.
- Keep `.env` and service-account JSON out of Git.
- Restrict `ADMIN_IDS`.
- Configure Firebase security rules and least-privilege service credentials.
- Back up SQLite and Firebase data.
- Add rate limits/WAF at the reverse proxy.
- Use a process manager (systemd) and monitor logs.


## Admin panel and premium controls (updated)
- `/admin` opens an inline-button admin dashboard.
- Firebase, device list, premium, users, broadcast, force-join, admins and settings have panel entries.
- `/premium_add <telegram_user_id> <days>` grants premium.
- `/premium_remove <telegram_user_id>` removes premium.
- `/premium_check <telegram_user_id>` checks premium expiry.
- `/add_admin <telegram_user_id>` and `/remove_admin <telegram_user_id>` manage additional admins.
- `/admins` lists configured admins.
- The initial owner/admin is bootstrapped from `ADMIN_IDS` in `.env`; additional admins are managed from the bot. This avoids locking yourself out.
- Bot token remains outside Python source in `.env` or a secret manager. A running Telegram bot cannot securely change its own token from an in-chat panel; token rotation requires updating the VPS secret and restarting the process.
- Telegram does not allow bots to set arbitrary inline keyboard button background colours. Crimson branding uses message design, labels and emoji; actual button appearance follows the user's Telegram theme.
