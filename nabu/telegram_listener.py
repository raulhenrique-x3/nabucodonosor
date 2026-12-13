"""TelegramListener: sessão de usuário (Telethon) monitorando grupos/canais.

Componente separado do PriceMonitor: falha em um não derruba o outro.
"""
import asyncio
import logging

from telethon import TelegramClient, events, types

from . import config, notifier, offer_detector, storage

log = logging.getLogger(__name__)


def _message_link(chat, message) -> str | None:
    if getattr(chat, "username", None):
        return f"https://t.me/{chat.username}/{message.id}"
    if getattr(chat, "id", None) is not None:
        internal = str(chat.id).removeprefix("-100")
        return f"https://t.me/c/{internal}/{message.id}"
    return None


def is_watched_chat(chat) -> bool:
    """Grupos e canais; conversas privadas (usuários/bots) são ignoradas.

    Bot = types.User com bot=True no Telethon — checar só types.User cobre ambos.
    """
    return chat is not None and not isinstance(chat, types.User)


class TelegramListener:
    def __init__(self):
        self.client = TelegramClient(
            config.TG_SESSION, config.TG_API_ID, config.TG_API_HASH)

    async def run(self) -> None:
        await self.client.start()  # usa sessão salva; não pede credenciais aqui
        me = await self.client.get_me()
        log.info("Sessão de usuário ativa: id=%s", me.id)
        await asyncio.to_thread(storage.set_state, "last_tg_ok",
                                self._stamp())

        if config.TG_MONITORED:
            log.info("Monitorando chats configurados: %s", config.TG_MONITORED)
        else:
            # Sem lista configurada: monitora todos os grupos/canais do usuário
            count = 0
            async for dialog in self.client.iter_dialogs():
                if not isinstance(dialog.entity, types.User):
                    count += 1
            log.info("Monitorando todos os grupos/canais (%s diálogos)", count)

        self.client.add_event_handler(self.on_message, events.NewMessage())
        await self.client.run_until_disconnected()
        await asyncio.to_thread(storage.set_state, "last_tg_ok", self._stamp())

    @staticmethod
    def _stamp() -> str:
        from datetime import datetime, timezone
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    async def on_message(self, event) -> None:
        try:
            chat = await event.get_chat()
            if not is_watched_chat(chat):
                return
            msg = event.message
            text = msg.raw_text or ""
            if not text:
                return
            await asyncio.to_thread(storage.set_state, "last_tg_ok",
                                    self._stamp())

            info = offer_detector.analyze(text)
            if not info["is_lg_tv"]:
                return

            log.info("Oferta LG detectada em %s (msg %s)", chat.title, msg.id)
            link = _message_link(chat, msg)
            offer = {
                "chat_id": chat.id,
                "message_id": msg.id,
                "chat_title": chat.title,
                "text": text,
                "model": info["model"],
                "price": info["price"],
                "link": link,
                "msg_hash": info["msg_hash"],
            }
            if not await asyncio.to_thread(storage.upsert_offer, offer):
                log.info("Duplicata ignorada: %s (hash %s)",
                         offer.get("chat_title"), info["msg_hash"])
                return

            sent = await asyncio.to_thread(
                notifier.send_offer_alert, model=info["model"], size=info["size"],
                price=info["price"], chat_title=chat.title, link=link)
            await asyncio.to_thread(storage.update_offer_status, chat.id, msg.id,
                                    "notified" if sent else "notify_failed")
            if not sent:
                return

            # Encaminha a mensagem original (preserva imagens/links) ao chat do bot
            bot_user = await asyncio.to_thread(notifier.get_me)
            if bot_user:
                try:
                    await self.client.forward_messages(
                        bot_user, msg, event.chat_id)
                    status = "forwarded"
                except Exception as exc:  # erro no encaminhamento não perde o alerta
                    log.warning("Encaminhamento falhou (%s); enviando texto", exc)
                    status = "text_fallback"
                    await asyncio.to_thread(notifier.send, text[:4000])
            else:
                status = "forward_unavailable"
            await asyncio.to_thread(storage.update_offer_status,
                                    chat.id, msg.id, status)
            log.info("Oferta processada: %s", status)
        except Exception:
            log.exception("Erro ao processar mensagem de %s", event.chat_id)
