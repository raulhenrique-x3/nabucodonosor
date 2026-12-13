"""Persistência SQLite (leve, migrável para PostgreSQL no futuro)."""
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config

log = logging.getLogger(__name__)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS products(
  item_id TEXT PRIMARY KEY, name TEXT, model TEXT, url TEXT
);
CREATE TABLE IF NOT EXISTS price_history(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  item_id TEXT, checked_at TEXT, status TEXT,
  price REAL, original_price REAL, note TEXT, error TEXT
);
CREATE INDEX IF NOT EXISTS idx_price_checked ON price_history(item_id, checked_at);
CREATE TABLE IF NOT EXISTS offers(
  chat_id INTEGER, message_id INTEGER, chat_title TEXT,
  text TEXT, model TEXT, price REAL, link TEXT, msg_hash TEXT,
  detected_at TEXT, status TEXT,
  PRIMARY KEY(chat_id, message_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_offer_hash ON offers(msg_hash);
CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY, value TEXT);
"""


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _local_now() -> str:
    # Histórico de preços é gravado no horário local: day_low compara com a data local
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(timespec="seconds")


@contextmanager
def _conn(path: str | None = None):
    con = sqlite3.connect(path or config.STORAGE_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init(path: str | None = None) -> None:
    import os
    os.makedirs(os.path.dirname(path or config.STORAGE_PATH) or ".", exist_ok=True)
    with _conn(path) as con:
        con.executescript(_SCHEMA)
        con.execute(
            "INSERT OR IGNORE INTO products VALUES (?,?,?,?)",
            (config.MELI_ITEM_ID, config.MELI_PRODUCT_NAME, config.MELI_MODEL,
             config.MELI_PRODUCT_URL),
        )
    con2 = sqlite3.connect(path or config.STORAGE_PATH)
    con2.execute("PRAGMA journal_mode=WAL")
    con2.close()
    log.info("Storage inicializado")


def record_price(item_id: str, status: str, price=None, original=None, note=None,
                 error=None, path: str | None = None) -> None:
    with _conn(path) as con:
        con.execute(
            "INSERT INTO price_history(item_id, checked_at, status, price, original_price,"
            " note, error) VALUES (?,?,?,?,?,?,?)",
            (item_id, _local_now(), status, price, original, note, error),
        )


def offers_count(day: str | None = None, path: str | None = None) -> int:
    """Total de ofertas (ou as detectadas em um dia, filtro por data UTC)."""
    q = "SELECT COUNT(*) FROM offers"
    args: tuple = ()
    if day:
        q += " WHERE substr(detected_at,1,10)=?"
        args = (day,)
    with _conn(path) as con:
        return con.execute(q, args).fetchone()[0]


def last_price(item_id: str, path: str | None = None):
    """Último preço válido registrado (ou None)."""
    with _conn(path) as con:
        row = con.execute(
            "SELECT price, original_price FROM price_history"
            " WHERE item_id=? AND status='ok' ORDER BY id DESC LIMIT 1",
            (item_id,),
        ).fetchone()
    return (row["price"], row["original_price"]) if row else (None, None)


def day_low(item_id: str, day: str, path: str | None = None):
    """Menor preço válido de um dia local (YYYY-MM-DD)."""
    with _conn(path) as con:
        row = con.execute(
            "SELECT MIN(price) AS low FROM price_history"
            " WHERE item_id=? AND status='ok' AND substr(checked_at,1,10)=?",
            (item_id, day),
        ).fetchone()
    return row["low"] if row else None


def upsert_offer(o: dict, path: str | None = None) -> bool:
    """Grava oferta; False se for duplicata (mesma mensagem ou mesmo conteúdo)."""
    with _conn(path) as con:
        try:
            con.execute(
                "INSERT INTO offers(chat_id, message_id, chat_title, text, model, price,"
                " link, msg_hash, detected_at, status) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (o["chat_id"], o["message_id"], o.get("chat_title"), o.get("text"),
                 o.get("model"), o.get("price"), o.get("link"), o["msg_hash"],
                 _utcnow(), o.get("status", "detected")),
            )
            return True
        except sqlite3.IntegrityError:
            return False


def update_offer_status(chat_id: int, message_id: int, status: str,
                        path: str | None = None) -> None:
    with _conn(path) as con:
        con.execute(
            "UPDATE offers SET status=? WHERE chat_id=? AND message_id=?",
            (status, chat_id, message_id),
        )


def set_state(key: str, value: str, path: str | None = None) -> None:
    with _conn(path) as con:
        con.execute(
            "INSERT INTO state(key, value) VALUES (?,?)"
            " ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )


def get_state(key: str, path: str | None = None) -> str | None:
    with _conn(path) as con:
        row = con.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
    return row["value"] if row else None
