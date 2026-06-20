#!/usr/bin/env python3
"""GUI-точка входа для системы учёта заказов (Tkinter)."""
import sys
import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

sys.path.insert(0, os.path.dirname(__file__))

import config
from db_factory import get_db
from models import Customer, Order, OrderItem
from data_export import export_json, export_xml, import_json, import_xml
from logger_config import setup_logger

logger = setup_logger("gui")

STATUS_OPTIONS = list(config.VALID_STATUSES)
ALL_STATUSES = ["(все)"] + STATUS_OPTIONS


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.db = get_db()
        self.title("Быстрая доставка")
        self.geometry("900x600")
        self.resizable(True, True)
        self._build_menu()
        self._build_notebook()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self):
        self.db.close()
        self.destroy()

    def _build_menu(self):
        menubar = tk.Menu(self)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Экспортировать заказы…", command=self._export)
        file_menu.add_command(label="Импортировать заказы…", command=self._import)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self._on_close)
        menubar.add_cascade(label="Файл", menu=file_menu)
        self.config(menu=menubar)

    def _build_notebook(self):
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=5, pady=5)

        self.orders_tab = OrdersTab(nb, self.db, self)
        self.customers_tab = CustomersTab(nb, self.db, self)

        nb.add(self.orders_tab, text="Заказы")
        nb.add(self.customers_tab, text="Клиенты")

    def _export(self):
        filepath = filedialog.asksaveasfilename(
            title="Экспортировать заказы",
            defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("XML", "*.xml")],
        )
        if not filepath:
            return
        try:
            ext = os.path.splitext(filepath)[1].lower()
            if ext == ".json":
                n = export_json(self.db, filepath)
            else:
                n = export_xml(self.db, filepath)
            messagebox.showinfo("Экспорт", f"Экспортировано {n} заказов\n→ {filepath}")
        except Exception as e:
            messagebox.showerror("Ошибка экспорта", str(e))

    def _import(self):
        filepath = filedialog.askopenfilename(
            title="Импортировать заказы",
            filetypes=[("JSON", "*.json"), ("XML", "*.xml"), ("Все", "*.*")],
        )
        if not filepath:
            return
        try:
            ext = os.path.splitext(filepath)[1].lower()
            if ext == ".json":
                n = import_json(self.db, filepath)
            else:
                n = import_xml(self.db, filepath)
            messagebox.showinfo("Импорт", f"Импортировано {n} заказов из\n{filepath}")
            self.orders_tab.refresh()
        except Exception as e:
            messagebox.showerror("Ошибка импорта", str(e))


# ── Orders Tab ─────────────────────────────────────────────────────────────

