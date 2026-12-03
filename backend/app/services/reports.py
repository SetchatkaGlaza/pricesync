"""Отчет о запуске в Excel: сводка + листы по категориям изменений."""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ..config import settings
from ..models import Run, Store
from .differ import STATUS_LABELS

HEAD_FILL = PatternFill("solid", fgColor="0F766E")
UP_FILL = PatternFill("solid", fgColor="FDE2E1")
DOWN_FILL = PatternFill("solid", fgColor="DCFCE7")

RUN_STATUS = {
    "analyzing": "Анализ", "preview": "Предпросмотр", "applying": "Применяется", "applied": "Применено",
    "applied_with_errors": "Применено с ошибками", "failed": "Ошибка", "rolling_back": "Откат",
    "rolled_back": "Откачено",
}


def _sheet(wb: Workbook, title: str, headers: list[str], rows: list[list], widths: list[int], color_col: int | None = None):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = HEAD_FILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r in rows:
        ws.append(r)
        if color_col is not None and isinstance(r[color_col], (int, float)):
            fill = UP_FILL if r[color_col] > 0 else DOWN_FILL if r[color_col] < 0 else None
            if fill:
                ws.cell(row=ws.max_row, column=color_col + 1).fill = fill
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


def build_report(run: Run, store: Store) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Сводка"
    st = run.stats or {}
    ws.append(["Отчет PriceSync о синхронизации"])
    ws["A1"].font = Font(bold=True, size=14)
    info = [
        ("Запуск №", run.id), ("Магазин", store.name), ("Источник", run.source_name),
        ("Статус", RUN_STATUS.get(run.status, run.status)),
        ("Создан", run.created_at.strftime("%d.%m.%Y %H:%M") if run.created_at else ""),
        ("Применен", run.applied_at.strftime("%d.%m.%Y %H:%M") if run.applied_at else "-"),
        ("Строк в прайсе", st.get("total_rows", 0)), ("Сопоставлено с сайтом", st.get("matched", 0)),
        ("Изменено / к изменению", st.get("changed", 0)), ("Без изменений", st.get("unchanged", 0)),
        ("Резкие изменения (на проверку)", st.get("warning", 0)), ("Найдено по названию", st.get("suggested", 0)),
        ("Нет на сайте", st.get("new", 0)), ("Нет в прайсе", st.get("missing", 0)), ("Ошибки в строках", st.get("invalid", 0)),
        ("Цена выросла", st.get("price_up", 0)), ("Цена снизилась", st.get("price_down", 0)),
        ("Изменен остаток", st.get("stock_changed", 0)), ("Среднее изменение цены, %", st.get("avg_change_percent", 0)),
    ]
    if run.rate_info:
        info += [(f"Курс {k}", f"{v.get('rate')} ({v.get('source')})") for k, v in run.rate_info.items()]
    for k, v in info:
        ws.append([k, v])
        ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 70

    def pct(it):
        if it.old_price and it.new_price is not None:
            return round((it.new_price - it.old_price) / it.old_price * 100, 1)
        return None

    groups = {s: [] for s in STATUS_LABELS}
    for it in sorted(run.items, key=lambda x: (x.row_no or 10**9)):
        groups.setdefault(it.status, []).append(it)
    change_rows = [[it.row_no, it.sku, it.site_name or it.name, it.old_price, it.new_price, pct(it), it.old_stock, it.new_stock,
                    STATUS_LABELS.get(it.status), "да" if it.applied else ("ошибка: " + it.apply_error if it.apply_error else "нет"),
                    it.message or ""]
                   for s in ("changed", "warning", "suggested") for it in groups[s]]
    _sheet(wb, "Изменения", ["Строка", "Артикул", "Наименование", "Цена было", "Цена стало", "Изм., %", "Остаток было",
                             "Остаток стало", "Статус", "Применено", "Комментарий"], change_rows,
           [8, 16, 55, 12, 12, 9, 12, 12, 24, 14, 50], color_col=5)
    _sheet(wb, "Нет на сайте", ["Строка", "Артикул", "Наименование", "Цена", "Остаток", "Комментарий"],
           [[it.row_no, it.sku, it.name, it.new_price, it.new_stock, it.message or ""] for it in groups["new"]], [8, 16, 60, 12, 10, 40])
    _sheet(wb, "Нет в прайсе", ["Артикул", "Наименование на сайте", "Цена", "Остаток", "Действие"],
           [[it.sku, it.site_name, it.old_price, it.old_stock, it.message or ""] for it in groups["missing"]], [16, 60, 12, 10, 40])
    _sheet(wb, "Ошибки", ["Строка", "Артикул", "Наименование", "Причина"],
           [[it.row_no, it.sku, it.name, it.message] for it in groups["invalid"]], [8, 16, 60, 60])
    path = settings.data_dir / "reports" / f"pricesync_run_{run.id}.xlsx"
    wb.save(path)
    return path
