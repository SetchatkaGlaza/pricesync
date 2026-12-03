# PriceSync: прайсы поставщиков и 1С → WooCommerce / OpenCart

Веб-сервис, который за минуты переносит цены и остатки из прайсов поставщиков (XLSX, XLS, CSV, Google Таблицы) и выгрузок 1С (CommerceML) в интернет-магазин на WooCommerce или OpenCart. Перед записью показывает предпросмотр «было / станет», ловит опечатки в прайсе и позволяет откатить любой запуск в один клик.

> Портфолио-проект, работает локально «из коробки». Внутри тестовый стенд на реалистичных данных: магазин электроинструмента «ИнструментПро» на WooCommerce REST API (1 560 позиций, включая вариации), прайсы поставщиков «ТехноСнаб» (XLSX) и «ГлобалТулс» (CSV в USD), выгрузка 1С:УТ 11, прайс по ссылке с ежедневным расписанием и история работы за две недели. В прайсах собраны типичные проблемы: грязные артикулы, шапка и разделы в Excel, опечатки в ценах, CSV в Windows-1251, цены в долларах.

![PriceSync: дашборд](docs/screenshots/dashboard.png)

## Какую задачу решает

Менеджер магазина получает от 3–10 поставщиков прайсы в разных форматах и вручную правит цены на сайте: 1 400 позиций это 10–12 часов работы и неизбежные ошибки. PriceSync делает это так:

1. **Загрузка**: файл, ссылка (в том числе Google Таблица) или автоматическая выгрузка из 1С.
2. **Разбор**: сам находит строку заголовков, пропускает шапку и разделы, угадывает колонки (артикул, цена, закупка, остаток, валюта), понимает «>50», «много», «нет», «1 290,00 ₽».
3. **Сопоставление** с каталогом сайта: по нормализованному артикулу (регистр, пробелы, дефисы, кириллица вместо латиницы), а если артикул не найден, то по похожему названию (RapidFuzz).
4. **Расчет цены**: РРЦ или закупка + наценка, курс ЦБ РФ с запасом, минимальная маржа, минимальная цена, красивое округление (…9, …90, …99).
5. **Предпросмотр**: что подорожает, что подешевеет, что пропало из прайса, каких товаров нет на сайте. Подозрительные скачки цены (например, +900% из-за лишнего нуля) не применяются без подтверждения.
6. **Применение** пакетами по 100 позиций с повторами при сбоях, прогресс-бар, отчет в Excel, уведомление в Telegram.
7. **Откат**: снимок «до» хранится у каждого запуска.

## Возможности

| Блок | Что умеет |
|---|---|
| Источники | XLSX / XLSM / XLS / CSV (автоопределение кодировки и разделителя), Google Таблицы по ссылке, прямые ссылки, 1С CommerceML (import.xml + offers.xml, ZIP) |
| Обмен с 1С | Стандартный протокол «1С → сайт» (`checkauth → init → file → import`), Basic-авторизация |
| Магазины | WooCommerce REST API v3 (простые товары и вариации, batch-запросы), OpenCart 3/4 (прямое подключение к MySQL) |
| Правила цены | Источник цены, наценка % и ₽, валюта и курс ЦБ / ручной курс, запас на курс, мин. маржа, мин. цена, 8 режимов округления |
| Защита | Порог резкого изменения цены, подтверждение совпадений по названию, ничего не пишется до кнопки «Применить», откат |
| Автоматизация | Шаблоны поставщиков, расписание cron (APScheduler), автоприменение, уведомления в Telegram |
| Отчеты | Excel-отчет по каждому запуску (сводка, изменения, нет на сайте, нет в прайсе, ошибки), дашборд с графиком |

## Быстрый старт

Нужен **Python 3.11+**. Node.js нужен только для пересборки интерфейса: собранная версия уже лежит в `backend/app/web`.

**Windows**: двойной клик по `scripts\run.bat`.

**Linux / macOS / WSL**:
```bash
./scripts/run.sh
```

Скрипт сам создаст виртуальное окружение `.venv`, установит зависимости и запустит сервер.

| | |
|---|---|
| Веб-интерфейс | http://localhost:8000 |
| Логин / пароль | `admin` / `admin123` |
| Документация API (Swagger) | http://localhost:8000/docs |
| URL для обмена с 1С | http://localhost:8000/api/1c/exchange (логин `1c`, пароль `1c-exchange`) |

Ручной запуск без скриптов:
```bash
python -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt     # Windows: .venv\Scripts\pip ...
cd backend && ../.venv/bin/python -m uvicorn app.main:app --port 8000
```

