# Архитектура PriceSync

## Общая схема

```
                ┌──────────────────────────────────────────────────────────────┐
  Браузер ────► │  React SPA (backend/app/web)  ──►  REST API /api/* (JWT)     │
                │                                                              │
  1С ─────────► │  /api/1c/exchange  (CommerceML, Basic auth, cookie-сессия)   │
                │                                                              │
  Расписание ─► │  APScheduler (cron из шаблонов) ──► скачивание по ссылке     │
                │                                                              │
                │  services/                                                   │
                │    uploads → tables / commerceml → mapping → differ          │
                │    pricing (наценка, курс ЦБ, округление) → pipeline         │
                │    jobs (пул потоков) → connectors → reports / notifier      │
                │                                                              │
                │  SQLite / PostgreSQL / MySQL (SQLAlchemy 2)                  │
                └───────────────┬─────────────────────────────┬────────────────┘
                                │                             │
                     WooCommerce REST API v3          OpenCart (MySQL)
                     (или встроенный эмулятор /mock/woo)
```

Один процесс FastAPI раздает и API, и собранный интерфейс. Долгие операции (анализ, применение, откат) выполняются в фоновом пуле потоков (`services/jobs.py`), интерфейс опрашивает статус запуска. Для продакшена пул заменяется на Celery / arq без изменения API.

## Жизненный цикл запуска (Run)

```
 загрузка файла ──► analyzing ──► preview ──► applying ──► applied
   (uploads)          │             │  ▲          │          │ applied_with_errors
                      ▼             │  └ выбор    ▼          ▼
                    failed          │  строк    failed    rolling_back ──► rolled_back
                                    │
                         auto_apply (расписание / 1С) сразу переводит в applying
```

1. **Загрузка** (`services/uploads.py`). Файл сохраняется под случайным токеном в `data/uploads/<token>/`. Для таблиц определяется лист, строка заголовков (эвристика по плотности текстовых ячеек и ключевым словам), подбирается сопоставление колонок (`services/mapping.py`, словарь синонимов). Для CommerceML (`services/commerceml.py`) import.xml и offers.xml объединяются в одну таблицу.
2. **Анализ** (`pipeline.analyze_job`). При необходимости обновляется кэш каталога магазина (`services/catalog.py`), строки прайса извлекаются и нормализуются (`services/normalizer.py`), затем `services/differ.py` сопоставляет их с товарами сайта:
   - точное совпадение нормализованного артикула (`DWT - 10001` = `dwt10001` = `DWТ-10001` с кириллической «Т»);
   - если не найдено и включен нечеткий поиск: `rapidfuzz.process.extractOne` по названию с порогом (по умолчанию 88%), статус `suggested`;
   - расчет новой цены (`services/pricing.py`): источник (РРЦ / закупка), курс, запас на курс, наценка %, наценка ₽, минимальная маржа к закупке, минимальная цена, округление;
   - статус строки: `changed`, `unchanged`, `warning` (изменение больше порога), `suggested`, `new` (нет на сайте), `missing` (есть на сайте, нет в прайсе), `invalid` (нет цены, битый артикул).
   По умолчанию выбраны только `changed`. Остальное пользователь отмечает вручную.
3. **Применение** (`pipeline.apply_job`). Выбранные строки отправляются пакетами по 100 (`/products/batch`, `/products/<id>/variations/batch` для вариаций, SQL-транзакция для OpenCart) с повторами при 429/5xx (1, 2, 4 с). Для `new` создаются черновики товаров. Прогресс пишется в `runs.progress`. После записи обновляется локальный кэш каталога, отправляется уведомление в Telegram.
4. **Откат** (`pipeline.rollback_job`). Для примененных строк в магазин записываются `old_price` / `old_stock`, созданные черновики удаляются.

## Схема БД

