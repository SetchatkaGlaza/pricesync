"""Сквозные сценарии через HTTP API: загрузка -> анализ -> применение -> отчет -> откат, обмен с 1С, OpenCart."""
import base64

from sqlalchemy import create_engine, text

from app.config import settings


def _sample_run(client, auth, sample="supplier_technosnab.xlsx", profile_idx=0, rules=None):
    up = client.post(f"/api/samples/{sample}/use", headers=auth).json()
    prof = client.get("/api/profiles", headers=auth).json()[profile_idx]
    body = {"store_id": 1, "token": up["token"], "mapping": prof["mapping"], "rules": {**prof["rules"], **(rules or {})},
            "profile_id": prof["id"]}
    r = client.post("/api/runs", headers=auth, json=body)
    assert r.status_code == 200, r.text
    return client.get(f"/api/runs/{r.json()['id']}", headers=auth).json()


def _remote(client, item):
    q = "consumer_key=ck_demo_7f3a9c2e"
    if item["parent_id"]:
        rows = client.get(f"/mock/woo/wp-json/wc/v3/products/{item['parent_id']}/variations?per_page=100&{q}").json()
        return next(p for p in rows if str(p["id"]) == item["external_id"])
    return client.get(f"/mock/woo/wp-json/wc/v3/products/{item['external_id']}?{q}").json()


def test_auth_required(client):
    assert client.get("/api/stores").status_code == 401
    assert client.post("/api/auth/login", json={"login": "admin", "password": "bad"}).status_code == 401


def test_full_cycle(client, auth, fresh_demo):
    run = _sample_run(client, auth)
    assert run["status"] == "preview", run["error"]
    st = run["stats"]
    assert st["changed"] > 1000 and st["warning"] == 3 and st["suggested"] == 6 and st["new"] == 40 and st["invalid"] == 3

    # подтверждаем одно найденное по названию совпадение
    sug = client.get(f"/api/runs/{run['id']}/items?status=suggested", headers=auth).json()["items"][0]
    assert client.patch(f"/api/runs/{run['id']}/items/{sug['id']}", headers=auth, json={"selected": True}).status_code == 200

    changed = client.get(f"/api/runs/{run['id']}/items?status=changed&per_page=200", headers=auth).json()["items"]
    sample = next(i for i in changed if i["new_price"] != i["old_price"])
    res = client.post(f"/api/runs/{run['id']}/apply", headers=auth)
    assert res.status_code == 200
    done = client.get(f"/api/runs/{run['id']}", headers=auth).json()
    assert done["status"] == "applied" and done["stats"]["applied"] == st["changed"] + 1

    # цена реально изменилась в магазине (эмулятор WooCommerce)
    assert float(_remote(client, sample)["regular_price"]) == sample["new_price"]

    rep = client.get(f"/api/runs/{run['id']}/report", headers=auth)
    assert rep.status_code == 200 and rep.content[:2] == b"PK"

    assert client.post(f"/api/runs/{run['id']}/rollback", headers=auth).status_code == 200
    rb = client.get(f"/api/runs/{run['id']}", headers=auth).json()
    assert rb["status"] == "rolled_back"
    assert float(_remote(client, sample)["regular_price"]) == sample["old_price"]


def test_usd_profile(client, auth, fresh_demo):
    run = _sample_run(client, auth, "importer_usd.csv", 1, {"rate_mode": "manual", "manual_rate": 90})
    assert run["status"] == "preview", run["error"]
    assert run["rate_info"]["USD"]["rate"] == 90
    items = client.get(f"/api/runs/{run['id']}/items?status=actionable&per_page=5", headers=auth).json()["items"]
    assert items and all(str(int(i["new_price"])).endswith("90") for i in items if i["new_price"])


def test_create_new_products(client, auth, fresh_demo):
    run = _sample_run(client, auth, rules={"create_new": True})
    assert run["stats"]["selected"] >= run["stats"]["changed"] + 40
    client.post(f"/api/runs/{run['id']}/apply", headers=auth)
    done = client.get(f"/api/runs/{run['id']}", headers=auth).json()
    assert done["status"] == "applied", done
    found = client.get("/mock/woo/wp-json/wc/v3/products?status=draft&search=BSH-70001&consumer_key=ck_demo_7f3a9c2e").json()
    assert found and found[0]["status"] == "draft"


