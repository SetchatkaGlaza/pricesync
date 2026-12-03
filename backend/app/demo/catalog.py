"""Детерминированный генератор каталога магазина инструмента «ИнструментПро» и прайсов поставщиков к нему.
Одинаковое зерно -> одинаковые данные: прайсы из samples/ всегда совпадают с демо-магазином."""
from __future__ import annotations

import random
from dataclasses import dataclass

TYPES = [
    ("Дрель-шуруповерт", "Шуруповерты", 3500, 15000), ("Перфоратор", "Перфораторы", 4500, 25000),
    ("Угловая шлифмашина", "Шлифмашины", 2500, 12000), ("Лобзик электрический", "Пилы", 2500, 9000),
    ("Пила циркулярная", "Пилы", 4000, 16000), ("Шлифмашина эксцентриковая", "Шлифмашины", 2500, 11000),
    ("Строительный фен", "Электроинструмент", 1500, 6000), ("Лазерный уровень", "Измерительный инструмент", 2000, 20000),
    ("Набор бит", "Оснастка", 300, 2500), ("Сверло по бетону SDS-plus", "Оснастка", 90, 900),
    ("Диск отрезной по металлу", "Оснастка", 60, 700), ("Удлинитель на катушке", "Электрика", 600, 3500),
    ("Рулетка измерительная", "Измерительный инструмент", 150, 1500), ("Молоток слесарный", "Ручной инструмент", 300, 2000),
    ("Отвертка аккумуляторная", "Шуруповерты", 1200, 5000), ("Краскопульт электрический", "Электроинструмент", 1800, 9000),
    ("Пылесос строительный", "Уборочная техника", 5000, 30000), ("Генератор бензиновый", "Генераторы", 15000, 90000),
    ("Компрессор масляный", "Компрессоры", 7000, 40000), ("Набор торцевых головок", "Ручной инструмент", 1200, 9000),
]
BRANDS = [("Bosch", "BSH"), ("Makita", "MKT"), ("DeWalt", "DWT"), ("Metabo", "MTB"), ("Интерскол", "INT"),
          ("Зубр", "ZBR"), ("Hammer", "HMR"), ("Ryobi", "RYB"), ("Patriot", "PTR"), ("Вихрь", "VHR"),
          ("Elitech", "ELT"), ("Stayer", "STR")]
SIZES = ["44-46", "48-50", "52-54"]

N_SIMPLE = 1500
N_VARIABLE = 20


@dataclass
class DemoItem:
    sku: str
    name: str
    category: str
    price: float
    stock: int
    kind: str = "simple"         # simple | variable | variation
    parent_sku: str | None = None
    attribute: str | None = None


def _pretty(v: float) -> float:
    if v < 1000:
        return float(int(v / 10) * 10 + 9)
    return float(int(v / 100) * 100 + 90)


# Код типа инструмента: (латиница для Bosch/Metabo/Stayer, латиница для Makita/Hammer/Patriot/Ryobi, кириллица для российских брендов)
CODES = {
    "Дрель-шуруповерт": ("SR", "DF", "ДА"), "Перфоратор": ("BH", "HR", "П"), "Угловая шлифмашина": ("WS", "GA", "УШМ"),
    "Лобзик электрический": ("ST", "JV", "ЛЭ"), "Пила циркулярная": ("KS", "HS", "ДП"),
    "Шлифмашина эксцентриковая": ("EX", "BO", "ЭШМ"), "Строительный фен": ("HG", "HG", "ФЭ"),
    "Лазерный уровень": ("LL", "SK", "ЛУ"), "Отвертка аккумуляторная": ("O", "TD", "ОА"),
    "Краскопульт электрический": ("PFS", "PS", "КРП"), "Пылесос строительный": ("AS", "VC", "ПСС"),
    "Генератор бензиновый": ("GE", "EG", "БГ"), "Компрессор масляный": ("CO", "AC", "КМ"),
}


