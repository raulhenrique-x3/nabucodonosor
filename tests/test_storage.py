"""Testes do Storage — roda com pytest ou python tests/test_storage.py"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from nabu import storage  # noqa: E402

TMP = os.path.join(tempfile.gettempdir(), "opencode", "nabu_test.db")


def _fresh_db():
    if os.path.exists(TMP):
        os.remove(TMP)
    storage.init(TMP)
    return TMP


def test_price_history_and_last_price():
    db = _fresh_db()
    storage.record_price("MLB123", "ok", price=2499.0, path=db)
    storage.record_price("MLB123", "error", error="timeout", path=db)  # falha não vira preço
    storage.record_price("MLB123", "ok", price=2299.0, path=db)
    assert storage.last_price("MLB123", db) == (2299.0, None)
    low = storage.day_low("MLB123", "1970-01-01", db)
    assert low is None  # sem leitura no dia consultado


def test_offer_dedup_same_message():
    db = _fresh_db()
    offer = {"chat_id": -100111, "message_id": 1, "chat_title": "Promo Brasil",
             "text": "TV LG OLED", "model": "OLED55", "price": 3499.0,
             "link": "https://t.me/x/1", "msg_hash": "abc"}
    assert storage.upsert_offer(offer, db) is True
    assert storage.upsert_offer(offer, db) is False  # mesma mensagem


def test_offer_dedup_same_offer_other_group():
    db = _fresh_db()
    a = {"chat_id": -100111, "message_id": 1, "msg_hash": "h1"}
    b = {"chat_id": -100222, "message_id": 9, "msg_hash": "h1"}  # mesma oferta, outro grupo
    assert storage.upsert_offer(a, db) is True
    assert storage.upsert_offer(b, db) is False


def test_offer_status_update():
    db = _fresh_db()
    offer = {"chat_id": 1, "message_id": 2, "msg_hash": "h2"}
    storage.upsert_offer(offer, db)
    storage.update_offer_status(1, 2, "forwarded", db)
    assert storage.update_offer_status(1, 2, "forwarded", db) is None  # sem erro
    # status refletido
    import sqlite3
    con = sqlite3.connect(db)
    row = con.execute("SELECT status FROM offers WHERE chat_id=1 AND message_id=2").fetchone()
    con.close()
    assert row[0] == "forwarded"


def test_state_roundtrip():
    db = _fresh_db()
    storage.set_state("last_meli_ok", "2026-12-12T10:00:00+00:00", db)
    assert storage.get_state("last_meli_ok", db) == "2026-12-12T10:00:00+00:00"
    storage.set_state("last_meli_ok", "2026-12-12T11:00:00+00:00", db)  # upsert
    assert storage.get_state("last_meli_ok", db).endswith("11:00:00+00:00")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
    print("Todos os testes de storage passaram.")
