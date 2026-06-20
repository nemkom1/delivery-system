import pytest
from models import Customer, Order, OrderItem


class TestCustomerCRUD:
    def test_add_and_get_customer(self, db):
        c = Customer(name="Тест", phone="123", address="адрес")
        cid = db.add_customer(c)
        assert cid > 0
        fetched = db.get_customer(cid)
        assert fetched is not None
        assert fetched.name == "Тест"
        assert fetched.phone == "123"

    def test_get_customers_sorted(self, db):
        db.add_customer(Customer(name="Яков"))
        db.add_customer(Customer(name="Анна"))
        names = [c.name for c in db.get_customers()]
        assert names == sorted(names)

    def test_update_customer(self, db):
        cid = db.add_customer(Customer(name="Старое имя"))
        c = db.get_customer(cid)
        c.name = "Новое имя"
        c.phone = "+79999999999"
        db.update_customer(c)
        updated = db.get_customer(cid)
        assert updated.name == "Новое имя"
        assert updated.phone == "+79999999999"

    def test_delete_customer_no_orders(self, db):
        cid = db.add_customer(Customer(name="Временный"))
        db.delete_customer(cid)
        assert db.get_customer(cid) is None

    def test_delete_customer_with_orders_raises(self, db):
        cid = db.add_customer(Customer(name="Клиент с заказом"))
        db.add_order(Order(customer_id=cid, order_date="2025-01-01", status="новый", total=100))
        with pytest.raises(ValueError, match="заказ"):
            db.delete_customer(cid)

    def test_get_nonexistent_customer_returns_none(self, db):
        assert db.get_customer(99999) is None


class TestOrderCRUD:
    def test_add_and_get_order(self, db):
        cid = db.add_customer(Customer(name="Покупатель"))
        items = [OrderItem("Товар", 2, 50.0)]
        oid = db.add_order(Order(customer_id=cid, order_date="2025-06-01", status="новый",
                                 total=100.0, items=items))
        o = db.get_order(oid)
        assert o is not None
        assert o.customer_id == cid
        assert o.status == "новый"
        assert len(o.items) == 1
        assert o.items[0].product_name == "Товар"

    def test_update_order_status(self, db):
        cid = db.add_customer(Customer(name="Клиент"))
        oid = db.add_order(Order(customer_id=cid, order_date="2025-06-01",
                                 status="новый", total=0))
        o = db.get_order(oid)
        o.status = "выполнен"
        db.update_order(o)
        assert db.get_order(oid).status == "выполнен"

    def test_delete_order(self, db):
        cid = db.add_customer(Customer(name="Клиент"))
        oid = db.add_order(Order(customer_id=cid, order_date="2025-06-01",
                                 status="новый", total=0))
        db.delete_order(oid)
        assert db.get_order(oid) is None

    def test_get_orders_filter_by_status(self, db_with_data):
        db, c1_id, c2_id = db_with_data
        orders = db.get_orders(status="новый")
        assert all(o.status == "новый" for o in orders)
        assert len(orders) == 1

    def test_get_orders_filter_by_date(self, db_with_data):
        db, *_ = db_with_data
        orders = db.get_orders(date_from="2025-02-01", date_to="2025-02-28")
        assert len(orders) == 1
        assert orders[0].order_date == "2025-02-15"

    def test_get_orders_no_filter(self, db_with_data):
        db, *_ = db_with_data
        assert len(db.get_orders()) == 3

    def test_get_nonexistent_order_returns_none(self, db):
        assert db.get_order(99999) is None


class TestReports:
    def test_report_by_status(self, db_with_data):
        db, *_ = db_with_data
        report = db.report_by_status()
        assert report["новый"] == 1
        assert report["выполнен"] == 1
        assert report["в доставке"] == 1

    def test_top_customers(self, db_with_data):
        db, c1_id, c2_id = db_with_data
        top = db.top_customers(3)
        assert len(top) > 0
        # Иван Иванов: 1500 + 300 = 1800 — должен быть первым
        assert top[0][0].id == c1_id
        assert top[0][1] == 1800.0

    def test_revenue_invalid_period(self, db):
        with pytest.raises(ValueError):
            db.revenue("year")

    def test_revenue_returns_float(self, db):
        assert isinstance(db.revenue("day"), float)
        assert isinstance(db.revenue("week"), float)
        assert isinstance(db.revenue("month"), float)
