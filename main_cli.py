#!/usr/bin/env python3
"""CLI-точка входа для системы учёта заказов."""
import argparse
import sys
import os

# Кириллица в Windows-консоли
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(__file__))

import config
from db_factory import get_db
from models import Customer, Order, OrderItem
from data_export import export_json, export_xml, import_json, import_xml
from logger_config import setup_logger

logger = setup_logger("cli")


def cmd_report(db, args):
    period = args.period
    print(f"\n=== Отчёт за период: {period} ===")

    by_status = db.report_by_status()
    print("\nЗаказы по статусам:")
    if not by_status:
        print("  нет данных")
    for status, cnt in by_status.items():
        print(f"  {status}: {cnt}")

    print("\nТоп-3 клиента по сумме заказов:")
    top = db.top_customers(3)
    if not top:
        print("  нет данных")
    for i, (customer, total) in enumerate(top, 1):
        print(f"  {i}. {customer.name} — {total:.2f} руб.")

    rev = db.revenue(period)
    labels = {"day": "день", "week": "неделю", "month": "месяц"}
    print(f"\nОбщая выручка за {labels.get(period, period)}: {rev:.2f} руб.")


def cmd_export(db, args):
    filepath = args.file
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".json":
        n = export_json(db, filepath)
    elif ext == ".xml":
        n = export_xml(db, filepath)
    else:
        print(f"Ошибка: неизвестное расширение '{ext}'. Используйте .json или .xml")
        sys.exit(1)
    print(f"Экспортировано {n} заказов → {filepath}")


def cmd_import(db, args):
    filepath = args.file
    if not os.path.exists(filepath):
        print(f"Ошибка: файл не найден: {filepath}")
        sys.exit(1)
    ext = os.path.splitext(filepath)[1].lower()
    try:
        if ext == ".json":
            n = import_json(db, filepath)
        elif ext == ".xml":
            n = import_xml(db, filepath)
        else:
            print(f"Ошибка: неизвестное расширение '{ext}'. Используйте .json или .xml")
            sys.exit(1)
    except ValueError as e:
        print(f"Ошибка валидации: {e}")
        sys.exit(1)
    print(f"Импортировано {n} заказов из {filepath}")


# ── Customers ──────────────────────────────────────────────────────────────

def cmd_customers_list(db, _args):
    customers = db.get_customers()
    if not customers:
        print("Клиентов нет.")
        return
    fmt = "{:<5} {:<25} {:<15} {}"
    print(fmt.format("ID", "Имя", "Телефон", "Адрес"))
    print("-" * 70)
    for c in customers:
        print(fmt.format(c.id, c.name, c.phone, c.address))


def cmd_customers_add(db, args):
    c = Customer(name=args.name, phone=args.phone or "", address=args.address or "")
    try:
        c.validate()
    except ValueError as e:
        print(f"Ошибка: {e}")
        sys.exit(1)
    cid = db.add_customer(c)
    print(f"Клиент добавлен, id={cid}")


def cmd_customers_edit(db, args):
    c = db.get_customer(args.id)
    if not c:
        print(f"Клиент id={args.id} не найден")
        sys.exit(1)
    if args.name:
        c.name = args.name
    if args.phone is not None:
        c.phone = args.phone
    if args.address is not None:
        c.address = args.address
    try:
        c.validate()
    except ValueError as e:
        print(f"Ошибка: {e}")
        sys.exit(1)
    db.update_customer(c)
    print(f"Клиент id={args.id} обновлён")


def cmd_customers_delete(db, args):
    try:
        db.delete_customer(args.id)
        print(f"Клиент id={args.id} удалён")
    except ValueError as e:
        print(f"Ошибка: {e}")
        sys.exit(1)


# ── Orders ─────────────────────────────────────────────────────────────────

def cmd_orders_list(db, args):
    orders = db.get_orders(
        status=args.status,
        date_from=args.date_from,
        date_to=args.date_to,
    )
    if not orders:
        print("Заказов не найдено.")
        return
    fmt = "{:<5} {:<8} {:<12} {:<14} {:>10}"
    print(fmt.format("ID", "Клиент", "Дата", "Статус", "Сумма"))
    print("-" * 55)
    for o in orders:
        print(fmt.format(o.id, o.customer_id, o.order_date, o.status, f"{o.total:.2f}"))


