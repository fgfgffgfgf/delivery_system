"""
Работа с базой данных SQLite
"""
import sqlite3
import os
from typing import List, Optional, Tuple
from datetime import datetime, timedelta

from models import Customer, Order, OrderItem, VALID_STATUSES
from logger_config import logger

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "delivery.db")


class Database:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._persistent_conn: Optional[sqlite3.Connection] = None
        if db_path == ":memory:":
            # In-memory: используем одно постоянное соединение
            self._persistent_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._persistent_conn.row_factory = sqlite3.Row
            self._persistent_conn.execute("PRAGMA foreign_keys = ON")
        else:
            dir_part = os.path.dirname(db_path)
            if dir_part:
                os.makedirs(dir_part, exist_ok=True)
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        if self._persistent_conn is not None:
            return self._persistent_conn
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self):
        logger.info(f"Инициализация БД: {self.db_path}")
        conn = self._get_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS customers (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                name    TEXT NOT NULL,
                phone   TEXT,
                address TEXT
            );

            CREATE TABLE IF NOT EXISTS orders (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
                order_date  TEXT NOT NULL,
                status      TEXT NOT NULL CHECK(status IN ('новый','в доставке','выполнен','отменён')),
                total       REAL NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS order_items (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                product_name TEXT,
                quantity     INTEGER,
                price        REAL
            );
        """)
        if self._persistent_conn is None:
            conn.commit()
        logger.info("БД инициализирована")

    # ─── CUSTOMERS ────────────────────────────────────────────────────────────

    def add_customer(self, customer: Customer) -> Customer:
        customer.validate()
        conn = self._get_conn()
        cur = conn.execute(
            "INSERT INTO customers (name, phone, address) VALUES (?, ?, ?)",
            (customer.name, customer.phone, customer.address),
        )
        customer.id = cur.lastrowid
        if self._persistent_conn is None:
            conn.commit()
            conn.close()
        logger.info(f"Добавлен клиент id={customer.id} name={customer.name!r}")
        return customer

    def get_customer(self, customer_id: int) -> Optional[Customer]:
        conn = self._get_conn()
        row = conn.execute("SELECT * FROM customers WHERE id=?", (customer_id,)).fetchone()
        if self._persistent_conn is None:
            conn.close()
        return Customer(**dict(row)) if row else None

    def get_all_customers(self) -> List[Customer]:
        conn = self._get_conn()
        rows = conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
        if self._persistent_conn is None:
            conn.close()
        return [Customer(**dict(r)) for r in rows]

    def update_customer(self, customer: Customer) -> bool:
        customer.validate()
        conn = self._get_conn()
        cur = conn.execute(
            "UPDATE customers SET name=?, phone=?, address=? WHERE id=?",
            (customer.name, customer.phone, customer.address, customer.id),
        )
        if self._persistent_conn is None:
            conn.commit()
            conn.close()
        logger.info(f"Обновлён клиент id={customer.id}")
        return cur.rowcount > 0

    def delete_customer(self, customer_id: int) -> bool:
        conn = self._get_conn()
        count = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE customer_id=?", (customer_id,)
        ).fetchone()[0]
        if count > 0:
            if self._persistent_conn is None:
                conn.close()
            raise ValueError(f"Нельзя удалить клиента: у него есть {count} заказ(ов)")
        cur = conn.execute("DELETE FROM customers WHERE id=?", (customer_id,))
        if self._persistent_conn is None:
            conn.commit()
            conn.close()
        logger.info(f"Удалён клиент id={customer_id}")
        return cur.rowcount > 0

    # ─── ORDERS ───────────────────────────────────────────────────────────────

    def add_order(self, order: Order) -> Order:
        order.validate()
        conn = self._get_conn()
        cur = conn.execute(
            "INSERT INTO orders (customer_id, order_date, status, total) VALUES (?, ?, ?, ?)",
            (order.customer_id, order.order_date, order.status, order.total),
        )
        order.id = cur.lastrowid
        for item in order.items:
            item.order_id = order.id
            item.validate()
            ic = conn.execute(
                "INSERT INTO order_items (order_id, product_name, quantity, price) VALUES (?, ?, ?, ?)",
                (item.order_id, item.product_name, item.quantity, item.price),
            )
            item.id = ic.lastrowid
        if self._persistent_conn is None:
            conn.commit()
            conn.close()
        logger.info(f"Добавлен заказ id={order.id} customer_id={order.customer_id}")
        return order

    def get_order(self, order_id: int) -> Optional[Order]:
        conn = self._get_conn()
        row = conn.execute(
            """SELECT o.*, c.name as customer_name
               FROM orders o JOIN customers c ON o.customer_id=c.id
               WHERE o.id=?""",
            (order_id,),
        ).fetchone()
        if not row:
            if self._persistent_conn is None:
                conn.close()
            return None
        order = self._row_to_order(row)
        order.items = self._get_items(conn, order_id)
        if self._persistent_conn is None:
            conn.close()
        return order

    def get_all_orders(
        self,
        status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> List[Order]:
        query = """SELECT o.*, c.name as customer_name
                   FROM orders o JOIN customers c ON o.customer_id=c.id
                   WHERE 1=1"""
        params: list = []
        if status:
            query += " AND o.status=?"
            params.append(status)
        if date_from:
            query += " AND o.order_date >= ?"
            params.append(date_from)
        if date_to:
            query += " AND o.order_date <= ?"
            params.append(date_to)
        query += " ORDER BY o.order_date DESC, o.id DESC"

        conn = self._get_conn()
        rows = conn.execute(query, params).fetchall()
        orders = []
        for row in rows:
            order = self._row_to_order(row)
            order.items = self._get_items(conn, order.id)
            orders.append(order)
        if self._persistent_conn is None:
            conn.close()
        return orders

    def update_order(self, order: Order) -> bool:
        order.validate()
        conn = self._get_conn()
        cur = conn.execute(
            "UPDATE orders SET customer_id=?, order_date=?, status=?, total=? WHERE id=?",
            (order.customer_id, order.order_date, order.status, order.total, order.id),
        )
        conn.execute("DELETE FROM order_items WHERE order_id=?", (order.id,))
        for item in order.items:
            item.order_id = order.id
            item.validate()
            ic = conn.execute(
                "INSERT INTO order_items (order_id, product_name, quantity, price) VALUES (?, ?, ?, ?)",
                (item.order_id, item.product_name, item.quantity, item.price),
            )
            item.id = ic.lastrowid
        if self._persistent_conn is None:
            conn.commit()
            conn.close()
        logger.info(f"Обновлён заказ id={order.id}")
        return cur.rowcount > 0

    def delete_order(self, order_id: int) -> bool:
        conn = self._get_conn()
        cur = conn.execute("DELETE FROM orders WHERE id=?", (order_id,))
        if self._persistent_conn is None:
            conn.commit()
            conn.close()
        logger.info(f"Удалён заказ id={order_id}")
        return cur.rowcount > 0

    # ─── REPORTS ──────────────────────────────────────────────────────────────

    def report_orders_by_status(self) -> dict:
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT status, COUNT(*) as cnt FROM orders GROUP BY status"
        ).fetchall()
        if self._persistent_conn is None:
            conn.close()
        result = {s: 0 for s in VALID_STATUSES}
        for row in rows:
            result[row["status"]] = row["cnt"]
        return result

    def report_top_customers(self, limit: int = 3) -> List[Tuple[str, float]]:
        conn = self._get_conn()
        rows = conn.execute(
            """SELECT c.name, SUM(o.total) as revenue
               FROM orders o JOIN customers c ON o.customer_id=c.id
               GROUP BY o.customer_id
               ORDER BY revenue DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
        if self._persistent_conn is None:
            conn.close()
        return [(r["name"], r["revenue"]) for r in rows]

    def report_revenue_for_period(self, period: str = "month") -> float:
        today = datetime.today()
        if period == "day":
            date_from = today.strftime("%Y-%m-%d")
        elif period == "week":
            date_from = (today - timedelta(days=7)).strftime("%Y-%m-%d")
        else:
            date_from = (today - timedelta(days=30)).strftime("%Y-%m-%d")

        conn = self._get_conn()
        row = conn.execute(
            "SELECT COALESCE(SUM(total), 0) as rev FROM orders WHERE order_date >= ?",
            (date_from,),
        ).fetchone()
        if self._persistent_conn is None:
            conn.close()
        return float(row["rev"])

    # ─── HELPERS ──────────────────────────────────────────────────────────────

    @staticmethod
    def _row_to_order(row: sqlite3.Row) -> Order:
        d = dict(row)
        return Order(
            id=d["id"],
            customer_id=d["customer_id"],
            customer_name=d.get("customer_name"),
            order_date=d["order_date"],
            status=d["status"],
            total=d["total"],
        )

    @staticmethod
    def _get_items(conn: sqlite3.Connection, order_id: int) -> List[OrderItem]:
        rows = conn.execute(
            "SELECT * FROM order_items WHERE order_id=?", (order_id,)
        ).fetchall()
        return [OrderItem(**dict(r)) for r in rows]
