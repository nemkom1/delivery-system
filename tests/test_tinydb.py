import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from database_tinydb import TinyDBDatabase
from db_factory import get_db
from models import Customer, Order, OrderItem
import config


@pytest.fixture
def tdb(tmp_path):
    path = str(tmp_path / "test_tinydb.json")
    d = TinyDBDatabase(path)
    yield d
    d.close()


class TestTinyDBCustomers:
    def test_add_and_get_customer(self, tdb):
        c = Customer(name="Анна", phone="111", address="ул. Мира")
        cid = tdb.add_customer(c)
        fetched = tdb.get_customer(cid)
        assert fetched is not None
        assert fetched.name == "Анна"

    def test_update_customer(self, tdb):
        cid = tdb.add_customer(Customer(name="Старый"))
        c = tdb.get_customer(cid)
        c.name = "Новый"
        tdb.update_customer(c)
        assert tdb.get_customer(cid).name == "Новый"

    def test_delete_customer_no_orders(self, tdb):
        cid = tdb.add_customer(Customer(name="Временный"))
        tdb.delete_customer(cid)
        assert tdb.get_customer(cid) is None

    def test_delete_customer_with_orders_raises(self, tdb):
        cid = tdb.add_customer(Customer(name="Клиент"))
        tdb.add_order(Order(customer_id=cid, order_date="2025-01-01",
                            status="новый", total=0))
        with pytest.raises(ValueError):
            tdb.delete_customer(cid)

    def test_get_customers_sorted(self, tdb):
        tdb.add_customer(Customer(name="Яков"))
        tdb.add_customer(Customer(name="Анна"))
        names = [c.name for c in tdb.get_customers()]
        assert names == sorted(names)


class TestTinyDBOrders:
    def _setup(self, tdb):
        cid = tdb.add_customer(Customer(name="Тест"))
        return cid

    def test_add_and_get_order(self, tdb):
        cid = self._setup(tdb)
        items = [OrderItem("Товар", 2, 100.0)]
        oid = tdb.add_order(Order(customer_id=cid, order_date="2025-06-01",
                                  status="новый", total=200.0, items=items))
        o = tdb.get_order(oid)
        assert o is not None
        assert len(o.items) == 1
        assert o.items[0].product_name == "Товар"

    def test_update_order(self, tdb):
        cid = self._setup(tdb)
        oid = tdb.add_order(Order(customer_id=cid, order_date="2025-06-01",
                                  status="новый", total=0))
        o = tdb.get_order(oid)
        o.status = "выполнен"
        tdb.update_order(o)
        assert tdb.get_order(oid).status == "выполнен"

    def test_delete_order(self, tdb):
        cid = self._setup(tdb)
        oid = tdb.add_order(Order(customer_id=cid, order_date="2025-06-01",
                                  status="новый", total=0))
        tdb.delete_order(oid)
        assert tdb.get_order(oid) is None

    def test_filter_by_status(self, tdb):
        cid = self._setup(tdb)
        tdb.add_order(Order(customer_id=cid, order_date="2025-01-01",
                            status="новый", total=0))
        tdb.add_order(Order(customer_id=cid, order_date="2025-01-02",
                            status="выполнен", total=0))
        result = tdb.get_orders(status="новый")
        assert len(result) == 1

    def test_filter_by_date(self, tdb):
        cid = self._setup(tdb)
        tdb.add_order(Order(customer_id=cid, order_date="2025-01-15", status="новый", total=0))
        tdb.add_order(Order(customer_id=cid, order_date="2025-03-20", status="новый", total=0))
        result = tdb.get_orders(date_from="2025-02-01", date_to="2025-12-31")
        assert len(result) == 1


class TestTinyDBReports:
    def test_report_by_status(self, tdb):
        cid = tdb.add_customer(Customer(name="Клиент"))
        tdb.add_order(Order(customer_id=cid, order_date="2025-01-01",
                            status="новый", total=100))
        tdb.add_order(Order(customer_id=cid, order_date="2025-01-02",
                            status="выполнен", total=200))
        report = tdb.report_by_status()
        assert report["новый"] == 1
        assert report["выполнен"] == 1

    def test_top_customers(self, tdb):
        c1 = tdb.add_customer(Customer(name="Богатый"))
        c2 = tdb.add_customer(Customer(name="Бедный"))
        tdb.add_order(Order(customer_id=c1, order_date="2025-01-01",
                            status="выполнен", total=5000))
        tdb.add_order(Order(customer_id=c2, order_date="2025-01-01",
                            status="выполнен", total=100))
        top = tdb.top_customers(2)
        assert top[0][0].name == "Богатый"

    def test_revenue_invalid_period(self, tdb):
        with pytest.raises(ValueError):
            tdb.revenue("year")


class TestDbFactory:
    def test_get_db_sqlite(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DB_TYPE", "sqlite")
        monkeypatch.setattr(config, "SQLITE_PATH", str(tmp_path / "test.db"))
        from database import SQLiteDatabase
        db = get_db()
        assert isinstance(db, SQLiteDatabase)
        db.close()

    def test_get_db_tinydb(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DB_TYPE", "tinydb")
        monkeypatch.setattr(config, "TINYDB_PATH", str(tmp_path / "test.json"))
        db = get_db()
        assert isinstance(db, TinyDBDatabase)
        db.close()
