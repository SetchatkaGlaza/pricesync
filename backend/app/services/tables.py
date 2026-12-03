"""Чтение табличных источников: XLSX, XLS, CSV (автоопределение кодировки и разделителя)."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path

from .normalizer import clean_text, parse_price

MAX_ROWS = 200_000


@dataclass
class Table:
    rows: list[list] = field(default_factory=list)  # все строки листа (сырые значения)
    sheets: list[str] = field(default_factory=list)
    sheet: str | None = None
    header_row: int = 0  # индекс строки заголовков (0-based)

    @property
    def headers(self) -> list[str]:
        if not self.rows:
            return []
        hdr = self.rows[self.header_row] if self.header_row < len(self.rows) else []
        width = max((len(r) for r in self.rows[self.header_row:self.header_row + 50]), default=len(hdr))
        out = []
        for i in range(width):
            name = clean_text(hdr[i]) if i < len(hdr) else ""
            out.append(name or f"Колонка {i + 1}")
        return out

    @property
    def data_rows(self) -> list[tuple[int, list]]:
        """(номер строки в файле начиная с 1, значения)"""
        return [(i + 1, r) for i, r in enumerate(self.rows) if i > self.header_row]

    def to_json(self) -> dict:
        return {"rows": self.rows, "sheets": self.sheets, "sheet": self.sheet, "header_row": self.header_row}

    @classmethod
    def from_json(cls, data: dict) -> Table:
        return cls(rows=data["rows"], sheets=data.get("sheets", []), sheet=data.get("sheet"), header_row=data.get("header_row", 0))


def _cell(v):
    if v is None:
        return None
    if isinstance(v, (int, float, str)):
        return v
    return str(v)


def read_xlsx(path: Path, sheet: str | None = None) -> Table:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        names = wb.sheetnames
        ws = wb[sheet] if sheet in names else wb[names[0]]
        rows: list[list] = []
        for r in ws.iter_rows(values_only=True):
            rows.append([_cell(v) for v in r])
            if len(rows) >= MAX_ROWS:
                break
        while rows and not any(clean_text(v) for v in rows[-1]):
            rows.pop()
        return Table(rows=rows, sheets=names, sheet=ws.title)
    finally:
        wb.close()


def read_xls(path: Path, sheet: str | None = None) -> Table:
    import xlrd

    book = xlrd.open_workbook(str(path))
    names = book.sheet_names()
    sh = book.sheet_by_name(sheet) if sheet in names else book.sheet_by_index(0)
    rows = [[_cell(v) for v in sh.row_values(i)] for i in range(min(sh.nrows, MAX_ROWS))]
    return Table(rows=rows, sheets=names, sheet=sh.name)


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1251"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def sniff_delimiter(text: str) -> str:
    """Выбирает разделитель, который встречается одинаковое число раз в большинстве строк (устойчивее csv.Sniffer)."""
    lines = [ln for ln in text.splitlines()[:30] if ln.strip()]
    best, best_score = ";", (-1.0, -1)
    for d in (";", "\t", ",", "|"):
        counts = [ln.count(d) for ln in lines]
        if not counts or max(counts) == 0:
            continue
        mode = max(set(counts), key=counts.count)
        if mode == 0:
            continue
        score = (counts.count(mode) / len(counts), mode)
        if score > best_score:
            best, best_score = d, score
    return best


def read_csv_bytes(raw: bytes) -> Table:
    text = _decode(raw)
    delim = sniff_delimiter(text)
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    rows = [list(r) for _, r in zip(range(MAX_ROWS), reader)]
    while rows and not any(clean_text(v) for v in rows[-1]):
        rows.pop()
    return Table(rows=rows, sheets=["CSV"], sheet="CSV")


def read_table(path: Path, sheet: str | None = None) -> Table:
    ext = path.suffix.lower()
    if ext in (".xlsx", ".xlsm"):
        t = read_xlsx(path, sheet)
    elif ext == ".xls":
        t = read_xls(path, sheet)
    elif ext in (".csv", ".txt", ".tsv"):
        t = read_csv_bytes(path.read_bytes())
    else:
        raise ValueError(f"Неподдерживаемый формат файла: {ext}. Поддерживаются XLSX, XLS, CSV, XML (CommerceML), ZIP.")
    t.header_row = detect_header_row(t.rows)
    return t


_HEADER_HINTS = ("артикул", "код", "sku", "наимен", "назван", "товар", "цена", "price", "остат", "налич", "кол", "номенклатур", "model", "модель")


def detect_header_row(rows: list[list], scan: int = 30) -> int:
    """Ищет строку заголовков: много текстовых ячеек и есть ключевые слова. Пропускает «шапку» прайса."""
    best, best_score = 0, -1.0
    for i, row in enumerate(rows[:scan]):
        cells = [clean_text(v) for v in row]
        filled = [c for c in cells if c]
        if len(filled) < 2:
            continue
        textual = sum(1 for c in filled if parse_price(c) is None)
        hints = sum(1 for c in filled if any(h in c.lower() for h in _HEADER_HINTS))
        score = hints * 3 + textual - (len(filled) - textual) * 2
        if score > best_score:
            best, best_score = i, score
    return best
