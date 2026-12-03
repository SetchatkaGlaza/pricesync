from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Profile, Run, Store
from ..services import scheduler
from ..services.pricing import merge_rules
from .common import get_or_404

router = APIRouter(prefix="/api/profiles", tags=["Шаблоны поставщиков"])


class ProfileIn(BaseModel):
    name: str
    store_id: int
    source_type: str = "file"
    source_url: str | None = None
    sheet: str | None = None
    header_row: int | None = None
    mapping: dict = {}
    rules: dict = {}
    schedule_cron: str | None = None
    auto_apply: bool = False


def profile_out(db: Session, p: Profile) -> dict:
    store = db.get(Store, p.store_id)
    last = db.scalar(select(Run).where(Run.profile_id == p.id).order_by(Run.id.desc()).limit(1))
    nr = scheduler.next_run(p.id)
    return {"id": p.id, "name": p.name, "store_id": p.store_id, "store_name": store.name if store else None,
            "source_type": p.source_type, "source_url": p.source_url, "sheet": p.sheet, "header_row": p.header_row,
            "mapping": p.mapping, "rules": merge_rules(p.rules), "schedule_cron": p.schedule_cron, "auto_apply": p.auto_apply,
            "created_at": p.created_at, "last_run_at": p.last_run_at, "next_run_at": nr.isoformat() if nr else None,
            "last_run": {"id": last.id, "status": last.status, "created_at": last.created_at} if last else None}


def _validate(db: Session, body: ProfileIn) -> None:
    get_or_404(db, Store, body.store_id, "Магазин")
    if body.schedule_cron:
        if not body.source_url:
            raise HTTPException(400, "Расписание работает только для источника по ссылке (URL или Google Таблица)")
        try:
            scheduler.validate_cron(body.schedule_cron)
        except ValueError as e:
            raise HTTPException(400, f"Неверное cron-выражение: {e}") from e


@router.get("")
def list_profiles(db: Session = Depends(get_db)):
    return [profile_out(db, p) for p in db.scalars(select(Profile).order_by(Profile.id)).all()]


@router.get("/{pid}")
def get_profile(pid: int, db: Session = Depends(get_db)):
    return profile_out(db, get_or_404(db, Profile, pid, "Шаблон"))


@router.post("")
def create_profile(body: ProfileIn, db: Session = Depends(get_db)):
    _validate(db, body)
    p = Profile(**body.model_dump(exclude={"rules"}), rules=merge_rules(body.rules))
    p.schedule_cron = p.schedule_cron or None
    db.add(p)
    db.commit()
    scheduler.schedule_profile(p)
    return profile_out(db, p)


@router.put("/{pid}")
def update_profile(pid: int, body: ProfileIn, db: Session = Depends(get_db)):
    p = get_or_404(db, Profile, pid, "Шаблон")
    _validate(db, body)
    for k, v in body.model_dump(exclude={"rules"}).items():
        setattr(p, k, v)
    p.rules = merge_rules(body.rules)
    p.schedule_cron = p.schedule_cron or None
    db.commit()
    scheduler.schedule_profile(p)
    return profile_out(db, p)


@router.delete("/{pid}")
def delete_profile(pid: int, db: Session = Depends(get_db)):
    p = get_or_404(db, Profile, pid, "Шаблон")
    scheduler.unschedule(p.id)
    db.delete(p)
    db.commit()
    return {"ok": True}


@router.post("/{pid}/run")
def run_now(pid: int, db: Session = Depends(get_db)):
    p = get_or_404(db, Profile, pid, "Шаблон")
    if not p.source_url:
        raise HTTPException(400, "У шаблона нет ссылки на прайс. Загрузите файл на странице «Новая синхронизация»")
    try:
        run_id = scheduler.run_profile(p.id, "manual")
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"run_id": run_id}
