"""Конфигурация приложения. Все параметры задаются переменными окружения (см. .env.example)."""
from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent


def _bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    def __init__(self) -> None:
        self.data_dir = Path(os.getenv("PRICESYNC_DATA_DIR", str(BACKEND_DIR / "data")))
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "uploads").mkdir(exist_ok=True)
        (self.data_dir / "reports").mkdir(exist_ok=True)
        (self.data_dir / "1c").mkdir(exist_ok=True)
        (self.data_dir / "samples").mkdir(exist_ok=True)

        self.database_url = os.getenv("DATABASE_URL", f"sqlite:///{self.data_dir / 'pricesync.db'}")
        self.admin_login = os.getenv("ADMIN_LOGIN", "admin")
        self.admin_password = os.getenv("ADMIN_PASSWORD", "admin123")
        self.secret_key = os.getenv("SECRET_KEY", "pricesync-local-secret-change-me")
        self.port = int(os.getenv("PORT", "8000"))
        self.internal_base_url = os.getenv("INTERNAL_BASE_URL", f"http://127.0.0.1:{self.port}")
        self.mock_latency_ms = int(os.getenv("MOCK_LATENCY_MS", "150"))
        self.mock_fail_rate = float(os.getenv("MOCK_FAIL_RATE", "0"))
        self.seed_demo = _bool("SEED_DEMO", "1")
        self.scheduler_enabled = _bool("SCHEDULER_ENABLED", "1")
        self.sync_jobs = _bool("SYNC_JOBS", "0")  # выполнять фоновые задачи синхронно (для тестов)
        self.web_dir = Path(os.getenv("WEB_DIR", str(BACKEND_DIR / "app" / "web")))
        self.samples_dir = PROJECT_DIR / "samples"


settings = Settings()
