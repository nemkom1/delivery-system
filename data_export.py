import json
import xml.etree.ElementTree as ET
from typing import List

from models import Customer, Order, OrderItem
from database import Database
from logger_config import setup_logger

logger = setup_logger("data_export")

VALID_STATUSES = ("новый", "в доставке", "выполнен", "отменён")


# ── JSON ───────────────────────────────────────────────────────────────────

def export_json(db: Database, filepath: str) -> int:
    orders = db.get_orders()
    customers = {c.id: c for c in db.get_customers()}
    payload = []
    for o in orders:
        c = customers.get(o.customer_id)
        payload.append({
            "id": o.id,
            "customer_id": o.customer_id,
            "customer_name": c.name if c else "",
            "order_date": o.order_date,
            "status": o.status,
            "total": o.total,
            "items": [
                {
                    "product_name": i.product_name,
                    "quantity": i.quantity,
                    "price": i.price,
                }
                for i in o.items
            ],
        })
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    logger.info("Экспортировано %d заказов в JSON: %s", len(payload), filepath)
    return len(payload)


def import_json(db: Database, filepath: str) -> int:
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("Корневой элемент JSON должен быть массивом")
    count = 0
    for idx, raw in enumerate(data):
        order = _validate_order_dict(raw, idx)
        db.add_order(order)
        count += 1
    logger.info("Импортировано %d заказов из JSON: %s", count, filepath)
    return count


# ── XML ────────────────────────────────────────────────────────────────────

def export_xml(db: Database, filepath: str) -> int:
    orders = db.get_orders()
    customers = {c.id: c for c in db.get_customers()}
    root = ET.Element("orders")
    for o in orders:
        c = customers.get(o.customer_id)
        o_el = ET.SubElement(root, "order")
        ET.SubElement(o_el, "id").text = str(o.id)
        ET.SubElement(o_el, "customer_id").text = str(o.customer_id)
        ET.SubElement(o_el, "customer_name").text = c.name if c else ""
        ET.SubElement(o_el, "order_date").text = o.order_date
        ET.SubElement(o_el, "status").text = o.status
        ET.SubElement(o_el, "total").text = str(o.total)
        items_el = ET.SubElement(o_el, "items")
        for i in o.items:
            i_el = ET.SubElement(items_el, "item")
            ET.SubElement(i_el, "product_name").text = i.product_name
            ET.SubElement(i_el, "quantity").text = str(i.quantity)
            ET.SubElement(i_el, "price").text = str(i.price)
    _indent_xml(root)
    tree = ET.ElementTree(root)
    tree.write(filepath, encoding="utf-8", xml_declaration=True)
    logger.info("Экспортировано %d заказов в XML: %s", len(orders), filepath)
    return len(orders)


def import_xml(db: Database, filepath: str) -> int:
    tree = ET.parse(filepath)
    root = tree.getroot()
    if root.tag != "orders":
        raise ValueError(f"Корневой тег XML должен быть <orders>, найдено <{root.tag}>")
    count = 0
    for idx, o_el in enumerate(root.findall("order")):
        raw = _xml_order_to_dict(o_el, idx)
        order = _validate_order_dict(raw, idx)
        db.add_order(order)
        count += 1
    logger.info("Импортировано %d заказов из XML: %s", count, filepath)
    return count


# ── Helpers ────────────────────────────────────────────────────────────────

def _validate_order_dict(raw: dict, idx: int) -> Order:
    required = ("customer_id", "order_date", "status", "total")
    for field in required:
        if field not in raw:
            raise ValueError(f"Заказ #{idx}: отсутствует поле '{field}'")
    try:
        customer_id = int(raw["customer_id"])
    except (ValueError, TypeError):
        raise ValueError(f"Заказ #{idx}: customer_id должен быть целым числом")
    status = str(raw["status"])
    if status not in VALID_STATUSES:
        raise ValueError(
            f"Заказ #{idx}: недопустимый статус '{status}'. "
            f"Допустимые: {', '.join(VALID_STATUSES)}"
        )
    try:
        total = float(raw["total"])
    except (ValueError, TypeError):
        raise ValueError(f"Заказ #{idx}: total должен быть числом")
    items: List[OrderItem] = []
    for j, i_raw in enumerate(raw.get("items", [])):
        try:
            items.append(
                OrderItem(
                    product_name=str(i_raw["product_name"]),
                    quantity=int(i_raw["quantity"]),
                    price=float(i_raw["price"]),
                )
            )
        except (KeyError, ValueError, TypeError) as e:
            raise ValueError(f"Заказ #{idx}, товар #{j}: {e}")
    return Order(
        customer_id=customer_id,
        order_date=str(raw["order_date"]),
        status=status,
        total=total,
        items=items,
    )


def _xml_order_to_dict(o_el: ET.Element, idx: int) -> dict:
    def txt(tag):
        el = o_el.find(tag)
        if el is None:
            raise ValueError(f"Заказ #{idx}: отсутствует тег <{tag}>")
        return el.text or ""
    items = []
    for i_el in o_el.findall("items/item"):
        items.append({
            "product_name": (i_el.findtext("product_name") or ""),
            "quantity": (i_el.findtext("quantity") or "0"),
            "price": (i_el.findtext("price") or "0"),
        })
    return {
        "customer_id": txt("customer_id"),
        "order_date": txt("order_date"),
        "status": txt("status"),
        "total": txt("total"),
        "items": items,
    }


def _indent_xml(elem: ET.Element, level: int = 0):
    indent = "\n" + "  " * level
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = indent + "  "
        if not elem.tail or not elem.tail.strip():
            elem.tail = indent
        for child in elem:
            _indent_xml(child, level + 1)
        if not child.tail or not child.tail.strip():
            child.tail = indent
    else:
        if level and (not elem.tail or not elem.tail.strip()):
            elem.tail = indent
