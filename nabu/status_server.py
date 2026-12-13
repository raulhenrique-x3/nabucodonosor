"""Página de status do Nabucodonosor — somente leitura, apenas localhost.

nginx faz o proxy (com basic auth) em https://nabucodonosorbot.duckdns.org
Conteúdo do chat dos grupos NUNCA é exposto aqui (seção 9 do escopo).
"""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from html import escape
from zoneinfo import ZoneInfo

from . import config, storage

_BIND = ("127.0.0.1", 8100)
_TZ = ZoneInfo("America/Sao_Paulo")


def _ago(iso: str | None) -> str:
    if not iso:
        return "nunca"
    try:
        delta = int((datetime.now(timezone.utc) -
                     datetime.fromisoformat(iso)).total_seconds())
    except ValueError:
        return iso
    if delta < 60:
        return f"há {delta}s"
    if delta < 3600:
        return f"há {delta // 60}min"
    if delta < 86400:
        return f"há {delta // 3600}h {(delta % 3600) // 60}min"
    return f"há {delta // 86400}d"


def _page() -> str:
    storage.init()
    meli_ok = _ago(storage.get_state("last_meli_ok"))
    tg_ok = _ago(storage.get_state("last_tg_ok"))
    price, original = storage.last_price(config.MELI_ITEM_ID)
    today = datetime.now(_TZ).strftime("%Y-%m-%d")
    low = storage.day_low(config.MELI_ITEM_ID, today)
    offers_today = storage.offers_count(today)
    offers_total = storage.offers_count()

    def brl(v) -> str:
        return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") \
            if v is not None else "—"

    return f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="60">
<title>Nabucodonosor | Status</title>
<style>
body{{font-family:system-ui,sans-serif;background:#111;color:#eee;max-width:640px;
margin:40px auto;padding:0 20px}}
h1{{font-size:1.4rem}} .card{{background:#1d1d1d;border-radius:10px;padding:16px;
margin-bottom:16px}} .ok{{color:#4caf50}} .stale{{color:#ffb74d}}
dl{{display:grid;grid-template-columns:auto auto;gap:6px 16px}}
dt{{color:#999}} dd{{margin:0;text-align:right}}
</style>
<h1>🐢 Nabucodonosor</h1>
<div class="card"><dl>
<dt>Monitor de preço (Meli)</dt><dd class="ok">{escape(meli_ok)}</dd>
<dt>Listener (Telegram)</dt><dd class="ok">{escape(tg_ok)}</dd>
<dt>Ofertas hoje / total</dt><dd>{offers_today} / {offers_total}</dd>
</dl></div>
<div class="card"><dl>
<dt>Produto</dt><dd>{escape(config.MELI_MODEL)}</dd>
<dt>Último preço</dt><dd><b>{brl(price)}</b></dd>
<dt>Menor preço hoje</dt><dd>{brl(low)}</dd>
<dt>Preço original</dt><dd>{brl(original)}</dd>
</dl></div>
<em style="color:#777">Atualiza a cada 60s · dados somente leitura</em>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = _page().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # nginx access log já cobre; silencia stdout
        pass


if __name__ == "__main__":
    print(f"status server em http://{_BIND[0]}:{_BIND[1]}", flush=True)
    ThreadingHTTPServer(_BIND, Handler).serve_forever()
