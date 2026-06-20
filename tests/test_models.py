import pytest
from models import Customer, Order, OrderItem


class TestCustomerModel:
    def test_valid_customer(self):
        c = Customer(name="Иван", phone="123", address="ул. Ленина")
        c.validate()  # не бросает исключение

    def test_empty_name_raises(self):
        c = Customer(name="")
        with pytest.raises(ValueError, match="пустым"):
            c.validate()

    def test_whitespace_name_raises(self):
        c = Customer(name="   ")
        with pytest.raises(ValueError):
            c.validate()


class TestOrderModel:
    def _make_order(self, **kwargs):
        defaults = dict(
            customer_id=1,
            order_date="2025-06-01",
            status="новый",
            total=100.0,
        )
        defaults.update(kwargs)
        return Order(**defaults)

    def test_valid_order(self):
        o = self._make_order()
        o.validate()

    def test_invalid_status_raises(self):
        o = self._make_order(status="доставлен")
        with pytest.raises(ValueError, match="статус"):
            o.validate()

    def test_negative_total_raises(self):
        o = self._make_order(total=-1.0)
        with pytest.raises(ValueError, match="отрицательной"):
            o.validate()

    def test_empty_date_raises(self):
        o = self._make_order(order_date="")
        with pytest.raises(ValueError, match="Дата"):
            o.validate()

    def test_recalculate_total(self):
        o = self._make_order(total=0, items=[
            OrderItem("A", 2, 100.0),
            OrderItem("B", 1, 50.0),
        ])
        o.recalculate_total()
        assert o.total == 250.0


class TestOrderItemModel:
    def test_subtotal(self):
        item = OrderItem("Товар", quantity=3, price=75.0)
        assert item.subtotal == 225.0
