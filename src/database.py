import os
import sqlite3
import hashlib

DB_DIR = "data"
DB_PATH = os.path.join(DB_DIR, "laundry.db")

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

_MIGRATED_PATHS = set()

def ensure_schema(conn):
    cur = conn.cursor()
    for tbl, col_def in [
        ("transactions", "paid_at DATETIME"),
        ("transactions", "payment_method TEXT DEFAULT 'CASH'"),
        ("transactions", "pickup_date TEXT"),
        ("transactions", "receipt_note TEXT DEFAULT ''"),
        ("transactions", "discount_amount REAL DEFAULT 0"),
        ("transactions", "delivery_fee REAL DEFAULT 0"),
        ("transactions", "cash_received REAL DEFAULT 0"),
        ("transactions", "rack_location TEXT DEFAULT ''"),
        ("transactions", "qris_ref TEXT DEFAULT ''"),
        ("transaction_items", "note TEXT DEFAULT ''"),
        ("expenses", "recorded_by TEXT DEFAULT 'admin'"),
        ("services", "stock REAL DEFAULT 0"),
    ]:
        try:
            cur.execute(f"ALTER TABLE {tbl} ADD COLUMN {col_def}")
        except sqlite3.OperationalError:
            pass
    conn.commit()

def get_connection():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA wal_autocheckpoint=100")
        conn.execute("PRAGMA busy_timeout=30000")
    except sqlite3.DatabaseError:
        conn.close()
        import shutil
        from datetime import datetime
        corrupt_bak = f"{DB_PATH}.corrupt_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        for ext in ("", "-wal", "-shm"):
            if os.path.exists(DB_PATH + ext):
                try: shutil.move(DB_PATH + ext, corrupt_bak + ext)
                except Exception: pass
        conn = sqlite3.connect(DB_PATH, timeout=30.0)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
    conn.row_factory = sqlite3.Row
    abs_p = os.path.abspath(DB_PATH)
    if abs_p not in _MIGRATED_PATHS:
        try:
            ensure_schema(conn)
            _MIGRATED_PATHS.add(abs_p)
        except Exception:
            pass
    return conn

def safe_add_column(cur, table, col_def):
    try:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {col_def}")
    except sqlite3.OperationalError:
        pass

def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL)")
    cur.execute("CREATE TABLE IF NOT EXISTS customers (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
    cur.execute("CREATE TABLE IF NOT EXISTS services (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, unit TEXT NOT NULL, price REAL NOT NULL, estimated_hours INTEGER DEFAULT 24, stock REAL DEFAULT 0)")
    cur.execute("CREATE TABLE IF NOT EXISTS transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_code TEXT UNIQUE NOT NULL, customer_id INTEGER NOT NULL, service_id INTEGER NOT NULL, weight_or_qty REAL NOT NULL, total_amount REAL NOT NULL, payment_status TEXT NOT NULL, laundry_status TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP, paid_at DATETIME)")
    cur.execute("CREATE TABLE IF NOT EXISTS expenses (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, category TEXT NOT NULL, amount REAL NOT NULL, recorded_by TEXT DEFAULT 'admin', created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")

    safe_add_column(cur, "transactions", "paid_at DATETIME")
    safe_add_column(cur, "transactions", "payment_method TEXT DEFAULT 'CASH'")
    safe_add_column(cur, "transactions", "pickup_date TEXT")
    safe_add_column(cur, "transactions", "receipt_note TEXT DEFAULT ''")
    safe_add_column(cur, "transactions", "discount_amount REAL DEFAULT 0")
    safe_add_column(cur, "transactions", "delivery_fee REAL DEFAULT 0")
    safe_add_column(cur, "transactions", "cash_received REAL DEFAULT 0")
    safe_add_column(cur, "transactions", "rack_location TEXT DEFAULT ''")
    safe_add_column(cur, "transactions", "qris_ref TEXT DEFAULT ''")
    cur.execute("CREATE TABLE IF NOT EXISTS transaction_items (id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_code TEXT NOT NULL, service_id INTEGER NOT NULL, qty REAL NOT NULL, price REAL NOT NULL, subtotal REAL NOT NULL)")
    safe_add_column(cur, "transaction_items", "note TEXT DEFAULT ''")
    safe_add_column(cur, "expenses", "recorded_by TEXT DEFAULT 'admin'")
    safe_add_column(cur, "services", "stock REAL DEFAULT 0")

    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", [
            ("admin", hash_pw("OwnerLP#2026"), "ADMIN"),
            ("kasir", hash_pw("kasir123"), "KASIR")
        ])

    items = [
        ("Cuci Komplit Reguler", "kg", 7000, 48),
        ("Cuci Komplit Express", "kg", 12000, 6),
        ("Cuci Kering Lipat", "kg", 5000, 24),
        ("Setrika Saja", "kg", 5000, 24),
        ("Bedcover Besar", "pcs", 25000, 72),
        ("Cuci Karpet", "m", 2000, 48),
        ("Isi Ulang Aqua Galon", "galon", 20000, 0),
        ("Gas LPG 3kg", "tabung", 22000, 0),
    ]
    for name, unit, price, hours in items:
        if not cur.execute("SELECT id FROM services WHERE name = ?", (name,)).fetchone():
            cur.execute("INSERT INTO services (name, unit, price, estimated_hours, stock) VALUES (?, ?, ?, ?, 0)", (name, unit, price, hours))

    conn.commit()
    conn.close()

def init_settings():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    defaults = [
        ("header_1", "LAUNDRY BERSIH"),
        ("header_2", "Jl. Contoh Alamat No. 123"),
        ("footer_1", "Terima Kasih Atas Kunjungan"),
        ("footer_2", "Simpan Struk Ini Sebagai"),
        ("footer_3", "Bukti Pengambilan"),
        ("paper_width", "32"),
        ("invoice_prefix", "INV")
    ]
    for k, v in defaults:
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))
    conn.commit()
    conn.close()

def init_stock():
    conn = get_connection()
    cur = conn.cursor()
    safe_add_column(cur, "services", "stock REAL DEFAULT 0")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS stock_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_id INTEGER NOT NULL,
            type TEXT NOT NULL,
            qty REAL NOT NULL,
            note TEXT,
            recorded_by TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()
