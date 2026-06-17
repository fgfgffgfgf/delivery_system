#!/usr/bin/env python3
"""
GUI-точка входа (Tkinter) для системы «Быстрая доставка»
"""
import sys
import os
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

from database import Database
from models import Customer, Order, OrderItem, VALID_STATUSES
from data_export import export_orders, import_orders
from logger_config import logger

# ─── Палитра цветов ───────────────────────────────────────────────────────────
BG       = "#f5f7fa"
SIDEBAR  = "#2d3e50"
ACCENT   = "#3498db"
ACCENT2  = "#2ecc71"
DANGER   = "#e74c3c"
TEXT_L   = "#ffffff"
TEXT_D   = "#2c3e50"
ROW_ODD  = "#ffffff"
ROW_EVEN = "#eaf1fb"


def _center(win, w=900, h=600):
    win.update_idletasks()
    x = (win.winfo_screenwidth()  - w) // 2
    y = (win.winfo_screenheight() - h) // 2
    win.geometry(f"{w}x{h}+{x}+{y}")


# ─── Диалог: Клиент ───────────────────────────────────────────────────────────

class CustomerDialog(tk.Toplevel):
    def __init__(self, parent, db: Database, customer: Customer = None):
        super().__init__(parent)
        self.db = db
        self.customer = customer
        self.result = None
        title = "Редактировать клиента" if customer else "Добавить клиента"
        self.title(title)
        self.resizable(False, False)
        self.grab_set()
        self._build()
        _center(self, 380, 240)

    def _build(self):
        pad = dict(padx=12, pady=6)
        tk.Label(self, text="Имя *").grid(row=0, column=0, sticky="e", **pad)
        self.e_name = ttk.Entry(self, width=30)
        self.e_name.grid(row=0, column=1, **pad)

        tk.Label(self, text="Телефон").grid(row=1, column=0, sticky="e", **pad)
        self.e_phone = ttk.Entry(self, width=30)
        self.e_phone.grid(row=1, column=1, **pad)

        tk.Label(self, text="Адрес").grid(row=2, column=0, sticky="e", **pad)
        self.e_addr = ttk.Entry(self, width=30)
        self.e_addr.grid(row=2, column=1, **pad)

        if self.customer:
            self.e_name.insert(0, self.customer.name)
            self.e_phone.insert(0, self.customer.phone)
            self.e_addr.insert(0, self.customer.address)

        btn_frame = tk.Frame(self)
        btn_frame.grid(row=3, column=0, columnspan=2, pady=10)
        ttk.Button(btn_frame, text="Сохранить", command=self._save).pack(side="left", padx=6)
        ttk.Button(btn_frame, text="Отмена", command=self.destroy).pack(side="left", padx=6)

    def _save(self):
        name  = self.e_name.get().strip()
        phone = self.e_phone.get().strip()
        addr  = self.e_addr.get().strip()
        if not name:
            messagebox.showwarning("Ошибка", "Имя не может быть пустым", parent=self)
            return
        try:
            if self.customer:
                self.customer.name = name
                self.customer.phone = phone
                self.customer.address = addr
                self.db.update_customer(self.customer)
                self.result = self.customer
            else:
                c = Customer(name=name, phone=phone, address=addr)
                self.result = self.db.add_customer(c)
            self.destroy()
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self)


# ─── Диалог: Товары в заказе ──────────────────────────────────────────────────

