"""Расписание автоматических запусков по шаблонам (cron), APScheduler в фоне."""
from __future__ import annotations

import logging
from urllib.parse import urlparse

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from ..db import SessionLocal
from ..models import Profile, Store, utcnow
from . import pipeline, uploads

log = logging.getLogger("pricesync.scheduler")
scheduler = BackgroundScheduler(timezone="Europe/Moscow")


def validate_cron(expr: str) -> None:
    CronTrigger.from_crontab(expr)


def _source_label(name: str) -> str:
    """«https://site/feeds/price.xlsx» → «price.xlsx», ссылка на Google Таблицу → «Google Таблица»."""
    if not name.startswith(("http://", "https://", "/")):
        return name
    if "docs.google.com" in name:
        return "Google Таблица"
    base = urlparse(name).path.rstrip("/").rsplit("/", 1)[-1]
    return base or urlparse(name).netloc or "прайс"


def run_profile(profile_id: int, trigger: str = "schedule") -> int | None:
    """Скачивает прайс по ссылке из шаблона и запускает анализ (и применение, если включено auto_apply)."""
    with SessionLocal() as db:
        profile = db.get(Profile, profile_id)
        if not profile or not profile.source_url:
            return None
        store = db.get(Store, profile.store_id)
        token = uploads.fetch_url(profile.source_url)
        if profile.sheet or profile.header_row is not None:
            uploads.reparse(token, profile.sheet, profile.header_row)
        fname = _source_label(uploads.describe(token, sample=0).get("filename") or profile.source_url)
        run = pipeline.create_run(db, store, token, profile.mapping, profile.rules, f"{fname} (по ссылке)",
                                  profile.id, trigger)
        profile.last_run_at = utcnow()
        db.commit()
        return run.id


def _safe_run(profile_id: int) -> None:
    try:
        run_profile(profile_id, "schedule")
    except Exception as e:  # pragma: no cover
        log.error("Плановый запуск шаблона %s не удался: %s", profile_id, e)


def schedule_profile(p: Profile) -> None:
    job_id = f"profile-{p.id}"
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)
    if p.schedule_cron and p.source_url:
        scheduler.add_job(_safe_run, CronTrigger.from_crontab(p.schedule_cron, timezone="Europe/Moscow"),
                          id=job_id, args=[p.id], replace_existing=True, misfire_grace_time=3600)


def unschedule(profile_id: int) -> None:
    job = scheduler.get_job(f"profile-{profile_id}")
    if job:
        job.remove()


def next_run(profile_id: int):
    job = scheduler.get_job(f"profile-{profile_id}")
    return getattr(job, "next_run_time", None) if job else None


def start() -> None:
    with SessionLocal() as db:
        for p in db.query(Profile).all():
            try:
                schedule_profile(p)
            except Exception as e:
                log.warning("Не удалось запланировать шаблон %s: %s", p.id, e)
    if not scheduler.running:
        scheduler.start()


def shutdown() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
