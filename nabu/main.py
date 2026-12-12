"""Nabucodonosor — ponto de entrada.

Executa PriceMonitor e TelegramListener como tarefas independentes.
Uso: python -m nabu.main [--status]
"""
import asyncio
import logging
import sys

from . import config, storage
from .price_monitor import price_loop
from .telegram_listener import TelegramListener

log = logging.getLogger("nabu")


def _status() -> None:
    storage.init()
    print("== Nabucodonosor | status ==")
    for key in ("last_meli_ok", "last_tg_ok", "last_price"):
        print(f"{key}: {storage.get_state(key) or '—'}")


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    storage.init()
    log.info("Nabucodonosor iniciado")

    tasks = []
    if config.notifier_ready():
        from . import notifier
        me = await asyncio.to_thread(notifier.get_me)
        if not me:
            log.error("Bot inacessível — verifique TG_BOT_TOKEN")
        elif not config.meli_ready() and not config.listener_ready():
            log.error("Nada para monitorar: configure MELI_ITEM_ID ou TG_API_ID/HASH")
        if config.meli_ready():
            tasks.append(asyncio.create_task(price_loop(), name="price"))
            log.info("PriceMonitor agendado (item %s, ~%ds + jitter)",
                     config.MELI_ITEM_ID, config.PRICE_INTERVAL)
        if config.listener_ready():
            tasks.append(asyncio.create_task(TelegramListener().run(),
                                             name="listener"))
            log.info("TelegramListener agendado")
    else:
        log.error("Notificações desabilitadas: defina TG_BOT_TOKEN e TG_CHAT_ID")

    if not tasks:
        log.error("Nenhum monitor ativo — encerrando")
        return
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for name, result in zip([t.get_name() for t in tasks], results):
        if isinstance(result, Exception):
            log.error("Componente %s encerrou com erro: %r", name, result)
    log.info("Nabucodonosor encerrado")


if __name__ == "__main__":
    if "--status" in sys.argv:
        _status()
    else:
        try:
            asyncio.run(main())
        except KeyboardInterrupt:
            pass