class ItemsDialog(tk.Toplevel):
    def __init__(self, parent, items=None):
        super().__init__(parent)
        self.title("Товары заказа")
        self.items = list(items or [])
        self.result = None
        self.grab_set()
        self.resizable(True, True)
        self._build()
        _center(self, 520, 380)

    def _build(self):
        cols = ("product_name", "quantity", "price", "subtotal")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=10)
        heads = {"product_name": "Товар", "quantity": "Кол-во", "price": "Цена", "subtotal": "Итого"}
        widths = {"product_name": 200, "quantity": 70, "price": 90, "subtotal": 90}
        for c in cols:
            self.tree.heading(c, text=heads[c])
            self.tree.column(c, width=widths[c])
        self.tree.pack(fill="both", expand=True, padx=8, pady=8)

        for item in self.items:
            self.tree.insert("", "end", values=(
                item.product_name, item.quantity,
                f"{item.price:.2f}", f"{item.subtotal:.2f}"
            ))

        add_frame = tk.LabelFrame(self, text="Добавить товар", padx=8, pady=4)
        add_frame.pack(fill="x", padx=8, pady=4)
        tk.Label(add_frame, text="Название").grid(row=0, column=0)
        self.e_name = ttk.Entry(add_frame, width=20)
        self.e_name.grid(row=0, column=1, padx=4)
        tk.Label(add_frame, text="Кол-во").grid(row=0, column=2)
        self.e_qty = ttk.Entry(add_frame, width=6)
        self.e_qty.grid(row=0, column=3, padx=4)
        tk.Label(add_frame, text="Цена").grid(row=0, column=4)
        self.e_price = ttk.Entry(add_frame, width=8)
        self.e_price.grid(row=0, column=5, padx=4)
        ttk.Button(add_frame, text="＋", command=self._add_item).grid(row=0, column=6, padx=4)

        btn_f = tk.Frame(self)
        btn_f.pack(pady=6)
        ttk.Button(btn_f, text="Удалить выбранный", command=self._del_item).pack(side="left", padx=4)
        ttk.Button(btn_f, text="Сохранить", command=self._save).pack(side="left", padx=4)
        ttk.Button(btn_f, text="Отмена", command=self.destroy).pack(side="left", padx=4)

    def _add_item(self):
        name = self.e_name.get().strip()
        try:
            qty   = int(self.e_qty.get())
            price = float(self.e_price.get())
        except ValueError:
            messagebox.showwarning("Ошибка", "Кол-во и цена должны быть числами", parent=self)
            return
        if not name or qty <= 0 or price < 0:
            messagebox.showwarning("Ошибка", "Проверьте данные товара", parent=self)
            return
        item = OrderItem(product_name=name, quantity=qty, price=price)
        self.items.append(item)
        self.tree.insert("", "end", values=(name, qty, f"{price:.2f}", f"{item.subtotal:.2f}"))
        for e in (self.e_name, self.e_qty, self.e_price):
            e.delete(0, "end")

    def _del_item(self):
        sel = self.tree.selection()
        if not sel:
            return
        idx = self.tree.index(sel[0])
        self.tree.delete(sel[0])
        self.items.pop(idx)

    def _save(self):
        self.result = self.items
        self.destroy()


# ─── Диалог: Заказ ────────────────────────────────────────────────────────────

class OrderDialog(tk.Toplevel):
    def __init__(self, parent, db: Database, order: Order = None):
        super().__init__(parent)
        self.db = db
        self.order = order
        self.result = None
        self._items = list(order.items) if order else []
        self.title("Редактировать заказ" if order else "Добавить заказ")
        self.resizable(False, False)
        self.grab_set()
        self._build()
        _center(self, 440, 320)

    def _build(self):
        pad = dict(padx=12, pady=6)
        customers = self.db.get_all_customers()
        self._cust_map = {str(c): c.id for c in customers}
        cust_names = [str(c) for c in customers]

        tk.Label(self, text="Клиент *").grid(row=0, column=0, sticky="e", **pad)
        self.cust_var = tk.StringVar()
        self.cust_cb  = ttk.Combobox(self, textvariable=self.cust_var, values=cust_names, width=28, state="readonly")
        self.cust_cb.grid(row=0, column=1, **pad)

        tk.Label(self, text="Дата *").grid(row=1, column=0, sticky="e", **pad)
        self.e_date = ttk.Entry(self, width=30)
        self.e_date.insert(0, datetime.today().strftime("%Y-%m-%d"))
        self.e_date.grid(row=1, column=1, **pad)

        tk.Label(self, text="Статус *").grid(row=2, column=0, sticky="e", **pad)
        self.status_var = tk.StringVar(value="новый")
        ttk.Combobox(self, textvariable=self.status_var,
                     values=list(VALID_STATUSES), width=28, state="readonly"
                     ).grid(row=2, column=1, **pad)

        self.items_btn = ttk.Button(self, text=f"Товары ({len(self._items)})", command=self._open_items)
        self.items_btn.grid(row=3, column=0, columnspan=2, pady=6)

        if self.order:
            # Ищем клиента в списке
            for name, cid in self._cust_map.items():
                if cid == self.order.customer_id:
                    self.cust_var.set(name)
                    break
            self.e_date.delete(0, "end")
            self.e_date.insert(0, self.order.order_date)
            self.status_var.set(self.order.status)

        btn_f = tk.Frame(self)
        btn_f.grid(row=4, column=0, columnspan=2, pady=10)
        ttk.Button(btn_f, text="Сохранить", command=self._save).pack(side="left", padx=6)
        ttk.Button(btn_f, text="Отмена", command=self.destroy).pack(side="left", padx=6)

    def _open_items(self):
        dlg = ItemsDialog(self, self._items)
        self.wait_window(dlg)
        if dlg.result is not None:
            self._items = dlg.result
        self.items_btn.config(text=f"Товары ({len(self._items)})")

    def _save(self):
        cust_name = self.cust_var.get()
        date      = self.e_date.get().strip()
        status    = self.status_var.get()

        if not cust_name:
            messagebox.showwarning("Ошибка", "Выберите клиента", parent=self)
            return
        customer_id = self._cust_map.get(cust_name)
        if not customer_id:
            messagebox.showwarning("Ошибка", "Клиент не найден", parent=self)
            return

        total = sum(i.subtotal for i in self._items)
        try:
            if self.order:
                self.order.customer_id = customer_id
                self.order.order_date  = date
                self.order.status      = status
                self.order.total       = total
                self.order.items       = self._items
                self.order.validate()
                self.db.update_order(self.order)
                self.result = self.order
            else:
                order = Order(
                    customer_id=customer_id,
                    order_date=date,
                    status=status,
                    total=total,
                    items=self._items,
                )
                order.validate()
                self.result = self.db.add_order(order)
            self.destroy()
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self)


