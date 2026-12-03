from app.models import StoreProduct
from app.services.differ import SrcRow, build_items
from app.services.pricing import merge_rules


def sp(i, sku, name, price, stock, kind="simple"):
    return StoreProduct(id=i, store_id=1, external_id=str(i), parent_id=None, kind=kind, sku=sku, sku_norm=sku,
                        name=name, price=price, stock=stock)


def row(n, sku, name, price, qty=None):
    return SrcRow(n, sku, sku, name, price, None, qty, None, str(price))


PRODUCTS = [sp(1, "A-1", "Дрель Bosch GSR 120", 1000, 5), sp(2, "A-2", "Перфоратор Makita HR 2470", 5000, 3),
            sp(3, "A-3", "Лобзик Зубр Л-570", 2000, 10), sp(4, "A-4", "Рулетка Stayer 5м", 300, 0)]


def run(rows, **rules):
    return build_items(rows, PRODUCTS, merge_rules(rules), lambda c: 1.0)


def test_statuses():
    items, stats = run([
        row(5, "A-1", "Дрель", 1100, 5),        # цена изменилась
        row(6, "A-2", "Перфоратор", 5000, 3),   # без изменений
        row(7, "A-3", "Лобзик", 9000, 10),      # +350% -> warning
        row(8, "B-9", "Новый товар", 700, 1),   # нет на сайте
        row(9, "A-1", "Дубль", 1, 1),           # дубль
    ])
    by = {i.get("row_no"): i for i in items}
    assert by[5]["status"] == "changed" and by[5]["selected"] and by[5]["new_price"] == 1100
    assert by[6]["status"] == "unchanged"
    assert by[7]["status"] == "warning" and not by[7]["selected"]
    assert by[8]["status"] == "new" and not by[8]["selected"]
    assert by[9]["status"] == "invalid"
    missing = [i for i in items if i["status"] == "missing"]
    assert [m["sku"] for m in missing] == ["A-4"]
    assert stats["changed"] == 1 and stats["warning"] == 1 and stats["price_up"] == 2


def test_fuzzy_match_by_name():
    items, _ = run([row(5, "", "Перфоратор MAKITA 2470 HR", 5100, 3)])
    sug = [i for i in items if i["status"] == "suggested"]
    assert sug and sug[0]["external_id"] == "2" and not sug[0]["selected"]


def test_missing_zero_stock_and_create_new():
    items, _ = run([row(5, "NEW-1", "Новинка", 990, 4)], missing_action="zero_stock", create_new=True)
    new = next(i for i in items if i["status"] == "new")
    assert new["selected"]
    zeroed = [i for i in items if i["status"] == "missing" and i["selected"]]
    assert {i["sku"] for i in zeroed} == {"A-1", "A-2", "A-3"}  # у A-4 остаток уже 0
    assert all(i["new_stock"] == 0 for i in zeroed)


def test_stock_only_mode():
    items, _ = run([row(5, "A-1", "Дрель", 1500, 9)], update_price=False)
    it = next(i for i in items if i.get("row_no") == 5)
    assert it["status"] == "changed" and it["new_price"] is None and it["new_stock"] == 9