```
stores                         store_products (кэш каталога)
───────────────────────        ──────────────────────────────
id            PK               id            PK
name                           store_id      FK → stores (CASCADE)
type          demo|woocommerce|opencart      external_id   ID товара / вариации в магазине
config        JSON (URL, ключи, db_url)      parent_id     ID родителя для вариаций
products_count                 kind          simple|variable|variation
last_sync_at, last_error       sku, sku_norm (индекс сопоставления)
created_at                     name, price, stock, status

profiles (шаблоны поставщиков)  runs (запуски)
──────────────────────────────  ──────────────────────────────────────────
id            PK                id             PK
name                            store_id       FK → stores (CASCADE)
store_id      FK → stores       profile_id     FK → profiles (SET NULL)
source_type   file|url|commerceml   source_name, source_token
source_url, sheet, header_row   trigger        manual|schedule|1c
mapping       JSON              status         analyzing|preview|applying|applied|...
rules         JSON              mapping, rules JSON (снимок на момент запуска)
schedule_cron, auto_apply       stats          JSON (счетчики, время применения)
created_at, last_run_at         rate_info      JSON (курс, источник, дата)
                                progress, total_to_apply, error
                                created_at, analyzed_at, applied_at, rolled_back_at, duration_ms

run_items (строки предпросмотра, они же снимок «до»)     settings (ключ-значение)
──────────────────────────────────────────────────     ───────────────────────────
id, run_id FK → runs (CASCADE), row_no                  key   PK  (telegram_*, onec_*, cbr_rates)
sku, name, site_name, external_id, parent_id            value JSON
source_price, source_currency
old_price, new_price, old_stock, new_stock              mock_products (данные эмулятора WooCommerce)
status, match_type, match_score                         ───────────────────────────
selected, applied, rolled_back, apply_error, message    id, parent_id, type, name, sku, status,
                                                        regular_price, stock_quantity, ...
```

Правила и сопоставление колонок копируются в запуск, поэтому изменение шаблона не меняет историю. `run_items` одновременно служит предпросмотром, журналом изменений и источником данных для отката и отчета.

## Правила цены (`rules`)

| Ключ | По умолчанию | Смысл |
|---|---|---|
| `update_price`, `update_stock` | `true` | что обновлять |
| `price_source` | `price` | `price`: РРЦ из прайса, `purchase`: закупка + наценка |
| `markup_percent`, `markup_fixed` | 0 | наценка |
| `currency`, `rate_mode`, `manual_rate` | RUB, cbr | валюта прайса и курс (ЦБ РФ с кэшем на сутки или вручную) |
| `currency_buffer_percent` | 0 | запас на курс |
| `min_margin_percent`, `min_price` | 0 | нижние границы цены |
| `round_mode` | none | `1`, `10`, `50`, `100`, `end9`, `end90`, `end99` |
| `max_change_percent` | 50 | порог «резкого изменения» |
| `stock_text_available` | 10 | чем считать «есть», «много» |
| `missing_action` | ignore | `zero_stock`: обнулять остатки товаров, которых нет в прайсе |
| `create_new` | false | создавать черновики для новых артикулов |
| `fuzzy_enabled`, `fuzzy_threshold` | true, 88 | поиск по названию |
| `refresh_catalog` | true | обновлять кэш каталога перед сравнением |

Формула: `цена = max(база × курс × (1 + запас) × (1 + наценка%) + наценка₽, закупка × курс × (1 + запас) × (1 + мин.маржа%), мин.цена)`, затем округление вверх по выбранному режиму.

## REST API

Все эндпоинты, кроме `/api/auth/login`, `/api/health`, `/api/1c/exchange`, `/feeds/*`, `/demo-files/*` и `/mock/*`, требуют заголовок `Authorization: Bearer <JWT>` (или `?access_token=` для скачивания файлов). Полная интерактивная документация: http://localhost:8000/docs.

