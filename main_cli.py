#!/usr/bin/env python3
"""
CLI-точка входа (argparse) для системы учёта заказов «Быстрая доставка»

Использование:
  python main_cli.py customers list
  python main_cli.py customers add --name "Иван" --phone "+7900" --address "Москва"
  python main_cli.py customers edit 1 --name "Новое имя"
  python main_cli.py customers delete 1

  python main_cli.py orders list [--status новый] [--from 2024-01-01] [--to 2024-12-31]
  python main_cli.py orders add --customer-id 1 --date 2024-06-01 --status новый
  python main_cli.py orders edit 1 --status выполнен
  python main_cli.py orders delete 1
  python main_cli.py orders show 1

  python main_cli.py report status
  python main_cli.py report top-customers
  python main_cli.py report revenue [--period day|week|month]

  python main_cli.py export --format json --output orders.json
  python main_cli.py export --format xml  --output orders.xml
  python main_cli.py import --file orders.json
"""

import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from database import Database
from models import Customer, Order, OrderItem
from data_export import export_orders, import_orders
from logger_config import logger


def get_db(args) -> Database:
    db_path = getattr(args, "db", None)
    if db_path:
        return Database(db_path)
    return Database()


# ─── Customers ────────────────────────────────────────────────────────────────

def cmd_customers(args, db: Database):
    if args.customers_cmd == "list":
        customers = db.get_all_customers()
        if not customers:
            print("Клиентов нет.")
            return
        print(f"{'ID':<5} {'Имя':<25} {'Телефон':<15} {'Адрес'}")
        print("-" * 70)
        for c in customers:
            print(f"{c.id:<5} {c.name:<25} {c.phone:<15} {c.address}")

    elif args.customers_cmd == "add":
        c = Customer(name=args.name, phone=args.phone or "", address=args.address or "")
        c = db.add_customer(c)
        print(f"✓ Добавлен клиент id={c.id}: {c.name}")

    elif args.customers_cmd == "edit":
        c = db.get_customer(args.id)
        if not c:
            print(f"Клиент id={args.id} не найден.")
            return
        if args.name:    c.name = args.name
        if args.phone:   c.phone = args.phone
        if args.address: c.address = args.address
        db.update_customer(c)
        print(f"✓ Клиент id={c.id} обновлён.")

    elif args.customers_cmd == "delete":
        try:
            db.delete_customer(args.id)
            print(f"✓ Клиент id={args.id} удалён.")
        except ValueError as e:
            print(f"✗ {e}")


# ─── Orders ───────────────────────────────────────────────────────────────────

def cmd_orders(args, db: Database):
    if args.orders_cmd == "list":
        orders = db.get_all_orders(
            status=args.status,
            date_from=getattr(args, "from", None) or getattr(args, "date_from", None),
            date_to=getattr(args, "to", None) or getattr(args, "date_to", None),
        )
        if not orders:
            print("Заказов нет.")
            return
        print(f"{'ID':<5} {'Дата':<12} {'Клиент':<20} {'Статус':<12} {'Сумма':>10}")
        print("-" * 65)
        for o in orders:
            print(f"{o.id:<5} {o.order_date:<12} {(o.customer_name or ''):<20} {o.status:<12} {o.total:>10.2f}")

    elif args.orders_cmd == "show":
        o = db.get_order(args.id)
        if not o:
            print(f"Заказ id={args.id} не найден.")
            return
        print(f"Заказ #{o.id}  Дата: {o.order_date}  Статус: {o.status}")
        print(f"Клиент: {o.customer_name} (id={o.customer_id})")
        if o.items:
            print(f"\n{'Товар':<25} {'Кол-во':>8} {'Цена':>10} {'Итого':>10}")
            print("-" * 55)
            for item in o.items:
                print(f"{item.product_name:<25} {item.quantity:>8} {item.price:>10.2f} {item.subtotal:>10.2f}")
        print(f"\nИТОГО: {o.total:.2f}")

    elif args.orders_cmd == "add":
        items = []
        if args.items:
            for raw in args.items:
                parts = raw.split(":")
                if len(parts) != 3:
                    print(f"✗ Неверный формат товара '{raw}'. Используйте 'Название:Кол-во:Цена'")
                    return
                items.append(OrderItem(
                    product_name=parts[0],
                    quantity=int(parts[1]),
                    price=float(parts[2]),
                ))
        order = Order(
            customer_id=args.customer_id,
            order_date=args.date,
            status=args.status,
            total=sum(i.subtotal for i in items),
            items=items,
        )
        order = db.add_order(order)
        print(f"✓ Добавлен заказ id={order.id}, сумма={order.total:.2f}")

    elif args.orders_cmd == "edit":
        o = db.get_order(args.id)
        if not o:
            print(f"Заказ id={args.id} не найден.")
            return
        if args.status:      o.status = args.status
        if args.date:        o.order_date = args.date
        if args.customer_id: o.customer_id = args.customer_id
        db.update_order(o)
        print(f"✓ Заказ id={o.id} обновлён.")

    elif args.orders_cmd == "delete":
        db.delete_order(args.id)
        print(f"✓ Заказ id={args.id} удалён.")