def _model(rnd: random.Random, brand: str, tname: str) -> str:
    lat, lat2, ru = CODES[tname]
    n2, n3 = rnd.randint(10, 99), rnd.randint(100, 999)
    cordless = tname in ("Дрель-шуруповерт", "Отвертка аккумуляторная") or rnd.random() < 0.3
    if brand == "Bosch":
        return f"G{lat} {rnd.choice(['12V', '18V'])}-{rnd.choice([15, 30, 45, 55, 60, 90, 150])} Professional" if cordless \
            else f"G{lat} {rnd.choice([600, 750, 850, 1200, 1400, 2200])} Professional"
    if brand == "Makita":
        return f"{'D' if cordless else ''}{lat2}{n3}{rnd.choice(['Z', 'DWAE', 'RFE', 'K', ''])}"
    if brand == "DeWalt":
        return f"D{'C' if cordless else 'W'}{lat2[0]}{n3}{rnd.choice(['N', 'P2', 'D2', 'M2', ''])}"
    if brand == "Metabo":
        return f"{lat} {n2} {rnd.choice(['LT', 'LTX', 'Quick', 'Plus', 'BL'])}"
    if brand == "Интерскол":
        return f"{ru}-{n2}/{n3}{rnd.choice(['ЭР', 'М', 'Э', ''])}"
    if brand == "Зубр":
        return f"{ru}-{n3}{rnd.choice(['-К', '-Н', ' Мастер', ''])}"
    if brand == "Hammer":
        return f"{rnd.choice(['Flex ', 'Premium ', ''])}{lat2}{n3}{rnd.choice(['A', 'LE', ''])}"
    if brand == "Ryobi":
        return f"{'R18' if cordless else 'R'}{lat2}{rnd.randint(2, 7)}-{rnd.choice(['0', '120S', '252S'])}"
    if brand == "Patriot":
        return f"{lat2} {n3}{rnd.choice(['Li', 'ES', 'UES', ''])}"
    if brand == "Вихрь":
        return f"{ru}-{n2}{rnd.choice(['Л-2К', 'У', 'Э', ''])}"
    if brand == "Elitech":
        return f"{ru} {n2}{rnd.choice(['БЛ', 'Л', 'Е', ''])}"
    return f"{lat}-{n2}{rnd.choice(['-2', 'K', ''])}"  # Stayer


def _accessory(rnd: random.Random, brand: str, tname: str) -> str | None:
    c = rnd.choice
    return {
        "Набор бит": lambda: f"Набор бит {brand} {c([10, 19, 32, 43, 65])} предм.",
        "Сверло по бетону SDS-plus": lambda: f"Сверло по бетону SDS-plus {brand} {c([5, 6, 8, 10, 12, 14])}×{c([110, 160, 210, 260])} мм",
        "Диск отрезной по металлу": lambda: f"Диск отрезной по металлу {brand} {c([115, 125, 150, 180, 230])}×{c(['1,0', '1,2', '1,6', '2,0'])}×22,2 мм",
        "Удлинитель на катушке": lambda: f"Удлинитель на катушке {brand} {c([3, 4])} розетки, {c([20, 30, 40, 50])} м",
        "Рулетка измерительная": lambda: f"Рулетка {brand} {c([3, 5, 8, 10])} м × {c([16, 19, 25])} мм",
        "Молоток слесарный": lambda: f"Молоток слесарный {brand} {c([300, 500, 800, 1000])} г",
        "Набор торцевых головок": lambda: f"Набор торцевых головок {brand} 1/2\", {c([24, 46, 82, 94, 108])} предм.",
    }.get(tname, lambda: None)()


def generate_catalog() -> list[DemoItem]:
    rnd = random.Random(20261201)
    items: list[DemoItem] = []
    seen: set[str] = set()
    for i in range(N_SIMPLE):
        tname, cat, lo, hi = TYPES[i % len(TYPES)]
        brand, code = BRANDS[rnd.randrange(len(BRANDS))]
        name = _accessory(rnd, brand, tname) or f"{tname} {brand} {_model(rnd, brand, tname)}"
        alt = random.Random(i)  # separate RNG: retries don't shift prices/stocks of the following items
        tries = 0
        while name in seen and tries < 25:
            name = _accessory(alt, brand, tname) or f"{tname} {brand} {_model(alt, brand, tname)}"
            tries += 1
        for suffix in ("", " (Pro)", " (в кейсе)", " (блистер)", " (2 шт.)", " (5 шт.)", " (10 шт.)", f" арт. {code}{10001 + i}"):
            if name + suffix not in seen:
                name += suffix
                break
        seen.add(name)
        price = _pretty(rnd.uniform(lo, hi))
        stock = 0 if rnd.random() < 0.12 else rnd.randint(1, 60)
        items.append(DemoItem(f"{code}-{10001 + i}", name, cat, price, stock))
    for j in range(N_VARIABLE):
        brand, code = BRANDS[j % len(BRANDS)]
        psku = f"KMB-{9001 + j}"
        pname = f"Комбинезон рабочий {brand} {rnd.choice(['Pro', 'Мастер', 'Standard', 'Winter'])} {rnd.choice(['синий', 'серый', 'черный', 'оранжевый'])}"
        if pname in seen:  # same brand/line/color twice: differentiate by fabric, like real catalogs do
            pname += " (усиленный)" if pname + " (усиленный)" not in seen else " (с капюшоном)"
        seen.add(pname)
        base = _pretty(rnd.uniform(1800, 6500))
        items.append(DemoItem(psku, pname, "Спецодежда", 0, 0, "variable"))
        for s in SIZES:
            items.append(DemoItem(f"{psku}-{s.split('-')[0]}", f"{pname} ({s})", "Спецодежда", base,
                                  rnd.randint(0, 25), "variation", psku, s))
    return items
