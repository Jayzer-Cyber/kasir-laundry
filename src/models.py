from src.database import get_connection, hash_pw

def authenticate_user(username, password):
    conn = get_connection()
    cur = conn.cursor()
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", [
            ("admin", hash_pw("OwnerLP#2026"), "ADMIN"),
            ("kasir", hash_pw("kasir123"), "KASIR")
        ])
        conn.commit()
    row = cur.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, hash_pw(password))).fetchone()
    conn.close()
    return row

def add_user(username, password, role):
    try:
        conn = get_connection()
        conn.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", (username, hash_pw(password), role))
        conn.commit()
        conn.close()
        return True
    except Exception:
        return False

def get_all_services():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM services ORDER BY id ASC").fetchall()
    conn.close()
    return rows

def update_service_price(sid, new_price):
    conn = get_connection()
    conn.execute("UPDATE services SET price = ? WHERE id = ?", (new_price, sid))
    conn.commit()
    conn.close()

def add_service(name, unit, price, hours):
    conn = get_connection()
    conn.execute("INSERT INTO services (name, unit, price, estimated_hours, stock) VALUES (?, ?, ?, ?, 0)", (name, unit, price, hours))
    conn.commit()
    conn.close()

def get_customers_summary():
    conn = get_connection()
    rows = conn.execute("""
        SELECT c.id, c.name, COALESCE(c.phone, '-') AS phone,
               COUNT(t.id) AS total_tx
        FROM customers c
        LEFT JOIN transactions t ON t.customer_id = c.id
        WHERE c.name NOT IN ('Pelanggan', 'Pembeli Umum')
        GROUP BY c.id
        ORDER BY c.name ASC
    """).fetchall()
    conn.close()
    return rows

def get_all_customers():
    conn = get_connection()
    rows = conn.execute("""
        SELECT id, name, COALESCE(phone, '') AS phone
        FROM customers
        WHERE name NOT IN ('Pelanggan', 'Pembeli Umum')
        ORDER BY name ASC
    """).fetchall()
    conn.close()
    return rows

def get_or_create_customer(name, phone):
    conn = get_connection()
    cur = conn.cursor()
    row = cur.execute("SELECT id, COALESCE(phone, '') AS phone FROM customers WHERE LOWER(name) = LOWER(?)", (name,)).fetchone()
    if row:
        cid = row["id"]
        if phone and phone != "-" and phone != row["phone"]:
            cur.execute("UPDATE customers SET phone = ? WHERE id = ?", (phone, cid))
            conn.commit()
    else:
        cur.execute("INSERT INTO customers (name, phone) VALUES (?, ?)", (name, phone))
        cid = cur.lastrowid
        conn.commit()
    conn.close()
    return cid

def create_transaction(inv, cid, sid, qty, total, pay_status, laundry_status, pay_method="CASH", pickup_date=None):
    conn = get_connection()
    paid_at = "datetime('now', 'localtime')" if pay_status == "LUNAS" else "NULL"
    conn.execute(
        f"INSERT INTO transactions (invoice_code, customer_id, service_id, weight_or_qty, total_amount, payment_status, laundry_status, created_at, paid_at, payment_method, pickup_date, receipt_note) VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'), {paid_at}, ?, ?, ?)",
        (inv, cid, sid, qty, total, pay_status, laundry_status, pay_method, pickup_date)
    )
    conn.commit()
    conn.close()

