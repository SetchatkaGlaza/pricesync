import pytest

from app.services.normalizer import norm_sku, parse_price, parse_qty


@pytest.mark.parametrize("raw,expected", [
    ("  bs-10 234 ", "BS-10234"), ("ВSН-10001", "BSH-10001"), (10234.0, "10234"), ("ab_12–3", "AB-12-3"), (None, ""),
])
def test_norm_sku(raw, expected):
    assert norm_sku(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    (1250, 1250.0), ("1 250,50 ₽", 1250.5), ("1.250,50", 1250.5), ("1,250.50", 1250.5), ("$12.5", 12.5),
    ("12,5", 12.5), ("1,250", 1250.0), ("0,5", 0.5), ("уточняйте", None), ("", None), (-5, None), ("1 590 руб.", 1590.0),
])
def test_parse_price(raw, expected):
    assert parse_price(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    (5, 5), ("5 шт", 5), (">50", 50), ("10+", 10), ("много", 10), ("есть", 10), ("нет", 0), ("под заказ", 0),
    ("-", 0), (None, None), ("", None), (3.7, 3), (-2, 0),
])
def test_parse_qty(raw, expected):
    assert parse_qty(raw) == expected
