"""Генерация демо-прайсов поставщиков, согласованных с демо-каталогом.
Каждый прайс специально содержит «грязные» данные, чтобы показать нормализацию и защитные механизмы."""
from __future__ import annotations

import csv
import io
import random
import zipfile
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from .catalog import BRANDS, DemoItem, generate_catalog

BRANDS_NEW = BRANDS[:6]

CYR = str.maketrans({"B": "В", "H": "Н", "M": "М", "K": "К", "T": "Т", "P": "Р", "E": "Е", "C": "С", "X": "Х", "A": "А"})


def _sellable(items: list[DemoItem]) -> list[DemoItem]:
    return [x for x in items if x.kind != "variable"]


def build_main_xlsx(path: Path) -> dict:
    """Прайс «ТехноСнаб» (XLSX): шапка, разделы-категории, РРЦ + закупка, разные форматы артикулов и остатков."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    rnd = random.Random(7)
    items = _sellable(generate_catalog())
    chosen = items[:1300] + [x for x in items if x.kind == "variation"][:45]
    wb = Workbook()
    ws = wb.active
    ws.title = "Прайс"
    ws.append([f"Прайс-лист ООО «ТехноСнаб» на {date(2026, 12, 1):%d.%m.%Y}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append(["Цены указаны в рублях с НДС. Остатки на складе в Москве."])
    ws.append([])
    headers = ["№", "Артикул", "Наименование товара", "Ед.", "Цена закупки, руб.", "РРЦ, руб.", "Наличие"]
    ws.append(headers)
    for c in ws[4]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E78")
        c.alignment = Alignment(horizontal="center")
    stats = {"rows": 0, "changed_expected": 0}
    n = 0
    last_cat = None
    for idx, it in enumerate(chosen):
        if it.category != last_cat and idx % 97 == 0:
            ws.append([it.category.upper()])  # строка-раздел
            last_cat = it.category
        n += 1
        roll = rnd.random()
        rrc = it.price if roll < 0.3 else round(it.price * rnd.uniform(0.92, 1.12))
        purchase = round(rrc * rnd.uniform(0.58, 0.74), 2)
        sku = it.sku
        fmt = rnd.random()
        if fmt < 0.06:
            sku = sku.lower()
        elif fmt < 0.10:
            sku = " " + sku.replace("-", " - ") + " "
        elif fmt < 0.13:
            sku = sku.translate(CYR)  # кириллица вместо латиницы
        qty_roll = rnd.random()
        qty: object
        if qty_roll < 0.08:
            qty = "нет"
        elif qty_roll < 0.12:
            qty = "под заказ"
        elif qty_roll < 0.18:
            qty = ">50"
        elif qty_roll < 0.22:
            qty = "много"
        else:
            qty = rnd.randint(0, 80)
        price_cell: object = rrc
        if rnd.random() < 0.05:
            price_cell = f"{rrc:,.2f}".replace(",", " ").replace(".", ",")  # "1 250,00"
        ws.append([n, sku, it.name, "шт", purchase, price_cell, qty])
    # опечатки в прайсе: цена x10 и /10 - сработает защита от резких изменений
    for it, k in ((items[1310], 10), (items[1311], 0.1), (items[1312], 9.8)):
        n += 1
        ws.append([n, it.sku, it.name, "шт", round(it.price * k * 0.65, 2), round(it.price * k), 5])
    # новые товары, которых нет на сайте
    novelties = [("Аккумулятор", "18V {ah}.0 Ач Li-Ion"), ("Зарядное устройство", "быстрое 18V, {ah} А"),
                 ("Набор аккумуляторов", "2 × 18V {ah}.0 Ач"), ("Гайковерт ударный аккумуляторный", "18V, {nm} Нм"),
                 ("Мультитул аккумуляторный", "12V, {ah}.0 Ач")]
    for i in range(40):
        n += 1
        brand, code = BRANDS_NEW[i % len(BRANDS_NEW)]
        kind, spec = novelties[i % len(novelties)]
        p = round(rnd.uniform(1500, 18000), -1) - 10
        ws.append([n, f"{code}-{70001 + i}", f"{kind} {brand} {spec.format(ah=2 + i % 4, nm=200 + 50 * (i % 6))}", "шт",
                   round(p * 0.65, 2), p, rnd.randint(1, 30)])
    # товары без артикула, но с похожим названием (нечеткое сопоставление)
    for it in items[1320:1326]:
        n += 1
        words = it.name.split()
        fuzzy_name = " ".join(words[:-2] + [words[-1], words[-2]]) if len(words) > 3 else it.name
        ws.append([n, "", fuzzy_name.replace("Bosch", "BOSCH"), "шт", round(it.price * 0.62, 2), round(it.price * 1.05), 7])
    # ошибки и дубли
    ws.append([n + 1, "BSH-99999", "Набор оснастки Bosch X-Line 34 предм.", "шт", None, "уточняйте", 3])
    ws.append([n + 2, None, None, "шт", 100, 200, 1])
    ws.append([n + 3, items[5].sku, items[5].name, "шт", 1, items[5].price, 4])  # дубль артикула
    widths = [6, 14, 60, 6, 18, 14, 12]
    for col, w in zip("ABCDEFG", widths):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A5"
    wb.save(path)
    return stats


def build_usd_csv(path: Path) -> None:
    """Прайс импортера в долларах: CSV, кодировка Windows-1251, разделитель «;», только закупочные цены."""
    rnd = random.Random(11)
    items = [x for x in _sellable(generate_catalog()) if any(w in x.name for w in ("Генератор", "Компрессор", "Пылесос"))]
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["Код товара", "Номенклатура", "Цена, USD", "Остаток на складе"])
    for it in items:
        usd = round(it.price / 85 * rnd.uniform(0.63, 0.75), 2)  # итог с наценкой: от -10% до +8% к цене сайта
        w.writerow([it.sku, it.name, f"{usd:.2f}".replace(".", ","), rnd.choice([0, 2, 5, 8, 12, "10+", "нет"])])
    path.write_bytes(buf.getvalue().encode("cp1251"))


def build_commerceml(dir_: Path) -> tuple[bytes, bytes]:
    """Выгрузка из 1С: import.xml (товары) + offers.xml (цены и остатки), CommerceML 2.05."""
    rnd = random.Random(23)
    items = _sellable(generate_catalog())[200:500]
    ns = 'xmlns="urn:1C.ru:commerceml_2" ВерсияСхемы="2.05" ДатаФормирования="2026-12-01T06:00:00"'
    goods, offers = [], []
    for i, it in enumerate(items):
        gid = f"a1b2c3d4-0000-4000-8000-{i:012d}"
        goods.append(f"<Товар><Ид>{gid}</Ид><Артикул>{escape(it.sku)}</Артикул><Наименование>{escape(it.name)}</Наименование>"
                     f"<БазоваяЕдиница Код=\"796\">шт</БазоваяЕдиница></Товар>")
        price = it.price if rnd.random() < 0.4 else round(it.price * rnd.uniform(0.95, 1.08))
        qty = rnd.randint(0, 40)
        offers.append(f"<Предложение><Ид>{gid}</Ид><Артикул>{escape(it.sku)}</Артикул><Наименование>{escape(it.name)}</Наименование>"
                      f"<Цены><Цена><Представление>{price} RUB за шт</Представление><ИдТипаЦены>retail</ИдТипаЦены>"
                      f"<ЦенаЗаЕдиницу>{price}</ЦенаЗаЕдиницу><Валюта>RUB</Валюта><Единица>шт</Единица></Цена></Цены>"
                      f"<Количество>{qty}</Количество></Предложение>")
    imp = (f'<?xml version="1.0" encoding="UTF-8"?>\n<КоммерческаяИнформация {ns}><Каталог><Ид>catalog-1</Ид>'
           f'<Наименование>Основной каталог товаров</Наименование><Товары>{"".join(goods)}</Товары></Каталог></КоммерческаяИнформация>')
    off = (f'<?xml version="1.0" encoding="UTF-8"?>\n<КоммерческаяИнформация {ns}><ПакетПредложений><Ид>catalog-1#</Ид>'
           f'<Наименование>Пакет предложений</Наименование><ТипыЦен><ТипЦены><Ид>retail</Ид><Наименование>Розничная</Наименование>'
           f'<Валюта>RUB</Валюта></ТипЦены></ТипыЦен><Предложения>{"".join(offers)}</Предложения></ПакетПредложений></КоммерческаяИнформация>')
    (dir_ / "import.xml").write_bytes(imp.encode("utf-8"))
    (dir_ / "offers.xml").write_bytes(off.encode("utf-8"))
    with zipfile.ZipFile(dir_ / "1c_exchange.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("import.xml", imp)
        zf.writestr("offers.xml", off)
    return imp.encode(), off.encode()


SAMPLE_FILES = {
    "supplier_technosnab.xlsx": "Прайс «ТехноСнаб»: 1 400+ строк, РРЦ и закупка, грязные артикулы, опечатки, новинки",
    "importer_usd.csv": "Прайс импортера: CSV в Windows-1251, цены в USD, только закупка",
    "import.xml": "1С CommerceML: каталог товаров",
    "offers.xml": "1С CommerceML: цены и остатки",
    "1c_exchange.zip": "1С CommerceML: архив import.xml + offers.xml",
}
# Как файлы выглядят во «Входящих»: имя, которое прислал поставщик, и краткое описание
SAMPLE_INBOX = {
    "supplier_technosnab.xlsx": ("Прайс_ТехноСнаб_01.12.2026.xlsx", "ООО «ТехноСнаб» · XLSX · 1 397 строк: РРЦ, закупка, остатки"),
    "importer_usd.csv": ("GlobalTools_price_USD_dec2026.csv", "ООО «ГлобалТулс» · CSV, Windows-1251 · закупка в USD"),
    "offers.xml": ("import.xml + offers.xml", "1С:Управление торговлей 11 · CommerceML 2.05 · 300 позиций"),
    "1c_exchange.zip": ("Обмен_1С_УТ11_01.12.2026.zip", "Архив выгрузки 1С: каталог, цены и остатки"),
}
# Прямые ссылки на прайсы поставщиков (имитация файлов на сайте поставщика), раздаются по /feeds/...
FEEDS = {"sklad-partner/price.xlsx": "supplier_technosnab.xlsx"}


def ensure_samples(target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    if not (target / "supplier_technosnab.xlsx").exists():
        build_main_xlsx(target / "supplier_technosnab.xlsx")
    if not (target / "importer_usd.csv").exists():
        build_usd_csv(target / "importer_usd.csv")
    if not (target / "offers.xml").exists():
        build_commerceml(target)
