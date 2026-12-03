"""Ключ-значение настроек в БД (Telegram, обмен с 1С, кэш курсов)."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..models import Setting

DEFAULTS: dict[str, Any] = {
    "telegram_token": "",
    "telegram_chat_id": "",
    "telegram_enabled": False,
    "onec_login": "1c",
    "onec_password": "1c-exchange",
    "onec_profile_id": None,
    "cbr_rates": None,
}


def get(db: Session, key: str) -> Any:
    row = db.get(Setting, key)
    return row.value if row is not None else DEFAULTS.get(key)


def set_(db: Session, key: str, value: Any) -> None:
    row = db.get(Setting, key)
    if row is None:
        db.add(Setting(key=key, value=value))
    else:
        row.value = value
    db.commit()


def all_public(db: Session) -> dict:
    data = {k: get(db, k) for k in DEFAULTS if k != "cbr_rates"}
    tok = data.get("telegram_token") or ""
    data["telegram_token_masked"] = (tok[:6] + "…" + tok[-4:]) if len(tok) > 12 else ("" if not tok else "***")
    data.pop("telegram_token")
    return data
