from app.config import settings
from app.demo.samples import ensure_samples
from app.services.commerceml import table_from_files
from app.services.mapping import resolve, suggest_mapping
from app.services.tables import read_csv_bytes, read_table


def test_header_detection_skips_title_rows():
    ensure_samples(settings.data_dir / "samples")
    t = read_table(settings.data_dir / "samples" / "supplier_technosnab.xlsx")
    assert t.header_row == 3
    assert "Артикул" in t.headers


def test_csv_cp1251_semicolon():
    raw = "Код товара;Номенклатура;Цена, USD;Остаток\nA-1;Генератор;100,50;5\n".encode("cp1251")
    t = read_csv_bytes(raw)
    assert t.rows[1] == ["A-1", "Генератор", "100,50", "5"]


def test_suggest_mapping_distinguishes_purchase_and_retail():
    m = suggest_mapping(["№", "Артикул", "Наименование товара", "Цена закупки, руб.", "РРЦ, руб.", "Наличие"])
    assert m == {"sku": "Артикул", "name": "Наименование товара", "price": "РРЦ, руб.",
                 "purchase_price": "Цена закупки, руб.", "quantity": "Наличие", "currency": None}


def test_resolve_by_header_name_after_column_reorder():
    idx = resolve({"sku": "Артикул", "price": "Цена"}, ["Цена", "Название", "АРТИКУЛ"])
    assert idx["sku"] == 2 and idx["price"] == 0


def test_commerceml_parse():
    folder = settings.data_dir / "samples"
    ensure_samples(folder)
    t = table_from_files({"import.xml": (folder / "import.xml").read_bytes(), "offers.xml": (folder / "offers.xml").read_bytes()})
    assert t.headers[:4] == ["Ид 1С", "Артикул", "Наименование", "Цена"]
    assert len(t.rows) == 301 and t.rows[1][1] and float(t.rows[1][3]) > 0
    z = table_from_files({"1c_exchange.zip": (folder / "1c_exchange.zip").read_bytes()})
    assert len(z.rows) == 301
