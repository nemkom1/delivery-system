import json
import os
import pytest
from models import Customer, Order, OrderItem
from data_export import export_json, export_xml, import_json, import_xml


@pytest.fixture
def populated_db(db):
    cid = db.add_customer(Customer(name="Тестовый клиент", phone="000"))
    db.add_order(Order(
        customer_id=cid,
        order_date="2025-05-01",
        status="выполнен",
        total=300.0,
        items=[OrderItem("Книга", 3, 100.0)],
    ))
    db.add_order(Order(
        customer_id=cid,
        order_date="2025-05-10",
        status="новый",
        total=200.0,
        items=[OrderItem("Ручка", 4, 50.0)],
    ))
    return db


class TestJSONExport:
    def test_export_creates_file(self, populated_db, tmp_path):
        path = str(tmp_path / "orders.json")
        n = export_json(populated_db, path)
        assert os.path.exists(path)
        assert n == 2

    def test_export_content_valid(self, populated_db, tmp_path):
        path = str(tmp_path / "orders.json")
        export_json(populated_db, path)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        assert isinstance(data, list)
        assert len(data) == 2
        assert data[0]["status"] in ("выполнен", "новый")

    def test_import_roundtrip(self, populated_db, db, tmp_path):
        """Экспорт → чистая БД → импорт → количество совпадает."""
        path = str(tmp_path / "orders.json")
        export_json(populated_db, path)
        n = import_json(db, path)
        assert n == 2

    def test_import_invalid_missing_field(self, db, tmp_path):
        path = str(tmp_path / "bad.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump([{"order_date": "2025-01-01"}], f)
        with pytest.raises(ValueError, match="customer_id"):
            import_json(db, path)

    def test_import_invalid_status(self, db, tmp_path):
        path = str(tmp_path / "bad_status.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump([{
                "customer_id": 1,
                "order_date": "2025-01-01",
                "status": "неизвестный",
                "total": 0,
            }], f)
        with pytest.raises(ValueError, match="статус"):
            import_json(db, path)

    def test_import_not_a_list(self, db, tmp_path):
        path = str(tmp_path / "notlist.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"order": {}}, f)
        with pytest.raises(ValueError, match="массивом"):
            import_json(db, path)


class TestXMLExport:
    def test_export_creates_file(self, populated_db, tmp_path):
        path = str(tmp_path / "orders.xml")
        n = export_xml(populated_db, path)
        assert os.path.exists(path)
        assert n == 2

    def test_import_roundtrip(self, populated_db, db, tmp_path):
        path = str(tmp_path / "orders.xml")
        export_xml(populated_db, path)
        n = import_xml(db, path)
        assert n == 2

    def test_import_invalid_root_tag(self, db, tmp_path):
        path = str(tmp_path / "bad.xml")
        with open(path, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" ?><data></data>')
        with pytest.raises(ValueError, match="orders"):
            import_xml(db, path)