def test_1c_exchange_protocol(client, auth, fresh_demo):
    cred = base64.b64encode(b"1c:1c-exchange").decode()
    bad = client.get("/api/1c/exchange?type=catalog&mode=checkauth", headers={"Authorization": "Basic " + base64.b64encode(b"1c:x").decode()})
    assert bad.text.startswith("failure")
    r = client.get("/api/1c/exchange?type=catalog&mode=checkauth", headers={"Authorization": f"Basic {cred}"})
    status, cookie, sid = r.text.split("\n")
    assert status == "success"
    client.cookies.set(cookie, sid)
    assert "zip=no" in client.get("/api/1c/exchange?type=catalog&mode=init").text
    folder = settings.data_dir / "samples"
    for name in ("import.xml", "offers.xml"):
        assert client.post(f"/api/1c/exchange?type=catalog&mode=file&filename={name}", content=(folder / name).read_bytes()).text == "success"
    assert client.get("/api/1c/exchange?type=catalog&mode=import&filename=import.xml").text == "success"
    res = client.get("/api/1c/exchange?type=catalog&mode=import&filename=offers.xml").text
    client.cookies.clear()
    assert res.startswith("success")
    runs = client.get("/api/runs", headers=auth).json()["items"]
    assert runs[0]["trigger"] == "1c" and runs[0]["status"] == "preview", runs[0]["error"]
    assert runs[0]["status"] == "preview" and runs[0]["stats"]["total_rows"] == 300


def test_opencart_connector(client, auth, tmp_path):
    db = tmp_path / "opencart.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE oc_product (product_id INTEGER PRIMARY KEY, model TEXT, sku TEXT, price REAL, quantity INTEGER, status INTEGER, date_modified TEXT)"))
        c.execute(text("CREATE TABLE oc_product_description (product_id INTEGER, language_id INTEGER, name TEXT)"))
        c.execute(text("INSERT INTO oc_product VALUES (1,'M-1','BSH-10001',1000,5,1,NULL),(2,'M-2','X-2',2000,1,1,NULL)"))
        c.execute(text("INSERT INTO oc_product_description VALUES (1,1,'Дрель'),(2,1,'Пила')"))
    store = client.post("/api/stores", headers=auth, json={"name": "OpenCart тест", "type": "opencart",
                                                            "config": {"db_url": f"sqlite:///{db}", "table_prefix": "oc_", "match_field": "model"}}).json()
    assert client.post(f"/api/stores/{store['id']}/test", headers=auth).json()["products_total"] == 2
    up = client.post("/api/uploads", headers=auth, files={"files": ("p.csv", "Модель;Название;Цена;Остаток\nM-1;Дрель;1290;7\n".encode(), "text/csv")}).json()
    assert up["suggested_mapping"]["sku"] == "Модель"
    run = client.post("/api/runs", headers=auth, json={"store_id": store["id"], "token": up["token"], "mapping": up["suggested_mapping"],
                                                       "rules": {"max_change_percent": 0}}).json()
    run = client.get(f"/api/runs/{run['id']}", headers=auth).json()
    assert run["stats"]["changed"] == 1 and run["stats"]["missing"] == 1
    client.post(f"/api/runs/{run['id']}/apply", headers=auth)
    with eng.connect() as c:
        assert tuple(c.execute(text("SELECT price, quantity FROM oc_product WHERE product_id=1")).one()) == (1290, 7)
    client.delete(f"/api/stores/{store['id']}", headers=auth)