def get_transactions(limit=25):
    conn = get_connection()
    rows = conn.execute("""
        SELECT t.*, c.name AS customer_name, c.phone AS customer_phone, s.name AS service_name, s.unit
        FROM transactions t
        JOIN customers c ON t.customer_id = c.id
        JOIN services s ON t.service_id = s.id
        ORDER BY t.id DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return rows

def get_transaction_by_invoice(inv):
    conn = get_connection()
    row = conn.execute("""
        SELECT t.*, c.name AS customer_name, c.phone AS customer_phone, s.name AS service_name, s.unit
        FROM transactions t
        JOIN customers c ON t.customer_id = c.id
        JOIN services s ON t.service_id = s.id
        WHERE t.invoice_code = ?
    """, (inv,)).fetchone()
    conn.close()
    return row

def update_transaction_status(inv, laundry_status=None, payment_status=None, pay_method=None, qris_ref=''):
    conn = get_connection()
    if laundry_status:
        conn.execute("UPDATE transactions SET laundry_status = ? WHERE invoice_code = ?", (laundry_status, inv))
    if payment_status:
        if payment_status == "LUNAS":
            pm = pay_method or "CASH"
            conn.execute("UPDATE transactions SET payment_status = 'LUNAS', payment_method = ?, qris_ref = COALESCE(NULLIF(?, ''), qris_ref), paid_at = COALESCE(paid_at, datetime('now', 'localtime')) WHERE invoice_code = ?", (pm, (qris_ref or '').strip() if pm=='QRIS' else '', inv))
        else:
            conn.execute("UPDATE transactions SET payment_status = ? WHERE invoice_code = ?", (payment_status, inv))
    conn.commit()
    conn.close()

def add_expense(title, category, amount, recorded_by="admin"):
    conn = get_connection()
    conn.execute("INSERT INTO expenses (title, category, amount, recorded_by, created_at) VALUES (?, ?, ?, ?, datetime('now', 'localtime'))", (title, category, amount, recorded_by))
    conn.commit()
    conn.close()

def get_recent_expenses(limit=15):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM expenses ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return rows

def get_financial_summary(month_filter=None):
    conn = get_connection()
    if month_filter:
        inc = conn.execute("SELECT COALESCE(SUM(total_amount),0) FROM transactions WHERE payment_status='LUNAS' AND strftime('%Y-%m', COALESCE(paid_at, created_at)) = ?", (month_filter,)).fetchone()[0]
        piu = conn.execute("SELECT COALESCE(SUM(total_amount),0) FROM transactions WHERE payment_status!='LUNAS' AND strftime('%Y-%m', created_at) = ?", (month_filter,)).fetchone()[0]
        exp = conn.execute("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE strftime('%Y-%m', created_at) = ?", (month_filter,)).fetchone()[0]
    else:
        inc = conn.execute("SELECT COALESCE(SUM(total_amount),0) FROM transactions WHERE payment_status='LUNAS'").fetchone()[0]
        piu = conn.execute("SELECT COALESCE(SUM(total_amount),0) FROM transactions WHERE payment_status!='LUNAS'").fetchone()[0]
        exp = conn.execute("SELECT COALESCE(SUM(amount),0) FROM expenses").fetchone()[0]
    conn.close()
    return {"income_lunas": inc, "piutang": piu, "expense": exp, "net_profit": inc - exp}

def get_receipt_settings():
    conn = get_connection()
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}

def update_receipt_settings(h1, h2, f1, f2, f3, width="32", prefix="INV", show_date="1", show_pickup="0"):
    conn = get_connection()
    data = [("header_1", h1), ("header_2", h2), ("footer_1", f1), ("footer_2", f2), ("footer_3", f3), ("paper_width", str(width)), ("invoice_prefix", prefix.strip().upper() or "INV"), ("show_pickup_date", "1" if str(show_date) == "1" else "0"), ("show_pickup_time", "1" if str(show_pickup) == "1" else "0")]
    conn.executemany("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", data)
    conn.commit()
    conn.close()

def adjust_stock(sid, log_type, qty, note="", recorded_by="admin"):
    conn = get_connection()
    delta = qty if log_type == "MASUK" else -qty
    conn.execute("UPDATE services SET stock = COALESCE(stock, 0) + ? WHERE id = ?", (delta, sid))
    conn.execute("INSERT INTO stock_logs (service_id, type, qty, note, recorded_by, created_at) VALUES (?, ?, ?, ?, ?, datetime('now', 'localtime'))", (sid, log_type, qty, note, recorded_by))
    conn.commit()
    conn.close()

def get_retail_stock_summary():
    conn = get_connection()
    items = conn.execute("SELECT id, name, unit, COALESCE(stock, 0) AS sisa_sistem FROM services WHERE estimated_hours = 0").fetchall()
    res = []
    for it in items:
        sid = it["id"]
        masuk = conn.execute("SELECT COALESCE(SUM(qty),0) FROM stock_logs WHERE service_id = ? AND type = 'MASUK'", (sid,)).fetchone()[0]
        terjual = conn.execute("SELECT COALESCE(SUM(qty),0) FROM stock_logs WHERE service_id = ? AND type = 'TERJUAL'", (sid,)).fetchone()[0]
        pakai = conn.execute("SELECT COALESCE(SUM(qty),0) FROM stock_logs WHERE service_id = ? AND type = 'PAKAI_LAUNDRY'", (sid,)).fetchone()[0]
        res.append({"id": sid, "name": it["name"], "unit": it["unit"], "masuk": masuk, "terjual": terjual, "pakai": pakai, "sisa_sistem": it["sisa_sistem"]})
    conn.close()
    return res

def get_report_by_date_range(start_date, end_date):
    conn = get_connection()
    txs = conn.execute("""
        SELECT t.*, c.name AS customer_name, c.phone AS customer_phone, s.name AS service_name, s.unit
        FROM transactions t
        JOIN customers c ON t.customer_id = c.id
        JOIN services s ON t.service_id = s.id
        WHERE date(t.created_at) BETWEEN date(?) AND date(?)
        ORDER BY t.id DESC
    """, (start_date, end_date)).fetchall()
    txs = [dict(r) for r in txs]
    for r in txs:
        it_rows = conn.execute("""
            SELECT ti.id, ti.service_id, ti.qty, ti.price, ti.subtotal,
                   COALESCE(s.name, '') AS service_name, COALESCE(s.unit, '') AS unit
            FROM transaction_items ti
            LEFT JOIN services s ON ti.service_id = s.id
            WHERE ti.invoice_code = ? ORDER BY ti.id ASC
        """, (r["invoice_code"],)).fetchall()
        r["items"] = [dict(x) for x in it_rows]

    exps = conn.execute("""
        SELECT * FROM expenses
        WHERE date(created_at) BETWEEN date(?) AND date(?)
        ORDER BY id DESC
    """, (start_date, end_date)).fetchall()

    for col, cdef in [("discount_amount", "REAL DEFAULT 0"), ("delivery_fee", "REAL DEFAULT 0"), ("cash_received", "REAL DEFAULT 0")]:
        try:
            conn.execute(f"ALTER TABLE transactions ADD COLUMN {col} {cdef}")
            conn.commit()
        except Exception:
            pass
    omzet_kotor = conn.execute("""
        SELECT COALESCE(SUM(total_amount),0) FROM transactions
        WHERE date(created_at) BETWEEN date(?) AND date(?)
    """, (start_date, end_date)).fetchone()[0]

    omzet_tunai = conn.execute("""
        SELECT COALESCE(SUM(total_amount),0) FROM transactions
        WHERE payment_status='LUNAS'
          AND date(created_at) BETWEEN date(?) AND date(?)
          AND date(COALESCE(paid_at, created_at)) BETWEEN date(?) AND date(?)
    """, (start_date, end_date, start_date, end_date)).fetchone()[0]

    omzet_pelunasan = conn.execute("""
        SELECT COALESCE(SUM(total_amount),0) FROM transactions
        WHERE payment_status='LUNAS'
          AND date(created_at) < date(?)
          AND date(COALESCE(paid_at, created_at)) BETWEEN date(?) AND date(?)
    """, (start_date, start_date, end_date)).fetchone()[0]

    piu = conn.execute("""
        SELECT COALESCE(SUM(total_amount),0) FROM transactions
        WHERE payment_status!='LUNAS' AND date(created_at) BETWEEN date(?) AND date(?)
    """, (start_date, end_date)).fetchone()[0]

    exp = conn.execute("""
        SELECT COALESCE(SUM(amount),0) FROM expenses
        WHERE date(created_at) BETWEEN date(?) AND date(?)
    """, (start_date, end_date)).fetchone()[0]

    cash_masuk = conn.execute("""
        SELECT COALESCE(SUM(total_amount),0) FROM transactions
        WHERE payment_status='LUNAS' AND COALESCE(payment_method,'CASH')='CASH'
          AND date(COALESCE(paid_at, created_at)) BETWEEN date(?) AND date(?)
    """, (start_date, end_date)).fetchone()[0]

    non_cash_masuk = conn.execute("""
        SELECT COALESCE(SUM(total_amount),0) FROM transactions
        WHERE payment_status='LUNAS' AND COALESCE(payment_method,'CASH')!='CASH'
          AND date(COALESCE(paid_at, created_at)) BETWEEN date(?) AND date(?)
    """, (start_date, end_date)).fetchone()[0]

    total_diskon = conn.execute("""
        SELECT COALESCE(SUM(discount_amount),0) FROM transactions
        WHERE date(created_at) BETWEEN date(?) AND date(?)
    """, (start_date, end_date)).fetchone()[0]

    total_ongkir = conn.execute("""
        SELECT COALESCE(SUM(delivery_fee),0) FROM transactions
        WHERE date(created_at) BETWEEN date(?) AND date(?)
    """, (start_date, end_date)).fetchone()[0]

    conn.close()
    total_kas_masuk = omzet_tunai + omzet_pelunasan
    return {
        "txs": txs,
        "exps": exps,
        "summary": {
            "omzet_kotor": omzet_kotor,
            "omzet_tunai": omzet_tunai,
            "omzet_pelunasan": omzet_pelunasan,
            "cash_masuk": cash_masuk,
            "non_cash_masuk": non_cash_masuk,
            "total_diskon": total_diskon,
            "total_ongkir": total_ongkir,
            "piutang": piu,
            "expense": exp,
            "net_profit": total_kas_masuk - exp
        }
    }

def edit_transaction_admin(inv, new_qty, new_pay_status, admin_user="admin", item_updates=None, laundry_status=None):
    if item_updates:
        conn = get_connection()
        cur = conn.cursor()
        tx = cur.execute("SELECT * FROM transactions WHERE invoice_code = ?", (inv,)).fetchone()
        if tx:
            items = cur.execute("SELECT ti.*, COALESCE(s.estimated_hours, 24) AS est_h FROM transaction_items ti LEFT JOIN services s ON ti.service_id = s.id WHERE ti.invoice_code = ? ORDER BY ti.id ASC", (inv,)).fetchall()
            new_total, sum_qty = 0.0, 0.0
            for it in items:
                iid, o_q = int(it["id"]), float(it["qty"])
                n_q = float(item_updates.get(iid, o_q))
                nsub = n_q * float(it["price"])
                cur.execute("UPDATE transaction_items SET qty = ?, subtotal = ? WHERE id = ?", (n_q, nsub, iid))
                if int(it["est_h"]) == 0 and abs(n_q - o_q) > 1e-6:
                    diff = o_q - n_q
                    cur.execute("UPDATE services SET stock = COALESCE(stock, 0) + ? WHERE id = ?", (diff, it["service_id"]))
                    cur.execute("INSERT INTO stock_logs (service_id, type, qty, note, recorded_by, created_at) VALUES (?, ?, ?, ?, ?, datetime('now', 'localtime'))", (it["service_id"], "MASUK" if diff > 0 else "TERJUAL", abs(diff), f"Koreksi nota {inv}", admin_user))
                new_total += nsub
                sum_qty += n_q
            paid_sql = ", paid_at = COALESCE(paid_at, datetime('now', 'localtime'))" if new_pay_status == "LUNAS" else ", paid_at = NULL"
            cur.execute(f"UPDATE transactions SET weight_or_qty = ?, total_amount = ?, payment_status = ?{paid_sql} WHERE invoice_code = ?", (sum_qty, new_total, new_pay_status, inv))
            if laundry_status in ("ANTREAN", "PROSES", "SIAP_DIAMBIL", "SUDAH_DIAMBIL"):
                cur.execute("UPDATE transactions SET laundry_status = ? WHERE invoice_code = ?", (laundry_status, inv))
            conn.commit()
        conn.close()
        return
    conn = get_connection()
    cur = conn.cursor()
    tx = cur.execute("""
        SELECT t.*, s.price, s.estimated_hours
        FROM transactions t JOIN services s ON t.service_id = s.id
        WHERE t.invoice_code = ?
    """, (inv,)).fetchone()
    if tx:
        old_qty = float(tx["weight_or_qty"])
        new_qty = float(new_qty)
        items = cur.execute("SELECT * FROM transaction_items WHERE invoice_code = ? ORDER BY id ASC", (inv,)).fetchall()
        if len(items) == 1:
            it = items[0]
            new_total = new_qty * float(it["price"])
            cur.execute("UPDATE transaction_items SET qty = ?, subtotal = ? WHERE id = ?", (new_qty, new_total, it["id"]))
        elif len(items) > 1:
            if abs(new_qty - old_qty) > 1e-6:
                f_it = items[0]
                nq = max(0.1, float(f_it["qty"]) + (new_qty - old_qty))
                nsub = nq * float(f_it["price"])
                cur.execute("UPDATE transaction_items SET qty = ?, subtotal = ? WHERE id = ?", (nq, nsub, f_it["id"]))
                new_total = nsub + sum(float(x["subtotal"]) for x in items[1:])
            else:
                new_total = sum(float(x["subtotal"]) for x in items)
        else:
            new_total = new_qty * float(tx["price"])
        if tx["estimated_hours"] == 0 and new_qty != old_qty:
            diff = old_qty - new_qty
            cur.execute("UPDATE services SET stock = COALESCE(stock, 0) + ? WHERE id = ?", (diff, tx["service_id"]))
            cur.execute("INSERT INTO stock_logs (service_id, type, qty, note, recorded_by, created_at) VALUES (?, ?, ?, ?, ?, datetime('now', 'localtime'))",
                        (tx["service_id"], "MASUK" if diff > 0 else "TERJUAL", abs(diff), f"Koreksi nota {inv}", admin_user))
        paid_sql = ", paid_at = COALESCE(paid_at, datetime('now', 'localtime'))" if new_pay_status == "LUNAS" else ", paid_at = NULL"
        cur.execute(f"UPDATE transactions SET weight_or_qty = ?, total_amount = ?, payment_status = ?{paid_sql} WHERE invoice_code = ?",
                    (new_qty, new_total, new_pay_status, inv))
        if laundry_status in ("ANTREAN", "PROSES", "SIAP_DIAMBIL", "SUDAH_DIAMBIL"):
            cur.execute("UPDATE transactions SET laundry_status = ? WHERE invoice_code = ?", (laundry_status, inv))
        conn.commit()
    conn.close()

def delete_transaction_admin(inv, admin_user="admin"):
    conn = get_connection()
    cur = conn.cursor()
    tx = cur.execute("""
        SELECT t.*, s.estimated_hours
        FROM transactions t JOIN services s ON t.service_id = s.id
        WHERE t.invoice_code = ?
    """, (inv,)).fetchone()
    if tx:
        if tx["estimated_hours"] == 0:
            qty = float(tx["weight_or_qty"])
            cur.execute("UPDATE services SET stock = COALESCE(stock, 0) + ? WHERE id = ?", (qty, tx["service_id"]))
            cur.execute("INSERT INTO stock_logs (service_id, type, qty, note, recorded_by, created_at) VALUES (?, 'MASUK', ?, ?, ?, datetime('now', 'localtime'))",
                        (tx["service_id"], qty, f"Batal/Hapus nota {inv}", admin_user))
        cur.execute("DELETE FROM transaction_items WHERE invoice_code = ?", (inv,))
        cur.execute("DELETE FROM transactions WHERE invoice_code = ?", (inv,))
        conn.commit()
    conn.close()

def get_all_users():
    conn = get_connection()
    rows = conn.execute("SELECT id, username, role FROM users ORDER BY id ASC").fetchall()
    conn.close()
    return rows

def update_user_password(uid, new_password):
    conn = get_connection()
    conn.execute("UPDATE users SET password = ? WHERE id = ?", (hash_pw(new_password), uid))
    conn.commit()
    conn.close()

def delete_user(uid):
    conn = get_connection()
    user = conn.execute("SELECT username FROM users WHERE id = ?", (uid,)).fetchone()
    if user and user["username"] != "admin":
        conn.execute("DELETE FROM users WHERE id = ?", (uid,))
        conn.commit()
        conn.close()
        return True
    conn.close()
    return False

def edit_expense_admin(eid, title, category, amount):
    conn = get_connection()
    conn.execute("UPDATE expenses SET title = ?, category = ?, amount = ? WHERE id = ?", (title, category, amount, eid))
    conn.commit()
    conn.close()

def delete_expense_admin(eid):
    conn = get_connection()
    conn.execute("DELETE FROM expenses WHERE id = ?", (eid,))
    conn.commit()
    conn.close()

def get_stock_logs_by_date(start_date, end_date):
    conn = get_connection()
    rows = conn.execute("""
        SELECT l.*, s.name AS service_name, s.unit
        FROM stock_logs l
        JOIN services s ON l.service_id = s.id
        WHERE date(l.created_at) BETWEEN date(?) AND date(?)
        ORDER BY l.id DESC
    """, (start_date, end_date)).fetchall()
    conn.close()
    return rows

def edit_stock_log_admin(lid, new_qty):
    conn = get_connection()
    cur = conn.cursor()
    log = cur.execute("SELECT * FROM stock_logs WHERE id = ?", (lid,)).fetchone()
    if log:
        old_qty = float(log["qty"])
        new_qty = float(new_qty)
        diff = new_qty - old_qty
        # Jika MASUK: stok bertambah (+diff); jika TERJUAL/PAKAI: stok berkurang (-diff)
        stock_delta = diff if log["type"] == "MASUK" else -diff
        cur.execute("UPDATE services SET stock = COALESCE(stock, 0) + ? WHERE id = ?", (stock_delta, log["service_id"]))
        cur.execute("UPDATE stock_logs SET qty = ? WHERE id = ?", (new_qty, lid))
        conn.commit()
    conn.close()

def delete_stock_log_admin(lid):
    conn = get_connection()
    cur = conn.cursor()
    log = cur.execute("SELECT * FROM stock_logs WHERE id = ?", (lid,)).fetchone()
    if log:
        qty = float(log["qty"])
        # Kembalikan stok ke kondisi sebelum log ini dicatat
        stock_delta = -qty if log["type"] == "MASUK" else qty
        cur.execute("UPDATE services SET stock = COALESCE(stock, 0) + ? WHERE id = ?", (stock_delta, log["service_id"]))
        cur.execute("DELETE FROM stock_logs WHERE id = ?", (lid,))
        conn.commit()
    conn.close()

def search_transactions_kasir(keyword="", start_date="", end_date="", status_filter="", limit=80):
    conn = get_connection()
    sql = """
        SELECT t.*, c.name AS customer_name, c.phone AS customer_phone, s.name AS service_name, s.unit
        FROM transactions t
        JOIN customers c ON t.customer_id = c.id
        JOIN services s ON t.service_id = s.id
        WHERE 1=1
    """
    params = []
    if keyword.strip():
        kw = f"%{keyword.strip()}%"
        sql += " AND (t.invoice_code LIKE ? OR c.name LIKE ?)"
        params.extend([kw, kw])
    if start_date.strip() and end_date.strip():
        if status_filter.strip() == "LUNAS":
            sql += " AND date(t.created_at) BETWEEN date(?) AND date(?)"
            params.extend([start_date.strip(), end_date.strip()])
        elif status_filter.strip() == "BELUM_LUNAS":
            sql += " AND t.payment_status = 'BELUM_LUNAS'"
        else:
            sql += " AND (date(t.created_at) BETWEEN date(?) AND date(?) OR t.payment_status = 'BELUM_LUNAS')"
            params.extend([start_date.strip(), end_date.strip()])
    if status_filter.strip():
        sql += " AND t.payment_status = ?"
        params.append(status_filter.strip())
    sql += " ORDER BY CASE WHEN t.payment_status != 'LUNAS' THEN 0 ELSE 1 END ASC, t.id DESC LIMIT ?"
    params.append(limit)
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    for r in rows:
        it_rows = conn.execute("""
            SELECT ti.qty, ti.subtotal, s.name AS service_name, s.unit
            FROM transaction_items ti
            JOIN services s ON ti.service_id = s.id
            WHERE ti.invoice_code = ?
            ORDER BY ti.id ASC
        """, (r["invoice_code"],)).fetchall()
        r["items"] = [dict(x) for x in it_rows]
    conn.close()
    return rows

def create_multi_transaction(inv, cid, items, total, pay_status, laundry_status, pay_method="CASH", pickup_date=None, receipt_note="", discount_amount=0.0, delivery_fee=0.0, cash_received=0.0, qris_ref=''):
    conn = get_connection()
    paid_at = "datetime('now', 'localtime')" if pay_status == "LUNAS" else "NULL"
    first = items[0]
    total_qty = sum(float(i["qty"]) for i in items)
    conn.execute(
        f"INSERT INTO transactions (invoice_code, customer_id, service_id, weight_or_qty, total_amount, payment_status, laundry_status, created_at, paid_at, payment_method, pickup_date, receipt_note, discount_amount, delivery_fee, cash_received, qris_ref) VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'), {paid_at}, ?, ?, ?, ?, ?, ?, ?)",
        (inv, cid, first["sid"], total_qty, total, pay_status, laundry_status, pay_method, pickup_date, receipt_note, float(discount_amount or 0), float(delivery_fee or 0), float(cash_received or 0), (qris_ref or '').strip() if (pay_status=='LUNAS' and pay_method=='QRIS') else '')
    )
    conn.execute("DELETE FROM transaction_items WHERE invoice_code = ?", (inv,))
    for it in items:
        conn.execute(
            "INSERT INTO transaction_items (invoice_code, service_id, qty, price, subtotal, note) VALUES (?, ?, ?, ?, ?, ?)",
            (inv, it["sid"], it["qty"], it["price"], it["subtotal"], it.get("note", ""))
        )
    conn.commit()
    conn.close()

def get_transaction_items(inv):
    conn = get_connection()
    rows = conn.execute("""
        SELECT ti.qty, ti.price, ti.subtotal, COALESCE(ti.note, '') AS note, s.name AS service_name, s.unit
        FROM transaction_items ti
        JOIN services s ON ti.service_id = s.id
        WHERE ti.invoice_code = ?
        ORDER BY ti.id ASC
    """, (inv,)).fetchall()
    conn.close()
    return rows


def get_kasir_menus():
    conn = get_connection()
    rows = conn.execute("SELECT key, value FROM settings WHERE key LIKE 'show_menu_%'").fetchall()
    conn.close()
    res = {"m1": True, "m2": True, "m3": True, "m4": True, "m5": True, "m6": True}
    for r in rows:
        k = r["key"].replace("show_menu_", "m")
        if k in res:
            res[k] = (r["value"] == "1")
    return res

def update_kasir_menus(m1, m2, m3, m4, m5=True, m6=True):
    conn = get_connection()
    for k, val in [("show_menu_1", m1), ("show_menu_2", m2), ("show_menu_3", m3), ("show_menu_4", m4), ("show_menu_5", m5), ("show_menu_6", m6)]:
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, "1" if val else "0"))
    conn.commit()
    conn.close()


def get_kasir_feature_opts():
    cfg = get_receipt_settings()
    legacy = cfg.get("opt_discount_delivery", "0")
    return {
        "opt_cash_calc": cfg.get("opt_cash_calc", "0") == "1",
        "opt_rack_loc": cfg.get("opt_rack_loc", "0") == "1",
        "opt_discount": cfg.get("opt_discount", legacy) == "1",
        "opt_delivery": cfg.get("opt_delivery", legacy) == "1",
        "opt_laundry_status": cfg.get("opt_laundry_status", "0") == "1",
        "qris_verify_mode": cfg.get("qris_verify_mode", "off"),
        "opt_qris_warn": cfg.get("qris_verify_mode", "off") in ("warn_only", "warn_and_ref"),
        "opt_qris_ref": cfg.get("qris_verify_mode", "off") == "warn_and_ref",
    }

def update_kasir_feature_opts(cash_calc, rack_loc, opt_disc, opt_deliv, opt_lstatus=False, qris_verify_mode="off"):
    conn = get_connection()
    conn.executemany("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", [
        ("opt_cash_calc", "1" if cash_calc else "0"),
        ("opt_rack_loc", "1" if rack_loc else "0"),
        ("opt_discount", "1" if opt_disc else "0"),
        ("opt_delivery", "1" if opt_deliv else "0"),
        ("opt_laundry_status", "1" if opt_lstatus else "0"),
        ("qris_verify_mode", qris_verify_mode if qris_verify_mode in ("off","warn_only","warn_and_ref") else "off"),
    ])
    conn.commit()
    conn.close()

def update_transaction_rack(inv, rack_loc):
    conn = get_connection()
    conn.execute("UPDATE transactions SET rack_location = ? WHERE invoice_code = ?", ((rack_loc or "").strip(), inv))
    conn.commit()
    conn.close()
