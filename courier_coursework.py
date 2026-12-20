import csv
import hashlib
import hmac
import math
import os
import random
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# Configuration
DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "delivery.db")
ADMIN_SECRET = os.getenv("ADMIN_SECRET", "admin")
PBKDF2_ITERATIONS = 100_000
VALID_ROLES = ("dispatcher", "courier")
VALID_ORDER_STATUSES = ("Новый", "Назначен", "В работе", "Доставлен")
VALID_ZONES = ("Зона А", "Зона Б")
VALID_PRIORITIES = ("Обычный", "Высокий")

THEME = {
    "primary": "#2c3e50",
    "secondary": "#34495e",
    "accent": "#27ae60",
    "warning": "#f39c12",
    "danger": "#c0392b",
    "info": "#2980b9",
    "bg": "#ecf0f1",
    "white": "#ffffff",
    "text": "#2c3e50",
}

FONTS = {
    "header": ("Segoe UI", 18, "bold"),
    "subheader": ("Segoe UI", 14, "bold"),
    "body": ("Segoe UI", 10),
    "bold": ("Segoe UI", 10, "bold"),
    "small": ("Segoe UI", 8),
}


def parse_price(raw_value) -> float:
    """Parse a finite non-negative order price accepting dot or comma decimals."""
    cleaned = str(raw_value if raw_value is not None else "").strip().replace(",", ".")
    if not cleaned:
        raise ValueError("Укажите стоимость заказа.")
    try:
        value = float(cleaned)
    except ValueError as exc:
        raise ValueError("Цена должна быть числом.") from exc
    if not math.isfinite(value) or value < 0:
        raise ValueError("Цена должна быть неотрицательным конечным числом.")
    return value


def export_orders_to_csv(filename: str, orders: list):
    """Write order rows (matching the 11 exported columns) to a UTF-8 BOM CSV."""
    headers = [
        "ID",
        "Клиент",
        "Адрес",
        "Описание",
        "Статус",
        "Курьер",
        "Приоритет",
        "Цена",
        "Зона",
        "Телефон",
        "Создан",
    ]
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(headers)
        for order in orders:
            writer.writerow(order[:11])


class Security:
    @staticmethod
    def hash_password(password: str) -> str:
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
        )
        return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"

    @staticmethod
    def verify_password(password: str, stored_hash: str) -> bool:
        if not stored_hash:
            return False
        if stored_hash.startswith("pbkdf2_sha256$"):
            parts = stored_hash.split("$")
            if len(parts) != 4:
                return False
            try:
                iterations = int(parts[1])
                salt = bytes.fromhex(parts[2])
                expected = bytes.fromhex(parts[3])
            except ValueError:
                return False
            actual = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), salt, iterations
            )
            return hmac.compare_digest(actual, expected)
        legacy_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(legacy_hash, stored_hash)


