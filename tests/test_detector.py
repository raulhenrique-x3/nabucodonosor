"""Testes do OfferDetector — roda com pytest ou python tests/test_detector.py"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from nabu import offer_detector as od  # noqa: E402


def test_detects_lg_tv():
    assert od.is_lg_tv("Smart TV LG 50\" QNED70 por R$ 2.299,00")
    assert od.is_lg_tv("LG OLED C4 55 polegadas imperdível")
    assert od.is_lg_tv("TV 4K LG 65UR7300PSA na promoção")
    assert od.is_lg_tv("https://mercadolivre.com.br/oferta LG 50QNED70BSA R$ 2.299,00")


def test_rejects_non_tv():
    assert not od.is_lg_tv("Fone bluetooth LG TONE Flex")
    assert not od.is_lg_tv("Air Fryer LG por R$ 399,00")
    assert not od.is_lg_tv("Smart TV Samsung 55\" OLED")
    assert not od.is_lg_tv("")
    assert not od.is_lg_tv("Monitor LG UltraGear 27\"")
    # Monitor sem termo de TV — deliberado: só TVs passam


def test_extract_model():
    assert od.extract_model("LG 50QNED70BSA Smart TV") == "50QNED70BSA"
    assert od.extract_model("TV LG OLED55C4PSA") == "OLED55C4PSA"
    assert od.extract_model("LG 65UR7300PSA") == "65UR7300PSA"
    assert od.extract_model("Smart TV LG QNED80 55\"") == "QNED80"
    assert od.extract_model("TV LG sem modelo na descrição") is None


def test_extract_price():
    assert od.extract_price("por R$ 2.299,00 à vista") == 2299.0
    assert od.extract_price("R$ 1.099,90") == 1099.9
    assert od.extract_price("R$2.299") == 2299.0
    assert od.extract_price("R$ 349,00") == 349.0
    assert od.extract_price("sem preço") is None


def test_extract_size():
    assert od.extract_size('TV LG 50" QNED') == "50"
    assert od.extract_size("OLED 65 polegadas") == "65"
    assert od.extract_size("LG TV") is None


def test_hash_dedup_across_groups():
    t1 = "TV LG OLED 55\" R$ 3.499,00!!!"
    t2 = "tv  lg   oled 55” r$ 3.499,00!!!"
    assert od.msg_hash(t1) == od.msg_hash(t2)


def test_analyze_full():
    info = od.analyze("Smart TV LG 50QNED70BSA por R$ 2.299,00")
    assert info["is_lg_tv"] and info["model"] == "50QNED70BSA"
    assert info["price"] == 2299.0 and info["msg_hash"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
    print("Todos os testes do detector passaram.")
