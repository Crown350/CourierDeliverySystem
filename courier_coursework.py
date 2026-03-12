import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
import csv
import random
import hashlib
import os

# Configuration
DB_NAME = "delivery.db"
ADMIN_SECRET = os.getenv("ADMIN_SECRET", "admin")

THEME = {
    "primary": "#2c3e50",
    "secondary": "#34495e",
    "accent": "#27ae60",
    "warning": "#f39c12",
    "danger": "#c0392b",
    "info": "#2980b9",
    "bg": "#ecf0f1",
    "white": "#ffffff",
    "text": "#2c3e50"
}

FONTS = {
    "header": ("Segoe UI", 18, "bold"),
    "subheader": ("Segoe UI", 14, "bold"),
    "body": ("Segoe UI", 10),
    "bold": ("Segoe UI", 10, "bold"),
    "small": ("Segoe UI", 8)
}


class Security:
    @staticmethod
    def hash_password(password: str) -> str:
        return hashlib.sha256(password.encode()).hexdigest()


class DeliveryRepository:
    def __init__(self):
        self.conn = sqlite3.connect(DB_NAME)
        self.cursor = self.conn.cursor()
        self._init_db()
        self._seed_if_empty()

    def _init_db(self):
        self.cursor.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT,
                role TEXT,
                full_name TEXT,
                phone TEXT,
                location TEXT,
                balance REAL DEFAULT 0,
                rating REAL DEFAULT 5.0,
                is_online INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_name TEXT,
                address TEXT,
                phone TEXT,
                description TEXT,
                status TEXT,
                priority TEXT,
                price REAL,
                courier_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                zone TEXT,
                FOREIGN KEY(courier_id) REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS status_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER,
                status TEXT,
                changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                changed_by TEXT
            );
        """)
        self.conn.commit()

    def _seed_if_empty(self):
        self.cursor.execute("SELECT count(*) FROM users")
        if self.cursor.fetchone()[0] > 0:
            return

        # Seed Admin
        admin_pass = Security.hash_password("admin")
        self.cursor.execute(
            "INSERT INTO users (username, password, role, full_name, phone) VALUES (?, ?, ?, ?, ?)",
            ("admin", admin_pass, "dispatcher", "Главный Администратор", "+79000000000")
        )

        # Seed Couriers
        names = ["Иван", "Петр", "Сергей", "Анна", "Мария", "Дмитрий", "Ольга", "Алексей"]
        surnames = ["Иванов", "Петров", "Сидоров", "Смирнов", "Кузнецов", "Попов", "Васильев"]
        
        for i in range(1, 11):
            fname = f"{random.choice(names)} {random.choice(surnames)}"
            zone = "Зона А" if i % 2 != 0 else "Зона Б"
            phone = f"+79{random.randint(100000000, 999999999)}"
            pwd = Security.hash_password("123")
            self.cursor.execute("""
                INSERT INTO users (username, password, role, full_name, phone, location, balance, rating, is_online) 
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (f"courier{i}", pwd, "courier", fname, phone, zone, random.randint(0, 5000), 
                  round(random.uniform(4.0, 5.0), 1), random.choice([0, 1])))

        # Seed Orders
        companies = ["ООО Ромашка", "ИП Вектор", "ЗАО Техно", "Кафе Уют", "Магазин 24"]
        streets = ["Ленина", "Гагарина", "Мира", "Советская", "Пушкина", "Лермонтова"]
        descriptions = ["Документы", "Коробка S", "Продукты", "Запчасти", "Цветы"]
        
        courier_ids = [row[0] for row in self.cursor.execute("SELECT id FROM users WHERE role='courier'").fetchall()]

        for _ in range(30):
            client = random.choice(companies)
            addr = f"ул. {random.choice(streets)}, д. {random.randint(1, 100)}"
            desc = random.choice(descriptions)
            zone = "Зона А" if random.random() > 0.5 else "Зона Б"
            price = random.choice([300, 450, 600, 1500])
            priority = "Высокий" if price > 1000 else "Обычный"
            
            status = "Новый"
            cid = None
            if courier_ids and random.random() > 0.3:
                status = random.choice(["Назначен", "В работе", "Доставлен"])
                cid = random.choice(courier_ids)

            self.cursor.execute("""
                INSERT INTO orders (client_name, address, phone, description, status, priority, price, courier_id, zone)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (client, addr, "+79991234567", desc, status, priority, price, cid, zone))
        
        self.conn.commit()

    def authenticate(self, username, password):
        pwd_hash = Security.hash_password(password)
        self.cursor.execute("SELECT * FROM users WHERE username=? AND password=?", (username, pwd_hash))
        return self.cursor.fetchone()

    def register_user(self, username, password, role, full_name, phone):
        try:
            pwd_hash = Security.hash_password(password)
            self.cursor.execute(
                "INSERT INTO users (username, password, role, full_name, phone, location, balance, is_online) VALUES (?, ?, ?, ?, ?, 'Зона А', 0, 0)",
                (username, pwd_hash, role, full_name, phone)
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def update_profile(self, user_id, full_name, phone, password=None):
        if password:
            pwd_hash = Security.hash_password(password)
            self.cursor.execute("UPDATE users SET full_name=?, phone=?, password=? WHERE id=?", (full_name, phone, pwd_hash, user_id))
        else:
            self.cursor.execute("UPDATE users SET full_name=?, phone=? WHERE id=?", (full_name, phone, user_id))
        self.conn.commit()

    def update_user_admin(self, user_id, full_name, phone, location, password=None):
        if password:
            pwd_hash = Security.hash_password(password)
            self.cursor.execute("UPDATE users SET full_name=?, phone=?, location=?, password=? WHERE id=?", 
                                (full_name, phone, location, pwd_hash, user_id))
        else:
            self.cursor.execute("UPDATE users SET full_name=?, phone=?, location=? WHERE id=?", 
                                (full_name, phone, location, user_id))
        self.conn.commit()

    def delete_user(self, user_id):
        self.cursor.execute("UPDATE orders SET courier_id=NULL, status='Новый' WHERE courier_id=?", (user_id,))
        self.cursor.execute("DELETE FROM users WHERE id=?", (user_id,))
        self.conn.commit()

    def toggle_online(self, user_id, is_online):
        self.cursor.execute("UPDATE users SET is_online = ? WHERE id = ?", (1 if is_online else 0, user_id))
        self.conn.commit()

    def get_couriers_stats(self):
        self.cursor.execute("""
            SELECT u.id, u.full_name, u.phone, u.location, u.balance, u.rating, u.is_online, COUNT(o.id), u.username
            FROM users u
            LEFT JOIN orders o ON u.id = o.courier_id AND o.status IN ('Назначен', 'В работе')
            WHERE u.role = 'courier'
            GROUP BY u.id
        """)
        return self.cursor.fetchall()

    def reset_balance(self, user_id):
        self.cursor.execute("UPDATE users SET balance = 0 WHERE id = ?", (user_id,))
        self.conn.commit()

    def get_orders(self, courier_id=None, status=None, search=None):
        query = """
            SELECT o.id, o.client_name, o.address, o.description, o.status, 
                   u.full_name, o.priority, o.price, o.zone, o.phone, o.created_at, o.courier_id
            FROM orders o 
            LEFT JOIN users u ON o.courier_id = u.id 
            WHERE 1=1
        """
        params = []
        if courier_id:
            query += " AND o.courier_id = ?"
            params.append(courier_id)
        if status and status != "Все":
            query += " AND o.status = ?"
            params.append(status)
        if search:
            query += " AND (o.client_name LIKE ? OR o.address LIKE ?)"
            params.append(f"%{search}%")
            params.append(f"%{search}%")
            
        query += " ORDER BY o.created_at DESC"
        self.cursor.execute(query, params)
        return self.cursor.fetchall()

    def create_order(self, data, creator):
        self.cursor.execute("""
            INSERT INTO orders (client_name, address, phone, description, status, priority, price, zone)
            VALUES (?, ?, ?, ?, 'Новый', ?, ?, ?)
        """, (data['client'], data['address'], data['phone'], data['desc'], data['priority'], data['price'], data['zone']))
        oid = self.cursor.lastrowid
        self._log_history(oid, "Новый", creator)
        self.conn.commit()

    def update_order(self, order_id, data):
        self.cursor.execute("""
            UPDATE orders SET client_name=?, address=?, phone=?, description=?, priority=?, price=?, zone=?, status=?
            WHERE id=?
        """, (data['client'], data['address'], data['phone'], data['desc'], data['priority'], data['price'], data['zone'], data['status'], order_id))
        self.conn.commit()

    def delete_order(self, order_id):
        self.cursor.execute("DELETE FROM status_history WHERE order_id=?", (order_id,))
        self.cursor.execute("DELETE FROM orders WHERE id=?", (order_id,))
        self.conn.commit()

    def update_order_status(self, order_id, status, user_name, courier_id=None):
        self.cursor.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
        self._log_history(order_id, status, user_name)
        if status == "Доставлен" and courier_id:
            self.cursor.execute("SELECT price FROM orders WHERE id=?", (order_id,))
            res = self.cursor.fetchone()
            if res:
                earnings = res[0] * 0.4
                self.cursor.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (earnings, courier_id))
        self.conn.commit()

    def _log_history(self, order_id, status, changed_by):
        self.cursor.execute("INSERT INTO status_history (order_id, status, changed_by) VALUES (?, ?, ?)",
                            (order_id, status, changed_by))

    def get_available_orders(self, zone):
        query = """
            SELECT o.id, o.client_name, o.address, o.description, o.status, 
                   u.full_name, o.priority, o.price, o.zone, o.phone, o.created_at, o.courier_id
            FROM orders o 
            LEFT JOIN users u ON o.courier_id = u.id 
            WHERE o.status = 'Новый' AND o.zone = ?
            ORDER BY o.created_at DESC
        """
        self.cursor.execute(query, (zone,))
        return self.cursor.fetchall()

    def assign_order(self, order_id, courier_id, courier_name):
        self.cursor.execute("UPDATE orders SET courier_id=?, status='Назначен' WHERE id=?", (courier_id, order_id))
        self._log_history(order_id, "Назначен", courier_name)
        self.conn.commit()

    def get_dashboard_stats(self):
        self.cursor.execute("SELECT COUNT(*) FROM orders WHERE status='Доставлен'")
        completed = self.cursor.fetchone()[0]
        self.cursor.execute("SELECT SUM(price) FROM orders WHERE status='Доставлен'")
        res = self.cursor.fetchone()
        revenue = res[0] if res and res[0] else 0
        self.cursor.execute("SELECT COUNT(*) FROM users WHERE role='courier' AND is_online=1")
        online = self.cursor.fetchone()[0]
        return completed, revenue, online

    def get_user_by_id(self, uid):
        self.cursor.execute("SELECT * FROM users WHERE id=?", (uid,))
        return self.cursor.fetchone()


class BaseView(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CityExpress Pro | Logistics Management")
        self.geometry("1200x800")
        self.configure(bg=THEME["bg"])
        self.repo = DeliveryRepository()
        self.current_user = None
        
        self._configure_styles()
        self.show_login()

    def _configure_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TFrame", background=THEME["bg"])
        style.configure("Card.TFrame", background=THEME["white"], relief="flat")
        
        # Buttons
        style.configure("Primary.TButton", font=FONTS["body"], background=THEME["primary"], foreground=THEME["white"], borderwidth=0)
        style.map("Primary.TButton", background=[('active', THEME["secondary"])])
        
        style.configure("Success.TButton", font=FONTS["body"], background=THEME["accent"], foreground=THEME["white"])
        style.map("Success.TButton", background=[('active', "#219150")])
        
        style.configure("Danger.TButton", font=FONTS["body"], background=THEME["danger"], foreground=THEME["white"])
        
        # Treeview
        style.configure("Treeview", font=FONTS["body"], rowheight=28, background=THEME["white"])
        style.configure("Treeview.Heading", font=FONTS["bold"], background=THEME["secondary"], foreground=THEME["white"])
        style.map("Treeview", background=[('selected', THEME["info"])])

    def clear_view(self):
        for widget in self.winfo_children():
            widget.destroy()

    def show_login(self):
        self.clear_view()
        container = tk.Frame(self, bg=THEME["primary"])
        container.pack(fill="both", expand=True)
        
        card = tk.Frame(container, bg=THEME["white"], padx=50, pady=50)
        card.place(relx=0.5, rely=0.5, anchor="center")
        
        tk.Label(card, text="CityExpress Pro", font=("Segoe UI", 24, "bold"), fg=THEME["primary"], bg=THEME["white"]).pack(pady=(0, 20))
        
        self._create_input(card, "Логин", "username")
        self._create_input(card, "Пароль", "password", show="•")
        
        ttk.Button(card, text="Войти", style="Primary.TButton", command=self._handle_login).pack(fill="x", pady=10)
        ttk.Button(card, text="Регистрация", command=self.show_registration).pack(fill="x", pady=5)
        
        self.bind('<Return>', lambda e: self._handle_login())

    def _create_input(self, parent, label, name, show=None):
        tk.Label(parent, text=label, font=FONTS["small"], fg="grey", bg=THEME["white"]).pack(anchor="w")
        entry = ttk.Entry(parent, font=FONTS["body"], width=30, show=show)
        entry.pack(pady=(0, 15))
        setattr(self, f"entry_{name}", entry)

    def _handle_login(self):
        username = self.entry_username.get()
        password = self.entry_password.get()
        user = self.repo.authenticate(username, password)
        
        if user:
            self.current_user = user
            self.unbind('<Return>')
            if user[3] == 'dispatcher':
                AdminDashboard(self)
            else:
                CourierDashboard(self)
        else:
            messagebox.showerror("Ошибка", "Неверный логин или пароль")

    def show_registration(self):
        RegisterDialog(self)


class RegisterDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Регистрация")
        self.geometry("400x550")
        self.configure(bg=THEME["white"])
        self.repo = parent.repo
        
        tk.Label(self, text="Новый аккаунт", font=FONTS["subheader"], bg=THEME["white"]).pack(pady=15)
        
        self.entries = {}
        fields = [("Логин", "username"), ("Пароль", "password"), ("ФИО", "fullname"), ("Телефон", "phone")]
        for lbl, key in fields:
            tk.Label(self, text=lbl, bg=THEME["white"]).pack(anchor="w", padx=30)
            e = ttk.Entry(self, width=40, show="•" if key == "password" else None)
            e.pack(padx=30, pady=5)
            self.entries[key] = e

        tk.Label(self, text="Роль", bg=THEME["white"]).pack(anchor="w", padx=30, pady=(10, 0))
        self.role_cb = ttk.Combobox(self, values=["Курьер", "Диспетчер"], state="readonly")
        self.role_cb.pack(fill="x", padx=30, pady=5)
        self.role_cb.set("Курьер")
        
        self.secret_lbl = tk.Label(self, text="Секретный код", bg=THEME["white"], fg="grey")
        self.secret_entry = ttk.Entry(self, width=40, show="•")
        
        self.role_cb.bind("<<ComboboxSelected>>", self._on_role_change)
        
        ttk.Button(self, text="Зарегистрироваться", style="Success.TButton", command=self._register).pack(pady=20, fill="x", padx=30)

    def _on_role_change(self, event):
        if self.role_cb.get() == "Диспетчер":
            self.secret_lbl.pack(anchor="w", padx=30)
            self.secret_entry.pack(padx=30, pady=5)
        else:
            self.secret_lbl.pack_forget()
            self.secret_entry.pack_forget()

    def _register(self):
        data = {k: v.get() for k, v in self.entries.items()}
        role = "dispatcher" if self.role_cb.get() == "Диспетчер" else "courier"
        
        if not all(data.values()):
            messagebox.showwarning("Внимание", "Заполните все поля")
            return
            
        if role == "dispatcher" and self.secret_entry.get() != ADMIN_SECRET:
            messagebox.showerror("Ошибка", "Неверный код администратора")
            return

        success = self.repo.register_user(data["username"], data["password"], role, data["fullname"], data["phone"])
        if success:
            messagebox.showinfo("Успех", "Аккаунт создан!")
            self.destroy()
        else:
            messagebox.showerror("Ошибка", "Логин уже занят")


class DashboardMixin:
    def logout(self):
        self.master.show_login()

    def open_settings(self):
        SettingsDialog(self.master, self.master.current_user)


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent, user_data):
        super().__init__(parent)
        self.repo = parent.repo
        self.user_id = user_data[0]
        self.title("Настройки профиля")
        self.geometry("400x350")
        self.configure(bg=THEME["white"])
        
        tk.Label(self, text="Редактирование профиля", font=FONTS["subheader"], bg=THEME["white"]).pack(pady=15)
        
        self.name_e = self._add_field("ФИО", user_data[4])
        self.phone_e = self._add_field("Телефон", user_data[5] or "")
        self.pass_e = self._add_field("Новый пароль", "", show="•")

        ttk.Button(self, text="Сохранить", style="Success.TButton", command=self._save).pack(pady=20, fill="x", padx=30)

    def _add_field(self, label, value, show=None):
        tk.Label(self, text=label, bg=THEME["white"]).pack(anchor="w", padx=30)
        e = ttk.Entry(self, width=40, show=show)
        e.pack(padx=30, pady=5)
        e.insert(0, value)
        return e

    def _save(self):
        new_name = self.name_e.get()
        if not new_name:
            messagebox.showwarning("Error", "ФИО не может быть пустым")
            return
            
        self.repo.update_profile(self.user_id, new_name, self.phone_e.get(), self.pass_e.get())
        
        # Refresh current user session
        updated_user = self.repo.get_user_by_id(self.user_id)
        self.master.current_user = updated_user
        
        messagebox.showinfo("Saved", "Данные обновлены")
        self.destroy()
        
        # Refresh parent dashboard title if applicable
        if isinstance(self.master, BaseView):
             # Force redraw of dashboard
             if updated_user[3] == 'dispatcher':
                 AdminDashboard(self.master)
             else:
                 CourierDashboard(self.master)


class AdminDashboard(DashboardMixin):
    def __init__(self, master):
        self.master = master
        self.repo = master.repo
        self.refresh_job = None
        self._setup_ui()

    def _setup_ui(self):
        self.master.clear_view()
        
        # Header
        header = tk.Frame(self.master, bg=THEME["white"], height=60, padx=20)
        header.pack(fill="x")
        
        user_name = self.master.current_user[4]
        tk.Label(header, text=f"Администратор: {user_name}", font=FONTS["subheader"], 
                 bg=THEME["white"], fg=THEME["primary"]).pack(side="left", pady=15)
        
        controls = tk.Frame(header, bg=THEME["white"])
        controls.pack(side="right")
        ttk.Button(controls, text="⚙️ Настройки", command=self.open_settings).pack(side="left", padx=5)
        ttk.Button(controls, text="Выход", command=self.logout).pack(side="left")

        # Stats
        stats_panel = tk.Frame(self.master, bg=THEME["bg"], pady=10, padx=20)
        stats_panel.pack(fill="x")
        completed, revenue, online = self.repo.get_dashboard_stats()
        self._stat_card(stats_panel, "Выручка", f"{revenue:,.0f} ₽", THEME["accent"])
        self._stat_card(stats_panel, "Доставлено", str(completed), THEME["info"])
        self._stat_card(stats_panel, "Курьеры Online", str(online), THEME["warning"])

        # Tabs
        notebook = ttk.Notebook(self.master)
        notebook.pack(fill="both", expand=True, padx=20, pady=10)
        
        self.tab_orders = ttk.Frame(notebook)
        self.tab_couriers = ttk.Frame(notebook)
        notebook.add(self.tab_orders, text="📦 Управление Заказами")
        notebook.add(self.tab_couriers, text="👥 База Курьеров")
        
        self._init_orders_tab()
        self._init_couriers_tab()

    def _stat_card(self, parent, title, value, color):
        f = tk.Frame(parent, bg=THEME["white"], padx=15, pady=10)
        f.pack(side="left", padx=10)
        tk.Label(f, text=title, font=FONTS["small"], fg="grey", bg=THEME["white"]).pack(anchor="w")
        tk.Label(f, text=value, font=("Segoe UI", 16, "bold"), fg=color, bg=THEME["white"]).pack(anchor="w")

    def _init_orders_tab(self):
        toolbar = tk.Frame(self.tab_orders, bg=THEME["bg"], pady=10)
        toolbar.pack(fill="x")
        
        ttk.Button(toolbar, text="➕ Создать", style="Success.TButton", command=self._modal_add_order).pack(side="left", padx=5)
        ttk.Button(toolbar, text="📄 Экспорт", command=self._export_csv).pack(side="left", padx=5)
        ttk.Button(toolbar, text="✏️ Редактировать", command=self._edit_order).pack(side="left", padx=5)
        ttk.Button(toolbar, text="🗑️ Удалить", style="Danger.TButton", command=self._delete_order).pack(side="left", padx=5)

        self.filter_var = tk.StringVar(value="Все")
        cb = ttk.Combobox(toolbar, textvariable=self.filter_var, values=["Все", "Новый", "Назначен", "В работе", "Доставлен"], state="readonly", width=15)
        cb.pack(side="right")
        cb.bind("<<ComboboxSelected>>", lambda e: self._refresh_orders())
        tk.Label(toolbar, text="Фильтр:", bg=THEME["bg"]).pack(side="right", padx=5)

        cols = ("ID", "Клиент", "Адрес", "Статус", "Приоритет", "Цена", "Курьер")
        self.tree_orders = ttk.Treeview(self.tab_orders, columns=cols, show="headings")
        for c in cols:
            self.tree_orders.heading(c, text=c)
            self.tree_orders.column(c, width=100)
        self.tree_orders.column("Адрес", width=250)
        self.tree_orders.pack(fill="both", expand=True)
        
        self.tree_orders.tag_configure("Высокий", foreground=THEME["danger"])
        self.tree_orders.tag_configure("Новый", background="#e8f6f3")
        
        self._refresh_orders()

    def _refresh_orders(self):
        for i in self.tree_orders.get_children():
            self.tree_orders.delete(i)
        
        orders = self.repo.get_orders(status=self.filter_var.get())
        for o in orders:
            vals = (o[0], o[1], o[2], o[4], o[6], f"{o[7]} ₽", o[5] or "—")
            self.tree_orders.insert("", "end", values=vals, tags=(o[6], o[4]))

    def _modal_add_order(self):
        OrderDialog(self.master, mode="add", callback=self._refresh_orders)

    def _edit_order(self):
        sel = self.tree_orders.selection()
        if not sel: return
        oid = self.tree_orders.item(sel[0])['values'][0]
        # Find full order data
        order = next((o for o in self.repo.get_orders() if o[0] == oid), None)
        if order:
            OrderDialog(self.master, mode="edit", order_data=order, callback=self._refresh_orders)

    def _delete_order(self):
        sel = self.tree_orders.selection()
        if not sel: return
        oid = self.tree_orders.item(sel[0])['values'][0]
        if messagebox.askyesno("Confirm", "Удалить заказ?"):
            self.repo.delete_order(oid)
            self._refresh_orders()

    def _export_csv(self):
        orders = self.repo.get_orders()
        filename = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not filename: return
        try:
            with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f, delimiter=';')
                writer.writerow(["ID", "Client", "Address", "Description", "Status", "Courier", "Priority", "Price", "Zone", "Phone", "Created"])
                writer.writerows(orders)
            messagebox.showinfo("Export", "Успешно сохранено")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _init_couriers_tab(self):
        cols = ("ID", "ФИО", "Телефон", "Зона", "Баланс", "Рейтинг", "Статус", "Активные")
        self.tree_couriers = ttk.Treeview(self.tab_couriers, columns=cols, show="headings")
        for c in cols:
            self.tree_couriers.heading(c, text=c)
            self.tree_couriers.column(c, width=100)
        self.tree_couriers.pack(fill="both", expand=True, padx=10, pady=10)
        
        menu = tk.Menu(self.master, tearoff=0)
        menu.add_command(label="💰 Выплатить зарплату", command=self._pay_courier)
        menu.add_command(label="✏️ Редактировать", command=self._edit_courier)
        menu.add_command(label="🗑️ Уволить", command=self._fire_courier)
        
        self.tree_couriers.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))
        
        ttk.Button(self.tab_couriers, text="Обновить", command=self._refresh_couriers).pack(pady=5)
        self._refresh_couriers()

    def _refresh_couriers(self):
        for i in self.tree_couriers.get_children():
            self.tree_couriers.delete(i)
        for c in self.repo.get_couriers_stats():
            status = "🟢 Online" if c[6] else "🔴 Offline"
            vals = (c[0], c[1], c[2], c[3], f"{c[4]:.0f} ₽", c[5], status, c[7])
            self.tree_couriers.insert("", "end", values=vals)

    def _pay_courier(self):
        sel = self.tree_couriers.selection()
        if not sel: return
        item = self.tree_couriers.item(sel[0])['values']
        if messagebox.askyesno("Payout", f"Выплатить {item[4]} курьеру {item[1]}?"):
            self.repo.reset_balance(item[0])
            self._refresh_couriers()

    def _edit_courier(self):
        # Implementation similar to OrderDialog but for User
        sel = self.tree_couriers.selection()
        if not sel: return
        cid = self.tree_couriers.item(sel[0])['values'][0]
        user = self.repo.get_user_by_id(cid)
        CourierEditDialog(self.master, user, self._refresh_couriers)

    def _fire_courier(self):
        sel = self.tree_couriers.selection()
        if not sel: return
        cid = self.tree_couriers.item(sel[0])['values'][0]
        if messagebox.askyesno("Warning", "Удалить курьера?"):
            self.repo.delete_user(cid)
            self._refresh_couriers()


class OrderDialog(tk.Toplevel):
    def __init__(self, parent, mode="add", order_data=None, callback=None):
        super().__init__(parent)
        self.repo = parent.repo
        self.mode = mode
        self.callback = callback
        self.order_id = order_data[0] if order_data else None
        
        self.title("Новый заказ" if mode == "add" else "Редактирование")
        self.geometry("400x600")
        self.configure(bg=THEME["white"])
        
        self.fields = {}
        data = order_data if order_data else [None]*12
        
        self._add_entry("Клиент", "client", data[1])
        self._add_entry("Адрес", "address", data[2])
        self._add_entry("Телефон", "phone", data[9])
        self._add_entry("Описание", "desc", data[3])
        self._add_entry("Стоимость", "price", data[7])
        
        self._add_combo("Зона", "zone", ["Зона А", "Зона Б"], data[8] or "Зона А")
        self._add_combo("Приоритет", "priority", ["Обычный", "Высокий"], data[6] or "Обычный")
        
        if mode == "edit":
            self._add_combo("Статус", "status", ["Новый", "Назначен", "В работе", "Доставлен"], data[4])

        ttk.Button(self, text="Сохранить", style="Success.TButton", command=self._save).pack(pady=20, fill="x", padx=20)

    def _add_entry(self, label, key, value):
        tk.Label(self, text=label, bg=THEME["white"]).pack(anchor="w", padx=20, pady=(5,0))
        e = ttk.Entry(self, width=40)
        e.pack(padx=20, pady=5)
        if value: e.insert(0, value)
        self.fields[key] = e

    def _add_combo(self, label, key, values, current):
        tk.Label(self, text=label, bg=THEME["white"]).pack(anchor="w", padx=20)
        cb = ttk.Combobox(self, values=values, state="readonly")
        cb.pack(fill="x", padx=20, pady=5)
        cb.set(current)
        self.fields[key] = cb

    def _save(self):
        data = {k: v.get() for k, v in self.fields.items()}
        try:
            data['price'] = float(data['price'])
        except ValueError:
            messagebox.showerror("Error", "Цена должна быть числом")
            return

        if self.mode == "add":
            self.repo.create_order(data, self.master.current_user[4])
        else:
            self.repo.update_order(self.order_id, data)
        
        if self.callback: self.callback()
        self.destroy()


class CourierEditDialog(tk.Toplevel):
    def __init__(self, parent, user, callback):
        super().__init__(parent)
        self.repo = parent.repo
        self.uid = user[0]
        self.callback = callback
        self.title("Редактирование курьера")
        self.configure(bg=THEME["white"])
        
        self.name = self._mk_field("ФИО", user[4])
        self.phone = self._mk_field("Телефон", user[5])
        
        tk.Label(self, text="Зона", bg=THEME["white"]).pack(anchor="w", padx=20)
        self.zone = ttk.Combobox(self, values=["Зона А", "Зона Б"])
        self.zone.set(user[6])
        self.zone.pack(fill="x", padx=20)
        
        self.pwd = self._mk_field("Новый пароль", "")
        
        ttk.Button(self, text="Сохранить", command=self._save).pack(pady=20)

    def _mk_field(self, lbl, val):
        tk.Label(self, text=lbl, bg=THEME["white"]).pack(anchor="w", padx=20)
        e = ttk.Entry(self)
        e.pack(fill="x", padx=20)
        if val: e.insert(0, val)
        return e

    def _save(self):
        self.repo.update_user_admin(self.uid, self.name.get(), self.phone.get(), self.zone.get(), self.pwd.get())
        self.callback()
        self.destroy()


class CourierDashboard(DashboardMixin):
    def __init__(self, master):
        self.master = master
        self.repo = master.repo
        self._setup_ui()

    def _setup_ui(self):
        self.master.clear_view()
        
        # Sidebar
        sidebar = tk.Frame(self.master, bg=THEME["primary"], width=250)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        
        tk.Label(sidebar, text="Мой Кабинет", font=("Segoe UI", 16, "bold"), bg=THEME["primary"], fg=THEME["white"]).pack(pady=30)
        
        user = self.master.current_user
        tk.Label(sidebar, text=user[4], font=FONTS["bold"], bg=THEME["primary"], fg=THEME["white"]).pack()
        tk.Label(sidebar, text=f"Рейтинг: ⭐ {user[8]}", bg=THEME["primary"], fg="#f1c40f").pack(pady=5)
        
        self.lbl_balance = tk.Label(sidebar, text=f"Баланс: {user[7]:.0f} ₽", font=("Segoe UI", 14), bg=THEME["primary"], fg=THEME["accent"])
        self.lbl_balance.pack(pady=20)
        
        self.is_online = bool(user[9])
        self.btn_shift = tk.Button(sidebar, text="Закончить смену" if self.is_online else "Выйти на линию", 
                                   bg=THEME["danger"] if self.is_online else THEME["accent"], fg="white",
                                   font=FONTS["bold"], command=self._toggle_shift)
        self.btn_shift.pack(fill="x", padx=20, pady=20)
        
        ttk.Button(sidebar, text="⚙️ Настройки", command=self.open_settings).pack(fill="x", padx=20, pady=5)
        ttk.Button(sidebar, text="Выход", command=self.logout).pack(side="bottom", pady=20)

        # Content
        content = tk.Frame(self.master, bg=THEME["bg"])
        content.pack(side="right", fill="both", expand=True)

        self.canvas_frame = tk.Frame(content, bg=THEME["bg"])
        self.canvas_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        self._setup_scroll()
        self._refresh_orders()

    def _setup_scroll(self):
        canvas = tk.Canvas(self.canvas_frame, bg=THEME["bg"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.canvas_frame, orient="vertical", command=canvas.yview)
        
        self.orders_container = tk.Frame(canvas, bg=THEME["bg"])
        self.orders_container.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        
        self.canvas_window = canvas.create_window((0, 0), window=self.orders_container, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(self.canvas_window, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))

    def _toggle_shift(self):
        self.is_online = not self.is_online
        self.repo.toggle_online(self.master.current_user[0], self.is_online)
        self.btn_shift.config(text="Закончить смену" if self.is_online else "Выйти на линию",
                              bg=THEME["danger"] if self.is_online else THEME["accent"])

    def _refresh_orders(self):
        for w in self.orders_container.winfo_children():
            w.destroy()
        
        user = self.master.current_user
        zone = user[6]
        
        # Available
        available = self.repo.get_available_orders(zone)
        if available:
            tk.Label(self.orders_container, text=f"Доступно в {zone}", font=FONTS["subheader"], bg=THEME["bg"]).pack(anchor="w", pady=10)
            for o in available:
                self._order_card(o, False)

        # Active
        orders = self.repo.get_orders(courier_id=user[0])
        active = [o for o in orders if o[4] in ['Назначен', 'В работе']]
        if active:
            tk.Label(self.orders_container, text="Мои заказы", font=FONTS["subheader"], bg=THEME["bg"]).pack(anchor="w", pady=10)
            for o in active:
                self._order_card(o, True)

    def _order_card(self, order, is_active):
        card = tk.Frame(self.orders_container, bg=THEME["white"], padx=20, pady=15)
        card.pack(fill="x", pady=5)
        
        header = tk.Frame(card, bg=THEME["white"])
        header.pack(fill="x")
        
        tk.Label(header, text=f"Order #{order[0]}", font=FONTS["bold"], bg=THEME["white"]).pack(side="left")
        price_txt = f"Earnings: {order[7]*0.4:.0f} ₽" if is_active else f"Price: {order[7]:.0f} ₽"
        tk.Label(header, text=price_txt, font=FONTS["bold"], fg=THEME["accent"], bg=THEME["white"]).pack(side="right")
        
        tk.Label(card, text=f"📍 {order[2]}", font=("Segoe UI", 12), bg=THEME["white"]).pack(anchor="w", pady=5)
        tk.Label(card, text=f"📝 {order[3]}", font=FONTS["body"], bg=THEME["white"]).pack(anchor="w")

        if not is_active:
            ttk.Button(card, text="Взять заказ", style="Success.TButton", 
                       command=lambda: self._take_order(order[0])).pack(fill="x", pady=10)
        else:
            self._active_actions(card, order)

    def _active_actions(self, parent, order):
        status = order[4]
        if status == "Назначен":
            ttk.Button(parent, text="Принять", style="Primary.TButton", 
                       command=lambda: self._change_status(order[0], "В работе")).pack(fill="x", pady=5)
        elif status == "В работе":
            ttk.Button(parent, text="✅ Доставлено", style="Success.TButton", 
                       command=lambda: self._change_status(order[0], "Доставлен")).pack(fill="x", pady=5)

    def _take_order(self, oid):
        self.repo.assign_order(oid, self.master.current_user[0], self.master.current_user[4])
        self._refresh_orders()

    def _change_status(self, oid, status):
        self.repo.update_order_status(oid, status, self.master.current_user[4], self.master.current_user[0])
        self._refresh_orders()
        
        if status == "Доставлен":
            # Update local balance display
            updated_user = self.repo.get_user_by_id(self.master.current_user[0])
            self.master.current_user = updated_user
            self.lbl_balance.config(text=f"Баланс: {updated_user[7]:.0f} ₽")


if __name__ == "__main__":
    app = BaseView()
    app.mainloop()
