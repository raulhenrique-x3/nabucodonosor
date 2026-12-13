"""Teste do filtro de chats do listener — pytest ou python tests/test_listener.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from nabu.telegram_listener import is_watched_chat  # noqa: E402
from telethon import types  # noqa: E402


def test_watched_chats():
    assert is_watched_chat(types.Channel(id=-100123, title="Promo Brasil",
                                         photo=None, date=0))
    assert is_watched_chat(types.Channel(id=-100456, title="Canal Promo",
                                         photo=None, date=0))
    assert is_watched_chat(types.Chat(id=-2001, title="Grupo pequeno",
                                      photo=None, date=0,
                                      participants_count=10, version=1))


def test_ignored_chats():
    assert not is_watched_chat(None)
    assert not is_watched_chat(types.User(id=1, first_name="Eu"))
    assert not is_watched_chat(types.User(id=2, first_name="Bot", bot=True))


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
    print("Todos os testes do listener passaram.")
