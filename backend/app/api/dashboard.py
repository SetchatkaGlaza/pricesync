from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Profile, Run, RunItem, Store, StoreProduct, utcnow
from .common import run_out

router = APIRouter(prefix="/api/dashboard", tags=["Дашборд"])


@router.get("")
def dashboard(db: Session = Depends(get_db)):
    now = utcnow()
    since = now - timedelta(days=13)
    applied_q = select(func.date(Run.applied_at), func.count(RunItem.id)).join(RunItem, RunItem.run_id == Run.id).where(
        RunItem.applied.is_(True), RunItem.rolled_back.is_(False),
        Run.applied_at >= since.replace(hour=0, minute=0, second=0)).group_by(func.date(Run.applied_at))
    per_day = {str(d): n for d, n in db.execute(applied_q).all()}
    chart = []
    for i in range(14):
        d = (since + timedelta(days=i)).date()
        chart.append({"date": d.isoformat(), "updated": per_day.get(d.isoformat(), 0)})
    month = now - timedelta(days=30)
    updated_30 = db.scalar(select(func.count(RunItem.id)).join(Run, Run.id == RunItem.run_id).where(
        RunItem.applied.is_(True), RunItem.rolled_back.is_(False), Run.applied_at >= month)) or 0
    runs_30 = db.scalar(select(func.count(Run.id)).where(Run.created_at >= month)) or 0
    applied_runs = db.scalars(select(Run).where(Run.applied_at.is_not(None)).order_by(Run.id.desc()).limit(50)).all()
    ms = [r.stats.get("apply_ms") for r in applied_runs if r.stats and r.stats.get("apply_ms")]
    applied_items = sum((r.stats or {}).get("applied", 0) for r in applied_runs if r.status != "rolled_back")
    saved_minutes = round(applied_items * 0.5)  # ~30 секунд ручной правки на одну позицию
    last = db.scalars(select(Run).order_by(Run.id.desc()).limit(8)).all()
    stores = {s.id: s for s in db.scalars(select(Store)).all()}
    profiles = {p.id: p for p in db.scalars(select(Profile)).all()}
    return {
        "kpi": {
            "stores": len(stores),
            "products": db.scalar(select(func.count(StoreProduct.id)).where(StoreProduct.kind != "variable")) or 0,
            "profiles": len(profiles),
            "scheduled": sum(1 for p in profiles.values() if p.schedule_cron),
            "runs_30": runs_30,
            "updated_30": updated_30,
            "avg_apply_sec": round(sum(ms) / len(ms) / 1000, 1) if ms else None,
            "saved_hours": round(saved_minutes / 60, 1),
        },
        "chart": chart,
        "last_runs": [run_out(r, stores.get(r.store_id), profiles.get(r.profile_id)) for r in last],
    }
