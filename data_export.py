"""
Экспорт / импорт заказов в XML и JSON
"""
import json
import os
import xml.etree.ElementTree as ET
from typing import List
from datetime import datetime

from models import Order, OrderItem
from logger_config import logger


# ─── JSON ─────────────────────────────────────────────────────────────────────

def export_json(orders: List[Order], filepath: str) -> str:
    os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)
    data = {
        "exported_at": datetime.now().isoformat(),
        "orders": [o.to_dict() for o in orders],
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    logger.info(f"Экспорт JSON: {len(orders)} заказов → {filepath}")
    return filepath


def import_json(filepath: str) -> List[Order]:
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    orders_data = data if isinstance(data, list) else data.get("orders", [])
    orders = []
    for i, od in enumerate(orders_data):
        try:
            order = Order.from_dict(od)
            order.validate()
            orders.append(order)
        except (KeyError, ValueError) as e:
            logger.warning(f"Пропускаем заказ #{i}: {e}")
    logger.info(f"Импорт JSON: загружено {len(orders)} заказов из {filepath}")
    return orders


# ─── XML ──────────────────────────────────────────────────────────────────────

def export_xml(orders: List[Order], filepath: str) -> str:
    os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)
    root = ET.Element("orders", exported_at=datetime.now().isoformat())
    for order in orders:
        o_el = ET.SubElement(root, "order",
                             id=str(order.id or ""),
                             customer_id=str(order.customer_id),
                             order_date=order.order_date,
                             status=order.status,
                             total=str(order.total))
        if order.customer_name:
            o_el.set("customer_name", order.customer_name)
        items_el = ET.SubElement(o_el, "items")
        for item in order.items:
            ET.SubElement(items_el, "item",
                          product_name=item.product_name,
                          quantity=str(item.quantity),
                          price=str(item.price))
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(filepath, encoding="utf-8", xml_declaration=True)
    logger.info(f"Экспорт XML: {len(orders)} заказов → {filepath}")
    return filepath


def import_xml(filepath: str) -> List[Order]:
    tree = ET.parse(filepath)
    root = tree.getroot()
    orders = []
    for i, o_el in enumerate(root.findall("order")):
        try:
            items = []
            items_el = o_el.find("items")
            if items_el is not None:
                for it in items_el.findall("item"):
                    items.append(OrderItem(
                        product_name=it.get("product_name", ""),
                        quantity=int(it.get("quantity", 1)),
                        price=float(it.get("price", 0)),
                    ))
            order = Order(
                id=int(o_el.get("id")) if o_el.get("id") else None,
                customer_id=int(o_el.get("customer_id")),
                customer_name=o_el.get("customer_name"),
                order_date=o_el.get("order_date"),
                status=o_el.get("status"),
                total=float(o_el.get("total", 0)),
                items=items,
            )
            order.validate()
            orders.append(order)
        except (ValueError, TypeError) as e:
            logger.warning(f"Пропускаем заказ #{i}: {e}")
    logger.info(f"Импорт XML: загружено {len(orders)} заказов из {filepath}")
    return orders


# ─── Универсальные функции ────────────────────────────────────────────────────

def export_orders(orders: List[Order], filepath: str, fmt: str = "json") -> str:
    fmt = fmt.lower()
    if fmt == "json":
        return export_json(orders, filepath)
    elif fmt == "xml":
        return export_xml(orders, filepath)
    else:
        raise ValueError(f"Неизвестный формат: {fmt}. Используйте 'json' или 'xml'.")


def import_orders(filepath: str) -> List[Order]:
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".json":
        return import_json(filepath)
    elif ext == ".xml":
        return import_xml(filepath)
    else:
        raise ValueError(f"Неизвестное расширение файла: {ext}. Используйте .json или .xml.")
