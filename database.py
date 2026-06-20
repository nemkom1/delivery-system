import sqlite3
import os
from abc import ABC, abstractmethod
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple

from models import Customer, Order, OrderItem
from logger_config import setup_logger

logger = setup_logger("database")


class Database(ABC):
    @abstractmethod
    def add_customer(self, customer: Customer) -> int: ...

    @abstractmethod
    def get_customer(self, customer_id: int) -> Optional[Customer]: ...

    @abstractmethod
    def get_customers(self) -> List[Customer]: ...

    @abstractmethod
    def update_customer(self, customer: Customer) -> None: ...

    @abstractmethod
    def delete_customer(self, customer_id: int) -> None: ...

    @abstractmethod
    def add_order(self, order: Order) -> int: ...

    @abstractmethod
    def get_order(self, order_id: int) -> Optional[Order]: ...

    @abstractmethod
    def get_orders(
        self,
        status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> List[Order]: ...

    @abstractmethod
    def update_order(self, order: Order) -> None: ...

    @abstractmethod
    def delete_order(self, order_id: int) -> None: ...

    @abstractmethod
    def report_by_status(self) -> Dict[str, int]: ...

    @abstractmethod
    def top_customers(self, n: int = 3) -> List[Tuple[Customer, float]]: ...

    @abstractmethod
    def revenue(self, period: str) -> float: ...

    def close(self) -> None:
        pass


class SQLiteDatabase(Database):
    def __init__(self, path: str):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._path = path
        self._conn = sqlite3.connect(path)
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.row_factory = sqlite3.Row
        self._create_tables()
        logger.info("SQLite БД подключена: %s", path)

    def _create_tables(self):
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS customers (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                name    TEXT NOT NULL,
                phone   TEXT DEFAULT '',
                address TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS orders (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
                order_date  TEXT NOT NULL,
                status      TEXT NOT NULL CHECK(status IN
                    ('новый','в доставке','выполнен','отменён')),
                total       REAL NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS order_items (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                product_name TEXT NOT NULL,
                quantity     INTEGER NOT NULL DEFAULT 1,
                price        REAL NOT NULL DEFAULT 0
            );
        """)
        self._conn.commit()

    # ── Customers ──────────────────────────────────────────────────────────

    def add_customer(self, customer: Customer) -> int:
        cur = self._conn.execute(
            "INSERT INTO customers(name, phone, address) VALUES(?,?,?)",
            (customer.name, customer.phone, customer.address),
        )
        self._conn.commit()
        logger.debug("Добавлен клиент id=%d name=%s", cur.lastrowid, customer.name)
        return cur.lastrowid

    def get_customer(self, customer_id: int) -> Optional[Customer]:
        row = self._conn.execute(
            "SELECT * FROM customers WHERE id=?", (customer_id,)
        ).fetchone()
        return self._row_to_customer(row) if row else None

    def get_customers(self) -> List[Customer]:
        rows = self._conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
        return [self._row_to_customer(r) for r in rows]

    def update_customer(self, customer: Customer) -> None:
        self._conn.execute(
            "UPDATE customers SET name=?, phone=?, address=? WHERE id=?",
            (customer.name, customer.phone, customer.address, customer.id),
        )
        self._conn.commit()
        logger.debug("Обновлён клиент id=%d", customer.id)

    def delete_customer(self, customer_id: int) -> None:
        cnt = self._conn.execute(
            "SELECT COUNT(*) FROM orders WHERE customer_id=?", (customer_id,)
        ).fetchone()[0]
        if cnt:
            raise ValueError(
                f"Нельзя удалить клиента id={customer_id}: у него {cnt} заказ(ов)"
            )
        self._conn.execute("DELETE FROM customers WHERE id=?", (customer_id,))
        self._conn.commit()
        logger.debug("Удалён клиент id=%d", customer_id)

    @staticmethod
    def _row_to_customer(row) -> Customer:
        return Customer(
            id=row["id"],
            name=row["name"],
            phone=row["phone"] or "",
            address=row["address"] or "",
        )

    # ── Orders ─────────────────────────────────────────────────────────────

    def add_order(self, order: Order) -> int:
        cur = self._conn.execute(
            "INSERT INTO orders(customer_id, order_date, status, total) VALUES(?,?,?,?)",
            (order.customer_id, order.order_date, order.status, order.total),
        )
        order_id = cur.lastrowid
        self._insert_items(order_id, order.items)
        self._conn.commit()
        logger.debug("Добавлен заказ id=%d", order_id)
        return order_id

    def get_order(self, order_id: int) -> Optional[Order]:
        row = self._conn.execute(
            "SELECT * FROM orders WHERE id=?", (order_id,)
        ).fetchone()
        if not row:
            return None
        return self._row_to_order(row)

    def get_orders(
        self,
        status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> List[Order]:
        sql = "SELECT * FROM orders WHERE 1=1"
        params: list = []
        if status:
            sql += " AND status=?"
            params.append(status)
        if date_from:
            sql += " AND order_date>=?"
            params.append(date_from)
        if date_to:
            sql += " AND order_date<=?"
            params.append(date_to)
        sql += " ORDER BY order_date DESC"
        rows = self._conn.execute(sql, params).fetchall()
        return [self._row_to_order(r) for r in rows]

    def update_order(self, order: Order) -> None:
        self._conn.execute(
            "UPDATE orders SET customer_id=?, order_date=?, status=?, total=? WHERE id=?",
            (order.customer_id, order.order_date, order.status, order.total, order.id),
        )
        self._conn.execute("DELETE FROM order_items WHERE order_id=?", (order.id,))
        self._insert_items(order.id, order.items)
        self._conn.commit()
        logger.debug("Обновлён заказ id=%d", order.id)

    def delete_order(self, order_id: int) -> None:
        self._conn.execute("DELETE FROM orders WHERE id=?", (order_id,))
        self._conn.commit()
        logger.debug("Удалён заказ id=%d", order_id)

    def _insert_items(self, order_id: int, items: List[OrderItem]):
        for item in items:
            self._conn.execute(
                "INSERT INTO order_items(order_id, product_name, quantity, price) VALUES(?,?,?,?)",
                (order_id, item.product_name, item.quantity, item.price),
            )

    def _row_to_order(self, row) -> Order:
        items = self._conn.execute(
            "SELECT * FROM order_items WHERE order_id=?", (row["id"],)
        ).fetchall()
        return Order(
            id=row["id"],
            customer_id=row["customer_id"],
            order_date=row["order_date"],
            status=row["status"],
            total=row["total"],
            items=[
                OrderItem(
                    product_name=i["product_name"],
                    quantity=i["quantity"],
                    price=i["price"],
                )
                for i in items
            ],
        )

    # ── Reports ────────────────────────────────────────────────────────────

    def report_by_status(self) -> Dict[str, int]:
        rows = self._conn.execute(
            "SELECT status, COUNT(*) as cnt FROM orders GROUP BY status"
        ).fetchall()
        return {r["status"]: r["cnt"] for r in rows}

    def top_customers(self, n: int = 3) -> List[Tuple[Customer, float]]:
        rows = self._conn.execute(
            """
            SELECT c.id, c.name, c.phone, c.address, COALESCE(SUM(o.total), 0) AS total
            FROM customers c
            LEFT JOIN orders o ON o.customer_id = c.id
            GROUP BY c.id
            ORDER BY total DESC
            LIMIT ?
            """,
            (n,),
        ).fetchall()
        return [
            (
                Customer(
                    id=r["id"],
                    name=r["name"],
                    phone=r["phone"] or "",
                    address=r["address"] or "",
                ),
                r["total"],
            )
            for r in rows
        ]

    def revenue(self, period: str) -> float:
        today = date.today().isoformat()
        if period == "day":
            date_from = today
        elif period == "week":
            date_from = (date.today() - timedelta(days=6)).isoformat()
        elif period == "month":
            date_from = (date.today() - timedelta(days=29)).isoformat()
        else:
            raise ValueError(f"Неизвестный период: {period}. Допустимые: day, week, month")
        row = self._conn.execute(
            "SELECT COALESCE(SUM(total), 0) FROM orders WHERE order_date>=? AND order_date<=?",
            (date_from, today),
        ).fetchone()
        return float(row[0])

    def close(self) -> None:
        self._conn.close()
        logger.info("SQLite соединение закрыто")
