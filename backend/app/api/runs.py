from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Profile, Run, RunItem, Store
from ..services import jobs, pipeline, scheduler, uploads
from ..services.differ import APPLYABLE, STATUS_LABELS
from ..services.pricing import merge_rules
from ..services.reports import build_report
from .common import get_or_404, run_out

router = APIRouter(prefix="/api/runs", tags=["Запуски"])


class SaveProfile(BaseModel):
    name: str
    source_url: str | None = None
    schedule_cron: str | None = None
    auto_apply: bool = False


class RunIn(BaseModel):
    store_id: int
    token: str
    mapping: dict
    rules: dict = {}
    profile_id: int | None = None
    save_profile: SaveProfile | None = None


def _out(db: Session, r: Run) -> dict:
    return run_out(r, db.get(Store, r.store_id), db.get(Profile, r.profile_id) if r.profile_id else None)


@router.post("")
def create(body: RunIn, db: Session = Depends(get_db)):
    store = get_or_404(db, Store, body.store_id, "Магазин")
    try:
        table, meta = uploads.load(body.token)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(400, "Источник не найден, загрузите файл заново") from e
    profile_id = body.profile_id
    if body.save_profile:
        sp = body.save_profile
        if sp.schedule_cron:
            try:
                scheduler.validate_cron(sp.schedule_cron)
            except ValueError as e:
                raise HTTPException(400, f"Неверное расписание: {e}") from e
        prof = Profile(name=sp.name, store_id=store.id, source_type="commerceml" if meta["kind"] == "commerceml" else ("url" if sp.source_url else "file"),
                       source_url=sp.source_url, sheet=table.sheet, header_row=table.header_row, mapping=body.mapping,
                       rules=merge_rules(body.rules), schedule_cron=sp.schedule_cron or None, auto_apply=sp.auto_apply)
        db.add(prof)
        db.commit()
        scheduler.schedule_profile(prof)
        profile_id = prof.id
    elif profile_id:
        prof = get_or_404(db, Profile, profile_id, "Шаблон")
    run = pipeline.create_run(db, store, body.token, body.mapping, body.rules, meta.get("filename") or "Прайс", profile_id)
    db.refresh(run)
    return _out(db, run)


@router.get("")
def list_runs(page: int = 1, per_page: int = 20, store_id: int | None = None, db: Session = Depends(get_db)):
    stmt = select(Run)
    if store_id:
        stmt = stmt.where(Run.store_id == store_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Run.id.desc()).offset((max(page, 1) - 1) * per_page).limit(per_page)).all()
    return {"total": total, "items": [_out(db, r) for r in rows]}


@router.get("/{run_id}")
def get_run(run_id: int, db: Session = Depends(get_db)):
    return _out(db, get_or_404(db, Run, run_id, "Запуск"))


SORTS = {
    "row": RunItem.row_no, "sku": RunItem.sku, "name": RunItem.name, "old_price": RunItem.old_price,
    "new_price": RunItem.new_price,
}


@router.get("/{run_id}/items")
def items(run_id: int, status: str = "", q: str = "", page: int = 1, per_page: int = 50, sort: str = "row",
          only_selected: bool = False, db: Session = Depends(get_db)):
    get_or_404(db, Run, run_id, "Запуск")
    base = select(RunItem).where(RunItem.run_id == run_id)
    counts = dict(db.execute(select(RunItem.status, func.count()).where(RunItem.run_id == run_id).group_by(RunItem.status)).all())
    stmt = base
    if status == "actionable":
        stmt = stmt.where(RunItem.status.in_(("changed", "warning", "suggested")))
    elif status:
        stmt = stmt.where(RunItem.status == status)
    if only_selected:
        stmt = stmt.where(RunItem.selected.is_(True))
    if q:
        stmt = stmt.where(or_(RunItem.sku.ilike(f"%{q}%"), RunItem.name.ilike(f"%{q}%"), RunItem.site_name.ilike(f"%{q}%")))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    desc = sort.startswith("-")
    col = SORTS.get(sort.lstrip("-"), RunItem.row_no)
    if sort.lstrip("-") == "delta":
        col = (RunItem.new_price - RunItem.old_price) / func.nullif(RunItem.old_price, 0)
    order = [col.desc() if desc else col.asc(), RunItem.id]
    per_page = max(1, min(per_page, 500))
    rows = db.scalars(stmt.order_by(*order).offset((max(page, 1) - 1) * per_page).limit(per_page)).all()

    def item_out(it: RunItem) -> dict:
        delta = round((it.new_price - it.old_price) / it.old_price * 100, 1) if it.old_price and it.new_price is not None else None
        return {c: getattr(it, c) for c in ("id", "row_no", "sku", "name", "site_name", "external_id", "parent_id", "source_price",
                                            "source_currency", "old_price", "new_price", "old_stock", "new_stock", "status",
                                            "match_type", "match_score", "selected", "applied", "rolled_back", "apply_error", "message")} | {
            "delta_percent": delta, "status_label": STATUS_LABELS.get(it.status, it.status), "selectable": it.status in APPLYABLE}

    return {"total": total, "page": page, "per_page": per_page, "counts": counts, "items": [item_out(i) for i in rows]}


