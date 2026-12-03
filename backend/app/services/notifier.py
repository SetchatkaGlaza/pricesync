"""Уведомления о результатах синхронизации в Telegram (опционально)."""
from __future__ import annotations

import logging

import httpx
from sqlalchemy.orm import Session

from . import settings_store

log = logging.getLogger("pricesync.notify")


def send_telegram(token: str, chat_id: str, text: str) -> None:
    r = httpx.post(f"https://api.telegram.org/bot{token}/sendMessage",
                   json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=15)
    data = r.json()
    if not data.get("ok"):
        raise ValueError(data.get("description", "Telegram вернул ошибку"))


def notify(db: Session, text: str) -> bool:
    if not settings_store.get(db, "telegram_enabled"):
        return False
    token, chat = settings_store.get(db, "telegram_token"), settings_store.get(db, "telegram_chat_id")
    if not token or not chat:
        return False
    try:
        send_telegram(token, str(chat), text)
        return True
    except Exception as e:  # уведомление не должно ломать синхронизацию
        log.warning("Не удалось отправить уведомление: %s", e)
        return False
