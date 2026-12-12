"""PriceMonitor: consulta o preço do produto no Mercado Livre.

Estratégia (seção 5): API oficial com token quando disponível; HTML como fallback.
Falha de consulta NUNCA vira preço — o último valor válido é preservado.
"""
import asyncio
import json
import logging
import random
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests

from . import config, notifier, storage

log = logging.getLogger(__name__)
_TZ = ZoneInfo("America/Sao_Paulo")

_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "pt-BR,pt;q=0.9",
}


@dataclass
class Snapshot:
    price: float
    original: float | None = None
    note: str | None = None


class FetchError(Exception):
    """Consulta não confiável (rede, bloqueio, HTML alterado, preço ausente)."""


def _now_local() -> str:
    return datetime.now(_TZ).strftime("%d/%m/%Y %H:%M:%S")


def _day_local() -> str:
    return datetime.now(_TZ).strftime("%Y-%m-%d")


def _load_token() -> str | None:
    return storage.get_state("meli_access_token") or config.MELI_TOKEN or None


def _refresh_token() -> str | None:
    """Renova o token via refresh_token (API oficial do ML)."""
    rt = storage.get_state("meli_refresh_token")
    if not (rt and config.MELI_CLIENT_ID and config.MELI_CLIENT_SECRET):
        return None
    try:
        r = requests.post(
            "https://api.mercadolibre.com/oauth/token",
            data={"grant_type": "refresh_token", "refresh_token": rt,
                  "client_id": config.MELI_CLIENT_ID,
                  "client_secret": config.MELI_CLIENT_SECRET},
            timeout=config.FETCH_TIMEOUT)
    except requests.RequestException as exc:
        log.error("Renovação de token falhou (rede): %s", exc)
        return None
    data = r.json() if r.status_code == 200 else {}
    if data.get("access_token"):
        storage.set_state("meli_access_token", data["access_token"])
        if data.get("refresh_token"):
            storage.set_state("meli_refresh_token", data["refresh_token"])
        log.info("Token do Mercado Livre renovado")
        return data["access_token"]
    log.error("Renovação de token falhou: %s — rode scripts/meli_auth.py",
              data.get("message", r.status_code))
    return None


def _api_fetch(session: requests.Session, item_id: str, token: str) -> Snapshot:
    try:
        r = session.get(
            f"https://api.mercadolibre.com/items/{item_id}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=config.FETCH_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise FetchError(f"conexão/timeout: {exc}") from exc
    if r.status_code == 401:  # token expirado: renova e tenta uma única vez
        new = _refresh_token()
        if new and new != token:
            return _api_fetch(session, item_id, new)
        raise FetchError("token do Mercado Livre inválido — rode scripts/meli_auth.py")
    if r.status_code == 429:
        retry = r.headers.get("Retry-After", "")
        raise FetchError(f"API limitada (429){', Retry-After=' + retry if retry else ''}")
    if r.status_code == 404:
        raise FetchError("item não encontrado (404)")
    if r.status_code != 200:
        raise FetchError(f"HTTP inesperado {r.status_code}")
    try:
        data = r.json()
    except ValueError as exc:
        raise FetchError("resposta não-JSON da API") from exc
    price = data.get("price")
    if not isinstance(price, (int, float)) or price <= 0:
        raise FetchError("preço ausente ou inválido na resposta da API")
    inst = data.get("installments") or {}
    note = (f"parcelado: {inst.get('quantity')}x {brl_safe(inst.get('amount'))}"
            if inst.get("quantity") else None)
    return Snapshot(float(price), data.get("original_price"), note)


def brl_safe(v):
    return f"R$ {v:,.2f}" if isinstance(v, (int, float)) else None


_LD_PRICE_RE = re.compile(r'"price"\s*:\s*([\d.]+)')
_FRACTION_RE = re.compile(
    r'andes-money-amount__fraction[^>]*>([\d.]+)<'
    r'(?:.*?andes-money-amount__cents[^>]*>,(\d{2})<)?', re.S)


def _html_fetch(session: requests.Session, url: str) -> Snapshot:
    try:
        r = session.get(url, timeout=config.FETCH_TIMEOUT, allow_redirects=True)
    except requests.RequestException as exc:
        raise FetchError(f"conexão/timeout: {exc}") from exc
    if r.status_code == 429:
        raise FetchError("página limitada (429)")
    if r.status_code != 200:
        raise FetchError(f"HTTP inesperado {r.status_code}")
    html = r.text

    # 1) JSON-LD com offers.price (estrutura estável do ML)
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>',
                         html, re.S):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        queue = [data]
        while queue:
            node = queue.pop()
            if isinstance(node, dict):
                offers = node.get("offers")
                if isinstance(offers, dict) and isinstance(offers.get("price"),
                                                           (int, float)):
                    return Snapshot(float(offers["price"]))
                if isinstance(node.get("price"), (int, float)) and node.get("@type"):
                    return Snapshot(float(node["price"]))
                queue.extend(v for v in node.values() if isinstance(v, (dict, list)))
            elif isinstance(node, list):
                queue.extend(node)

    # 2) meta itemprop price
    m = re.search(r'itemprop="price"[^>]*content="([\d.]+)"', html)
    if m:
        return Snapshot(float(m.group(1)))

    # 3) bloco de valor andes (preço exibido)
    m = _FRACTION_RE.search(html)
    if m:
        whole = m.group(1).replace(".", "")
        cents = m.group(2) or "0"
        return Snapshot(int(whole) + int(cents) / 100)

    raise FetchError("estrutura da página não reconhecida (HTML alterado?)")