def test_upload_validation(client, auth):
    r = client.post("/api/uploads", headers=auth, files={"files": ("virus.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 400
    r = client.post("/api/uploads", headers=auth, files={"files": ("p.csv", "Артикул;Цена\nA;1\nB;2\n".encode(), "text/csv")})
    assert r.status_code == 200
    tok = r.json()["token"]
    r2 = client.post(f"/api/uploads/{tok}/parse", headers=auth, json={"header_row": 1})
    assert r2.json()["headers"][0] == "A"


def test_profile_schedule_validation(client, auth):
    bad = client.post("/api/profiles", headers=auth, json={"name": "x", "store_id": 1, "schedule_cron": "0 6 * * *"})
    assert bad.status_code == 400  # нет ссылки
    bad = client.post("/api/profiles", headers=auth, json={"name": "x", "store_id": 1, "source_url": "https://e.com/p.xlsx", "schedule_cron": "99 * *"})
    assert bad.status_code == 400
    ok = client.post("/api/profiles", headers=auth, json={"name": "x", "store_id": 1, "source_url": "https://e.com/p.xlsx", "schedule_cron": "0 6 * * 1-5"})
    assert ok.status_code == 200
    client.delete(f"/api/profiles/{ok.json()['id']}", headers=auth)


def test_dashboard_and_meta(client, auth):
    d = client.get("/api/dashboard", headers=auth).json()
    assert len(d["chart"]) == 14 and "kpi" in d
    m = client.get("/api/meta", headers=auth).json()
    assert "end90" in m["round_modes"]


def test_demo_files_public_and_url_profile(client, auth):
    """Демо-прайс по прямой ссылке доступен без авторизации; в демо есть шаблон по ссылке с расписанием."""
    r = client.get("/demo-files/supplier_technosnab.xlsx")
    assert r.status_code == 200 and len(r.content) > 10_000
    assert client.get("/demo-files/pricesync.db").status_code == 404  # только белый список демо-файлов
    profs = client.get("/api/profiles", headers=auth).json()
    url_prof = next(p for p in profs if p["source_type"] == "url")
    assert url_prof["schedule_cron"] == "0 6 * * *" and url_prof["source_url"].startswith("/feeds/")
    feed = client.get(url_prof["source_url"])
    assert feed.status_code == 200 and feed.content[:2] == b"PK"
    assert client.get("/feeds/sklad-partner/pricesync.db").status_code == 404  # только известные фиды


def test_inbox_samples_have_supplier_file_names(client, auth):
    lst = client.get("/api/samples", headers=auth).json()
    assert any(x["title"].startswith("Прайс_ТехноСнаб") for x in lst)
    up = client.post("/api/samples/supplier_technosnab.xlsx/use", headers=auth).json()
    assert up["filename"].startswith("Прайс_ТехноСнаб") and up["total_rows"] > 1300


def test_history_seed(client, auth, monkeypatch):
    """История за 2 недели: запуски разных типов, график дашборда заполнен, откат исторического запуска работает."""
    from app.db import SessionLocal
    from app.demo.seed import reset_demo
    monkeypatch.setenv("SEED_HISTORY", "1")
    with SessionLocal() as db:
        reset_demo(db)
    runs = client.get("/api/runs?per_page=100", headers=auth).json()["items"]
    assert len(runs) >= 20
    assert {r["trigger"] for r in runs} == {"manual", "schedule", "1c"}
    assert {"applied", "preview", "rolled_back", "applied_with_errors"} <= {r["status"] for r in runs}
    d = client.get("/api/dashboard", headers=auth).json()
    assert sum(1 for x in d["chart"] if x["updated"] > 0) >= 10 and d["kpi"]["updated_30"] > 3000
    last_applied = next(r for r in runs if r["status"] == "applied")
    assert client.post(f"/api/runs/{last_applied['id']}/rollback", headers=auth).status_code == 200
    assert client.get(f"/api/runs/{last_applied['id']}", headers=auth).json()["status"] == "rolled_back"
    monkeypatch.setenv("SEED_HISTORY", "0")
    with SessionLocal() as db:
        reset_demo(db)


def test_health_and_spa_fallback(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/runs").status_code == 401  # API закрыт без токена


def test_scheduled_source_label():
    """В истории запусков по ссылке показывается имя файла, а не длинный URL."""
    from app.services.scheduler import _source_label
    assert _source_label("http://127.0.0.1:8000/feeds/sklad-partner/price.xlsx") == "price.xlsx"
    assert _source_label("https://docs.google.com/spreadsheets/d/abc/export?format=xlsx") == "Google Таблица"
    assert _source_label("Прайс.xlsx") == "Прайс.xlsx"
