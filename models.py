from dataclasses import dataclass, field
from typing import List, Optional
from config import VALID_STATUSES


@dataclass
class OrderItem:
    product_name: str
    quantity: int
    price: float

    @property
    def subtotal(self) -> float:
        return self.quantity * self.price


@dataclass
class Customer:
    name: str
    phone: str = ""
    address: str = ""
    id: Optional[int] = None

    def validate(self):
        if not self.name or not self.name.strip():
            raise ValueError("Имя клиента не может быть пустым")


@dataclass
class Order:
    customer_id: int
    order_date: str
    status: str
    total: float
    items: List[OrderItem] = field(default_factory=list)
    id: Optional[int] = None

    def validate(self):
        if self.status not in VALID_STATUSES:
            raise ValueError(
                f"Недопустимый статус '{self.status}'. "
                f"Допустимые: {', '.join(VALID_STATUSES)}"
            )
        if not self.order_date:
            raise ValueError("Дата заказа не может быть пустой")
        if self.total < 0:
            raise ValueError("Сумма заказа не может быть отрицательной")

    def recalculate_total(self):
        self.total = sum(item.subtotal for item in self.items)
