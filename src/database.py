import os
import sqlite3
import hashlib

DB_DIR = "data"
DB_PATH = os.path.join(DB_DIR, "laundry.db")

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def get_connection():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL)")
    cur.execute("CREATE TABLE IF NOT EXISTS customers (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
    cur.execute("CREATE TABLE IF NOT EXISTS services (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, unit TEXT NOT NULL, price REAL NOT NULL, estimated_hours INTEGER DEFAULT 24)")
    cur.execute("CREATE TABLE IF NOT EXISTS transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_code TEXT UNIQUE NOT NULL, customer_id INTEGER NOT NULL, service_id INTEGER NOT NULL, weight_or_qty REAL NOT NULL, total_amount REAL NOT NULL, payment_status TEXT NOT NULL, laundry_status TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP, paid_at DATETIME)")
    cur.execute("CREATE TABLE IF NOT EXISTS expenses (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, category TEXT NOT NULL, amount REAL NOT NULL, recorded_by TEXT DEFAULT 'admin', created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")

    # Migrasi kolom aman
    t_cols = [r[1] for r in cur.execute("PRAGMA table_info(transactions)").fetchall()]
    if "paid_at" not in t_cols:
        cur.execute("ALTER TABLE transactions ADD COLUMN paid_at DATETIME")
        cur.execute("UPDATE transactions SET paid_at = created_at WHERE payment_status = 'LUNAS'")

    e_cols = [r[1] for r in cur.execute("PRAGMA table_info(expenses)").fetchall()]
    if "recorded_by" not in e_cols:
        cur.execute("ALTER TABLE expenses ADD COLUMN recorded_by TEXT DEFAULT 'admin'")

    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", [
            ("admin", hash_pw("admin123"), "ADMIN"),
            ("kasir", hash_pw("kasir123"), "KASIR")
        ])

    if cur.execute("SELECT COUNT(*) FROM services").fetchone()[0] == 0:
        cur.executemany("INSERT INTO services (name, unit, price, estimated_hours) VALUES (?, ?, ?, ?)", [
            ("Cuci Komplit Reguler", "kg", 7000, 48),
            ("Cuci Komplit Express", "kg", 12000, 6),
            ("Cuci Kering Lipat", "kg", 5000, 24),
            ("Setrika Saja", "kg", 5000, 24),
            ("Bedcover Besar", "pcs", 25000, 72),
            ("Isi Ulang Aqua Galon", "galon", 20000, 0),
            ("Gas LPG 3kg", "tabung", 22000, 0),
        ])
    else:
        # Tambahkan Aqua & Gas jika database lama belum memilikinya
        for item in [("Isi Ulang Aqua Galon", "galon", 20000, 0), ("Gas LPG 3kg", "tabung", 22000, 0)]:
            exists = cur.execute("SELECT id FROM services WHERE name = ?", (item[0],)).fetchone()
            if not exists:
                cur.execute("INSERT INTO services (name, unit, price, estimated_hours) VALUES (?, ?, ?, ?)", item)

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
        ("footer_3", "Bukti Pengambilan")
    ]
    for k, v in defaults:
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))
    conn.commit()
    conn.close()

def init_stock():
    conn = get_connection()
    cur = conn.cursor()
    s_cols = [r for r in cur.execute("PRAGMA table_info(services)").fetchall()]
    if "stock" not in s_cols:
        cur.execute("ALTER TABLE services ADD COLUMN stock REAL DEFAULT 0")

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
