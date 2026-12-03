"""Нормализация «грязных» данных из прайсов поставщиков: артикулы, цены, остатки."""
from __future__ import annotations

import math
import re

# Кириллические буквы, визуально совпадающие с латиницей (частая ошибка в артикулах)
_LOOKALIKES = str.maketrans({
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O",
    "Р": "P", "С": "C", "Т": "T", "Х": "X", "У": "Y", "Ё": "E",
})
_DASHES = str.maketrans({"–": "-", "—": "-", "‐": "-", "−": "-", "_": "-"})
_SPACES_RE = re.compile(r"[\s\u00a0\u202f]+")


def clean_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        if value.is_integer():
            return str(int(value))
    return _SPACES_RE.sub(" ", str(value)).strip()


def norm_sku(value) -> str:
    """'  bs-10 234 ' -> 'BS-10234', 'ВSH-1' (кириллица) -> 'BSH-1', 10234.0 -> '10234'."""
    s = clean_text(value)
    if not s:
        return ""
    s = s.upper().translate(_LOOKALIKES).translate(_DASHES)
    s = _SPACES_RE.sub("", s)
    if re.fullmatch(r"\d+\.0+", s):
        s = s.split(".")[0]
    return s


_PRICE_JUNK_RE = re.compile(r"(руб\.?|р\.|₽|rub|usd|eur|cny|\$|€|¥)", re.IGNORECASE)


def parse_price(value) -> float | None:
    """Разбор цены: 1250, '1 250,50 ₽', '1.250,50', '1,250.50', '$12.5'. Возвращает None, если это не цена."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and math.isnan(value):
            return None
        return round(float(value), 4) if value >= 0 else None
    s = _PRICE_JUNK_RE.sub("", str(value))
    s = _SPACES_RE.sub("", s).replace("'", "")
    if not s:
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")  # 1.250,50
        else:
            s = s.replace(",", "")  # 1,250.50
    elif "," in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) == 3 and len(parts[0]) <= 3 and parts[0] != "0":
            s = s.replace(",", "")  # 1,250 -> тысячи
        else:
            s = s.replace(",", ".")
    try:
        num = float(s)
    except ValueError:
        return None
    if num < 0 or math.isinf(num) or math.isnan(num):
        return None
    return round(num, 4)


_ZERO_WORDS = ("нет", "отсутств", "под заказ", "ожида", "закончил", "no", "out")
_YES_WORDS = ("много", "есть", "в наличии", "налич", "да", "yes", "in stock", "+")


def parse_qty(value, text_available: int = 10) -> int | None:
    """Остаток: 5, '5 шт', '>50', '10+', 'много' -> text_available, 'нет' / 'под заказ' -> 0."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and math.isnan(value):
            return None
        return max(0, int(value))
    s = clean_text(value).lower()
    if not s:
        return None
    if s in {"-", "—", "0"}:
        return 0
    m = re.search(r"\d+(?:[.,]\d+)?", s.replace(" ", ""))
    if m:
        return max(0, int(float(m.group(0).replace(",", "."))))
    if any(w in s for w in _ZERO_WORDS):
        return 0
    if any(w in s for w in _YES_WORDS):
        return text_available
    return None
