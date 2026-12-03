"""Хранилище загруженных источников: оригинальные файлы + разобранная таблица (JSON)."""
from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from ..config import settings
from . import commerceml
from .mapping import suggest_mapping
from .normalizer import clean_text
from .tables import Table, detect_header_row, read_table

MAX_FILE_MB = 50
ALLOWED = (".xlsx", ".xlsm", ".xls", ".csv", ".txt", ".tsv", ".xml", ".zip")


def _dir(token: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", token or ""):
        raise ValueError("Неверный идентификатор загрузки")
    return settings.data_dir / "uploads" / token


def _parse(folder: Path, sheet: str | None = None) -> tuple[Table, str]:
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.name != "table.json")
    if not files:
        raise ValueError("Файлы не найдены")
    xmlish = [p for p in files if p.suffix.lower() in (".xml", ".zip")]
    if xmlish:
        table = commerceml.table_from_files({p.name: p.read_bytes() for p in xmlish})
        return table, "commerceml"
    table = read_table(files[0], sheet)
    return table, "table"


def save_files(files: list[tuple[str, bytes]], source_label: str | None = None) -> str:
    if not files:
        raise ValueError("Нет файлов")
    token = uuid.uuid4().hex
    folder = _dir(token)
    folder.mkdir(parents=True)
    try:
        for name, data in files:
            safe = Path(name).name or "file"
            if Path(safe).suffix.lower() not in ALLOWED:
                raise ValueError(f"Формат «{Path(safe).suffix}» не поддерживается. Допустимо: XLSX, XLS, CSV, XML (1С), ZIP")
            if len(data) > MAX_FILE_MB * 1024 * 1024:
                raise ValueError(f"Файл больше {MAX_FILE_MB} МБ")
            (folder / safe).write_bytes(data)
        table, kind = _parse(folder)
        if len(table.rows) < 2:
            raise ValueError("В файле нет данных")
        meta = {"kind": kind, "filename": source_label or ", ".join(Path(n).name for n, _ in files), **table.to_json()}
        (folder / "table.json").write_text(json.dumps(meta, ensure_ascii=False, default=str), encoding="utf-8")
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return token


def google_sheet_export(url: str) -> str:
    m = re.search(r"docs\.google\.com/spreadsheets/d/([A-Za-z0-9_-]+)", url)
    if not m:
        return url
    gid = re.search(r"[#&?]gid=(\d+)", url)
    return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=xlsx" + (f"&gid={gid.group(1)}" if gid else "")


def fetch_url(url: str) -> str:
    """Скачивает прайс по ссылке (прямая ссылка на файл или Google Таблица с доступом по ссылке)."""
    if (url or "").startswith(("/demo-files/", "/feeds/")):  # файл, который раздает сам PriceSync (демо-поставщик)
        url = settings.internal_base_url + url
    if not re.match(r"^https?://", url or ""):
        raise ValueError("Ссылка должна начинаться с http:// или https://")
    real = google_sheet_export(url)
    with httpx.Client(timeout=60, follow_redirects=True, headers={"User-Agent": "PriceSync/1.0"}) as c:
        r = c.get(real)
    if r.status_code != 200:
        raise ValueError(f"Не удалось скачать файл: HTTP {r.status_code}")
    ctype = r.headers.get("content-type", "")
    name = Path(urlsplit(str(r.url)).path).name or "pricelist"
    cd = r.headers.get("content-disposition", "")
    m = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)', cd)
    if m:
        name = Path(m.group(1)).name
    if not Path(name).suffix:
        if "spreadsheetml" in ctype or "export?format=xlsx" in real:
            name += ".xlsx"
        elif "csv" in ctype or "text/plain" in ctype:
            name += ".csv"
        elif "xml" in ctype:
            name += ".xml"
        elif "zip" in ctype:
            name += ".zip"
        else:
            name += ".xlsx"
    return save_files([(name, r.content)], source_label=url)


def load(token: str) -> tuple[Table, dict]:
    meta = json.loads((_dir(token) / "table.json").read_text(encoding="utf-8"))
    return Table.from_json(meta), meta


def reparse(token: str, sheet: str | None = None, header_row: int | None = None) -> str:
    folder = _dir(token)
    table, meta = load(token)
    if sheet and sheet != table.sheet and meta["kind"] == "table":
        table, _ = _parse(folder, sheet)
    if header_row is not None and 0 <= header_row < len(table.rows):
        table.header_row = header_row
    elif sheet:
        table.header_row = detect_header_row(table.rows)
    meta.update(table.to_json())
    (folder / "table.json").write_text(json.dumps(meta, ensure_ascii=False, default=str), encoding="utf-8")
    return token


def describe(token: str, sample: int = 15) -> dict:
    table, meta = load(token)
    headers = table.headers
    rows = table.data_rows
    preview_start = max(0, table.header_row - 3)
    return {
        "token": token,
        "kind": meta["kind"],
        "filename": meta.get("filename"),
        "sheets": table.sheets,
        "sheet": table.sheet,
        "header_row": table.header_row,
        "headers": headers,
        "total_rows": len(rows),
        "raw_top": [[clean_text(v) for v in r] for r in table.rows[preview_start:table.header_row + 1]],
        "raw_top_start": preview_start,
        "sample": [[clean_text(v) for v in r] for _, r in rows[:sample]],
        "suggested_mapping": suggest_mapping(headers),
    }
