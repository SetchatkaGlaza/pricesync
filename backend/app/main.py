"""PriceSync: синхронизация цен и остатков из Excel / CSV / 1С / Google Таблиц с WooCommerce и OpenCart."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import auth, dashboard, exchange_1c, profiles, runs, settings_api, stores, uploads
from .config import settings
from .db import Base, SessionLocal, engine
from .demo.samples import FEEDS, SAMPLE_FILES, ensure_samples
from .demo.seed import seed
from .mock_store.router import router as mock_router
from .security import require_user
from .services import catalog, jobs, scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("apscheduler").setLevel(logging.WARNING)


class _HideMockAccess(logging.Filter):
    """Не засоряем лог сотнями запросов к встроенному эмулятору магазина."""
    def filter(self, record: logging.LogRecord) -> bool:
        return "/mock/" not in record.getMessage()


logging.getLogger("uvicorn.access").addFilter(_HideMockAccess())
VERSION = "1.0.0"


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    if settings.seed_demo:
        with SessionLocal() as db:
            seed(db)
        ensure_samples(settings.data_dir / "samples")
    if settings.scheduler_enabled:
        scheduler.start()
    if not settings.sync_jobs:
        jobs.submit(catalog.warmup_demo_catalogs, 2.0)
    yield
    scheduler.shutdown()


app = FastAPI(title="PriceSync API", version=VERSION, lifespan=lifespan,
              description="Синхронизация прайсов поставщиков и 1С с WooCommerce / OpenCart. Документация: /docs")

protected = [Depends(require_user)]
app.include_router(auth.router)
app.include_router(stores.router, dependencies=protected)
app.include_router(uploads.router, dependencies=protected)
app.include_router(runs.router, dependencies=protected)
app.include_router(profiles.router, dependencies=protected)
app.include_router(dashboard.router, dependencies=protected)
app.include_router(settings_api.router, dependencies=protected)
app.include_router(exchange_1c.router)
app.include_router(mock_router)


@app.get("/api/health", tags=["Служебное"])
def health():
    return {"status": "ok", "version": VERSION}


@app.exception_handler(ValueError)
async def value_error_handler(_, exc: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.get("/demo-files/{name}", tags=["Служебное"], summary="Файлы тестового стенда по прямой ссылке (для шаблонов «по ссылке» и расписания)")
def demo_file(name: str):
    if name not in SAMPLE_FILES:
        raise HTTPException(404, "Нет такого файла")
    ensure_samples(settings.data_dir / "samples")
    return FileResponse(settings.data_dir / "samples" / name, filename=name)


@app.get("/feeds/{path:path}", tags=["Служебное"], summary="Прайсы поставщиков по прямой ссылке (имитация сайта поставщика)")
def feed_file(path: str):
    name = FEEDS.get(path)
    if not name:
        raise HTTPException(404, "Нет такого файла")
    ensure_samples(settings.data_dir / "samples")
    return FileResponse(settings.data_dir / "samples" / name, filename=path.rsplit("/", 1)[-1])


# --- веб-интерфейс (собранный React) ---
if (settings.web_dir / "assets").exists():
    app.mount("/assets", StaticFiles(directory=settings.web_dir / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith(("api/", "mock/", "demo-files/", "feeds/", "docs", "openapi")):
        raise HTTPException(404)
    file = settings.web_dir / path
    if path and file.is_file() and settings.web_dir in file.resolve().parents:
        return FileResponse(file)
    index = settings.web_dir / "index.html"
    if index.exists():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})  # всегда свежий index.html после пересборки
    return JSONResponse({"detail": "Веб-интерфейс не собран. Выполните: cd frontend && npm install && npm run build"}, status_code=404)
