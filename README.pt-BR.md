# Nabucodonosor

> 🇺🇸 English documentation: [README.md](README.md)

Monitoramento inteligente de preços e promoções:

1. **PriceMonitor** — acompanha o preço da Smart TV 4K 50" LG QNED70 (`50QNED70BSA`, item `MLB4865035777`) no Mercado Livre, a cada ~5 minutos com jitter, gravando histórico e avisando alterações.
2. **TelegramListener** — sessão de usuário (Telethon) lê grupos/canais em tempo real; o **OfferDetector** identifica ofertas de TVs LG e o **NotificationService** (bot) alerta no chat privado, encaminhando a mensagem original.

Uma única aplicação modular, sem interface web. Telegram é a interface.

## Estrutura

```
nabu/
  config.py             # variáveis de ambiente (.env)
  storage.py            # SQLite (histórico de preços, ofertas, estado)
  offer_detector.py     # identificação de TVs LG, modelo, preço, dedup por hash
  price_monitor.py      # consulta ML (API oficial com token; HTML como fallback)
  telegram_listener.py  # sessão de usuário, tempo real, encaminhamento
  notifier.py           # bot: alertas de preço e ofertas (Bot API HTTPS)
  main.py               # entrada: python -m nabu.main [--status]
scripts/login.py        # autenticação única da sessão de usuário do Telegram
scripts/meli_auth.py    # autorização única (OAuth) no Mercado Livre
tests/                  # testes do detector e do storage
```

## Setup

1. **Python 3.11+** e dependências (Debian/Ubuntu exigem venv):
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **Bot de notificações**: fale com o @BotFather, crie o bot, copie o token → `TG_BOT_TOKEN`.
3. **Credenciais de API de usuário**: em https://my.telegram.org → *API development tools* → `TG_API_ID` e `TG_API_HASH`.
4. **Configuração**:
   ```
   cp .env.example .env   # edite com os valores acima
   ```
5. **Sessão de usuário do Telegram** (uma vez, interativa — pede telefone e o código enviado pelo Telegram):
   ```
   python scripts/login.py
   ```
   O script imprime seu id numérico → use como `TG_CHAT_ID`. Envie `/start` ao seu bot para ele poder lhe escrever.
6. **Token do Mercado Livre** (recomendado, destrava IPs de datacenter):
   - Crie um aplicativo gratuito em [developers.mercadolibre.com.br](https://developers.mercadolibre.com.br) e cadastre a callback `https://example.com/callback` (ou defina `MELI_REDIRECT_URI`).
   - Coloque `MELI_CLIENT_ID` e `MELI_CLIENT_SECRET` no `.env`, depois:
     ```
     python scripts/meli_auth.py
     ```
   - Abra a URL impressa, autorize e cole o código. O refresh_token fica salvo e é renovado sozinho a cada ~6 h.
7. **Executar**:
   ```
   python -m nabu.main
   ```
8. **Testes**:
   ```
   python tests/test_detector.py
   python tests/test_storage.py
   ```
9. **Verificar os dois monitores**:
   ```
   python -m nabu.main --status
   ```

## Preço no Mercado Livre

- Com token (`scripts/meli_auth.py`) usa a **API oficial** `/items/{id}` — caminho estável e permitido. Sem token, consulta a página HTML com User-Agent de navegador e extrai o preço de JSON-LD → `itemprop` → bloco `andes-money-amount`.
- Intervalo: 300 s ± 45 s; em falha, backoff exponencial com jitter (cap 45 min); `429` respeita o limite e reprograma. Consulta falha **nunca** vira preço — o último valor válido é preservado.
- Mudança só é notificada com diferença ≥ R$ 0,01 (ruído de apresentação é ignorado).

## Ofertas no Telegram

- Sem `TG_MONITORED_CHATS`, monitora **todos** os grupos/canais do usuário; com lista, só os configurados.
- Detecção: marca `LG` + termo de TV (`tv`, `oled`, `qned`, `nanocell`, `uhd`, `4k`…) ou um modelo reconhecido (ex.: `50QNED70BSA`, `OLED55C4PSA`, `65UR7300PSA`). Modelo e preço `R$` extraídos quando presentes; sem eles, encaminha mesmo assim.
- Deduplicação: `UNIQUE(chat_id, message_id)` + hash do conteúdo normalizado (mesma oferta repostada em outro grupo é ignorada).
- Fluxo: alerta do bot → encaminhamento da mensagem original ao chat do bot (fallback: texto) → status gravado.

## Confiabilidade

- Histórico de preços e ofertas, e a última execução bem-sucedida de cada tarefa (`last_meli_ok`, `last_tg_ok`) ficam em SQLite (`data/nabu.db`, WAL) — reinício não repete notificações nem perde dados.
- PriceMonitor e TelegramListener rodam como tarefas independentes; falha de um não derruba o outro.
- Telethon reconecta automaticamente; o handler captura erros por mensagem.
- Bot API respeita limite (`retry_after`) com uma retentativa.
- Segurança: credenciais só em `.env` (não versionado), sessão com `chmod 600`, sem execução de links/conteúdo recebido, sem log de tokens.

## Observações

- Consultas ao ML a partir de **IP de datacenter/VPN** caem na verificação anti-bot do ML (`account-verification`). Da rede residencial o caminho HTML funciona; a API oficial (`scripts/meli_auth.py`) é a solução definitiva.
- A sessão do Telegram é pessoal: quem tiver o arquivo `.session` fala como você no Telegram. Mantenha-o seguro.
