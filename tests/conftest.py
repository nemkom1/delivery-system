import sys
import os
import pytest

# Добавляем корень проекта в sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from database import SQLiteDatabase
from models import Customer, Order, OrderItem


@pytest.fixture
def db(tmp_path):
    path = str(tmp_path / "test.db")
    d = SQLiteDatabase(path)
    yield d
    d.close()


@pytest.fixture
def db_with_data(db):
    """БД с предзаполненными данными."""
    c1 = Customer(name="Иван Иванов", phone="+71112223344", address="ул. Ленина, 1")
    c2 = Customer(name="Мария Петрова", phone="+79998887766", address="пр. Мира, 5")
    c1_id = db.add_customer(c1)
    c2_id = db.add_customer(c2)

    o1 = Order(
        customer_id=c1_id,
        order_date="2025-01-10",
        status="выполнен",
        total=1500.0,
        items=[OrderItem("Пицца", 2, 750.0)],
    )
    o2 = Order(
        customer_id=c2_id,
        order_date="2025-02-15",
        status="новый",
        total=500.0,
        items=[OrderItem("Суши", 5, 100.0)],
    )
    o3 = Order(
        customer_id=c1_id,
        order_date="2025-03-01",
        status="в доставке",
        total=300.0,
        items=[OrderItem("Бургер", 3, 100.0)],
    )
    db.add_order(o1)
    db.add_order(o2)
    db.add_order(o3)
    return db, c1_id, c2_id