def fetch_snapshot(session: requests.Session, item_id: str, url: str) -> Snapshot:
    token = _load_token()
    if token:
        return _api_fetch(session, item_id, token)
    return _html_fetch(session, url)


async def _notify_change(previous, current: Snapshot) -> None:
    day_low = storage.day_low(config.MELI_ITEM_ID, _day_local())
    diff = current.price - (previous or 0)
    pct = (diff / previous * 100) if previous else 0.0
    ok = await asyncio.to_thread(
        notifier.send_price_alert,
        previous=previous, current=current.price, diff=diff, pct=pct,
        day_low=day_low, when=_now_local(),
    )
    if ok:
        log.info("Notificação de alteração enviada (%.2f -> %.2f)",
                 previous if previous is not None else -1, current.price)


async def price_loop(session: requests.Session | None = None) -> None:
    session = session or requests.Session()
    session.headers.update(_HEADERS)
    failures = 0  # backoff exponencial com jitter nas falhas
    while True:
        item_id, url = config.MELI_ITEM_ID, config.MELI_PRODUCT_URL
        delay = config.PRICE_INTERVAL + random.uniform(-config.PRICE_JITTER,
                                                       config.PRICE_JITTER)
        try:
            snap = await asyncio.to_thread(fetch_snapshot, session, item_id, url)
        except FetchError as exc:
            failures += 1
            backoff = min(config.PRICE_MAX_BACKOFF,
                          config.PRICE_INTERVAL * 2 ** failures)
            delay = max(delay, backoff + random.uniform(0, config.PRICE_JITTER))
            await asyncio.to_thread(storage.record_price, item_id, "error",
                                    error=str(exc))
            log.warning("Consulta falhou (%s); última leitura preservada; "
                        "próxima tentativa em %.0fs", exc, delay)
            await asyncio.sleep(delay)
            continue

        prev, prev_original = await asyncio.to_thread(
            storage.last_price, item_id)
        await asyncio.to_thread(
            storage.record_price, item_id, "ok", snap.price,
            snap.original, snap.note)
        await asyncio.to_thread(
            storage.set_state, "last_meli_ok", datetime.now(timezone.utc).isoformat(timespec="seconds"))
        failures = 0

        if prev is None:
            await asyncio.to_thread(notifier.send_first_reading,
                                    snap.price, _now_local())
            log.info("Primeira leitura: %.2f", snap.price)
        elif abs(snap.price - prev) >= 0.01:  # tolerância: ruído de apresentação não é mudança
            await _notify_change(prev, snap)
            log.info("Preço alterado: %.2f -> %.2f", prev, snap.price)
        else:
            log.info("Preço estável em %.2f", snap.price)

        await asyncio.sleep(delay)
