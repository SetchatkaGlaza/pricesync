# Публикация на GitHub

**Название репозитория:** `pricesync`

**Описание (About):**
Синхронизация цен и остатков из прайсов поставщиков (Excel, CSV, Google Таблицы) и 1С в WooCommerce и OpenCart: предпросмотр «было / станет», защита от опечаток, откат, расписание. FastAPI + React.

**Topics:** `woocommerce`, `opencart`, `1c`, `commerceml`, `price-list`, `excel`, `fastapi`, `react`, `typescript`, `sqlalchemy`, `ecommerce`, `inventory-sync`

**Website:** оставить пустым (проект запускается локально).

## Первый пуш

```bash
cd c2-pricesync
git init -b main
git add .
git commit -m "PriceSync: синхронизация цен и остатков из прайсов и 1С с WooCommerce / OpenCart"
git remote add origin https://github.com/<логин>/pricesync.git
git push -u origin main
```

После пуша вкладка Actions прогонит автотесты (`.github/workflows/tests.yml`): pytest на Python 3.11 и 3.13 и проверку сборки интерфейса. Значок для README: `![tests](https://github.com/<логин>/pricesync/actions/workflows/tests.yml/badge.svg)`.

В репозиторий не попадают `.venv`, `node_modules`, `backend/data` (база и загрузки) и `.env` (см. `.gitignore`).
