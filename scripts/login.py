"""Autenticação única da sessão de usuário do Telegram.

Cria o arquivo de sessão usado pelo TelegramListener. Rodar uma vez:
    python scripts/login.py
O código enviado ao seu Telegram é usado apenas aqui — não é armazenado.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from nabu import config  # noqa: E402


def main() -> None:
    if not config.listener_ready():
        print("Defina TG_API_ID e TG_API_HASH no arquivo .env primeiro.")
        print("Obtenha em https://my.telegram.org -> API development tools.")
        sys.exit(1)
    from telethon import TelegramClient

    def ask_phone() -> str:
        v = input("Número de telefone do SEU Telegram (ex: +5511999999999): ").strip()
        if ":" in v:
            print("Isso parece um token de bot — NÃO use-o aqui.")
            print("A sessão precisa ser da sua conta pessoal (telefone).")
            sys.exit(1)
        return v

    client = TelegramClient(config.TG_SESSION, config.TG_API_ID, config.TG_API_HASH)
    client.start(phone=ask_phone)  # interativo: telefone e código enviados ao seu Telegram
    me = client.loop.run_until_complete(client.get_me())
    print(f"\nSessão criada: {config.TG_SESSION}.session")
    print(f"Seu id de usuário (use como TG_CHAT_ID no .env): {me.id}")
    print("Protegendo o arquivo de sessão...")
    try:
        os.chmod(f"{config.TG_SESSION}.session", 0o600)
    except OSError:
        pass
    client.loop.run_until_complete(client.disconnect())


if __name__ == "__main__":
    main()
