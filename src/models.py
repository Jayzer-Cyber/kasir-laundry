from datetime import datetime
from src.database import get_connection, hash_pw

def authenticate_user(username, password):
    conn = get_connection()
    cur = conn.cursor()
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", [
            ("admin", hash_pw("admin123"), "ADMIN"),
            ("kasir", hash_pw("kasir123"), "KASIR")
        ])
        conn.commit()
    row = cur.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, hash_pw(password))).fetchone()
    conn.close()
    return row

def add_user(username, password, role):
    conn = get_connection()
    try:
        conn.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", (username, hash_pw(password), role))
        conn.commit()
        ok = True
    except Exception:
        ok = False
    conn.close()
    return ok

def get_all_services():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM services ORDER BY id ASC").fetchall()
    conn.close()
    return rows

def add_service(name, unit, price, hours):
    conn = get_connection()
    conn.execute("INSERT INTO services (name, unit, price, estimated_hours) VALUES (?, ?, ?, ?)", (name, unit, price, hours))
    conn.commit()
    conn.close()

def update_service_price(service_id, new_price):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE services SET price = ? WHERE id = ?", (new_price, service_id))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok

def get_or_create_customer(name, phone):
    conn = get_connection()
    cur = conn.cursor()
    row = cur.execute("SELECT id FROM customers WHERE LOWER(name) = LOWER(?) AND phone = ?", (name, phone)).fetchone()
    if row:
        cid = row["id"]
    else:
        cur.execute("INSERT INTO customers (name, phone) VALUES (?, ?)", (name, phone))
        cid = cur.lastrowid
        conn.commit()
    conn.close()
    return cid

def create_transaction(inv, cid, sid, qty, total, pay_status, initial_status="ANTREAN"):
    conn = get_connection()
    paid_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if pay_status == "LUNAS" else None
    conn.execute(
        "INSERT INTO transactions (invoice_code, customer_id, service_id, weight_or_qty, total_amount, payment_status, laundry_status, paid_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (inv, cid, sid, qty, total, pay_status, initial_status, paid_at)
    )
    conn.commit()
    conn.close()

def get_transactions(limit=20):
    conn = get_connection()
    rows = conn.execute(
        "SELECT t.*, c.name AS customer_name, c.phone AS customer_phone, s.name AS service_name, s.unit FROM transactions t JOIN customers c ON t.customer_id = c.id JOIN services s ON t.service_id = s.id ORDER BY t.created_at DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return rows

def get_transaction_by_invoice(inv):
    conn = get_connection()
    row = conn.execute(
        "SELECT t.*, c.name AS customer_name, s.name AS service_name, s.unit FROM transactions t JOIN customers c ON t.customer_id = c.id JOIN services s ON t.service_id = s.id WHERE t.invoice_code = ?",
        (inv,)
    ).fetchone()[0]
    conn.close()
    return row

def update_transaction_status(inv, l_stat=None, p_stat=None):
    conn = get_connection()
    cur = conn.cursor()
    if l_stat:
        cur.execute("UPDATE transactions SET laundry_status = ? WHERE invoice_code = ?", (l_stat, inv))
    if p_stat == "LUNAS":
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute("UPDATE transactions SET payment_status = 'LUNAS', paid_at = COALESCE(paid_at, ?) WHERE invoice_code = ?", (now_str, inv))
    elif p_stat == "BELUM_LUNAS":
        cur.execute("UPDATE transactions SET payment_status = 'BELUM_LUNAS', paid_at = NULL WHERE invoice_code = ?", (inv,))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok

def add_expense(title, category, amount, recorded_by):
    conn = get_connection()
    conn.execute("INSERT INTO expenses (title, category, amount, recorded_by) VALUES (?, ?, ?, ?)", (title, category, amount, recorded_by))
    conn.commit()
    conn.close()

def get_recent_expenses(limit=15):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM expenses ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return rows

def get_financial_summary(month=None):
    conn = get_connection()
    if month:
        inc = conn.execute("SELECT COALESCE(SUM(total_amount), 0) FROM transactions WHERE payment_status = 'LUNAS' AND strftime('%Y-%m', paid_at) = ?", (month,)).fetchone()[0]
        piu = conn.execute("SELECT COALESCE(SUM(total_amount), 0) FROM transactions WHERE payment_status = 'BELUM_LUNAS' AND strftime('%Y-%m', created_at) = ?", (month,)).fetchone()[0]
        exp = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE strftime('%Y-%m', created_at) = ?", (month,)).fetchone()[0]
    else:
        inc = conn.execute("SELECT COALESCE(SUM(total_amount), 0) FROM transactions WHERE payment_status = 'LUNAS'").fetchone()[0]
        piu = conn.execute("SELECT COALESCE(SUM(total_amount), 0) FROM transactions WHERE payment_status = 'BELUM_LUNAS'").fetchone()[0]
        exp = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM expenses").fetchone()[0]
    conn.close()
    return {"income_lunas": inc, "piutang": piu, "expense": exp, "net_profit": inc - exp}

def get_receipt_settings():
    conn = get_connection()
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}

def update_receipt_settings(h1, h2, f1, f2, f3):
    conn = get_connection()
    data = [("header_1", h1), ("header_2", h2), ("footer_1", f1), ("footer_2", f2), ("footer_3", f3)]
    conn.executemany("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", data)
    conn.commit()
    conn.close()

def adjust_stock(service_id, log_type, qty, note, recorded_by):
    conn = get_connection()
    cur = conn.cursor()
    if log_type == "MASUK":
        cur.execute("UPDATE services SET stock = COALESCE(stock, 0) + ? WHERE id = ?", (qty, service_id))
    else:
        cur.execute("UPDATE services SET stock = COALESCE(stock, 0) - ? WHERE id = ?", (qty, service_id))
    cur.execute(
        "INSERT INTO stock_logs (service_id, type, qty, note, recorded_by) VALUES (?, ?, ?, ?, ?)",
        (service_id, log_type, qty, note, recorded_by)
    )
    conn.commit()
    conn.close()

def get_retail_stock_summary():
    conn = get_connection()
    items = conn.execute("SELECT * FROM services WHERE estimated_hours = 0 ORDER BY id ASC").fetchall()
    result = []
    for it in items:
        sid = it["id"]
        masuk = conn.execute("SELECT COALESCE(SUM(qty), 0) FROM stock_logs WHERE service_id = ? AND type = 'MASUK'", (sid,)).fetchone()
        terjual = conn.execute("SELECT COALESCE(SUM(qty), 0) FROM stock_logs WHERE service_id = ? AND type = 'TERJUAL'", (sid,)).fetchone()
        pakai = conn.execute("SELECT COALESCE(SUM(qty), 0) FROM stock_logs WHERE service_id = ? AND type = 'PAKAI_LAUNDRY'", (sid,)).fetchone()
        result.append({
            "id": sid,
            "name": it["name"],
            "unit": it["unit"],
            "masuk": masuk,
            "terjual": terjual,
            "pakai": pakai,
            "sisa_sistem": it["stock"] or 0
        })
    conn.close()
    return result
