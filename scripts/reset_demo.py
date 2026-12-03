"""Сброс тестового стенда без запуска сервера: python scripts/reset_demo.py
Возвращает цены и остатки 1 560 позиций эмулятора магазина к исходным и очищает историю запусков."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import app.models  # noqa: E402,F401
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.demo.seed import reset_demo  # noqa: E402

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        reset_demo(db)
    print("Тестовый стенд восстановлен")