class DeliveryRepository:
    def __init__(self, db_path=None):
        self.db_path = DB_NAME if db_path is None else db_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.cursor = self.conn.cursor()
        self._init_db()
        self._seed_if_empty()

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None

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
                changed_by TEXT,
                FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE
            );
        """)
        self.conn.commit()

    def _seed_if_empty(self):
        self.cursor.execute("SELECT COUNT(*) FROM users")
        if self.cursor.fetchone()[0] > 0:
            return

        rng = random.Random(42)

        # Seed demo admin
        admin_pass = Security.hash_password("admin")
        self.cursor.execute(
            "INSERT INTO users (username, password, role, full_name, phone) "
            "VALUES (?, ?, ?, ?, ?)",
            ("admin", admin_pass, "dispatcher", "Главный Администратор", "+79000000000"),
        )

        # Seed demo couriers
        names = [
            "Иван",
            "Петр",
            "Сергей",
            "Анна",
            "Мария",
            "Дмитрий",
            "Ольга",
            "Алексей",
        ]
        surnames = [
            "Иванов",
            "Петров",
            "Сидоров",
            "Смирнов",
            "Кузнецов",
            "Попов",
            "Васильев",
        ]

        for i in range(1, 11):
            fname = f"{rng.choice(names)} {rng.choice(surnames)}"
            zone = "Зона А" if i % 2 != 0 else "Зона Б"
            phone = f"+79{rng.randint(100000000, 999999999)}"
            pwd = Security.hash_password("123")
            self.cursor.execute(
                """
                INSERT INTO users (
                    username, password, role, full_name, phone,
                    location, balance, rating, is_online
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"courier{i}",
                    pwd,
                    "courier",
                    fname,
                    phone,
                    zone,
                    rng.randint(0, 5000),
                    round(rng.uniform(4.0, 5.0), 1),
                    rng.choice([0, 1]),
                ),
            )

        # Seed demo orders
        companies = ["ООО Ромашка", "ИП Вектор", "ЗАО Техно", "Кафе Уют", "Магазин 24"]
        streets = ["Ленина", "Гагарина", "Мира", "Советская", "Пушкина", "Лермонтова"]
        descriptions = ["Документы", "Коробка S", "Продукты", "Запчасти", "Цветы"]

        courier_ids = [
            row[0]
            for row in self.cursor.execute(
                "SELECT id FROM users WHERE role='courier'"
            ).fetchall()
        ]

        for _ in range(30):
            client = rng.choice(companies)
            addr = f"ул. {rng.choice(streets)}, д. {rng.randint(1, 100)}"
            desc = rng.choice(descriptions)
            zone = "Зона А" if rng.random() > 0.5 else "Зона Б"
            price = rng.choice([300, 450, 600, 1500])
            priority = "Высокий" if price > 1000 else "Обычный"

            status = "Новый"
            cid = None
            if courier_ids and rng.random() > 0.3:
                status = rng.choice(["Назначен", "В работе", "Доставлен"])
                cid = rng.choice(courier_ids)

            self.cursor.execute(
                """
                INSERT INTO orders (
                    client_name, address, phone, description, status,
                    priority, price, courier_id, zone, completed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CASE WHEN ? = 'Доставлен' THEN CURRENT_TIMESTAMP ELSE NULL END)
                """,
                (
                    client,
                    addr,
                    "+79991234567",
                    desc,
                    status,
                    priority,
                    price,
                    cid,
                    zone,
                    status,
                ),
            )

        self.conn.commit()

    def authenticate(self, username: str, password: str):
        username = (username or "").strip()
        if not username or not password:
            return None
        self.cursor.execute("SELECT * FROM users WHERE username=?", (username,))
        user = self.cursor.fetchone()
        if user and Security.verify_password(password, user[2]):
            return user
        return None

    def register_user(self, username, password, role, full_name, phone):
        username = (username or "").strip()
        full_name = (full_name or "").strip()
        phone = (phone or "").strip()
        if not username or not password or not full_name or not phone:
            return False
        if role not in VALID_ROLES:
            return False
        try:
            pwd_hash = Security.hash_password(password)
            self.cursor.execute(
                """
                INSERT INTO users (username, password, role, full_name, phone, location, balance, is_online)
                VALUES (?, ?, ?, ?, ?, 'Зона А', 0, 0)
                """,
                (username, pwd_hash, role, full_name, phone),
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def update_profile(self, user_id, full_name, phone, password=None):
        full_name = (full_name or "").strip()
        phone = (phone or "").strip()
        if not full_name:
            raise ValueError("ФИО не может быть пустым.")
        if password:
            pwd_hash = Security.hash_password(password)
            self.cursor.execute(
                "UPDATE users SET full_name=?, phone=?, password=? WHERE id=?",
                (full_name, phone, pwd_hash, user_id),
            )
        else:
            self.cursor.execute(
                "UPDATE users SET full_name=?, phone=? WHERE id=?",
                (full_name, phone, user_id),
            )
        self.conn.commit()

    def update_user_admin(self, user_id, full_name, phone, location, password=None):
        full_name = (full_name or "").strip()
        phone = (phone or "").strip()
        location = (location or "").strip()
        if not full_name:
            raise ValueError("ФИО не может быть пустым.")
        if password:
            pwd_hash = Security.hash_password(password)
            self.cursor.execute(
                "UPDATE users SET full_name=?, phone=?, location=?, password=? WHERE id=?",
                (full_name, phone, location, pwd_hash, user_id),
            )
        else:
            self.cursor.execute(
                "UPDATE users SET full_name=?, phone=?, location=? WHERE id=?",
                (full_name, phone, location, user_id),
            )
        self.conn.commit()

    def delete_user(self, user_id):
        # Return only active orders to the pool; preserve delivered order history
        self.cursor.execute(
            "UPDATE orders SET courier_id=NULL, status='Новый' "
            "WHERE courier_id=? AND status IN ('Назначен', 'В работе')",
            (user_id,),
        )
        self.cursor.execute(
            "UPDATE orders SET courier_id=NULL WHERE courier_id=?",
            (user_id,),
        )
        self.cursor.execute("DELETE FROM users WHERE id=?", (user_id,))
        self.conn.commit()

    def toggle_online(self, user_id, is_online):
        self.cursor.execute(
            "UPDATE users SET is_online = ? WHERE id = ?",
            (1 if is_online else 0, user_id),
        )
        self.conn.commit()

    def get_couriers_stats(self):
        self.cursor.execute("""
            SELECT u.id, u.full_name, u.phone, u.location, u.balance, u.rating,
                   u.is_online, COUNT(o.id), u.username
            FROM users u
            LEFT JOIN orders o
              ON u.id = o.courier_id AND o.status IN ('Назначен', 'В работе')
            WHERE u.role = 'courier'
            GROUP BY u.id
            ORDER BY u.id
        """)
        return self.cursor.fetchall()

    def reset_balance(self, user_id):
        self.cursor.execute("UPDATE users SET balance = 0 WHERE id = ?", (user_id,))
        self.conn.commit()

    def get_orders(self, courier_id=None, status=None, search=None):
        query = """
            SELECT o.id, o.client_name, o.address, o.description, o.status,
                   u.full_name, o.priority, o.price, o.zone, o.phone,
                   o.created_at, o.courier_id
            FROM orders o
            LEFT JOIN users u ON o.courier_id = u.id
            WHERE 1=1
        """
        params = []
        if courier_id is not None:
            query += " AND o.courier_id = ?"
            params.append(courier_id)
        if status and status != "Все":
            query += " AND o.status = ?"
            params.append(status)
        if search:
            query += " AND (o.client_name LIKE ? OR o.address LIKE ?)"
            params.extend([f"%{search}%", f"%{search}%"])

        query += " ORDER BY o.created_at DESC, o.id DESC"
        self.cursor.execute(query, params)
        return self.cursor.fetchall()

    def create_order(self, data, creator):
        price = parse_price(data.get("price"))
        client = (data.get("client") or "").strip()
        address = (data.get("address") or "").strip()
        if not client or not address:
            raise ValueError("Укажите клиента и адрес доставки.")
        self.cursor.execute(
            """
            INSERT INTO orders (client_name, address, phone, description, status, priority, price, zone)
            VALUES (?, ?, ?, ?, 'Новый', ?, ?, ?)
            """,
            (
                client,
                address,
                (data.get("phone") or "").strip(),
                (data.get("desc") or "").strip(),
                data.get("priority", "Обычный"),
                price,
                data.get("zone", "Зона А"),
            ),
        )
        oid = self.cursor.lastrowid
        self._log_history(oid, "Новый", creator)
        self.conn.commit()
        return oid

    def update_order(self, order_id, data, changed_by="Администратор"):
        price = parse_price(data.get("price"))
        client = (data.get("client") or "").strip()
        address = (data.get("address") or "").strip()
        new_status = data.get("status", "Новый")
        if not client or not address:
            raise ValueError("Укажите клиента и адрес доставки.")
        if new_status not in VALID_ORDER_STATUSES:
            raise ValueError(f"Недопустимый статус: {new_status}")

        prev = self.cursor.execute(
            "SELECT status, completed_at FROM orders WHERE id=?", (order_id,)
        ).fetchone()
        if not prev:
            return False

        prev_status, prev_completed = prev
        if new_status == "Доставлен" and not prev_completed:
            completed_expr = "CURRENT_TIMESTAMP"
        elif new_status != "Доставлен":
            completed_expr = "NULL"
        else:
            completed_expr = "completed_at"

        self.cursor.execute(
            f"""
            UPDATE orders
            SET client_name=?, address=?, phone=?, description=?, priority=?,
                price=?, zone=?, status=?, completed_at={completed_expr}
            WHERE id=?
            """,
            (
                client,
                address,
                (data.get("phone") or "").strip(),
                (data.get("desc") or "").strip(),
                data.get("priority", "Обычный"),
                price,
                data.get("zone", "Зона А"),
                new_status,
                order_id,
            ),
        )
        if prev_status != new_status:
            self._log_history(order_id, new_status, changed_by)
        self.conn.commit()
        return True

    def delete_order(self, order_id):
        self.cursor.execute("DELETE FROM status_history WHERE order_id=?", (order_id,))
        self.cursor.execute("DELETE FROM orders WHERE id=?", (order_id,))
        self.conn.commit()

    def update_order_status(self, order_id, status, user_name, courier_id=None):
        if status not in VALID_ORDER_STATUSES:
            return False
        row = self.cursor.execute(
            "SELECT status, price, courier_id FROM orders WHERE id=?", (order_id,)
        ).fetchone()
        if not row:
            return False

        prev_status, price, assigned_courier = row
        if status == "Доставлен":
            self.cursor.execute(
                "UPDATE orders SET status = ?, completed_at = CURRENT_TIMESTAMP WHERE id = ?",
                (status, order_id),
            )
            # Guard against double-crediting if already delivered
            target_courier = courier_id if courier_id is not None else assigned_courier
            if prev_status != "Доставлен" and target_courier is not None:
                earnings = round(price * 0.4, 2)
                self.cursor.execute(
                    "UPDATE users SET balance = balance + ? WHERE id = ?",
                    (earnings, target_courier),
                )
        else:
            self.cursor.execute(
                "UPDATE orders SET status = ?, completed_at = NULL WHERE id = ?",
                (status, order_id),
            )

        if prev_status != status:
            self._log_history(order_id, status, user_name)
        self.conn.commit()
        return True

    def _log_history(self, order_id, status, changed_by):
        self.cursor.execute(
            "INSERT INTO status_history (order_id, status, changed_by) VALUES (?, ?, ?)",
            (order_id, status, changed_by),
        )

    def get_available_orders(self, zone):
        query = """
            SELECT o.id, o.client_name, o.address, o.description, o.status,
                   u.full_name, o.priority, o.price, o.zone, o.phone,
                   o.created_at, o.courier_id
            FROM orders o
            LEFT JOIN users u ON o.courier_id = u.id
            WHERE o.status = 'Новый' AND o.zone = ?
            ORDER BY o.created_at DESC, o.id DESC
        """
        self.cursor.execute(query, (zone,))
        return self.cursor.fetchall()

    def assign_order(self, order_id, courier_id, courier_name):
        self.cursor.execute(
            "UPDATE orders SET courier_id=?, status='Назначен' "
            "WHERE id=? AND status='Новый' AND courier_id IS NULL",
            (courier_id, order_id),
        )
        if self.cursor.rowcount == 0:
            self.conn.rollback()
            return False
        self._log_history(order_id, "Назначен", courier_name)
        self.conn.commit()
        return True

    def get_dashboard_stats(self):
        self.cursor.execute("SELECT COUNT(*) FROM orders WHERE status='Доставлен'")
        completed = self.cursor.fetchone()[0]
        self.cursor.execute("SELECT SUM(price) FROM orders WHERE status='Доставлен'")
        res = self.cursor.fetchone()
        revenue = res[0] if res and res[0] else 0
        self.cursor.execute(
            "SELECT COUNT(*) FROM users WHERE role='courier' AND is_online=1"
        )
        online = self.cursor.fetchone()[0]
        return completed, revenue, online

    def get_user_by_id(self, uid):
        self.cursor.execute("SELECT * FROM users WHERE id=?", (uid,))
        return self.cursor.fetchone()


class BaseView(tk.Tk):
    def __init__(self, db_path=None):
        super().__init__()
        self.title("CityExpress Pro | Система управления курьерской службой")
        self.geometry("1200x800")
        self.configure(bg=THEME["bg"])
        self.repo = DeliveryRepository(db_path=db_path)
        self.current_user = None

        self._configure_styles()
        self.show_login()

    def destroy(self):
        if hasattr(self, "repo") and self.repo:
            self.repo.close()
        super().destroy()

    def _configure_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background=THEME["bg"])
        style.configure("Card.TFrame", background=THEME["white"], relief="flat")

        style.configure(
            "Primary.TButton",
            font=FONTS["body"],
            background=THEME["primary"],
            foreground=THEME["white"],
            borderwidth=0,
        )
        style.map("Primary.TButton", background=[("active", THEME["secondary"])])

        style.configure(
            "Success.TButton",
            font=FONTS["body"],
            background=THEME["accent"],
            foreground=THEME["white"],
        )
        style.map("Success.TButton", background=[("active", "#219150")])

        style.configure(
            "Danger.TButton",
            font=FONTS["body"],
            background=THEME["danger"],
            foreground=THEME["white"],
        )
        style.map("Danger.TButton", background=[("active", "#962d22")])

        style.configure(
            "Treeview", font=FONTS["body"], rowheight=28, background=THEME["white"]
        )
        style.configure(
            "Treeview.Heading",
            font=FONTS["bold"],
            background=THEME["secondary"],
            foreground=THEME["white"],
        )
        style.map(
            "Treeview",
            background=[("selected", THEME["info"])],
            foreground=[("selected", THEME["white"])],
        )

    def clear_view(self):
        for widget in self.winfo_children():
            widget.destroy()

    def show_login(self):
        self.unbind_all("<MouseWheel>")
        self.clear_view()
        container = tk.Frame(self, bg=THEME["primary"])
        container.pack(fill="both", expand=True)

        card = tk.Frame(container, bg=THEME["white"], padx=50, pady=50)
        card.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(
            card,
            text="CityExpress Pro",
            font=("Segoe UI", 24, "bold"),
            fg=THEME["primary"],
            bg=THEME["white"],
        ).pack(pady=(0, 20))

        self._create_input(card, "Логин", "username")
        self._create_input(card, "Пароль", "password", show="•")

        ttk.Button(
            card,
            text="Войти",
            style="Primary.TButton",
            command=self._handle_login,
        ).pack(fill="x", pady=10)
        ttk.Button(card, text="Регистрация", command=self.show_registration).pack(
            fill="x", pady=5
        )

        self.entry_username.focus_set()
        self.bind("<Return>", lambda e: self._handle_login())

    def _create_input(self, parent, label, name, show=None):
        tk.Label(
            parent, text=label, font=FONTS["small"], fg="grey", bg=THEME["white"]
        ).pack(anchor="w")
        entry = ttk.Entry(parent, font=FONTS["body"], width=30, show=show)
        entry.pack(pady=(0, 15))
        setattr(self, f"entry_{name}", entry)

    def _handle_login(self):
        username = self.entry_username.get().strip()
        password = self.entry_password.get()
        user = self.repo.authenticate(username, password)

        if user:
            self.current_user = user
            self.unbind("<Return>")
            if user[3] == "dispatcher":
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
        self.transient(parent)
        self.grab_set()
        self.repo = parent.repo

        tk.Label(
            self, text="Новый аккаунт", font=FONTS["subheader"], bg=THEME["white"]
        ).pack(pady=15)

        self.entries = {}
        fields = [
            ("Логин", "username"),
            ("Пароль", "password"),
            ("ФИО", "fullname"),
            ("Телефон", "phone"),
        ]
        for lbl, key in fields:
            tk.Label(self, text=lbl, bg=THEME["white"]).pack(anchor="w", padx=30)
            e = ttk.Entry(self, width=40, show="•" if key == "password" else None)
            e.pack(padx=30, pady=5)
            self.entries[key] = e

        tk.Label(self, text="Роль", bg=THEME["white"]).pack(
            anchor="w", padx=30, pady=(10, 0)
        )
        self.role_cb = ttk.Combobox(
            self, values=["Курьер", "Диспетчер"], state="readonly"
        )
        self.role_cb.pack(fill="x", padx=30, pady=5)
        self.role_cb.set("Курьер")

        self.secret_lbl = tk.Label(
            self, text="Секретный код", bg=THEME["white"], fg="grey"
        )
        self.secret_entry = ttk.Entry(self, width=40, show="•")

        self.role_cb.bind("<<ComboboxSelected>>", self._on_role_change)

        self.submit_btn = ttk.Button(
            self,
            text="Зарегистрироваться",
            style="Success.TButton",
            command=self._register,
        )
        self.submit_btn.pack(pady=20, fill="x", padx=30)

    def _on_role_change(self, event):
        if self.role_cb.get() == "Диспетчер":
            self.secret_lbl.pack(anchor="w", padx=30, before=self.submit_btn)
            self.secret_entry.pack(padx=30, pady=5, before=self.submit_btn)
        else:
            self.secret_lbl.pack_forget()
            self.secret_entry.pack_forget()

    def _register(self):
        data = {k: v.get().strip() if k != "password" else v.get() for k, v in self.entries.items()}
        role = "dispatcher" if self.role_cb.get() == "Диспетчер" else "courier"

        if not all(data.values()):
            messagebox.showwarning("Внимание", "Заполните все поля")
            return

        if role == "dispatcher" and not hmac.compare_digest(
            self.secret_entry.get(), ADMIN_SECRET
        ):
            messagebox.showerror("Ошибка", "Неверный код администратора")
            return

        success = self.repo.register_user(
            data["username"], data["password"], role, data["fullname"], data["phone"]
        )
        if success:
            messagebox.showinfo("Успех", "Аккаунт создан!")
            self.destroy()
        else:
            messagebox.showerror("Ошибка", "Логин уже занят")


