"""
Модели данных: Customer, Order, OrderItem
"""
from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime


VALID_STATUSES = ('новый', 'в доставке', 'выполнен', 'отменён')


@dataclass
class OrderItem:
    product_name: str
    quantity: int
    price: float
    id: Optional[int] = None
    order_id: Optional[int] = None

    def validate(self):
        if not self.product_name or not self.product_name.strip():
            raise ValueError("Название товара не может быть пустым")
        if self.quantity <= 0:
            raise ValueError("Количество должно быть больше 0")
        if self.price < 0:
            raise ValueError("Цена не может быть отрицательной")

    @property
    def subtotal(self) -> float:
        return self.quantity * self.price

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "order_id": self.order_id,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "price": self.price,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "OrderItem":
        return cls(
            id=data.get("id"),
            order_id=data.get("order_id"),
            product_name=data["product_name"],
            quantity=int(data["quantity"]),
            price=float(data["price"]),
        )


@dataclass
class Customer:
    name: str
    phone: str = ""
    address: str = ""
    id: Optional[int] = None

    def validate(self):
        if not self.name or not self.name.strip():
            raise ValueError("Имя клиента не может быть пустым")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "phone": self.phone,
            "address": self.address,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Customer":
        return cls(
            id=data.get("id"),
            name=data["name"],
            phone=data.get("phone", ""),
            address=data.get("address", ""),
        )

    def __str__(self) -> str:
        return f"{self.name} ({self.phone})"


@dataclass
class Order:
    customer_id: int
    order_date: str
    status: str
    total: float
    id: Optional[int] = None
    items: List[OrderItem] = field(default_factory=list)
    customer_name: Optional[str] = None

    def validate(self):
        if self.status not in VALID_STATUSES:
            raise ValueError(f"Недопустимый статус: {self.status}. Допустимые: {VALID_STATUSES}")
        if self.total < 0:
            raise ValueError("Итоговая сумма не может быть отрицательной")
        try:
            datetime.strptime(self.order_date, "%Y-%m-%d")
        except ValueError:
            raise ValueError("Дата должна быть в формате YYYY-MM-DD")

    def recalculate_total(self):
        self.total = sum(item.subtotal for item in self.items)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "customer_name": self.customer_name,
            "order_date": self.order_date,
            "status": self.status,
            "total": self.total,
            "items": [item.to_dict() for item in self.items],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Order":
        items = [OrderItem.from_dict(i) for i in data.get("items", [])]
        return cls(
            id=data.get("id"),
            customer_id=int(data["customer_id"]),
            customer_name=data.get("customer_name"),
            order_date=data["order_date"],
            status=data["status"],
            total=float(data["total"]),
            items=items,
        )
