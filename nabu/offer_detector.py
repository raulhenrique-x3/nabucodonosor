"""Identificação de ofertas de televisores LG em texto (seção 3 do escopo)."""
import hashlib
import re

# Séries conhecidas de TVs LG (não exaustivo — serve de base, não de lista fixa)
_SERIES = (
    r"(?:OLED|QNED|NANO(?:CELL)?|UT|UR|UN|UM|UP|UQ|US|LH|LM|LN|LS|LK|SM|SK|SL|SQ)"
)
_SIZE = r"(?:4[3]|5[05]|6[5]|7[057]|8[6])"

BRAND_RE = re.compile(r"\bLG\b", re.I)
TV_TERM_RE = re.compile(
    r"\b(tv|tvs|televisores?|televisao|televisão|oled|qned|nanocell|uhd|4k|8k)\b", re.I
)
MODEL_RE = re.compile(
    rf"\b({_SIZE}?{_SERIES}\d{{2}}[A-Z0-9]{{0,8}})\b", re.I
)
PRICE_RE = re.compile(r"R\$\s*([\d.]{0,9}\d)(?:,(\d{2}))?")
SIZE_RE = re.compile(r"\b(4[3]|5[05]|6[5]|7[057]|8[6])\s?(?:\"|”|polegadas?)", re.I)


def is_lg_tv(text: str) -> bool:
    """Marca LG + termo de TV (ou um modelo de TV reconhecido)."""
    if not text or not BRAND_RE.search(text):
        return False
    return bool(TV_TERM_RE.search(text) or MODEL_RE.search(text))


def extract_model(text: str) -> str | None:
    m = MODEL_RE.search(text)
    if not m:
        return None
    return re.sub(r"\s+", "", m.group(1)).upper()


def extract_size(text: str) -> str | None:
    m = SIZE_RE.search(text)
    return m.group(1) if m else None


def extract_price(text: str) -> float | None:
    m = PRICE_RE.search(text)
    if not m:
        return None
    whole = m.group(1).replace(".", "") or "0"
    cents = m.group(2) or "0"
    return int(whole) + int(cents) / 100


def msg_hash(text: str) -> str:
    """Hash do conteúdo normalizado — detecta a mesma oferta em grupos diferentes."""
    norm = re.sub(r"[^\w]", "", text.lower())
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:16]


def analyze(text: str) -> dict:
    """Resultado completo para uma mensagem."""
    return {
        "is_lg_tv": is_lg_tv(text),
        "model": extract_model(text),
        "size": extract_size(text),
        "price": extract_price(text),
        "msg_hash": msg_hash(text),
    }