class DashboardMixin:
    def logout(self):
        self.master.current_user = None
        self.master.show_login()

    def open_settings(self):
        SettingsDialog(self.master, self.master.current_user)


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent, user_data):
        super().__init__(parent)
        self.repo = parent.repo
        self.user_id = user_data[0]
        self.title("Настройки профиля")
        self.geometry("400x360")
        self.configure(bg=THEME["white"])
        self.transient(parent)
        self.grab_set()

        tk.Label(
            self,
            text="Редактирование профиля",
            font=FONTS["subheader"],
            bg=THEME["white"],
        ).pack(pady=15)

        self.name_e = self._add_field("ФИО", user_data[4] or "")
        self.phone_e = self._add_field("Телефон", user_data[5] or "")
        self.pass_e = self._add_field("Новый пароль (необязательно)", "", show="•")

        ttk.Button(
            self, text="Сохранить", style="Success.TButton", command=self._save
        ).pack(pady=20, fill="x", padx=30)

    def _add_field(self, label, value, show=None):
        tk.Label(self, text=label, bg=THEME["white"]).pack(anchor="w", padx=30)
        e = ttk.Entry(self, width=40, show=show)
        e.pack(padx=30, pady=5)
        e.insert(0, value)
        return e

    def _save(self):
        new_name = self.name_e.get().strip()
        if not new_name:
            messagebox.showwarning("Ошибка", "ФИО не может быть пустым")
            return

        new_password = self.pass_e.get() or None
        self.repo.update_profile(
            self.user_id, new_name, self.phone_e.get().strip(), new_password
        )

        updated_user = self.repo.get_user_by_id(self.user_id)
        self.master.current_user = updated_user

        messagebox.showinfo("Сохранено", "Данные обновлены")
        self.destroy()

        if isinstance(self.master, BaseView):
            if updated_user[3] == "dispatcher":
                AdminDashboard(self.master)
            else:
                CourierDashboard(self.master)