class OrdersTab(tk.Frame):
    def __init__(self, parent, db, app):
        super().__init__(parent)
        self.db = db
        self.app = app
        self._build()
        self.refresh()

    def _build(self):
        # Filter bar
        filter_frame = tk.LabelFrame(self, text="Фильтр")
        filter_frame.pack(fill="x", padx=5, pady=5)

        tk.Label(filter_frame, text="Статус:").pack(side="left", padx=4)
        self.status_var = tk.StringVar(value="(все)")
        cb = ttk.Combobox(
            filter_frame, textvariable=self.status_var, values=ALL_STATUSES, width=14, state="readonly"
        )
        cb.pack(side="left", padx=4)
        cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        tk.Label(filter_frame, text="С:").pack(side="left", padx=4)
        self.date_from_var = tk.StringVar()
        tk.Entry(filter_frame, textvariable=self.date_from_var, width=12).pack(side="left")

        tk.Label(filter_frame, text="По:").pack(side="left", padx=4)
        self.date_to_var = tk.StringVar()
        tk.Entry(filter_frame, textvariable=self.date_to_var, width=12).pack(side="left")

        tk.Button(filter_frame, text="Применить", command=self.refresh).pack(side="left", padx=8)
        tk.Button(filter_frame, text="Сброс", command=self._reset_filter).pack(side="left")

        # Treeview
        cols = ("id", "customer", "date", "status", "total")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        headers = {"id": "ID", "customer": "Клиент", "date": "Дата", "status": "Статус", "total": "Сумма"}
        widths = {"id": 50, "customer": 200, "date": 100, "status": 120, "total": 100}
        for col in cols:
            self.tree.heading(col, text=headers[col])
            self.tree.column(col, width=widths[col], anchor="center")
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(fill="both", expand=True, padx=5, side="left")
        sb.pack(fill="y", side="right", padx=(0, 5))

        # Buttons
        btn_frame = tk.Frame(self)
        btn_frame.pack(fill="x", padx=5, pady=5)
        tk.Button(btn_frame, text="Добавить", command=self._add).pack(side="left", padx=2)
        tk.Button(btn_frame, text="Редактировать", command=self._edit).pack(side="left", padx=2)
        tk.Button(btn_frame, text="Удалить", command=self._delete).pack(side="left", padx=2)
        tk.Button(btn_frame, text="Показать отчёт", command=self._report).pack(side="right", padx=2)

    def _reset_filter(self):
        self.status_var.set("(все)")
        self.date_from_var.set("")
        self.date_to_var.set("")
        self.refresh()

    def refresh(self):
        status = self.status_var.get()
        if status == "(все)":
            status = None
        date_from = self.date_from_var.get().strip() or None
        date_to = self.date_to_var.get().strip() or None

        orders = self.db.get_orders(status=status, date_from=date_from, date_to=date_to)
        customers = {c.id: c.name for c in self.db.get_customers()}

        for row in self.tree.get_children():
            self.tree.delete(row)
        for o in orders:
            self.tree.insert(
                "",
                "end",
                iid=str(o.id),
                values=(
                    o.id,
                    customers.get(o.customer_id, f"id={o.customer_id}"),
                    o.order_date,
                    o.status,
                    f"{o.total:.2f}",
                ),
            )

    def _selected_order_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Выбор", "Выберите заказ в списке")
            return None
        return int(sel[0])

    def _add(self):
        customers = self.db.get_customers()
        if not customers:
            messagebox.showwarning("Нет клиентов", "Сначала добавьте хотя бы одного клиента")
            return
        dlg = OrderDialog(self, self.db, customers)
        self.wait_window(dlg)
        if dlg.result:
            self.db.add_order(dlg.result)
            self.refresh()

    def _edit(self):
        oid = self._selected_order_id()
        if oid is None:
            return
        order = self.db.get_order(oid)
        customers = self.db.get_customers()
        dlg = OrderDialog(self, self.db, customers, order=order)
        self.wait_window(dlg)
        if dlg.result:
            dlg.result.id = oid
            self.db.update_order(dlg.result)
            self.refresh()

    def _delete(self):
        oid = self._selected_order_id()
        if oid is None:
            return
        if messagebox.askyesno("Удаление", f"Удалить заказ #{oid}?"):
            self.db.delete_order(oid)
            self.refresh()

    def _report(self):
        ReportWindow(self, self.db)


# ── Customers Tab ──────────────────────────────────────────────────────────