Автотесты (66 тестов, около 30 секунд):
```bash
./scripts/test.sh          # Windows: scripts\test.bat
```

Пошаговая проверка всех функций: [docs/TESTING.md](docs/TESTING.md).

## Скриншоты

| Предпросмотр запуска: было / станет | Сопоставление колонок прайса |
|---|---|
| ![Предпросмотр](docs/screenshots/run_preview.png) | ![Колонки](docs/screenshots/mapping.png) |
| **Резкие изменения цены ждут подтверждения** | **Шаблоны поставщиков и расписание** |
| ![Опечатки](docs/screenshots/run_warning.png) | ![Шаблоны](docs/screenshots/profiles.png) |
| **История запусков** | **Каталог магазина** |
| ![История](docs/screenshots/runs.png) | ![Каталог](docs/screenshots/products.png) |

<p align="center">
  <img src="docs/screenshots/m_dashboard.png" width="230" alt="Дашборд на телефоне">
  <img src="docs/screenshots/m_run.png" width="230" alt="Запуск на телефоне">
  <img src="docs/screenshots/m_inbox.png" width="230" alt="Входящие прайсы на телефоне">
</p>

## Стек

- **Backend**: Python 3.11+, FastAPI, SQLAlchemy 2 (SQLite по умолчанию, PostgreSQL / MySQL через `DATABASE_URL`), openpyxl / xlrd, RapidFuzz, APScheduler, httpx, PyJWT.
- **Frontend**: React 19, TypeScript (strict), Vite 7, Tailwind CSS 4, React Router 7, lucide-react.
- **Тесты**: pytest, 66 тестов: нормализация, расчет цен, разбор таблиц, сравнение, сквозные сценарии через HTTP API, протокол 1С, OpenCart.

## Структура

```
c2-pricesync/
├── backend/
│   ├── app/
│   │   ├── api/            # REST: auth, stores, uploads, runs, profiles, dashboard, settings, exchange_1c
│   │   ├── services/       # разбор таблиц, CommerceML, нормализация, цены, сравнение, применение, отчеты, курс ЦБ, расписание
│   │   ├── connectors/     # WooCommerce (REST, OAuth1 / Basic), OpenCart (SQL)
│   │   ├── mock_store/     # встроенный магазин: эмулятор WooCommerce REST API v3 для локальной проверки
│   │   ├── demo/           # тестовый стенд: каталог 1 560 товаров, прайсы поставщиков, шаблоны, история за 2 недели
│   │   ├── web/            # собранный React-интерфейс
│   │   └── main.py
│   ├── tests/              # pytest
│   └── requirements*.txt
├── frontend/               # исходники интерфейса (React + TS + Tailwind)
├── samples/                # прайсы поставщиков и выгрузка 1С для ручной проверки (drag-and-drop)
├── scripts/                # run.sh / run.bat, test.sh / test.bat, reset_demo.py, make_opencart_demo.py
├── docs/                   # ARCHITECTURE, TESTING, KWORK, screenshots/, kwork/ (слайды), docker/
└── .env.example
```

## Документация

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): архитектура, схема БД, жизненный цикл запуска, API.
- [docs/TESTING.md](docs/TESTING.md): инструкция по проверке, сценарии и ожидаемые результаты.
- [docs/KWORK.md](docs/KWORK.md): как оформить кейс в портфолио Kwork; готовые слайды 1800×1200 лежат в `docs/kwork/`.

## Подключение настоящего магазина

**WooCommerce**: WordPress → WooCommerce → Настройки → Дополнительно → REST API → «Добавить ключ» (права «Чтение/Запись»). В PriceSync: Магазины → Подключить магазин → WooCommerce, указать адрес сайта, Consumer key и Consumer secret, нажать «Проверить подключение».

**OpenCart**: нужен доступ к MySQL. Строка подключения: `mysql+pymysql://user:pass@host:3306/opencart`, префикс таблиц обычно `oc_`. Для проверки без MySQL: `python scripts/make_opencart_demo.py` создаст SQLite-копию структуры OpenCart на 1 500 товаров.

Проверить на «живом» магазине можно в Docker: готовые файлы `docs/docker/docker-compose.woocommerce.yml` (WordPress + MariaDB, порт 8081) и `docs/docker/docker-compose.opencart.yml` (OpenCart 4 + MySQL, порт 8082), инструкции внутри файлов. Это не обязательно: встроенный эмулятор реализует те же эндпоинты WooCommerce REST API.

## Лицензия

MIT, см. [LICENSE](LICENSE).
# pricesync