class SelectIn(BaseModel):
    selected: bool


def _editable(run: Run) -> None:
    if run.status != "preview":
        raise HTTPException(409, "Изменять выбор можно только на этапе предпросмотра")


def _update_selected_stat(db: Session, run: Run) -> None:
    n = db.scalar(select(func.count()).where(RunItem.run_id == run.id, RunItem.selected.is_(True)))
    run.stats = {**(run.stats or {}), "selected": n}
    db.commit()


@router.patch("/{run_id}/items/{item_id}")
def select_item(run_id: int, item_id: int, body: SelectIn, db: Session = Depends(get_db)):
    run = get_or_404(db, Run, run_id, "Запуск")
    _editable(run)
    it = db.get(RunItem, item_id)
    if not it or it.run_id != run_id:
        raise HTTPException(404, "Строка не найдена")
    if it.status not in APPLYABLE:
        raise HTTPException(400, "Эту строку нельзя применить")
    if it.status == "new" and body.selected and (not it.sku or it.new_price is None):
        raise HTTPException(400, "Для создания товара нужны артикул и цена")
    it.selected = body.selected
    db.commit()
    _update_selected_stat(db, run)
    return {"ok": True, "selected": it.selected, "stats": run.stats}


class BulkSelectIn(BaseModel):
    status: str
    selected: bool


@router.post("/{run_id}/select")
def bulk_select(run_id: int, body: BulkSelectIn, db: Session = Depends(get_db)):
    run = get_or_404(db, Run, run_id, "Запуск")
    _editable(run)
    if body.status not in APPLYABLE:
        raise HTTPException(400, "Недопустимый статус")
    stmt = update(RunItem).where(RunItem.run_id == run_id, RunItem.status == body.status)
    if body.status == "new":
        stmt = stmt.where(RunItem.sku.is_not(None), RunItem.new_price.is_not(None))
    if body.status == "missing":
        db.execute(update(RunItem).where(RunItem.run_id == run_id, RunItem.status == "missing")
                   .values(selected=body.selected, new_stock=0 if body.selected else None))
    else:
        db.execute(stmt.values(selected=body.selected))
    db.commit()
    _update_selected_stat(db, run)
    return {"ok": True, "stats": run.stats}


@router.post("/{run_id}/apply")
def apply(run_id: int, db: Session = Depends(get_db)):
    run = get_or_404(db, Run, run_id, "Запуск")
    if run.status != "preview":
        raise HTTPException(409, f"Запуск в статусе «{run.status}», применить нельзя")
    if not (run.stats or {}).get("selected"):
        raise HTTPException(400, "Не выбрано ни одной позиции для применения")
    run.status = "applying"
    db.commit()
    jobs.submit(pipeline.apply_job, run.id)
    db.refresh(run)
    return _out(db, run)


@router.post("/{run_id}/rollback")
def rollback(run_id: int, db: Session = Depends(get_db)):
    run = get_or_404(db, Run, run_id, "Запуск")
    if run.status not in ("applied", "applied_with_errors"):
        raise HTTPException(409, "Откатить можно только примененный запуск")
    run.status = "rolling_back"
    db.commit()
    jobs.submit(pipeline.rollback_job, run.id)
    db.refresh(run)
    return _out(db, run)


@router.get("/{run_id}/report")
def report(run_id: int, db: Session = Depends(get_db)):
    run = get_or_404(db, Run, run_id, "Запуск")
    if run.status in ("analyzing", "failed"):
        raise HTTPException(409, "Отчет доступен после анализа")
    path = build_report(run, db.get(Store, run.store_id))
    return FileResponse(path, filename=f"PriceSync_отчет_{run.id}.xlsx",
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@router.delete("/{run_id}")
def delete_run(run_id: int, db: Session = Depends(get_db)):
    run = get_or_404(db, Run, run_id, "Запуск")
    if run.status in ("applying", "rolling_back", "analyzing"):
        raise HTTPException(409, "Нельзя удалить выполняющийся запуск")
    db.delete(run)
    db.commit()
    return {"ok": True}
