"""Пул фоновых задач. Для локального продукта достаточно потоков; в продакшене легко заменить на Celery / arq."""
from __future__ import annotations

import logging
import traceback
from concurrent.futures import ThreadPoolExecutor

from ..config import settings

log = logging.getLogger("pricesync.jobs")
_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="job")


def _wrap(fn, *args):
    try:
        fn(*args)
    except Exception:  # pragma: no cover
        log.error("Ошибка фоновой задачи %s: %s", fn.__name__, traceback.format_exc())


def submit(fn, *args) -> None:
    if settings.sync_jobs:
        fn(*args)
    else:
        _executor.submit(_wrap, fn, *args)