def cmd_orders_add(db, args):
    items: list = []
    print("Добавьте товары (пустая строка — конец ввода):")
    while True:
        name = input("  Название товара: ").strip()
        if not name:
            break
        try:
            qty = int(input("  Количество: "))
            price = float(input("  Цена за шт.: "))
        except ValueError:
            print("  Некорректное значение, попробуйте снова")
            continue
        items.append(OrderItem(product_name=name, quantity=qty, price=price))

    total = sum(i.subtotal for i in items)
    o = Order(
        customer_id=args.customer_id,
        order_date=args.date,
        status=args.status,
        total=total,
        items=items,
    )
    try:
        o.validate()
    except ValueError as e:
        print(f"Ошибка: {e}")
        sys.exit(1)
    oid = db.add_order(o)
    print(f"Заказ добавлен, id={oid}, сумма={total:.2f} руб.")


def cmd_orders_edit(db, args):
    o = db.get_order(args.id)
    if not o:
        print(f"Заказ id={args.id} не найден")
        sys.exit(1)
    if args.status:
        o.status = args.status
    if args.customer_id:
        o.customer_id = args.customer_id
    try:
        o.validate()
    except ValueError as e:
        print(f"Ошибка: {e}")
        sys.exit(1)
    db.update_order(o)
    print(f"Заказ id={args.id} обновлён")


def cmd_orders_delete(db, args):
    db.delete_order(args.id)
    print(f"Заказ id={args.id} удалён")


# ── Parser setup ───────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main_cli.py",
        description="Система учёта заказов «Быстрая доставка»",
    )
    parser.add_argument(
        "--db",
        choices=["sqlite", "tinydb"],
        default=None,
        help="Тип базы данных (переопределяет config.py)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # report
    p_report = sub.add_parser("report", help="Показать отчёт")
    p_report.add_argument(
        "--period",
        choices=["day", "week", "month"],
        default="month",
        help="Период выручки",
    )

    # export
    p_export = sub.add_parser("export", help="Экспортировать заказы")
    p_export.add_argument("--file", required=True, help="Путь к файлу (.json / .xml)")

    # import
    p_import = sub.add_parser("import", help="Импортировать заказы")
    p_import.add_argument("--file", required=True, help="Путь к файлу (.json / .xml)")

    # customers
    p_customers = sub.add_parser("customers", help="Управление клиентами")
    csub = p_customers.add_subparsers(dest="subcommand", required=True)

    csub.add_parser("list", help="Список клиентов")

    p_cadd = csub.add_parser("add", help="Добавить клиента")
    p_cadd.add_argument("--name", required=True)
    p_cadd.add_argument("--phone", default="")
    p_cadd.add_argument("--address", default="")

    p_cedit = csub.add_parser("edit", help="Редактировать клиента")
    p_cedit.add_argument("--id", type=int, required=True)
    p_cedit.add_argument("--name")
    p_cedit.add_argument("--phone")
    p_cedit.add_argument("--address")

    p_cdel = csub.add_parser("delete", help="Удалить клиента")
    p_cdel.add_argument("--id", type=int, required=True)

    # orders
    p_orders = sub.add_parser("orders", help="Управление заказами")
    osub = p_orders.add_subparsers(dest="subcommand", required=True)

    p_olist = osub.add_parser("list", help="Список заказов")
    p_olist.add_argument("--status")
    p_olist.add_argument("--date-from")
    p_olist.add_argument("--date-to")

    p_oadd = osub.add_parser("add", help="Добавить заказ")
    p_oadd.add_argument("--customer-id", type=int, required=True)
    p_oadd.add_argument("--date", required=True, help="Дата в формате YYYY-MM-DD")
    p_oadd.add_argument(
        "--status",
        choices=config.VALID_STATUSES,
        default="новый",
    )

    p_oedit = osub.add_parser("edit", help="Изменить заказ")
    p_oedit.add_argument("--id", type=int, required=True)
    p_oedit.add_argument("--status", choices=config.VALID_STATUSES)
    p_oedit.add_argument("--customer-id", type=int)

    p_odel = osub.add_parser("delete", help="Удалить заказ")
    p_odel.add_argument("--id", type=int, required=True)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.db:
        config.DB_TYPE = args.db

    db = get_db()
    try:
        if args.command == "report":
            cmd_report(db, args)
        elif args.command == "export":
            cmd_export(db, args)
        elif args.command == "import":
            cmd_import(db, args)
        elif args.command == "customers":
            handlers = {
                "list": cmd_customers_list,
                "add": cmd_customers_add,
                "edit": cmd_customers_edit,
                "delete": cmd_customers_delete,
            }
            handlers[args.subcommand](db, args)
        elif args.command == "orders":
            handlers = {
                "list": cmd_orders_list,
                "add": cmd_orders_add,
                "edit": cmd_orders_edit,
                "delete": cmd_orders_delete,
            }
            handlers[args.subcommand](db, args)
    finally:
        db.close()


if __name__ == "__main__":
    main()
