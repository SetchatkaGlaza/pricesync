import pytest

from app.services.pricing import calc_price, merge_rules, round_price


@pytest.mark.parametrize("value,mode,expected", [
    (1243.2, "none", 1243.2), (1243.2, "1", 1244), (1243, "10", 1250), (1243, "100", 1300), (1243, "end9", 1249),
    (1249, "end9", 1249), (1243, "end90", 1290), (1295, "end90", 1390), (1243, "end99", 1299), (1250, "50", 1250),
])
def test_round(value, mode, expected):
    assert round_price(value, mode) == expected


def test_markup_currency_and_rounding():
    rules = merge_rules({"price_source": "purchase", "markup_percent": 45, "round_mode": "end90", "currency_buffer_percent": 2})
    price, err = calc_price(None, 100, 92.0, rules)  # 100 USD * 92 * 1.02 * 1.45 = 13 606.8 -> 13 690
    assert err is None and price == 13690


def test_min_margin_floor():
    rules = merge_rules({"price_source": "price", "min_margin_percent": 30})
    price, _ = calc_price(1000, 900, 1.0, rules)  # РРЦ ниже закупки + 30%
    assert price == 1170


def test_missing_purchase():
    rules = merge_rules({"price_source": "purchase"})
    assert calc_price(1000, None, 1.0, rules) == (None, "Нет цены закупки")
