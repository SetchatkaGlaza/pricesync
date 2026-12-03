"""Разбор выгрузки 1С в формате CommerceML 2.x (import.xml + offers.xml) в таблицу для общего конвейера."""
from __future__ import annotations

import io
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from .tables import Table

HEADERS = ["Ид 1С", "Артикул", "Наименование", "Цена", "Валюта", "Остаток"]


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(el, name: str) -> str | None:
    for c in el:
        if _local(c.tag) == name:
            return (c.text or "").strip()
    return None


def _find(el, name: str):
    for c in el:
        if _local(c.tag) == name:
            return c
    return None


def parse_import(data: bytes) -> dict[str, dict]:
    """import.xml: Ид -> {sku, name}. Потоковый разбор (iterparse), экономно по памяти."""
    goods: dict[str, dict] = {}
    for _, el in ET.iterparse(io.BytesIO(data), events=("end",)):
        if _local(el.tag) == "Товар":
            gid = _child_text(el, "Ид")
            if gid:
                goods[gid] = {"sku": _child_text(el, "Артикул") or "", "name": _child_text(el, "Наименование") or ""}
            el.clear()
    return goods


def parse_offers(data: bytes) -> list[dict]:
    offers = []
    for _, el in ET.iterparse(io.BytesIO(data), events=("end",)):
        if _local(el.tag) != "Предложение":
            continue
        oid = _child_text(el, "Ид") or ""
        price = currency = None
        prices = _find(el, "Цены")
        if prices is not None:
            first = _find(prices, "Цена")
            if first is not None:
                price = _child_text(first, "ЦенаЗаЕдиницу")
                currency = _child_text(first, "Валюта")
        qty = _child_text(el, "Количество")
        if qty is None:  # CommerceML 2.08+: Остатки/Остаток/Склад/Количество
            rest = _find(el, "Остатки")
            if rest is not None:
                total = 0.0
                for node in rest.iter():
                    if _local(node.tag) == "Количество" and node.text:
                        try:
                            total += float(node.text.replace(",", "."))
                        except ValueError:
                            pass
                qty = str(total)
        offers.append({"id": oid, "sku": _child_text(el, "Артикул"), "name": _child_text(el, "Наименование"),
                       "price": price, "currency": currency or "RUB", "qty": qty})
        el.clear()
    return offers


def build_table(import_xml: bytes | None, offers_xml: bytes) -> Table:
    goods = parse_import(import_xml) if import_xml else {}
    rows: list[list] = [HEADERS]
    for o in parse_offers(offers_xml):
        base_id = o["id"].split("#")[0]
        g = goods.get(o["id"]) or goods.get(base_id) or {}
        sku = o["sku"] or g.get("sku") or ""
        name = o["name"] or g.get("name") or ""
        cur = (o["currency"] or "RUB").upper().replace("РУБ", "RUB")
        rows.append([o["id"], sku, name, o["price"], cur, o["qty"]])
    return Table(rows=rows, sheets=["CommerceML"], sheet="CommerceML", header_row=0)


def table_from_files(files: dict[str, bytes]) -> Table:
    """files: имя -> содержимое. Поддерживает отдельные XML и ZIP-архив с ними."""
    flat: dict[str, bytes] = {}
    for name, data in files.items():
        if name.lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                for n in zf.namelist():
                    if n.lower().endswith(".xml"):
                        flat[Path(n).name.lower()] = zf.read(n)
        else:
            flat[Path(name).name.lower()] = data
    offers = next((v for k, v in flat.items() if k.startswith("offers")), None)
    imp = next((v for k, v in flat.items() if k.startswith("import")), None)
    if offers is None:
        # возможно, одиночный файл с предложениями под другим именем
        for v in flat.values():
            if b"\xd0\x9f\xd1\x80\xd0\xb5\xd0\xb4\xd0\xbb\xd0\xbe\xd0\xb6\xd0\xb5\xd0\xbd\xd0\xb8\xd0\xb5" in v:  # «Предложение»
                offers = v
                break
    if offers is None:
        raise ValueError("Не найден offers.xml (пакет предложений 1С с ценами и остатками)")
    return build_table(imp, offers)
