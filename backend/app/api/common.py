from __future__ import annotations

from fastapi import HTTPException

from ..models import Profile, Run, Store
from ..services.reports import RUN_STATUS


def get_or_404(db, model, id_: int, what: str = "Объект"):
    obj = db.get(model, id_)
    if obj is None:
        raise HTTPException(404, f"{what} не найден")
    return obj


def mask(v: str | None) -> str:
    if not v:
        return ""
    return v[:7] + "…" + v[-4:] if len(v) > 14 else "***"


def store_out(s: Store) -> dict:
    cfg = dict(s.config or {})
    for k in ("consumer_secret", "db_url"):
        if cfg.get(k):
            cfg[k + "_masked"] = mask(cfg[k])
            cfg.pop(k)
    if cfg.get("consumer_key"):
        cfg["consumer_key_masked"] = mask(cfg.pop("consumer_key"))
    return {"id": s.id, "name": s.name, "type": s.type, "config": cfg, "products_count": s.products_count,
            "last_sync_at": s.last_sync_at, "last_error": s.last_error, "created_at": s.created_at}


def run_out(r: Run, store: Store | None = None, profile: Profile | None = None) -> dict:
    return {"id": r.id, "store_id": r.store_id, "store_name": store.name if store else None,
            "profile_id": r.profile_id, "profile_name": profile.name if profile else None,
            "source_name": r.source_name, "trigger": r.trigger, "status": r.status,
            "status_label": RUN_STATUS.get(r.status, r.status), "stats": r.stats or {}, "rules": r.rules or {},
            "mapping": r.mapping or {}, "rate_info": r.rate_info or {}, "progress": r.progress,
            "total_to_apply": r.total_to_apply, "error": r.error, "created_at": r.created_at,
            "analyzed_at": r.analyzed_at, "applied_at": r.applied_at, "rolled_back_at": r.rolled_back_at,
            "duration_ms": r.duration_ms}