| Метод и путь | Назначение |
|---|---|
| `POST /api/auth/login` | вход, выдает JWT на 7 дней |
| `GET /api/meta` | справочники для интерфейса |
| `GET /api/dashboard` | KPI, график за 14 дней, последние запуски |
| `GET/POST/PUT/DELETE /api/stores[/{id}]` | магазины |
| `POST /api/stores/test`, `/api/stores/{id}/test` | проверка подключения |
| `POST /api/stores/{id}/sync`, `GET /api/stores/{id}/products` | кэш каталога |
| `POST /api/uploads`, `POST /api/uploads/url` | загрузка файла(ов) или скачивание по ссылке |
| `POST /api/uploads/{token}/parse` | сменить лист / строку заголовков |
| `GET /api/samples`, `POST /api/samples/{name}/use` | входящие прайсы тестового стенда (`title`: имя файла от поставщика) |
| `GET /feeds/sklad-partner/price.xlsx` | прайс «Склад-Партнер» по прямой ссылке, для шаблона с расписанием |
| `POST /api/runs` | создать запуск (анализ) и, опционально, сохранить шаблон |
| `GET /api/runs`, `GET /api/runs/{id}` | история, статус и прогресс |
| `GET /api/runs/{id}/items` | строки: `status` (`actionable`, `warning`, ...), `q`, `sort`, `page`, `per_page` |
| `PATCH /api/runs/{id}/items/{item}`, `POST /api/runs/{id}/select` | выбор строк |
| `POST /api/runs/{id}/apply`, `POST /api/runs/{id}/rollback` | применить / откатить |
| `GET /api/runs/{id}/report` | Excel-отчет |
| `GET/POST/PUT/DELETE /api/profiles[/{id}]`, `POST /api/profiles/{id}/run` | шаблоны и запуск по ссылке |
| `GET/PUT /api/settings`, `POST /api/settings/telegram-test` | настройки |
| `GET /api/rates` | курсы ЦБ РФ (кэш на 6 часов, резервные значения без интернета) |
| `POST /api/demo/reset` | сброс тестового стенда: каталог, цены, остатки, история за 2 недели |
| `GET/POST /api/1c/exchange` | протокол обмена 1С |

## Обмен с 1С

Реализован стандартный протокол обмена «1С:Предприятие → сайт» (тот же, что у модулей 1С-Битрикс и WooCommerce-плагинов):

```
GET  ?type=catalog&mode=checkauth          Basic auth → "success\npricesync_1c\n<sid>"
GET  ?type=catalog&mode=init               → "zip=no\nfile_limit=104857600"
POST ?type=catalog&mode=file&filename=…    тело файла (import.xml, offers.xml или ZIP)
GET  ?type=catalog&mode=import&filename=…  после offers.xml создается запуск по шаблону из настроек
```

Если у выбранного шаблона включено автоприменение, изменения сразу пишутся на сайт (кроме резких скачков цены).

## Безопасность

- JWT (HS256), пароль администратора и секрет задаются в `.env`.
- Ключи магазинов и строки подключения маскируются в ответах API, пустое поле секрета при редактировании означает «оставить прежнее».
- Имена загружаемых файлов санитизируются, XML из ZIP читаются в память без распаковки на диск, файлы стенда (`/feeds/*`, `/demo-files/*`) раздаются строго по белому списку.
- Ничего не пишется в магазин без явного подтверждения (кроме шаблонов с автоприменением).

## Встроенный эмулятор WooCommerce

`app/mock_store/router.py` реализует подмножество WooCommerce REST API v3: `GET /products` (пагинация, заголовки `X-WP-Total`, `X-WP-TotalPages`, `_fields`, `search`, `sku`), `GET /products/{id}/variations`, `POST /products/batch`, `POST /products/{id}/variations/batch`, проверку ключей (Basic и OAuth 1.0a). Параметры `MOCK_LATENCY_MS` и `MOCK_FAIL_RATE` эмулируют медленный хостинг и случайные ошибки, чтобы проверить повторы.
