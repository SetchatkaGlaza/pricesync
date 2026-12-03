from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import settings
from ..connectors import STORE_TYPES
from ..db import get_db
from ..demo.seed import reset_demo
from ..services import catalog, currency, jobs, notifier, settings_store
from ..services.differ import STATUS_LABELS
from ..services.mapping import FIELD_LABELS
from ..services.pricing import DEFAULT_RULES, ROUND_MODES
from ..services.reports import RUN_STATUS

router = APIRouter(prefix="/api", tags=["Настройки"])


@router.get("/meta")
def meta():
    return {"default_rules": DEFAULT_RULES, "round_modes": ROUND_MODES, "field_labels": FIELD_LABELS,
            "store_types": STORE_TYPES, "status_labels": STATUS_LABELS, "run_status": RUN_STATUS,
            "currencies": ["RUB", "USD", "EUR", "CNY", "KZT", "BYN"]}


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    data = settings_store.all_public(db)
    data["onec_url"] = f"{settings.internal_base_url}/api/1c/exchange"
    return data


class SettingsIn(BaseModel):
    telegram_token: str | None = None
    telegram_chat_id: str | None = None
    telegram_enabled: bool | None = None
    onec_login: str | None = None
    onec_password: str | None = None
    onec_profile_id: int | None = None


@router.put("/settings")
def put_settings(body: SettingsIn, db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_unset=True).items():
        if k == "telegram_token" and not v:
            continue
        settings_store.set_(db, k, v)
    return get_settings(db)


@router.post("/settings/telegram-test")
def telegram_test(db: Session = Depends(get_db)):
    token, chat = settings_store.get(db, "telegram_token"), settings_store.get(db, "telegram_chat_id")
    if not token or not chat:
        raise HTTPException(400, "Укажите токен бота и chat_id")
    try:
        notifier.send_telegram(token, str(chat), "✅ PriceSync: тестовое уведомление. Интеграция работает.")
    except Exception as e:
        raise HTTPException(400, f"Telegram: {e}") from e
    return {"ok": True}


@router.get("/rates")
def rates(force: bool = False, db: Session = Depends(get_db)):
    info = currency.get_rates(db, force)
    main = {k: info["rates"].get(k) for k in ("USD", "EUR", "CNY", "KZT", "BYN")}
    return {"rates": main, "date": info.get("date"), "source": info.get("source")}


@router.post("/demo/reset")
def demo_reset(db: Session = Depends(get_db)):
    reset_demo(db)
    if not settings.sync_jobs:
        jobs.submit(catalog.warmup_demo_catalogs, 0.0)
    return {"ok": True}
