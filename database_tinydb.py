import os
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple

from tinydb import TinyDB, Query
from tinydb.storages import JSONStorage
from tinydb.middlewares import CachingMiddleware

from models import Customer, Order, OrderItem
from database import Database
from logger_config import setup_logger

logger = setup_logger("database_tinydb")


class TinyDBDatabase(Database):
    def __init__(self, path: str):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._db = TinyDB(path, storage=CachingMiddleware(JSONStorage))
        self._customers = self._db.table("customers")
        self._orders = self._db.table("orders")
        logger.info("TinyDB подключена: %s", path)

    def _next_id(self, table) -> int:
        all_ids = [doc.get("id", 0) for doc in table.all()]
        return max(all_ids, default=0) + 1

    # ── Customers ──────────────────────────────────────────────────────────

    def add_customer(self, customer: Customer) -> int:
        new_id = self._next_id(self._customers)
        self._customers.insert({
            "id": new_id,
            "name": customer.name,
            "phone": customer.phone,
            "address": customer.address,
        })
        logger.debug("Добавлен клиент id=%d name=%s", new_id, customer.name)
        return new_id

    def get_customer(self, customer_id: int) -> Optional[Customer]:
        Q = Query()
        doc = self._customers.get(Q.id == customer_id)
        return self._doc_to_customer(doc) if doc else None

    def get_customers(self) -> List[Customer]:
        docs = sorted(self._customers.all(), key=lambda d: d["name"])
        return [self._doc_to_customer(d) for d in docs]

    def update_customer(self, customer: Customer) -> None:
        Q = Query()
        self._customers.update(
            {"name": customer.name, "phone": customer.phone, "address": customer.address},
            Q.id == customer.id,
        )
        logger.debug("Обновлён клиент id=%d", customer.id)

    def delete_customer(self, customer_id: int) -> None:
        Q = Query()
        cnt = len(self._orders.search(Q.customer_id == customer_id))
        if cnt:
            raise ValueError(
                f"Нельзя удалить клиента id={customer_id}: у него {cnt} заказ(ов)"
            )
        self._customers.remove(Q.id == customer_id)
        logger.debug("Удалён клиент id=%d", customer_id)

    @staticmethod
    def _doc_to_customer(doc) -> Customer:
        return Customer(
            id=doc["id"],
            name=doc["name"],
            phone=doc.get("phone", ""),
            address=doc.get("address", ""),
        )

    # ── Orders ─────────────────────────────────────────────────────────────

    def add_order(self, order: Order) -> int:
        new_id = self._next_id(self._orders)
        self._orders.insert({
            "id": new_id,
            "customer_id": order.customer_id,
            "order_date": order.order_date,
            "status": order.status,
            "total": order.total,
            "items": [
                {
                    "product_name": i.product_name,
                    "quantity": i.quantity,
                    "price": i.price,
                }
                for i in order.items
            ],
        })
        logger.debug("Добавлен заказ id=%d", new_id)
        return new_id

    def get_order(self, order_id: int) -> Optional[Order]:
        Q = Query()
        doc = self._orders.get(Q.id == order_id)
        return self._doc_to_order(doc) if doc else None

    def get_orders(
        self,
        status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> List[Order]:
        docs = self._orders.all()
        if status:
            docs = [d for d in docs if d["status"] == status]
        if date_from:
            docs = [d for d in docs if d["order_date"] >= date_from]
        if date_to:
            docs = [d for d in docs if d["order_date"] <= date_to]
        docs.sort(key=lambda d: d["order_date"], reverse=True)
        return [self._doc_to_order(d) for d in docs]

    def update_order(self, order: Order) -> None:
        Q = Query()
        self._orders.update(
            {
                "customer_id": order.customer_id,
                "order_date": order.order_date,
                "status": order.status,
                "total": order.total,
                "items": [
                    {
                        "product_name": i.product_name,
                        "quantity": i.quantity,
                        "price": i.price,
                    }
                    for i in order.items
                ],
            },
            Q.id == order.id,
        )
        logger.debug("Обновлён заказ id=%d", order.id)

    def delete_order(self, order_id: int) -> None:
        Q = Query()
        self._orders.remove(Q.id == order_id)
        logger.debug("Удалён заказ id=%d", order_id)

    @staticmethod
    def _doc_to_order(doc) -> Order:
        return Order(
            id=doc["id"],
            customer_id=doc["customer_id"],
            order_date=doc["order_date"],
            status=doc["status"],
            total=doc["total"],
            items=[
                OrderItem(
                    product_name=i["product_name"],
                    quantity=i["quantity"],
                    price=i["price"],
                )
                for i in doc.get("items", [])
            ],
        )

    # ── Reports ────────────────────────────────────────────────────────────

    def report_by_status(self) -> Dict[str, int]:
        result: Dict[str, int] = {}
        for doc in self._orders.all():
            s = doc["status"]
            result[s] = result.get(s, 0) + 1
        return result

    def top_customers(self, n: int = 3) -> List[Tuple[Customer, float]]:
        totals: Dict[int, float] = {}
        for doc in self._orders.all():
            cid = doc["customer_id"]
            totals[cid] = totals.get(cid, 0.0) + doc["total"]

        customers = self.get_customers()
        ranked = sorted(
            customers,
            key=lambda c: totals.get(c.id, 0.0),
            reverse=True,
        )
        return [(c, totals.get(c.id, 0.0)) for c in ranked[:n]]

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
        total = sum(
            doc["total"]
            for doc in self._orders.all()
            if date_from <= doc["order_date"] <= today
        )
        return float(total)

    def close(self) -> None:
        self._db.close()
        logger.info("TinyDB закрыта")