class AdminDashboard(DashboardMixin):
    def __init__(self, master):
        self.master = master
        self.repo = master.repo
        self.stat_labels = {}
        self._setup_ui()

    def _setup_ui(self):
        self.master.unbind_all("<MouseWheel>")
        self.master.clear_view()

        header = tk.Frame(self.master, bg=THEME["white"], height=60, padx=20)
        header.pack(fill="x")

        user_name = self.master.current_user[4]
        tk.Label(
            header,
            text=f"Администратор: {user_name}",
            font=FONTS["subheader"],
            bg=THEME["white"],
            fg=THEME["primary"],
        ).pack(side="left", pady=15)

        controls = tk.Frame(header, bg=THEME["white"])
        controls.pack(side="right")
        ttk.Button(controls, text="⚙️ Настройки", command=self.open_settings).pack(
            side="left", padx=5
        )
        ttk.Button(controls, text="Выход", command=self.logout).pack(side="left")

        stats_panel = tk.Frame(self.master, bg=THEME["bg"], pady=10, padx=20)
        stats_panel.pack(fill="x")
        self.stat_labels["revenue"] = self._stat_card(
            stats_panel, "Выручка", "0 ₽", THEME["accent"]
        )
        self.stat_labels["completed"] = self._stat_card(
            stats_panel, "Доставлено", "0", THEME["info"]
        )
        self.stat_labels["online"] = self._stat_card(
            stats_panel, "Курьеры Online", "0", THEME["warning"]
        )
        self._refresh_stats()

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
        tk.Label(
            f, text=title, font=FONTS["small"], fg="grey", bg=THEME["white"]
        ).pack(anchor="w")
        lbl = tk.Label(
            f, text=value, font=("Segoe UI", 16, "bold"), fg=color, bg=THEME["white"]
        )
        lbl.pack(anchor="w")
        return lbl

    def _refresh_stats(self):
        completed, revenue, online = self.repo.get_dashboard_stats()
        self.stat_labels["revenue"].config(text=f"{revenue:,.0f} ₽")
        self.stat_labels["completed"].config(text=str(completed))
        self.stat_labels["online"].config(text=str(online))

    def _init_orders_tab(self):
        toolbar = tk.Frame(self.tab_orders, bg=THEME["bg"], pady=10)
        toolbar.pack(fill="x")

        ttk.Button(
            toolbar,
            text="➕ Создать",
            style="Success.TButton",
            command=self._modal_add_order,
        ).pack(side="left", padx=5)
        ttk.Button(toolbar, text="📄 Экспорт", command=self._export_csv).pack(
            side="left", padx=5
        )
        ttk.Button(toolbar, text="✏️ Редактировать", command=self._edit_order).pack(
            side="left", padx=5
        )
        ttk.Button(
            toolbar,
            text="🗑️ Удалить",
            style="Danger.TButton",
            command=self._delete_order,
        ).pack(side="left", padx=5)

        self.filter_var = tk.StringVar(value="Все")
        cb = ttk.Combobox(
            toolbar,
            textvariable=self.filter_var,
            values=["Все"] + list(VALID_ORDER_STATUSES),
            state="readonly",
            width=15,
        )
        cb.pack(side="right")
        cb.bind("<<ComboboxSelected>>", lambda e: self._refresh_orders())
        tk.Label(toolbar, text="Фильтр:", bg=THEME["bg"]).pack(side="right", padx=5)

        cols = ("ID", "Клиент", "Адрес", "Статус", "Приоритет", "Цена", "Курьер")
        table_frame = tk.Frame(self.tab_orders)
        table_frame.pack(fill="both", expand=True)

        self.tree_orders = ttk.Treeview(
            table_frame, columns=cols, show="headings", selectmode="browse"
        )
        for c in cols:
            self.tree_orders.heading(c, text=c)
            self.tree_orders.column(c, width=105)
        self.tree_orders.column("ID", width=55)
        self.tree_orders.column("Адрес", width=250)

        sb = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.tree_orders.yview
        )
        self.tree_orders.configure(yscrollcommand=sb.set)
        self.tree_orders.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self.tree_orders.tag_configure("Высокий", foreground=THEME["danger"])
        self.tree_orders.tag_configure("Новый", background="#e8f6f3")

        self._refresh_orders()

    def _refresh_orders(self):
        for item in self.tree_orders.get_children():
            self.tree_orders.delete(item)

        orders = self.repo.get_orders(status=self.filter_var.get())
        for o in orders:
            vals = (o[0], o[1], o[2], o[4], o[6], f"{o[7]:g} ₽", o[5] or "—")
            self.tree_orders.insert("", "end", values=vals, tags=(o[6], o[4]))
        self._refresh_stats()

    def _modal_add_order(self):
        OrderDialog(self.master, mode="add", callback=self._refresh_orders)

    def _edit_order(self):
        sel = self.tree_orders.selection()
        if not sel:
            return
        oid = int(self.tree_orders.item(sel[0])["values"][0])
        order = next((o for o in self.repo.get_orders() if o[0] == oid), None)
        if order:
            OrderDialog(
                self.master,
                mode="edit",
                order_data=order,
                callback=self._refresh_orders,
            )

    def _delete_order(self):
        sel = self.tree_orders.selection()
        if not sel:
            return
        oid = int(self.tree_orders.item(sel[0])["values"][0])
        if messagebox.askyesno("Подтверждение", "Удалить заказ?"):
            self.repo.delete_order(oid)
            self._refresh_orders()

    def _export_csv(self):
        orders = self.repo.get_orders()
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")]
        )
        if not filename:
            return
        try:
            export_orders_to_csv(filename, orders)
            messagebox.showinfo("Экспорт", "Успешно сохранено")
        except Exception as exc:
            messagebox.showerror("Ошибка", str(exc))

    def _init_couriers_tab(self):
        cols = (
            "ID",
            "ФИО",
            "Телефон",
            "Зона",
            "Баланс",
            "Рейтинг",
            "Статус",
            "Активные",
        )
        self.tree_couriers = ttk.Treeview(
            self.tab_couriers, columns=cols, show="headings", selectmode="browse"
        )
        for c in cols:
            self.tree_couriers.heading(c, text=c)
            self.tree_couriers.column(c, width=105)
        self.tree_couriers.column("ID", width=55)
        self.tree_couriers.pack(fill="both", expand=True, padx=10, pady=10)

        self.courier_menu = tk.Menu(self.master, tearoff=0)
        self.courier_menu.add_command(
            label="💰 Выплатить зарплату", command=self._pay_courier
        )
        self.courier_menu.add_command(
            label="✏️ Редактировать", command=self._edit_courier
        )
        self.courier_menu.add_command(label="🗑️ Уволить", command=self._fire_courier)

        self.tree_couriers.bind("<Button-3>", self._show_courier_menu)

        ttk.Button(
            self.tab_couriers, text="Обновить", command=self._refresh_couriers
        ).pack(pady=5)
        self._refresh_couriers()

    def _show_courier_menu(self, event):
        item = self.tree_couriers.identify_row(event.y)
        if not item:
            return
        self.tree_couriers.selection_set(item)
        self.courier_menu.tk_popup(event.x_root, event.y_root)

    def _refresh_couriers(self):
        for item in self.tree_couriers.get_children():
            self.tree_couriers.delete(item)
        for c in self.repo.get_couriers_stats():
            status = "🟢 Online" if c[6] else "🔴 Offline"
            vals = (c[0], c[1], c[2], c[3], f"{c[4]:.0f} ₽", c[5], status, c[7])
            self.tree_couriers.insert("", "end", values=vals)
        self._refresh_stats()

    def _pay_courier(self):
        sel = self.tree_couriers.selection()
        if not sel:
            return
        item = self.tree_couriers.item(sel[0])["values"]
        if messagebox.askyesno("Выплата", f"Выплатить {item[4]} курьеру {item[1]}?"):
            self.repo.reset_balance(int(item[0]))
            self._refresh_couriers()

    def _edit_courier(self):
        sel = self.tree_couriers.selection()
        if not sel:
            return
        cid = int(self.tree_couriers.item(sel[0])["values"][0])
        user = self.repo.get_user_by_id(cid)
        if user:
            CourierEditDialog(self.master, user, self._refresh_couriers)

    def _fire_courier(self):
        sel = self.tree_couriers.selection()
        if not sel:
            return
        cid = int(self.tree_couriers.item(sel[0])["values"][0])
        if messagebox.askyesno("Внимание", "Удалить курьера?"):
            self.repo.delete_user(cid)
            self._refresh_couriers()
            self._refresh_orders()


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
        self.transient(parent)
        self.grab_set()

        self.fields = {}
        data = order_data if order_data else [None] * 12

        self._add_entry("Клиент", "client", data[1])
        self._add_entry("Адрес", "address", data[2])
        self._add_entry("Телефон", "phone", data[9])
        self._add_entry("Описание", "desc", data[3])
        self._add_entry("Стоимость", "price", data[7])

        self._add_combo("Зона", "zone", list(VALID_ZONES), data[8] or "Зона А")
        self._add_combo(
            "Приоритет", "priority", list(VALID_PRIORITIES), data[6] or "Обычный"
        )

        if mode == "edit":
            self._add_combo(
                "Статус", "status", list(VALID_ORDER_STATUSES), data[4] or "Новый"
            )

        ttk.Button(
            self, text="Сохранить", style="Success.TButton", command=self._save
        ).pack(pady=20, fill="x", padx=20)

    def _add_entry(self, label, key, value):
        tk.Label(self, text=label, bg=THEME["white"]).pack(
            anchor="w", padx=20, pady=(5, 0)
        )
        e = ttk.Entry(self, width=40)
        e.pack(padx=20, pady=5)
        if value is not None:
            e.insert(0, str(value))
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
            data["price"] = parse_price(data["price"])
            if self.mode == "add":
                self.repo.create_order(data, self.master.current_user[4])
            else:
                self.repo.update_order(
                    self.order_id, data, self.master.current_user[4]
                )
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return

        if self.callback:
            self.callback()
        self.destroy()


