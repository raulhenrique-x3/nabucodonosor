"""Configuração: variáveis de ambiente (arquivo .env é carregado se existir)."""
import os

_DEFAULT_URL = (
    "https://www.mercadolivre.com.br/p/MLB75001430"
    "?pdp_filters=item_id%3AMLB4865035777"
)


def _load_env(path: str = ".env") -> None:
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, _, value = line.partition("=")
                    os.environ.setdefault(key.strip(), value.strip().strip('"'))
    except FileNotFoundError:
        pass


_load_env()

# Produto monitorado (seção 2 do escopo)
MELI_ITEM_ID = os.getenv("MELI_ITEM_ID", "MLB4865035777")
MELI_PRODUCT_URL = os.getenv("MELI_PRODUCT_URL", _DEFAULT_URL)
MELI_PRODUCT_NAME = os.getenv(
    "MELI_PRODUCT_NAME", 'Smart TV 4K 50" LG QNED Mini LED AI QNED70 2026'
)
MELI_MODEL = os.getenv("MELI_MODEL", "50QNED70BSA")

# Consulta de preço
MELI_TOKEN = os.getenv("MELI_TOKEN", "").strip()
MELI_CLIENT_ID = os.getenv("MELI_CLIENT_ID", "").strip()
MELI_CLIENT_SECRET = os.getenv("MELI_CLIENT_SECRET", "").strip()
MELI_REDIRECT_URI = os.getenv("MELI_REDIRECT_URI", "https://example.com/callback").strip()
PRICE_INTERVAL = int(os.getenv("PRICE_INTERVAL", "300"))      # ~5 min
PRICE_JITTER = int(os.getenv("PRICE_JITTER", "45"))           # variação ±s
PRICE_MAX_BACKOFF = int(os.getenv("PRICE_MAX_BACKOFF", "2700"))
FETCH_TIMEOUT = int(os.getenv("FETCH_TIMEOUT", "30"))

# Telegram
TG_API_ID = int(os.getenv("TG_API_ID", "0") or 0)
TG_API_HASH = os.getenv("TG_API_HASH", "").strip()
TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN", "").strip()
TG_CHAT_ID = os.getenv("TG_CHAT_ID", "").strip()  # chat privado do usuário (id numérico)
TG_SESSION = os.getenv("TG_SESSION", "nabu_session")
TG_MONITORED = [
    c.strip()
    for c in os.getenv("TG_MONITORED_CHATS", "").replace(";", ",").split(",")
    if c.strip()
]

STORAGE_PATH = os.getenv("STORAGE_PATH", "data/nabu.db")


def meli_ready() -> bool:
    return bool(MELI_ITEM_ID)


def listener_ready() -> bool:
    return TG_API_ID > 0 and bool(TG_API_HASH)


def notifier_ready() -> bool:
    return bool(TG_BOT_TOKEN and TG_CHAT_ID)