# ─── Окно отчёта ──────────────────────────────────────────────────────────────

class ReportWindow(tk.Toplevel):
    def __init__(self, parent, db: Database):
        super().__init__(parent)
        self.title("Отчёт")
        self.db = db
        self.resizable(True, True)
        self._build()
        _center(self, 500, 420)

    def _build(self):
        text = tk.Text(self, font=("Consolas", 11), bg="#f8f8f8", padx=10, pady=10)
        text.pack(fill="both", expand=True, padx=8, pady=8)

        lines = []
        lines.append("═" * 44)
        lines.append("   ОТЧЁТ «БЫСТРАЯ ДОСТАВКА»")
        lines.append("═" * 44)
        lines.append("")

        # По статусам
        lines.append("▶ ЗАКАЗЫ ПО СТАТУСАМ:")
        by_status = self.db.report_orders_by_status()
        for st, cnt in by_status.items():
            lines.append(f"   {st:<16} : {cnt}")
        lines.append("")

        # Топ-3 клиента
        lines.append("▶ ТОП-3 КЛИЕНТА ПО СУММЕ:")
        top = self.db.report_top_customers()
        if top:
            for i, (name, rev) in enumerate(top, 1):
                lines.append(f"   {i}. {name:<20} {rev:>10.2f} руб.")
        else:
            lines.append("   Нет данных")
        lines.append("")

        # Выручка
        lines.append("▶ ВЫРУЧКА:")
        for period, label in [("day","за сегодня"), ("week","за неделю"), ("month","за месяц")]:
            rev = self.db.report_revenue_for_period(period)
            lines.append(f"   {label:<18} : {rev:>12.2f} руб.")
        lines.append("")
        lines.append("═" * 44)

        text.insert("end", "\n".join(lines))
        text.config(state="disabled")
        ttk.Button(self, text="Закрыть", command=self.destroy).pack(pady=6)