class CourierEditDialog(tk.Toplevel):
    def __init__(self, parent, user, callback):
        super().__init__(parent)
        self.repo = parent.repo
        self.uid = user[0]
        self.callback = callback
        self.title("Редактирование курьера")
        self.geometry("360x320")
        self.configure(bg=THEME["white"])
        self.transient(parent)
        self.grab_set()

        self.name = self._mk_field("ФИО", user[4] or "")
        self.phone = self._mk_field("Телефон", user[5] or "")

        tk.Label(self, text="Зона", bg=THEME["white"]).pack(
            anchor="w", padx=20, pady=(6, 0)
        )
        self.zone = ttk.Combobox(self, values=list(VALID_ZONES), state="readonly")
        self.zone.set(user[6] or "Зона А")
        self.zone.pack(fill="x", padx=20, pady=4)

        self.pwd = self._mk_field("Новый пароль (необязательно)", "", show="•")

        ttk.Button(self, text="Сохранить", command=self._save).pack(pady=20)

    def _mk_field(self, lbl, val, show=None):
        tk.Label(self, text=lbl, bg=THEME["white"]).pack(
            anchor="w", padx=20, pady=(6, 0)
        )
        e = ttk.Entry(self, show=show)
        e.pack(fill="x", padx=20, pady=4)
        if val:
            e.insert(0, val)
        return e

    def _save(self):
        try:
            self.repo.update_user_admin(
                self.uid,
                self.name.get(),
                self.phone.get(),
                self.zone.get(),
                self.pwd.get() or None,
            )
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        self.callback()
        self.destroy()


