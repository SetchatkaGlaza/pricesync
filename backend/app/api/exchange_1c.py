"""Протокол обмена 1С:Предприятие с сайтом (CommerceML, «Обмен с сайтом» / УНФ / УТ / Бухгалтерия).
Последовательность: checkauth -> init -> file (загрузка import.xml / offers.xml) -> import."""
from __future__ import annotations

import base64
import hmac
import re
import secrets
import shutil

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse

from ..config import settings
from ..db import SessionLocal
from ..models import Profile, Store
from ..services import pipeline, settings_store, uploads

router = APIRouter(prefix="/api/1c", tags=["Обмен с 1С"])
COOKIE = "pricesync_1c"
_sessions: set[str] = set()


def _txt(s: str) -> PlainTextResponse:
    return PlainTextResponse(s, media_type="text/plain; charset=utf-8")


def _check_basic(request: Request) -> bool:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("basic "):
        return False
    try:
        login, password = base64.b64decode(auth[6:]).decode().split(":", 1)
    except Exception:
        return False
    with SessionLocal() as db:
        ok_l = settings_store.get(db, "onec_login") or ""
        ok_p = settings_store.get(db, "onec_password") or ""
    return hmac.compare_digest(login, ok_l) and hmac.compare_digest(password, ok_p)


def _session_dir(sid: str):
    return settings.data_dir / "1c" / sid


def _process_import(folder, sid: str) -> str:
    """Разбор пакета 1С и запуск анализа (выполняется в пуле потоков, не блокируя event loop)."""
    files = [(p.name, p.read_bytes()) for p in folder.iterdir() if p.suffix.lower() in (".xml", ".zip")]
    with SessionLocal() as db:
        pid = settings_store.get(db, "onec_profile_id")
        profile = db.get(Profile, pid) if pid else None
        if profile is None:
            return "failure\nВ настройках PriceSync не выбран шаблон для обмена с 1С"
        try:
            token = uploads.save_files(files, source_label="Обмен с 1С (CommerceML)")
        except ValueError as e:
            return f"failure\n{e}"
        store = db.get(Store, profile.store_id)
        run = pipeline.create_run(db, store, token, profile.mapping, profile.rules, "Обмен с 1С (CommerceML)", profile.id, "1c")
    shutil.rmtree(folder, ignore_errors=True)
    _sessions.discard(sid)
    return f"success\nЗапуск PriceSync №{run.id}"


@router.api_route("/exchange", methods=["GET", "POST"])
async def exchange(request: Request):
    mode = request.query_params.get("mode", "")
    if mode == "checkauth":
        if not _check_basic(request):
            return _txt("failure\nНеверный логин или пароль обмена")
        sid = secrets.token_hex(16)
        _sessions.add(sid)
        _session_dir(sid).mkdir(parents=True, exist_ok=True)
        return _txt(f"success\n{COOKIE}\n{sid}")
    sid = request.cookies.get(COOKIE, "")
    if sid not in _sessions:
        return _txt("failure\nНет сессии обмена, выполните checkauth")
    folder = _session_dir(sid)
    if mode == "init":
        return _txt("zip=no\nfile_limit=104857600")
    if mode == "file":
        name = request.query_params.get("filename", "")
        if not re.fullmatch(r"[\w\-./]+\.(xml|zip)", name) or ".." in name:
            return _txt("failure\nНедопустимое имя файла")
        body = await request.body()
        path = folder / name.replace("/", "_")
        with open(path, "ab") as f:  # 1С может присылать файл частями
            f.write(body)
        return _txt("success")
    if mode == "import":
        name = request.query_params.get("filename", "")
        if not name.lower().startswith("offers"):
            return _txt("success")  # import.xml принят, ждем offers.xml
        return _txt(await run_in_threadpool(_process_import, folder, sid))
    if mode == "success":
        return _txt("success")
    return _txt("failure\nНеизвестный режим")