# ─── Главное окно ─────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.title("Быстрая доставка — Учёт заказов")
        self.configure(bg=BG)
        _center(self, 1050, 620)
        self._setup_styles()
        self._build_ui()
        self._load_orders()

    def _setup_styles(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("Treeview",
                      background=ROW_ODD, fieldbackground=ROW_ODD,
                      foreground=TEXT_D, rowheight=26, font=("Segoe UI", 10))
        st.configure("Treeview.Heading",
                      background=SIDEBAR, foreground=TEXT_L,
                      font=("Segoe UI", 10, "bold"), relief="flat")
        st.map("Treeview", background=[("selected", ACCENT)])
        st.configure("TButton", font=("Segoe UI", 10))
        st.configure("Accent.TButton",
                      background=ACCENT, foreground=TEXT_L, font=("Segoe UI", 10, "bold"))
        st.configure("Danger.TButton",
                      background=DANGER, foreground=TEXT_L)
        st.configure("TCombobox", fieldbackground="white")

    def _build_ui(self):
        # ── Верхняя панель ──
        top = tk.Frame(self, bg=SIDEBAR, height=54)
        top.pack(fill="x")
        tk.Label(top, text="🚚  Быстрая доставка", font=("Segoe UI", 14, "bold"),
                 bg=SIDEBAR, fg=TEXT_L).pack(side="left", padx=16, pady=12)

        # ── Фильтры ──
        flt = tk.Frame(self, bg=BG, pady=6)
        flt.pack(fill="x", padx=12)
        tk.Label(flt, text="Статус:", bg=BG, font=("Segoe UI", 10)).pack(side="left")
        self.filter_var = tk.StringVar(value="Все")
        opts = ["Все"] + list(VALID_STATUSES)
        ttk.Combobox(flt, textvariable=self.filter_var, values=opts, width=14, state="readonly"
                     ).pack(side="left", padx=6)
        ttk.Button(flt, text="Применить", command=self._load_orders).pack(side="left", padx=4)
        ttk.Button(flt, text="Сбросить", command=self._reset_filter).pack(side="left", padx=2)

        # ── Treeview заказов ──
        cols = ("id","date","customer","status","total","items_count")
        frame_tree = tk.Frame(self, bg=BG)
        frame_tree.pack(fill="both", expand=True, padx=12, pady=4)
        self.tree = ttk.Treeview(frame_tree, columns=cols, show="headings", selectmode="browse")
        heads = {"id":"#","date":"Дата","customer":"Клиент","status":"Статус",
                 "total":"Сумма","items_count":"Товаров"}
        widths = {"id":40,"date":100,"customer":200,"status":110,"total":100,"items_count":70}
        for c in cols:
            self.tree.heading(c, text=heads[c])
            self.tree.column(c, width=widths[c], anchor="center" if c not in ("customer",) else "w")
        self.tree.tag_configure("odd",  background=ROW_ODD)
        self.tree.tag_configure("even", background=ROW_EVEN)
        sb = ttk.Scrollbar(frame_tree, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self._edit_order())

        # ── Нижняя панель кнопок ──
        bot = tk.Frame(self, bg=BG, pady=8)
        bot.pack(fill="x", padx=12)
        buttons = [
            ("➕ Добавить заказ",   self._add_order,    "Accent.TButton"),
            ("✏️ Редактировать",    self._edit_order,   "TButton"),
            ("🗑️ Удалить",         self._delete_order, "Danger.TButton"),
            ("👥 Клиенты",         self._open_customers,"TButton"),
            ("📊 Показать отчёт",  self._show_report,  "TButton"),
            ("⬆️ Экспорт",        self._export,       "TButton"),
            ("⬇️ Импорт",         self._import,       "TButton"),
        ]
        for txt, cmd, style in buttons:
            ttk.Button(bot, text=txt, command=cmd, style=style).pack(side="left", padx=4)

        # ── Строка статуса ──
        self.status_bar = tk.Label(self, text="", bg=SIDEBAR, fg=TEXT_L,
                                   font=("Segoe UI", 9), anchor="w")
        self.status_bar.pack(fill="x")

    def _set_status(self, msg):
        self.status_bar.config(text=f"  {msg}")

    def _load_orders(self):
        status = self.filter_var.get()
        if status == "Все":
            status = None
        orders = self.db.get_all_orders(status=status)
        self.tree.delete(*self.tree.get_children())
        for i, o in enumerate(orders):
            tag = "odd" if i % 2 == 0 else "even"
            self.tree.insert("", "end", iid=str(o.id), values=(
                o.id, o.order_date, o.customer_name or "",
                o.status, f"{o.total:.2f}", len(o.items)
            ), tags=(tag,))
        self._set_status(f"Загружено заказов: {len(orders)}")

    def _reset_filter(self):
        self.filter_var.set("Все")
        self._load_orders()

    def _selected_order_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Выберите заказ", "Выберите заказ в списке")
            return None
        return int(sel[0])

    def _add_order(self):
        dlg = OrderDialog(self, self.db)
        self.wait_window(dlg)
        if dlg.result:
            self._load_orders()
            self._set_status(f"Заказ id={dlg.result.id} добавлен")

    def _edit_order(self):
        oid = self._selected_order_id()
        if oid is None:
            return
        order = self.db.get_order(oid)
        if not order:
            return
        dlg = OrderDialog(self, self.db, order)
        self.wait_window(dlg)
        if dlg.result:
            self._load_orders()
            self._set_status(f"Заказ id={oid} обновлён")

    def _delete_order(self):
        oid = self._selected_order_id()
        if oid is None:
            return
        if messagebox.askyesno("Подтверждение", f"Удалить заказ #{oid}?"):
            self.db.delete_order(oid)
            self._load_orders()
            self._set_status(f"Заказ id={oid} удалён")

    def _open_customers(self):
        win = tk.Toplevel(self)
        win.title("Клиенты")
        win.grab_set()
        _center(win, 620, 400)

        cols = ("id","name","phone","address")
        tree = ttk.Treeview(win, columns=cols, show="headings")
        for c, lbl, w in [("id","#",40),("name","Имя",180),("phone","Телефон",120),("address","Адрес",220)]:
            tree.heading(c, text=lbl)
            tree.column(c, width=w)
        tree.pack(fill="both", expand=True, padx=8, pady=8)

        def refresh():
            tree.delete(*tree.get_children())
            for c in self.db.get_all_customers():
                tree.insert("", "end", iid=str(c.id), values=(c.id, c.name, c.phone, c.address))

        refresh()

        def add():
            dlg = CustomerDialog(win, self.db)
            win.wait_window(dlg)
            if dlg.result:
                refresh()

        def edit():
            sel = tree.selection()
            if not sel:
                return
            c = self.db.get_customer(int(sel[0]))
            if c:
                dlg = CustomerDialog(win, self.db, c)
                win.wait_window(dlg)
                if dlg.result:
                    refresh()

        def delete():
            sel = tree.selection()
            if not sel:
                return
            cid = int(sel[0])
            if messagebox.askyesno("Удалить", f"Удалить клиента id={cid}?", parent=win):
                try:
                    self.db.delete_customer(cid)
                    refresh()
                except ValueError as e:
                    messagebox.showerror("Ошибка", str(e), parent=win)

        bf = tk.Frame(win)
        bf.pack(pady=6)
        for txt, cmd in [("➕ Добавить", add), ("✏️ Редактировать", edit), ("🗑️ Удалить", delete)]:
            ttk.Button(bf, text=txt, command=cmd).pack(side="left", padx=4)

    def _show_report(self):
        ReportWindow(self, self.db)

    def _export(self):
        fmt = simpledialog.askstring("Формат", "Введите формат (json/xml):", initialvalue="json", parent=self)
        if not fmt:
            return
        fmt = fmt.lower().strip()
        if fmt not in ("json", "xml"):
            messagebox.showwarning("Ошибка", "Допустимые форматы: json, xml")
            return
        filepath = filedialog.asksaveasfilename(
            defaultextension=f".{fmt}",
            filetypes=[(f"{fmt.upper()} files", f"*.{fmt}"), ("All files", "*.*")],
            initialfile=f"orders.{fmt}",
        )
        if not filepath:
            return
        orders = self.db.get_all_orders()
        if not orders:
            messagebox.showinfo("Пусто", "Нет заказов для экспорта")
            return
        export_orders(orders, filepath, fmt=fmt)
        messagebox.showinfo("Готово", f"Экспортировано {len(orders)} заказов\n→ {filepath}")
        self._set_status(f"Экспорт: {len(orders)} заказов → {filepath}")

    def _import(self):
        filepath = filedialog.askopenfilename(
            filetypes=[("JSON/XML files", "*.json *.xml"), ("All files", "*.*")]
        )
        if not filepath:
            return
        try:
            orders = import_orders(filepath)
        except Exception as e:
            messagebox.showerror("Ошибка импорта", str(e))
            return
        imported = 0
        for order in orders:
            order.id = None
            for item in order.items:
                item.id = None
                item.order_id = None
            try:
                self.db.add_order(order)
                imported += 1
            except Exception as e:
                logger.warning(f"Не удалось импортировать заказ: {e}")
        self._load_orders()
        messagebox.showinfo("Импорт", f"Импортировано {imported} из {len(orders)} заказов")
        self._set_status(f"Импорт завершён: {imported} заказов")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Быстрая доставка — GUI")
    parser.add_argument("--db", help="Путь к файлу БД")
    args = parser.parse_args()
    db = Database(args.db) if args.db else Database()
    app = App(db)
    app.mainloop()


if __name__ == "__main__":
    main()