class CourierDashboard(DashboardMixin):
    def __init__(self, master):
        self.master = master
        self.repo = master.repo
        self.canvas = None
        self._setup_ui()

    def _setup_ui(self):
        self.master.unbind_all("<MouseWheel>")
        self.master.clear_view()

        sidebar = tk.Frame(self.master, bg=THEME["primary"], width=250)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(
            sidebar,
            text="Мой Кабинет",
            font=("Segoe UI", 16, "bold"),
            bg=THEME["primary"],
            fg=THEME["white"],
        ).pack(pady=30)

        user = self.master.current_user
        tk.Label(
            sidebar,
            text=user[4],
            font=FONTS["bold"],
            bg=THEME["primary"],
            fg=THEME["white"],
        ).pack()
        tk.Label(
            sidebar,
            text=f"Рейтинг: ⭐ {user[8]}",
            bg=THEME["primary"],
            fg="#f1c40f",
        ).pack(pady=5)

        self.lbl_balance = tk.Label(
            sidebar,
            text=f"Баланс: {user[7]:.0f} ₽",
            font=("Segoe UI", 14),
            bg=THEME["primary"],
            fg=THEME["accent"],
        )
        self.lbl_balance.pack(pady=20)

        self.is_online = bool(user[9])
        self.btn_shift = tk.Button(
            sidebar,
            text="Закончить смену" if self.is_online else "Выйти на линию",
            bg=THEME["danger"] if self.is_online else THEME["accent"],
            fg="white",
            font=FONTS["bold"],
            command=self._toggle_shift,
        )
        self.btn_shift.pack(fill="x", padx=20, pady=20)

        ttk.Button(sidebar, text="⚙️ Настройки", command=self.open_settings).pack(
            fill="x", padx=20, pady=5
        )
        ttk.Button(sidebar, text="Выход", command=self.logout).pack(
            side="bottom", pady=20
        )

        content = tk.Frame(self.master, bg=THEME["bg"])
        content.pack(side="right", fill="both", expand=True)

        self.canvas_frame = tk.Frame(content, bg=THEME["bg"])
        self.canvas_frame.pack(fill="both", expand=True, padx=20, pady=20)

        self._setup_scroll()
        self._refresh_orders()

    def _setup_scroll(self):
        canvas = tk.Canvas(self.canvas_frame, bg=THEME["bg"], highlightthickness=0)
        self.canvas = canvas
        scrollbar = ttk.Scrollbar(
            self.canvas_frame, orient="vertical", command=canvas.yview
        )

        self.orders_container = tk.Frame(canvas, bg=THEME["bg"])
        self.orders_container.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")),
        )

        self.canvas_window = canvas.create_window(
            (0, 0), window=self.orders_container, anchor="nw"
        )
        canvas.bind(
            "<Configure>",
            lambda e: canvas.itemconfig(self.canvas_window, width=e.width),
        )
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def on_mousewheel(event):
            if canvas.winfo_exists():
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind(
            "<Enter>", lambda e: canvas.bind_all("<MouseWheel>", on_mousewheel)
        )
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

    def _toggle_shift(self):
        self.is_online = not self.is_online
        self.repo.toggle_online(self.master.current_user[0], self.is_online)
        self.master.current_user = self.repo.get_user_by_id(self.master.current_user[0])
        self.btn_shift.config(
            text="Закончить смену" if self.is_online else "Выйти на линию",
            bg=THEME["danger"] if self.is_online else THEME["accent"],
        )

    def _refresh_orders(self):
        for w in self.orders_container.winfo_children():
            w.destroy()

        user = self.master.current_user
        zone = user[6]

        available = self.repo.get_available_orders(zone) if zone else []
        if available:
            tk.Label(
                self.orders_container,
                text=f"Доступно в {zone}",
                font=FONTS["subheader"],
                bg=THEME["bg"],
            ).pack(anchor="w", pady=10)
            for o in available:
                self._order_card(o, False)

        orders = self.repo.get_orders(courier_id=user[0])
        active = [o for o in orders if o[4] in ("Назначен", "В работе")]
        if active:
            tk.Label(
                self.orders_container,
                text="Мои заказы",
                font=FONTS["subheader"],
                bg=THEME["bg"],
            ).pack(anchor="w", pady=10)
            for o in active:
                self._order_card(o, True)

        if not available and not active:
            tk.Label(
                self.orders_container,
                text="Нет доступных или активных заказов.",
                font=FONTS["body"],
                fg="grey",
                bg=THEME["bg"],
            ).pack(anchor="w", pady=20)

    def _order_card(self, order, is_active):
        card = tk.Frame(self.orders_container, bg=THEME["white"], padx=20, pady=15)
        card.pack(fill="x", pady=5)

        header = tk.Frame(card, bg=THEME["white"])
        header.pack(fill="x")

        tk.Label(
            header, text=f"Заказ #{order[0]}", font=FONTS["bold"], bg=THEME["white"]
        ).pack(side="left")
        price_txt = (
            f"Заработок: {order[7] * 0.4:.0f} ₽"
            if is_active
            else f"Стоимость: {order[7]:.0f} ₽"
        )
        tk.Label(
            header,
            text=price_txt,
            font=FONTS["bold"],
            fg=THEME["accent"],
            bg=THEME["white"],
        ).pack(side="right")

        tk.Label(
            card, text=f"📍 {order[2]}", font=("Segoe UI", 12), bg=THEME["white"]
        ).pack(anchor="w", pady=5)
        tk.Label(
            card, text=f"📝 {order[3]}", font=FONTS["body"], bg=THEME["white"]
        ).pack(anchor="w")

        if not is_active:
            ttk.Button(
                card,
                text="Взять заказ",
                style="Success.TButton",
                command=lambda oid=order[0]: self._take_order(oid),
            ).pack(fill="x", pady=10)
        else:
            self._active_actions(card, order)

    def _active_actions(self, parent, order):
        status = order[4]
        if status == "Назначен":
            ttk.Button(
                parent,
                text="Принять",
                style="Primary.TButton",
                command=lambda oid=order[0]: self._change_status(oid, "В работе"),
            ).pack(fill="x", pady=5)
        elif status == "В работе":
            ttk.Button(
                parent,
                text="✅ Доставлено",
                style="Success.TButton",
                command=lambda oid=order[0]: self._change_status(oid, "Доставлен"),
            ).pack(fill="x", pady=5)

    def _take_order(self, oid):
        if not self.repo.assign_order(
            oid, self.master.current_user[0], self.master.current_user[4]
        ):
            messagebox.showwarning("Внимание", "Заказ уже взят другим курьером.")
        self._refresh_orders()

    def _change_status(self, oid, status):
        self.repo.update_order_status(
            oid, status, self.master.current_user[4], self.master.current_user[0]
        )
        self._refresh_orders()

        if status == "Доставлен":
            updated_user = self.repo.get_user_by_id(self.master.current_user[0])
            self.master.current_user = updated_user
            self.lbl_balance.config(text=f"Баланс: {updated_user[7]:.0f} ₽")


if __name__ == "__main__":
    app = BaseView()
    app.mainloop()
