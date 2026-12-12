# Nabucodonosor

Personal price and deal monitor:

1. **PriceMonitor** — tracks the price of the Smart TV 4K 50" LG QNED70 (`50QNED70BSA`, item `MLB4865035777`) on Mercado Livre every ~5 minutes (with jitter), keeps a price history and alerts on changes.
2. **TelegramListener** — a user session (Telethon) reads groups/channels in real time; the **OfferDetector** spots LG TV deals and the **NotificationService** (bot) alerts your private chat, forwarding the original message.

A single modular app, no web UI. Telegram is the interface.

> 🇧🇷 Documentação em português: [README.pt-BR.md](README.pt-BR.md)

## Layout

```
nabu/
  config.py             # environment variables (.env)
  storage.py            # SQLite (price history, offers, runtime state)
  offer_detector.py     # LG TV detection, model/price extraction, dedup hash
  price_monitor.py      # ML fetch (official API with token; HTML fallback)
  telegram_listener.py  # user session, real time, message forwarding
  notifier.py           # bot: price and deal alerts (Bot API over HTTPS)
  main.py               # entry point: python -m nabu.main [--status]
scripts/login.py        # one-time Telegram user login
scripts/meli_auth.py    # one-time Mercado Livre OAuth authorization
tests/                  # detector and storage tests
```

## Setup

1. **Python 3.11+** and dependencies (Debian/Ubuntu require a venv):
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **Notification bot**: talk to @BotFather, create a bot, copy the token → `TG_BOT_TOKEN`.
3. **User API credentials**: https://my.telegram.org → *API development tools* → `TG_API_ID` and `TG_API_HASH`.
4. **Configuration**:
   ```
   cp .env.example .env   # edit with the values above
   ```
5. **Telegram user session** (once, interactive — asks for your phone and the code Telegram sends):
   ```
   python scripts/login.py
   ```
   It prints your numeric user id → use it as `TG_CHAT_ID`. Send `/start` to your bot so it can message you.
6. **Mercado Livre token** (recommended, unblocks datacenter IPs):
   - Create a free app at [developers.mercadolibre.com.br](https://developers.mercadolibre.com.br) and register the callback URL `https://example.com/callback` (or set `MELI_REDIRECT_URI`).
   - Put `MELI_CLIENT_ID` and `MELI_CLIENT_SECRET` in `.env`, then:
     ```
     python scripts/meli_auth.py
     ```
   - Open the printed URL, authorize, paste the code. The refresh token is stored and renewed automatically every ~6 h.
7. **Run**:
   ```
   python -m nabu.main
   ```
8. **Tests**:
   ```
   python tests/test_detector.py
   python tests/test_storage.py
   ```
9. **Check both monitors**:
   ```
   python -m nabu.main --status
   ```

## Price monitoring

- With a token (`scripts/meli_auth.py`) it uses the **official API** `/items/{id}` — the stable, sanctioned path. Without one, it fetches the HTML page with a browser user agent and extracts the price from JSON-LD → `itemprop` → `andes-money-amount`.
- Interval: 300 s ± 45 s; on failure, exponential backoff with jitter (capped at 45 min); `429` responses are respected and rescheduled. A failed fetch **never** becomes a price — the last valid value is preserved.
- Changes are only notified with a difference ≥ R$ 0.01 (presentation noise is ignored).

## Telegram offers

- Without `TG_MONITORED_CHATS` it watches **all** your groups/channels; with a list, only those.
- Detection: the `LG` brand + a TV term (`tv`, `oled`, `qned`, `nanocell`, `uhd`, `4k`…) or a recognized model (e.g. `50QNED70BSA`, `OLED55C4PSA`, `65UR7300PSA`). Model and price are extracted when present; posts without them are still forwarded.
- Deduplication: `UNIQUE(chat_id, message_id)` plus a hash of the normalized content (the same deal reposted in another group is ignored).
- Flow: bot alert → original message forwarded to the bot chat (text fallback) → status stored.

## Reliability

- Price/offer history and the last successful run of each task (`last_meli_ok`, `last_tg_ok`) live in SQLite (`data/nabu.db`, WAL) — a restart never repeats notifications nor loses data.
- PriceMonitor and TelegramListener run as independent tasks; one failing does not take down the other.
- Telethon auto-reconnects; the handler catches errors per message.
- Bot API respects rate limits (`retry_after`) with a single retry.
- Security: credentials only in `.env` (not versioned), session file `chmod 600`, never executes received links/content, never logs tokens.

## Notes

- ML blocks **datacenter/VPN IPs** with an anti-bot wall (`account-verification`). From a residential IP the HTML path works; the official API (`scripts/meli_auth.py`) is the definitive fix.
- The Telegram session is personal: whoever holds the `.session` file talks as you. Keep it safe.
