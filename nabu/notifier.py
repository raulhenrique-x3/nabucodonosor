"""NotificationService: envio de alertas pelo bot (Bot API via HTTPS)."""
import logging
import time

import requests

from . import config

log = logging.getLogger(__name__)
_API = "https://api.telegram.org/bot{token}/{method}"

_bot_username: str | None = None


def brl(value) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _call(method: str, payload: dict) -> dict | None:
    try:
        r = requests.post(
            _API.format(token=config.TG_BOT_TOKEN, method=method),
            json=payload,
            timeout=config.FETCH_TIMEOUT,
        )
        data = r.json()
        if data.get("ok"):
            return data
        # Limitação da API: aguarda retry_after e tenta uma única vez de novo
        if r.status_code == 429 and data.get("parameters", {}).get("retry_after"):
            wait = min(int(data["parameters"]["retry_after"]), 60)
            log.warning("Bot limitado (429), aguardando %ss", wait)
            time.sleep(wait)
            return _call(method, payload)
        log.error("Bot API %s falhou: %s", method, data.get("description"))
    except requests.RequestException as exc:
        log.error("Bot API %s erro de rede: %s", method, exc)
    return None


def get_me() -> str | None:
    """Username do bot (usado para encaminhar mensagens ao chat privado)."""
    global _bot_username
    if _bot_username is None:
        data = _call("getMe", {})
        if data:
            _bot_username = data["result"]["username"]
            log.info("Bot autenticado: @%s", _bot_username)
    return _bot_username


def send(text: str) -> bool:
    if not config.notifier_ready():
        log.error("TG_BOT_TOKEN/TG_CHAT_ID não configurados — notificação perdida")
        return False
    data = _call("sendMessage", {
        "chat_id": config.TG_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "link_preview_options": {"is_disabled": False},
    })
    return data is not None


def send_price_alert(*, previous, current, diff, pct, day_low, when, stable=False) -> bool:
    if stable:
        return True  # preço inalterado não gera notificação
    direction = "Redução" if diff < 0 else "Aumento"
    prev_txt = brl(previous) if previous is not None else "—"
    low_txt = brl(day_low) if day_low is not None else brl(current)
    return send(
        f"<b>Nabucodonosor | Monitoramento de preço</b>\n\n"
        f"<b>{config.MELI_PRODUCT_NAME}</b>\n"
        f"Modelo: <code>{config.MELI_MODEL}</code>\n\n"
        f"• Preço anterior: {prev_txt}\n"
        f"• Preço atual: <b>{brl(current)}</b>\n"
        f"• {direction}: {brl(abs(diff))} ({pct:+.1f}%)\n"
        f"• Menor preço do dia: {low_txt}\n\n"
        f"Consultado em: {when}\n"
        f'<a href="{config.MELI_PRODUCT_URL}">Ver produto no Mercado Livre</a>'
    )


def send_first_reading(current, when) -> bool:
    return send(
        f"<b>Nabucodonosor | Monitoramento de preço</b>\n\n"
        f"<b>{config.MELI_PRODUCT_NAME}</b>\n"
        f"Modelo: <code>{config.MELI_MODEL}</code>\n\n"
        f"• Preço atual: <b>{brl(current)}</b>\n"
        f"• Menor preço do dia: {brl(current)}\n\n"
        f"Primeira leitura em: {when}\n"
        f'<a href="{config.MELI_PRODUCT_URL}">Ver produto no Mercado Livre</a>'
    )


def send_offer_alert(*, model, size, price, chat_title, link) -> bool:
    product = "LG "
    product += f"{model or (size + '\"' if size else 'TV')}"
    watched = (f"\n🎯 <b>Modelo monitorado ({config.MELI_MODEL})!</b>"
               if model == config.MELI_MODEL else "")
    return send(
        f"<b>Nabucodonosor | Nova oferta de TV LG</b>\n\n"
        f"• Produto: <b>{product}</b>\n"
        f"• Preço anunciado: {brl(price) if price else '—'}\n"
        f"• Origem: {chat_title or '—'}\n"
        f"• Identificação: Oferta de televisão LG.{watched}\n"
        + (f'\n<a href="{link}">Ver mensagem original</a>' if link else "")
    )
