"""Создает демо-БД OpenCart (SQLite, те же таблицы oc_product / oc_product_description, что в MySQL OpenCart 3/4).

    python scripts/make_opencart_demo.py            -> backend/data/opencart_demo.db
Затем в PriceSync: Магазины -> Подключить магазин -> OpenCart,
строка подключения: sqlite:///<полный путь, который выведет скрипт>, префикс oc_, ключ товара sku.
Для настоящего OpenCart на MySQL строка вида mysql+pymysql://user:pass@localhost:3306/opencart
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import create_engine, text  # noqa: E402

from app.demo.catalog import generate_catalog  # noqa: E402


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "backend" / "data" / "opencart_demo.db"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    eng = create_engine(f"sqlite:///{target}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE oc_product (product_id INTEGER PRIMARY KEY, model TEXT, sku TEXT, price DECIMAL(15,4), "
                       "quantity INTEGER, status INTEGER, date_modified TEXT)"))
        c.execute(text("CREATE TABLE oc_product_description (product_id INTEGER, language_id INTEGER, name TEXT)"))
        n = 0
        for it in generate_catalog():
            if it.kind == "variable" or it.parent_sku:  # в OpenCart нет вариаций WooCommerce, берем простые товары
                continue
            n += 1
            c.execute(text("INSERT INTO oc_product VALUES (:id, :model, :sku, :price, :qty, 1, NULL)"),
                      {"id": n, "model": it.sku, "sku": it.sku, "price": it.price, "qty": it.stock})
            c.execute(text("INSERT INTO oc_product_description VALUES (:id, 1, :name)"), {"id": n, "name": it.name})
    print(f"Готово: {n} товаров")
    print(f"Строка подключения: sqlite:///{target.resolve().as_posix()}")


if __name__ == "__main__":
    main()