class CustomersTab(tk.Frame):
    def __init__(self, parent, db, app):
        super().__init__(parent)
        self.db = db
        self.app = app
        self._build()
        self.refresh()

    def _build(self):
        cols = ("id", "name", "phone", "address")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        headers = {"id": "ID", "name": "Имя", "phone": "Телефон", "address": "Адрес"}
        widths = {"id": 50, "name": 200, "phone": 130, "address": 300}
        for col in cols:
            self.tree.heading(col, text=headers[col])
            self.tree.column(col, width=widths[col])
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(fill="both", expand=True, padx=5, pady=5, side="left")
        sb.pack(fill="y", side="right", padx=(0, 5), pady=5)

        btn_frame = tk.Frame(self)
        btn_frame.pack(fill="x", padx=5, pady=5)
        tk.Button(btn_frame, text="Добавить", command=self._add).pack(side="left", padx=2)
        tk.Button(btn_frame, text="Редактировать", command=self._edit).pack(side="left", padx=2)
        tk.Button(btn_frame, text="Удалить", command=self._delete).pack(side="left", padx=2)

    def refresh(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        for c in self.db.get_customers():
            self.tree.insert("", "end", iid=str(c.id), values=(c.id, c.name, c.phone, c.address))

    def _selected_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Выбор", "Выберите клиента в списке")
            return None
        return int(sel[0])

    def _add(self):
        dlg = CustomerDialog(self)
        self.wait_window(dlg)
        if dlg.result:
            self.db.add_customer(dlg.result)
            self.refresh()

    def _edit(self):
        cid = self._selected_id()
        if cid is None:
            return
        customer = self.db.get_customer(cid)
        dlg = CustomerDialog(self, customer=customer)
        self.wait_window(dlg)
        if dlg.result:
            dlg.result.id = cid
            self.db.update_customer(dlg.result)
            self.refresh()

    def _delete(self):
        cid = self._selected_id()
        if cid is None:
            return
        try:
            if messagebox.askyesno("Удаление", f"Удалить клиента #{cid}?"):
                self.db.delete_customer(cid)
                self.refresh()
        except ValueError as e:
            messagebox.showerror("Ошибка", str(e))


# ── Dialogs ────────────────────────────────────────────────────────────────

class CustomerDialog(tk.Toplevel):
    def __init__(self, parent, customer: Customer = None):
        super().__init__(parent)
        self.result = None
        self.title("Клиент")
        self.resizable(False, False)
        self.grab_set()

        fields = [("Имя*:", "name"), ("Телефон:", "phone"), ("Адрес:", "address")]
        self._vars = {}
        for label, key in fields:
            row = tk.Frame(self)
            row.pack(fill="x", padx=10, pady=4)
            tk.Label(row, text=label, width=10, anchor="w").pack(side="left")
            var = tk.StringVar(value=getattr(customer, key, "") if customer else "")
            tk.Entry(row, textvariable=var, width=30).pack(side="left")
            self._vars[key] = var

        btns = tk.Frame(self)
        btns.pack(pady=8)
        tk.Button(btns, text="OK", command=self._ok, width=10).pack(side="left", padx=5)
        tk.Button(btns, text="Отмена", command=self.destroy, width=10).pack(side="left", padx=5)

    def _ok(self):
        name = self._vars["name"].get().strip()
        if not name:
            messagebox.showwarning("Ошибка", "Имя обязательно", parent=self)
            return
        self.result = Customer(
            name=name,
            phone=self._vars["phone"].get().strip(),
            address=self._vars["address"].get().strip(),
        )
        self.destroy()


class OrderDialog(tk.Toplevel):
    def __init__(self, parent, db, customers, order: Order = None):
        super().__init__(parent)
        self.db = db
        self.customers = customers
        self.order = order
        self.result = None
        self.title("Заказ")
        self.geometry("620x500")
        self.grab_set()
        self._build(order)

    def _build(self, order):
        top = tk.Frame(self)
        top.pack(fill="x", padx=10, pady=8)

        # Customer selector
        tk.Label(top, text="Клиент*:", width=12, anchor="w").grid(row=0, column=0, sticky="w")
        self.customer_names = [f"{c.id}: {c.name}" for c in self.customers]
        self.customer_var = tk.StringVar()
        cb = ttk.Combobox(top, textvariable=self.customer_var, values=self.customer_names,
                          state="readonly", width=28)
        cb.grid(row=0, column=1, sticky="w", padx=4)
        if order:
            match = next((n for n in self.customer_names if n.startswith(f"{order.customer_id}:")), None)
            if match:
                self.customer_var.set(match)

        # Date
        tk.Label(top, text="Дата* (YYYY-MM-DD):", width=18, anchor="w").grid(row=1, column=0, sticky="w", pady=4)
        self.date_var = tk.StringVar(value=order.order_date if order else "")
        tk.Entry(top, textvariable=self.date_var, width=14).grid(row=1, column=1, sticky="w", padx=4)

        # Status
        tk.Label(top, text="Статус*:", width=12, anchor="w").grid(row=2, column=0, sticky="w")
        self.status_var = tk.StringVar(value=order.status if order else STATUS_OPTIONS[0])
        ttk.Combobox(top, textvariable=self.status_var, values=STATUS_OPTIONS,
                     state="readonly", width=16).grid(row=2, column=1, sticky="w", padx=4)

        # Items table
        tk.Label(self, text="Товары:", anchor="w").pack(fill="x", padx=10)
        item_frame = tk.Frame(self)
        item_frame.pack(fill="both", expand=True, padx=10)

        item_cols = ("product_name", "quantity", "price", "subtotal")
        self.items_tree = ttk.Treeview(item_frame, columns=item_cols, show="headings", height=8)
        for col, hdr, w in zip(item_cols, ("Название", "Кол-во", "Цена", "Итого"), (200, 70, 80, 90)):
            self.items_tree.heading(col, text=hdr)
            self.items_tree.column(col, width=w, anchor="center")
        self.items_tree.pack(fill="both", expand=True, side="left")

        item_btn_frame = tk.Frame(item_frame)
        item_btn_frame.pack(fill="y", padx=4)
        tk.Button(item_btn_frame, text="+ Добавить", command=self._add_item).pack(fill="x", pady=2)
        tk.Button(item_btn_frame, text="- Удалить", command=self._remove_item).pack(fill="x", pady=2)

        # Total label
        self.total_var = tk.StringVar(value="Итого: 0.00 руб.")
        tk.Label(self, textvariable=self.total_var, anchor="e", font=("", 11, "bold")).pack(fill="x", padx=10)

        if order:
            for i in order.items:
                self.items_tree.insert("", "end",
                    values=(i.product_name, i.quantity, f"{i.price:.2f}", f"{i.subtotal:.2f}"))
            self._update_total()

        btns = tk.Frame(self)
        btns.pack(pady=8)
        tk.Button(btns, text="Сохранить", command=self._save, width=12).pack(side="left", padx=5)
        tk.Button(btns, text="Отмена", command=self.destroy, width=12).pack(side="left", padx=5)

    def _add_item(self):
        dlg = ItemDialog(self)
        self.wait_window(dlg)
        if dlg.result:
            i = dlg.result
            self.items_tree.insert("", "end",
                values=(i.product_name, i.quantity, f"{i.price:.2f}", f"{i.subtotal:.2f}"))
            self._update_total()

    def _remove_item(self):
        sel = self.items_tree.selection()
        if sel:
            self.items_tree.delete(sel[0])
            self._update_total()

    def _update_total(self):
        total = sum(
            float(self.items_tree.set(row, "subtotal"))
            for row in self.items_tree.get_children()
        )
        self.total_var.set(f"Итого: {total:.2f} руб.")

    def _save(self):
        cname = self.customer_var.get()
        if not cname:
            messagebox.showwarning("Ошибка", "Выберите клиента", parent=self)
            return
        customer_id = int(cname.split(":")[0])
        order_date = self.date_var.get().strip()
        if not order_date:
            messagebox.showwarning("Ошибка", "Укажите дату заказа", parent=self)
            return
        items = []
        for row in self.items_tree.get_children():
            vals = self.items_tree.item(row, "values")
            items.append(OrderItem(
                product_name=vals[0],
                quantity=int(vals[1]),
                price=float(vals[2]),
            ))
        total = sum(i.subtotal for i in items)
        self.result = Order(
            customer_id=customer_id,
            order_date=order_date,
            status=self.status_var.get(),
            total=total,
            items=items,
        )
        self.destroy()


class ItemDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.result = None
        self.title("Товар")
        self.resizable(False, False)
        self.grab_set()

        fields = [("Название*:", "name", ""), ("Количество*:", "qty", "1"), ("Цена*:", "price", "0")]
        self._vars = {}
        for label, key, default in fields:
            row = tk.Frame(self)
            row.pack(fill="x", padx=10, pady=4)
            tk.Label(row, text=label, width=14, anchor="w").pack(side="left")
            var = tk.StringVar(value=default)
            tk.Entry(row, textvariable=var, width=16).pack(side="left")
            self._vars[key] = var

        btns = tk.Frame(self)
        btns.pack(pady=8)
        tk.Button(btns, text="OK", command=self._ok, width=8).pack(side="left", padx=5)
        tk.Button(btns, text="Отмена", command=self.destroy, width=8).pack(side="left", padx=5)

    def _ok(self):
        name = self._vars["name"].get().strip()
        if not name:
            messagebox.showwarning("Ошибка", "Укажите название", parent=self)
            return
        try:
            qty = int(self._vars["qty"].get())
            price = float(self._vars["price"].get())
        except ValueError:
            messagebox.showwarning("Ошибка", "Количество и цена должны быть числами", parent=self)
            return
        self.result = OrderItem(product_name=name, quantity=qty, price=price)
        self.destroy()


# ── Report Window ──────────────────────────────────────────────────────────

class ReportWindow(tk.Toplevel):
    def __init__(self, parent, db):
        super().__init__(parent)
        self.db = db
        self.title("Отчёт")
        self.geometry("480x420")
        self.grab_set()
        self._build()

    def _build(self):
        # By status
        tk.Label(self, text="Заказы по статусам:", font=("", 11, "bold"), anchor="w").pack(fill="x", padx=10, pady=(10, 2))
        by_status = self.db.report_by_status()
        if by_status:
            for status, cnt in by_status.items():
                tk.Label(self, text=f"  {status}: {cnt}", anchor="w").pack(fill="x", padx=20)
        else:
            tk.Label(self, text="  нет данных", anchor="w").pack(fill="x", padx=20)

        ttk.Separator(self).pack(fill="x", padx=10, pady=8)

        # Top customers
        tk.Label(self, text="Топ-3 клиента по сумме:", font=("", 11, "bold"), anchor="w").pack(fill="x", padx=10, pady=(0, 2))
        top = self.db.top_customers(3)
        if top:
            for i, (c, total) in enumerate(top, 1):
                tk.Label(self, text=f"  {i}. {c.name} — {total:.2f} руб.", anchor="w").pack(fill="x", padx=20)
        else:
            tk.Label(self, text="  нет данных", anchor="w").pack(fill="x", padx=20)

        ttk.Separator(self).pack(fill="x", padx=10, pady=8)

        # Revenue
        tk.Label(self, text="Выручка:", font=("", 11, "bold"), anchor="w").pack(fill="x", padx=10, pady=(0, 4))
        self.period_var = tk.StringVar(value="month")
        self.revenue_label = tk.Label(self, text="", anchor="w", font=("", 11))
        self.revenue_label.pack(fill="x", padx=20)

        rb_frame = tk.Frame(self)
        rb_frame.pack(fill="x", padx=20, pady=4)
        for val, lbl in [("day", "День"), ("week", "Неделя"), ("month", "Месяц")]:
            tk.Radiobutton(
                rb_frame, text=lbl, variable=self.period_var,
                value=val, command=self._update_revenue
            ).pack(side="left", padx=8)

        self._update_revenue()

        tk.Button(self, text="Закрыть", command=self.destroy, width=12).pack(pady=12)

    def _update_revenue(self):
        period = self.period_var.get()
        rev = self.db.revenue(period)
        labels = {"day": "день", "week": "неделю", "month": "месяц"}
        self.revenue_label.config(text=f"  За {labels[period]}: {rev:.2f} руб.")


# ── Entry point ────────────────────────────────────────────────────────────

def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
