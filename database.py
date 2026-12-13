"""SQLite persistence layer: schema, validation, CRUD and demo data."""
import csv
import math
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta

import pandas as pd

import config


class ValidationError(ValueError):
    """Raised when user input is invalid. The message is safe to show to the user."""


# ---------------------------------------------------------------- connection
@contextmanager
def get_conn():
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    category TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    unit_price REAL NOT NULL CHECK (unit_price > 0),
    cost_price REAL NOT NULL CHECK (cost_price >= 0),
    reorder_level INTEGER NOT NULL CHECK (reorder_level >= 0),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT DEFAULT '',
    email TEXT DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Retail',
    city TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_date TEXT NOT NULL,
    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    product_name TEXT NOT NULL,
    customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    unit_cost REAL NOT NULL DEFAULT 0,
    total REAL NOT NULL,
    note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    expense_date TEXT NOT NULL,
    category TEXT NOT NULL,
    amount REAL NOT NULL CHECK (amount > 0),
    description TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(sale_date);
CREATE INDEX IF NOT EXISTS idx_sales_customer ON sales(customer_id);
"""


# ---------------------------------------------------------------- validation
def _text(value, field, required=True, max_len=100):
    v = re.sub(r"\s+", " ", str(value or "")).strip()
    if required and not v:
        raise ValidationError(f"{field} is required.")
    if len(v) > max_len:
        raise ValidationError(f"{field} must be at most {max_len} characters.")
    return v


def _int(value, field, minimum=0):
    try:
        f = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a whole number.")
    if not math.isfinite(f) or f != int(f):
        raise ValidationError(f"{field} must be a whole number.")
    if int(f) < minimum:
        raise ValidationError(f"{field} must be at least {minimum}.")
    return int(f)


def _float(value, field, minimum=0.0, exclusive=False):
    try:
        f = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a number.")
    if not math.isfinite(f):
        raise ValidationError(f"{field} must be a valid number.")
    if (f <= minimum) if exclusive else (f < minimum):
        raise ValidationError(f"{field} must be {'greater than' if exclusive else 'at least'} {minimum:g}.")
    return round(f, 2)


def _date(value, field, allow_future=False):
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, str):
        try:
            value = date.fromisoformat(value)
        except ValueError:
            raise ValidationError(f"{field} must be a valid date (YYYY-MM-DD).")
    if not isinstance(value, date):
        raise ValidationError(f"{field} must be a valid date.")
    if not allow_future and value > date.today():
        raise ValidationError(f"{field} cannot be in the future.")
    return value.isoformat()


def _phone(value):
    v = _text(value, "Phone", required=False, max_len=20)
    if v and not re.fullmatch(r"[0-9+\-\s()]{7,20}", v):
        raise ValidationError("Phone may contain only digits, spaces, + - ( ) and be 7-20 characters long.")
    return v


def _email(value):
    v = _text(value, "Email", required=False, max_len=100)
    if v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
        raise ValidationError("Email address is not valid.")
    return v


# -------------------------------------------------------------- init / demo
SEED_PRODUCTS = [  # name, category, qty, price, cost, reorder level
    ("Basmati Rice 5kg", "Grocery", 42, 1450, 1180, 15),
    ("Cooking Oil 1L", "Grocery", 9, 520, 450, 20),
    ("Sugar 1kg", "Grocery", 60, 155, 138, 25),
    ("Tea Pack 475g", "Beverages", 28, 890, 740, 12),
    ("Cola 1.5L", "Beverages", 75, 170, 128, 30),
    ("Mineral Water 1.5L", "Beverages", 120, 90, 60, 40),
    ("Shampoo 400ml", "Personal Care", 6, 640, 480, 10),
    ("Hand Wash 250ml", "Personal Care", 34, 260, 175, 12),
    ("Detergent Powder 1kg", "Household", 22, 430, 340, 10),
    ("Dishwash Liquid 500ml", "Household", 4, 310, 225, 8),
    ("Potato Chips Family Pack", "Snacks", 48, 120, 84, 20),
    ("Chocolate Biscuits", "Snacks", 55, 70, 48, 25),
    ("Notebook 200 Pages", "Stationery", 40, 180, 120, 15),
    ("Ball Pen Pack of 10", "Stationery", 10, 150, 95, 12),
]
SEED_CUSTOMERS = [  # fictional people only
    ("Ahmed Raza", "0300-0000001", "ahmed.raza@example.com", "Retail", "Faisalabad"),
    ("Sana Malik", "0300-0000002", "sana.malik@example.com", "Retail", "Faisalabad"),
    ("Bilal Hussain", "0300-0000003", "bilal.h@example.com", "Wholesale", "Faisalabad"),
    ("Ayesha Khan", "0300-0000004", "ayesha.khan@example.com", "Retail", "Jhang"),
    ("Usman Tariq", "0300-0000005", "usman.t@example.com", "Retail", "Faisalabad"),
    ("Fatima Noor", "0300-0000006", "fatima.noor@example.com", "Online", "Lahore"),
    ("Hamza Sheikh", "0300-0000007", "hamza.s@example.com", "Walk-in", "Faisalabad"),
    ("Zainab Iqbal", "0300-0000008", "zainab.i@example.com", "Online", "Multan"),
    ("Imran Butt", "0300-0000009", "imran.butt@example.com", "Wholesale", "Faisalabad"),
    ("Mariam Aslam", "0300-0000010", "mariam.a@example.com", "Retail", "Faisalabad"),
    ("Kashif Mehmood", "0300-0000011", "kashif.m@example.com", "Walk-in", "Sargodha"),
    ("Noor-ul-Ain", "0300-0000012", "noor.ain@example.com", "Online", "Faisalabad"),
]
# category, day-of-month offset (days before month end marker), amounts for 4 months (newest first)
SEED_EXPENSES = [
    ("Rent", 20, [30000, 30000, 30000, 30000], "Shop rent"),
    ("Electricity", 12, [11800, 10400, 9200, 8900], "Electricity bill"),
    ("Salaries", 5, [35000, 35000, 35000, 33000], "Staff salaries"),
    ("Transport", 15, [6200, 5800, 6900, 5400], "Delivery and transport"),
    ("Marketing", 9, [4500, 3000, 5200, 2500], "Flyers and social media ads"),
    ("Miscellaneous", 7, [2800, 3100, 2200, 2600], "Cleaning, packaging, misc."),
    ("Maintenance", 17, [0, 1500, 0, 2200], "Shop repairs"),
]


def init_db():
    """Create tables and load demo data on first run only."""
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        seeded = conn.execute("SELECT value FROM meta WHERE key='data_mode'").fetchone()
        if seeded is None:
            _seed(conn)


def _seed(conn):
    today = date.today()
    conn.executemany(
        "INSERT INTO products(name,category,quantity,unit_price,cost_price,reorder_level) VALUES (?,?,?,?,?,?)",
        SEED_PRODUCTS,
    )
    conn.executemany(
        "INSERT INTO customers(name,phone,email,category,city) VALUES (?,?,?,?,?)", SEED_CUSTOMERS
    )
    products = {r["name"]: r for r in conn.execute("SELECT * FROM products")}
    customers = {r["name"]: r["id"] for r in conn.execute("SELECT id,name FROM customers")}
    if config.SAMPLE_DATA_PATH.exists():
        with open(config.SAMPLE_DATA_PATH, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                p = products.get(row["product"])
                if p is None:
                    continue
                qty = int(row["quantity"])
                d = (today - timedelta(days=int(row["days_ago"]))).isoformat()
                conn.execute(
                    "INSERT INTO sales(sale_date,product_id,product_name,customer_id,quantity,unit_price,unit_cost,total) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (d, p["id"], p["name"], customers.get(row["customer"] or None), qty,
                     p["unit_price"], p["cost_price"], round(qty * p["unit_price"], 2)),
                )
    for category, offset, amounts, desc in SEED_EXPENSES:
        for m, amount in enumerate(amounts):
            if amount:
                d = (today - timedelta(days=30 * m + offset)).isoformat()
                conn.execute(
                    "INSERT INTO expenses(expense_date,category,amount,description) VALUES (?,?,?,?)",
                    (d, category, amount, desc),
                )
    conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES ('data_mode','demo')")


def _wipe(conn):
    for table in ("sales", "expenses", "customers", "products"):
        conn.execute(f"DELETE FROM {table}")
    conn.execute("DELETE FROM sqlite_sequence")


def reset_demo():
    """Replace ALL data with the fictional demo data set."""
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _wipe(conn)
        _seed(conn)


def clear_all():
    """Delete ALL records so the user can start with their own business data."""
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _wipe(conn)
        conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES ('data_mode','empty')")


def data_mode():
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM meta WHERE key='data_mode'").fetchone()
    return row["value"] if row else "empty"


# ------------------------------------------------------------------ products
def list_products() -> pd.DataFrame:
    with get_conn() as conn:
        return pd.read_sql_query("SELECT id,name,category,quantity,unit_price,cost_price,reorder_level FROM products ORDER BY name", conn)


def get_product(product_id):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM products WHERE id=?", (int(product_id),)).fetchone()
    return dict(row) if row else None


def _product_values(name, category, quantity, unit_price, cost_price, reorder_level):
    name = _text(name, "Product name", max_len=80)
    category = _text(category, "Category", max_len=40)
    quantity = _int(quantity, "Stock quantity", 0)
    unit_price = _float(unit_price, "Unit price", 0, exclusive=True)
    cost_price = _float(cost_price, "Cost price", 0)
    reorder_level = _int(reorder_level, "Reorder level", 0)
    if cost_price > unit_price:
        raise ValidationError("Cost price is higher than the selling price. Please check both values.")
    return name, category, quantity, unit_price, cost_price, reorder_level


def add_product(name, category, quantity, unit_price, cost_price, reorder_level):
    vals = _product_values(name, category, quantity, unit_price, cost_price, reorder_level)
    try:
        with get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO products(name,category,quantity,unit_price,cost_price,reorder_level) VALUES (?,?,?,?,?,?)", vals)
            return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValidationError("A product with this name already exists.")


def update_product(product_id, name, category, quantity, unit_price, cost_price, reorder_level):
    vals = _product_values(name, category, quantity, unit_price, cost_price, reorder_level)
    try:
        with get_conn() as conn:
            cur = conn.execute(
                "UPDATE products SET name=?,category=?,quantity=?,unit_price=?,cost_price=?,reorder_level=? WHERE id=?",
                (*vals, int(product_id)))
            if cur.rowcount == 0:
                raise ValidationError("Product not found.")
    except sqlite3.IntegrityError:
        raise ValidationError("Another product already uses this name.")


def delete_product(product_id):
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM products WHERE id=?", (int(product_id),))
        if cur.rowcount == 0:
            raise ValidationError("Product not found.")


# ----------------------------------------------------------------- customers
def list_customers() -> pd.DataFrame:
    with get_conn() as conn:
        return pd.read_sql_query("SELECT id,name,phone,email,category,city,created_at FROM customers ORDER BY name", conn)


def get_customer(customer_id):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM customers WHERE id=?", (int(customer_id),)).fetchone()
    return dict(row) if row else None


def add_customer(name, phone, email, category, city):
    vals = (_text(name, "Customer name", max_len=80), _phone(phone), _email(email),
            _text(category, "Category", max_len=30), _text(city, "City", required=False, max_len=50))
    with get_conn() as conn:
        return conn.execute("INSERT INTO customers(name,phone,email,category,city) VALUES (?,?,?,?,?)", vals).lastrowid


def update_customer(customer_id, name, phone, email, category, city):
    vals = (_text(name, "Customer name", max_len=80), _phone(phone), _email(email),
            _text(category, "Category", max_len=30), _text(city, "City", required=False, max_len=50))
    with get_conn() as conn:
        cur = conn.execute("UPDATE customers SET name=?,phone=?,email=?,category=?,city=? WHERE id=?", (*vals, int(customer_id)))
        if cur.rowcount == 0:
            raise ValidationError("Customer not found.")


def delete_customer(customer_id):
    """Deletes the customer. Their past sales stay in the books as 'Walk-in / Unknown'."""
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM customers WHERE id=?", (int(customer_id),))
        if cur.rowcount == 0:
            raise ValidationError("Customer not found.")


# --------------------------------------------------------------------- sales
def add_sale(product_id, quantity, unit_price, sale_date, customer_id=None, note=""):
    """Record a sale and reduce stock in a single transaction."""
    quantity = _int(quantity, "Quantity", 1)
    unit_price = _float(unit_price, "Unit price", 0, exclusive=True)
    sale_date = _date(sale_date, "Sale date")
    note = _text(note, "Note", required=False, max_len=200)
    product_id = int(product_id) if product_id is not None else None
    customer_id = int(customer_id) if customer_id is not None else None
    with get_conn() as conn:
        p = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if p is None:
            raise ValidationError("Please select a valid product.")
        if quantity > p["quantity"]:
            raise ValidationError(f"Only {p['quantity']} units of '{p['name']}' are in stock.")
        if customer_id is not None and conn.execute("SELECT 1 FROM customers WHERE id=?", (customer_id,)).fetchone() is None:
            raise ValidationError("Selected customer no longer exists.")
        conn.execute(
            "INSERT INTO sales(sale_date,product_id,product_name,customer_id,quantity,unit_price,unit_cost,total,note) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (sale_date, p["id"], p["name"], customer_id, quantity, unit_price, p["cost_price"],
             round(quantity * unit_price, 2), note))
        conn.execute("UPDATE products SET quantity = quantity - ? WHERE id=?", (quantity, p["id"]))


def list_sales() -> pd.DataFrame:
    q = """SELECT s.id, s.sale_date, s.product_id, s.product_name,
                  COALESCE(p.category,'Uncategorised') AS category,
                  s.customer_id, COALESCE(c.name,'Walk-in / Unknown') AS customer_name,
                  s.quantity, s.unit_price, s.unit_cost, s.total,
                  s.quantity * s.unit_cost AS cogs, s.note
           FROM sales s
           LEFT JOIN customers c ON c.id = s.customer_id
           LEFT JOIN products p ON p.id = s.product_id
           ORDER BY s.sale_date DESC, s.id DESC"""
    with get_conn() as conn:
        df = pd.read_sql_query(q, conn)
    df["sale_date"] = pd.to_datetime(df["sale_date"])
    return df


def delete_sale(sale_id, restore_stock=True):
    with get_conn() as conn:
        s = conn.execute("SELECT * FROM sales WHERE id=?", (int(sale_id),)).fetchone()
        if s is None:
            raise ValidationError("Sale not found.")
        conn.execute("DELETE FROM sales WHERE id=?", (int(sale_id),))
        if restore_stock and s["product_id"] is not None:
            conn.execute("UPDATE products SET quantity = quantity + ? WHERE id=?", (s["quantity"], s["product_id"]))


# ------------------------------------------------------------------ expenses
def add_expense(expense_date, category, amount, description=""):
    vals = (_date(expense_date, "Expense date"), _text(category, "Category", max_len=40),
            _float(amount, "Amount", 0, exclusive=True), _text(description, "Description", required=False, max_len=200))
    with get_conn() as conn:
        conn.execute("INSERT INTO expenses(expense_date,category,amount,description) VALUES (?,?,?,?)", vals)


def list_expenses() -> pd.DataFrame:
    with get_conn() as conn:
        df = pd.read_sql_query("SELECT id, expense_date, category, amount, description FROM expenses ORDER BY expense_date DESC, id DESC", conn)
    df["expense_date"] = pd.to_datetime(df["expense_date"])
    return df


def delete_expense(expense_id):
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM expenses WHERE id=?", (int(expense_id),))
        if cur.rowcount == 0:
            raise ValidationError("Expense not found.")
