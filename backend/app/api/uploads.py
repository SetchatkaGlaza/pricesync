from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..config import settings
from ..demo.samples import SAMPLE_FILES, SAMPLE_INBOX, ensure_samples
from ..services import uploads

router = APIRouter(prefix="/api", tags=["Источники"])


@router.post("/uploads")
async def upload(files: list[UploadFile] = File(...)):
    data = [(f.filename or "file", await f.read()) for f in files]
    try:
        token = uploads.save_files(data)
        return uploads.describe(token)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(400, f"Не удалось прочитать файл: {e}") from e


class UrlIn(BaseModel):
    url: str


@router.post("/uploads/url")
def upload_url(body: UrlIn):
    try:
        return uploads.describe(uploads.fetch_url(body.url.strip()))
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(400, f"Не удалось загрузить по ссылке: {e}") from e


class ParseIn(BaseModel):
    sheet: str | None = None
    header_row: int | None = None


@router.get("/uploads/{token}")
def get_upload(token: str):
    try:
        return uploads.describe(token)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(404, "Загрузка не найдена") from e


@router.post("/uploads/{token}/parse")
def reparse(token: str, body: ParseIn):
    try:
        return uploads.describe(uploads.reparse(token, body.sheet, body.header_row))
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(400, str(e)) from e


@router.get("/samples")
def samples():
    ensure_samples(settings.data_dir / "samples")
    return [{"name": n, "description": SAMPLE_INBOX.get(n, (n, d))[1], "title": SAMPLE_INBOX.get(n, (n, d))[0]}
            for n, d in SAMPLE_FILES.items()]


@router.get("/samples/{name}")
def sample_file(name: str):
    if name not in SAMPLE_FILES:
        raise HTTPException(404, "Нет такого файла")
    ensure_samples(settings.data_dir / "samples")
    return FileResponse(settings.data_dir / "samples" / name, filename=name)


@router.post("/samples/{name}/use")
def use_sample(name: str):
    """Загрузить входящий прайс тестового стенда как источник одним кликом."""
    if name not in SAMPLE_FILES:
        raise HTTPException(404, "Нет такого файла")
    folder = settings.data_dir / "samples"
    ensure_samples(folder)
    if name in ("import.xml", "offers.xml"):
        files = [("import.xml", (folder / "import.xml").read_bytes()), ("offers.xml", (folder / "offers.xml").read_bytes())]
    else:
        files = [(SAMPLE_INBOX.get(name, (name,))[0], (folder / name).read_bytes())]
    return uploads.describe(uploads.save_files(files))