# ─── Reports ──────────────────────────────────────────────────────────────────

def cmd_report(args, db: Database):
    if args.report_cmd == "status":
        data = db.report_orders_by_status()
        print("Заказы по статусам:")
        for status, cnt in data.items():
            print(f"  {status:<15}: {cnt}")

    elif args.report_cmd == "top-customers":
        top = db.report_top_customers()
        if not top:
            print("Нет данных.")
            return
        print("Топ-3 клиента по сумме заказов:")
        for i, (name, rev) in enumerate(top, 1):
            print(f"  {i}. {name:<25} — {rev:.2f} руб.")

    elif args.report_cmd == "revenue":
        period = getattr(args, "period", "month") or "month"
        rev = db.report_revenue_for_period(period)
        labels = {"day": "день", "week": "неделю", "month": "месяц"}
        print(f"Выручка за {labels.get(period, period)}: {rev:.2f} руб.")


# ─── Export / Import ──────────────────────────────────────────────────────────

def cmd_export(args, db: Database):
    orders = db.get_all_orders()
    if not orders:
        print("Нет заказов для экспорта.")
        return
    path = export_orders(orders, args.output, fmt=args.format)
    print(f"✓ Экспортировано {len(orders)} заказов → {path}")


def cmd_import(args, db: Database):
    orders = import_orders(args.file)
    imported = 0
    for order in orders:
        # При импорте сбрасываем id — создаём новые записи
        order.id = None
        for item in order.items:
            item.id = None
            item.order_id = None
        try:
            db.add_order(order)
            imported += 1
        except Exception as e:
            logger.warning(f"Не удалось импортировать заказ: {e}")
    print(f"✓ Импортировано {imported} из {len(orders)} заказов.")


# ─── Main ─────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="delivery",
        description="Система учёта заказов «Быстрая доставка»",
    )
    parser.add_argument("--db", help="Путь к файлу БД (по умолчанию data/delivery.db)")
    sub = parser.add_subparsers(dest="command")

    # ── customers ──
    pc = sub.add_parser("customers", help="Управление клиентами")
    cs = pc.add_subparsers(dest="customers_cmd")
    cs.add_parser("list", help="Список клиентов")
    a = cs.add_parser("add", help="Добавить клиента")
    a.add_argument("--name", required=True)
    a.add_argument("--phone")
    a.add_argument("--address")
    e = cs.add_parser("edit", help="Редактировать клиента")
    e.add_argument("id", type=int)
    e.add_argument("--name")
    e.add_argument("--phone")
    e.add_argument("--address")
    d = cs.add_parser("delete", help="Удалить клиента")
    d.add_argument("id", type=int)

    # ── orders ──
    po = sub.add_parser("orders", help="Управление заказами")
    os_ = po.add_subparsers(dest="orders_cmd")
    ol = os_.add_parser("list", help="Список заказов")
    ol.add_argument("--status", choices=["новый","в доставке","выполнен","отменён"])
    ol.add_argument("--from", dest="date_from", metavar="DATE")
    ol.add_argument("--to",   dest="date_to",   metavar="DATE")
    sh = os_.add_parser("show", help="Детали заказа")
    sh.add_argument("id", type=int)
    oa = os_.add_parser("add", help="Добавить заказ")
    oa.add_argument("--customer-id", type=int, required=True)
    oa.add_argument("--date", required=True, help="YYYY-MM-DD")
    oa.add_argument("--status", default="новый",
                    choices=["новый","в доставке","выполнен","отменён"])
    oa.add_argument("--items", nargs="*", metavar="Название:Кол-во:Цена",
                    help="Товары в формате 'Название:Кол-во:Цена'")
    oe = os_.add_parser("edit", help="Редактировать заказ")
    oe.add_argument("id", type=int)
    oe.add_argument("--status", choices=["новый","в доставке","выполнен","отменён"])
    oe.add_argument("--date")
    oe.add_argument("--customer-id", type=int)
    od = os_.add_parser("delete", help="Удалить заказ")
    od.add_argument("id", type=int)

    # ── report ──
    pr = sub.add_parser("report", help="Отчёты")
    rs = pr.add_subparsers(dest="report_cmd")
    rs.add_parser("status",        help="Заказы по статусам")
    rs.add_parser("top-customers", help="Топ-3 клиента")
    rev = rs.add_parser("revenue", help="Выручка за период")
    rev.add_argument("--period", choices=["day","week","month"], default="month")

    # ── export ──
    pe = sub.add_parser("export", help="Экспорт заказов")
    pe.add_argument("--format", choices=["json","xml"], default="json")
    pe.add_argument("--output", default="orders.json")

    # ── import ──
    pi = sub.add_parser("import", help="Импорт заказов")
    pi.add_argument("--file", required=True)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    db = get_db(args)

    try:
        if args.command == "customers":
            cmd_customers(args, db)
        elif args.command == "orders":
            cmd_orders(args, db)
        elif args.command == "report":
            cmd_report(args, db)
        elif args.command == "export":
            cmd_export(args, db)
        elif args.command == "import":
            cmd_import(args, db)
    except Exception as e:
        logger.error(f"Ошибка: {e}")
        print(f"✗ Ошибка: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
