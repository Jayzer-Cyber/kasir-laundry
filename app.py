import shutil
import sqlite3
import os
import json
import ssl
import urllib.request
from datetime import datetime, timedelta
from flask import Flask, render_template, send_file, request, redirect, url_for, session, flash, jsonify
from src import database, models, services, license_guard, backup_crypto

if os.getenv("ANDROID_APP_DATA"):
    database.DB_DIR = os.getenv("ANDROID_APP_DATA")
    database.DB_PATH = os.path.join(database.DB_DIR, "laundry.db")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)
app.secret_key = "laundry_pro_webview_secret"

def _get_current_license_rows():
    try:
        c = database.get_connection()
        rows = [dict(r) for r in c.execute("SELECT * FROM app_license").fetchall()]
        c.close()
        return rows
    except Exception:
        return []

def _smart_merge_from_sqlite(src_db_path):
    _create_encrypted_backup_file(prefix="PreRestore_Safety")
    dst = database.get_connection()
    src = sqlite3.connect(src_db_path)
    src.row_factory = sqlite3.Row
    added_tx, updated_tx = 0, 0
    try:
        cust_map = {}
        for r in dst.execute("SELECT id, name, COALESCE(phone,'') AS phone FROM customers").fetchall():
            cust_map[(r["name"].strip().lower(), r["phone"].strip())] = r["id"]
        for r in src.execute("SELECT * FROM customers").fetchall():
            key = ((r["name"] or "").strip().lower(), (r["phone"] or "").strip())
            if key not in cust_map:
                cur = dst.execute("INSERT INTO customers (name, phone) VALUES (?, ?)",
                                  (r["name"], r["phone"] or ""))
                cust_map[key] = cur.lastrowid

        srv_map = {}
        for r in dst.execute("SELECT id, name FROM services").fetchall():
            srv_map[r["name"].strip().lower()] = r["id"]
        for r in src.execute("SELECT * FROM services").fetchall():
            skey = (r["name"] or "").strip().lower()
            if skey not in srv_map:
                cur = dst.execute("INSERT INTO services (name, unit, price, estimated_hours, stock) VALUES (?, ?, ?, ?, ?)",
                                  (r["name"], r["unit"] or "Kg", r["price"] or 0, r["estimated_hours"] if "estimated_hours" in r.keys() else 24, r["stock"] if "stock" in r.keys() else 0))
                srv_map[skey] = cur.lastrowid

        src_cust_to_dst = {}
        for r in src.execute("SELECT id, name, COALESCE(phone,'') AS phone FROM customers").fetchall():
            src_cust_to_dst[r["id"]] = cust_map.get(((r["name"] or "").strip().lower(), (r["phone"] or "").strip()), 1)
        src_srv_to_dst = {}
        for r in src.execute("SELECT id, name FROM services").fetchall():
            src_srv_to_dst[r["id"]] = srv_map.get((r["name"] or "").strip().lower(), 1)

        existing_invs = {r["invoice_code"]: dict(r) for r in dst.execute("SELECT * FROM transactions").fetchall()}
        for t in src.execute("SELECT * FROM transactions").fetchall():
            td = dict(t)
            inv = td["invoice_code"]
            new_cid = src_cust_to_dst.get(td["customer_id"], 1)
            new_sid = src_srv_to_dst.get(td["service_id"], 1)
            if inv not in existing_invs:
                dst.execute("""
                    INSERT INTO transactions (
                        invoice_code, customer_id, service_id, weight_or_qty, total_amount,
                        payment_status, laundry_status, created_at, paid_at, payment_method,
                        pickup_date, receipt_note, discount_amount, delivery_fee, cash_received,
                        rack_location, qris_ref
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    inv, new_cid, new_sid, td.get("weight_or_qty", 1), td.get("total_amount", 0),
                    td.get("payment_status", "BELUM_LUNAS"), td.get("laundry_status", "ANTREAN"),
                    td.get("created_at"), td.get("paid_at"), td.get("payment_method", "CASH"),
                    td.get("pickup_date"), td.get("receipt_note", ""), td.get("discount_amount", 0),
                    td.get("delivery_fee", 0), td.get("cash_received", 0),
                    td.get("rack_location", ""), td.get("qris_ref", "")
                ))
                for it in src.execute("SELECT * FROM transaction_items WHERE invoice_code = ?", (inv,)).fetchall():
                    itd = dict(it)
                    dst.execute("INSERT INTO transaction_items (invoice_code, service_id, qty, price, subtotal, note) VALUES (?, ?, ?, ?, ?, ?)",
                                (inv, src_srv_to_dst.get(itd["service_id"], new_sid), itd.get("qty", 1), itd.get("price", 0), itd.get("subtotal", 0), itd.get("note", "")))
                added_tx += 1
            else:
                cur_tx = existing_invs[inv]
                final_pay = "LUNAS" if (cur_tx.get("payment_status") == "LUNAS" or td.get("payment_status") == "LUNAS") else "BELUM_LUNAS"
                final_paid_at = cur_tx.get("paid_at") or td.get("paid_at")
                final_pm = cur_tx.get("payment_method") if cur_tx.get("payment_status") == "LUNAS" else td.get("payment_method", "CASH")
                dst.execute("""
                    UPDATE transactions SET
                        service_id = ?, weight_or_qty = ?, total_amount = ?,
                        payment_status = ?, paid_at = ?, payment_method = ?,
                        laundry_status = ?, discount_amount = ?, delivery_fee = ?, qris_ref = ?
                    WHERE invoice_code = ?
                """, (
                    new_sid, td.get("weight_or_qty", cur_tx.get("weight_or_qty", 1)),
                    td.get("total_amount", cur_tx.get("total_amount", 0)),
                    final_pay, final_paid_at, final_pm,
                    td.get("laundry_status", cur_tx.get("laundry_status", "ANTREAN")),
                    td.get("discount_amount", 0), td.get("delivery_fee", 0),
                    td.get("qris_ref") or cur_tx.get("qris_ref", ""), inv
                ))
                src_items = src.execute("SELECT * FROM transaction_items WHERE invoice_code = ?", (inv,)).fetchall()
                if src_items:
                    dst.execute("DELETE FROM transaction_items WHERE invoice_code = ?", (inv,))
                    for it in src_items:
                        itd = dict(it)
                        dst.execute("INSERT INTO transaction_items (invoice_code, service_id, qty, price, subtotal, note) VALUES (?, ?, ?, ?, ?, ?)",
                                    (inv, src_srv_to_dst.get(itd["service_id"], new_sid), itd.get("qty", 1), itd.get("price", 0), itd.get("subtotal", 0), itd.get("note", "")))
                updated_tx += 1

        exp_by_ts = {r["created_at"]: r["id"] for r in dst.execute("SELECT id, created_at FROM expenses").fetchall()}
        for e in src.execute("SELECT * FROM expenses").fetchall():
            ed = dict(e)
            ts = ed["created_at"]
            if ts in exp_by_ts:
                dst.execute("UPDATE expenses SET title = ?, category = ?, amount = ? WHERE id = ?",
                            (ed["title"], ed["category"], ed["amount"], exp_by_ts[ts]))
            else:
                cur = dst.execute("INSERT INTO expenses (title, category, amount, created_at, recorded_by) VALUES (?, ?, ?, ?, ?)",
                                  (ed["title"], ed["category"], ed["amount"], ts, ed.get("recorded_by", "admin")))
                exp_by_ts[ts] = cur.lastrowid

        has_src_stk = src.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='stock_logs'").fetchone()
        stk_keys = {(r["created_at"], r["type"], float(r["qty"]), r["note"] or "") for r in dst.execute("SELECT created_at, type, qty, note FROM stock_logs").fetchall()} if has_src_stk else set()
        for l in (src.execute("SELECT * FROM stock_logs").fetchall() if has_src_stk else []):
            ld = dict(l)
            sk = (ld["created_at"], ld["type"], float(ld["qty"]), ld.get("note") or "")
            if sk not in stk_keys:
                dst.execute("INSERT INTO stock_logs (service_id, type, qty, note, created_at, recorded_by) VALUES (?, ?, ?, ?, ?, ?)",
                            (src_srv_to_dst.get(ld["service_id"], 1), ld["type"], ld["qty"], ld.get("note", ""), ld["created_at"], ld.get("recorded_by", "admin")))
                stk_keys.add(sk)

        dst.commit()
        return added_tx, updated_tx
    finally:
        src.close()
        dst.close()

def _restore_license_rows(rows):
    if not rows:
        return
    try:
        c = database.get_connection()
        c.execute("DELETE FROM app_license")
        cols = list(rows[0].keys())
        ph = ",".join(["?"] * len(cols))
        col_str = ",".join(cols)
        for r in rows:
            c.execute(f"INSERT INTO app_license ({col_str}) VALUES ({ph})", [r[k] for k in cols])
        c.commit()
        c.close()
    except Exception:
        pass

def set_flash(msg, cat="success"):
    session.pop("_flashes", None)
    flash(msg, cat)


def get_app_version():
    try:
        from src.version import APP_VERSION
        return "v" + APP_VERSION.lstrip("v")
    except Exception:
        return "v2.3.0"

CURRENT_VERSION = get_app_version()

@app.context_processor
def inject_helpers():
    return dict(format_rupiah=services.format_rupiah, app_version=CURRENT_VERSION)

@app.route("/api/check-update")
def check_update():
    try:
        ctx = ssl._create_unverified_context()
        req = urllib.request.Request(
            "https://github.com/Jayzer-Cyber/laundry-pro-releases/releases/latest",
            headers={"User-Agent": "Mozilla/5.0 (Linux; Android 13) LaundryPro"}
        )
        with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
            tag = resp.geturl().rstrip("/").split("/")[-1]
            if tag.startswith("v") and tag != CURRENT_VERSION:
                return jsonify({"update": True, "version": tag, "url": f"https://github.com/Jayzer-Cyber/laundry-pro-releases/releases/download/{tag}/LaundryPro.apk"})
        return jsonify({"update": False, "version": CURRENT_VERSION})
    except Exception as e:
        return jsonify({"update": False, "version": CURRENT_VERSION, "error": str(e)})

@app.before_request
def check_activation_gate():
    allowed_endpoints = ("activate_app", "static", "check_update")
    if request.endpoint in allowed_endpoints:
        return None
    ok, msg, _ = license_guard.check_license_status()
    if not ok:
        if request.endpoint != "activate_app":
            flash(msg, "danger")
        return redirect(url_for("activate_app"))

@app.route("/activate", methods=["GET", "POST"])
def activate_app():
    ok, _, _ = license_guard.check_license_status()
    if ok:
        return redirect(url_for("login"))
    if request.method == "POST":
        voucher = request.form.get("voucher_code", "")
        success, msg = license_guard.verify_and_activate(voucher)
        if success:
            flash(msg, "success")
            return redirect(url_for("login"))
        flash(msg, "danger")
    return render_template("activate.html", device_id=license_guard.get_device_id(), version=CURRENT_VERSION)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = request.form.get("username", "").strip()
        p = request.form.get("password", "")
        user = models.authenticate_user(u, p)
        if user:
            session["user"] = {"username": user["username"], "role": user["role"]}
            return redirect(url_for("dashboard"))
        flash("Username atau password salah!", "danger")
    return render_template("login.html", version=CURRENT_VERSION)

@app.route("/logout")
def logout():
    if "user" in session:
        try:
            _create_encrypted_backup_file(prefix="AutoBackup_Logout")
        except Exception:
            pass
    session.pop("user", None)
    return redirect(url_for("login"))


@app.after_request
def add_no_cache(resp):
    if request.endpoint == "dashboard":
        resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return resp

@app.route("/")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    today_str = datetime.now().strftime("%Y-%m-%d")
    q = request.args.get("q", "")
    tx_start = request.args.get("tx_start", today_str)
    tx_end = request.args.get("tx_end", today_str)
    st = request.args.get("st", "")
    stk_start = request.args.get("stk_start", today_str)
    stk_end = request.args.get("stk_end", today_str)
    exp_start = request.args.get("exp_start", today_str)
    exp_end = request.args.get("exp_end", today_str)
    return render_template(
        "dashboard.html", cfg=models.get_receipt_settings(),
        user=session["user"],
        services=models.get_all_services(),
        customers=models.get_all_customers(),
        q=q, tx_start=tx_start, tx_end=tx_end, st=st,
        txs=models.search_transactions_kasir(q, tx_start, tx_end, st, 80),
        stock=models.get_retail_stock_summary(), stock_logs=models.get_stock_logs_by_date(stk_start, stk_end), stk_start=stk_start, stk_end=stk_end,
        exp_logs=models.get_report_by_date_range(exp_start, exp_end)["exps"],
        exp_start=exp_start, exp_end=exp_end,
        menus=models.get_kasir_menus(), feature_opts=models.get_kasir_feature_opts(),
        owner_wa=models.get_receipt_settings().get("owner_wa", ""),
        default_pickup=(datetime.now() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    )

@app.route("/transaksi", methods=["POST"])
def tambah_transaksi():
    if "user" not in session: return redirect(url_for("login"))
    sids = request.form.getlist("service_id[]")
    qtys = request.form.getlist("qty[]")
    notes = request.form.getlist("note[]")
    if len(notes) < len(sids):
        notes += [""] * (len(sids) - len(notes))
    srvs = {s["id"]: s for s in models.get_all_services()}

    items = []
    total = 0.0
    all_retail = True
    for sid_str, qty_str, note_str in zip(sids, qtys, notes):
        if not sid_str or not qty_str: continue
        sid = int(sid_str)
        qty = float(qty_str)
        sel = srvs.get(sid)
        if not sel or qty <= 0: continue
        sub = qty * float(sel["price"])
        total += sub
        if sel["estimated_hours"] != 0:
            all_retail = False
        items.append({"sid": sid, "qty": qty, "price": float(sel["price"]), "subtotal": sub, "note": (note_str or "").strip(), "is_retail": sel["estimated_hours"] == 0})

    if not items:
        flash("Pilih minimal 1 item layanan/barang!", "danger")
        return redirect(url_for("dashboard"))

    name = request.form.get("name", "").strip() or ("Pembeli Umum" if all_retail else "Pelanggan")
    phone = request.form.get("phone", "-").strip() or "-"
    pay = request.form["payment_status"]
    pm = request.form.get("payment_method", "CASH")
    pickup = request.form.get("pickup_date", "")
    receipt_note = request.form.get("receipt_note", "").strip()
    receipt_note = request.form.get("receipt_note", "").strip()

    disc_amt = max(0.0, float(request.form.get("discount_amount") or 0))
    deliv_fee = max(0.0, float(request.form.get("delivery_fee") or 0))
    cash_rcv = max(0.0, float(request.form.get("cash_received") or 0))
    qris_ref = (request.form.get("qris_ref") or "").strip()[:12]
    final_total = max(0.0, total - disc_amt + deliv_fee)
    cid = models.get_or_create_customer(name, phone)
    inv = services.generate_invoice_code()
    models.create_multi_transaction(inv, cid, items, final_total, pay, "SELESAI" if all_retail else "ANTREAN", pm, pickup, receipt_note, disc_amt, deliv_fee, cash_rcv, qris_ref)

    for it in items:
        if it["is_retail"]:
            models.adjust_stock(it["sid"], "TERJUAL", it["qty"], f"Nota {inv} ({name})", session["user"]["username"])

    return redirect(url_for("struk", inv=inv, from_transaksi="1"))



@app.route("/admin/toggle_kasir_menu", methods=["POST"])
def toggle_kasir_menu():
    if "user" not in session or session["user"]["role"] != "ADMIN":
        return jsonify({"ok": False}), 401
    models.update_kasir_menus(
        request.form.get("m1") == "1",
        request.form.get("m2") == "1",
        request.form.get("m3") == "1",
        request.form.get("m4") == "1",
        request.form.get("m5") == "1",
        request.form.get("m6") == "1"
    )
    models.update_kasir_feature_opts(
        request.form.get("opt_cash_calc") == "1",
        request.form.get("opt_rack_loc") == "1",
        request.form.get("opt_discount") == "1",
        request.form.get("opt_delivery") == "1",
        request.form.get("opt_laundry_status") == "1",
        ("warn_and_ref" if request.form.get("opt_qris_ref") == "1" else ("warn_only" if request.form.get("opt_qris_warn") == "1" else "off"))
    )
    return jsonify({"ok": True})


@app.route("/update_laundry_status/<inv>", methods=["POST"])
def update_laundry_status(inv):
    if "user" not in session:
        return jsonify({"ok": False}), 401
    st = (request.form.get("laundry_status") or "").strip().upper()
    if st not in ("ANTREAN", "PROSES", "SIAP_DIAMBIL", "SUDAH_DIAMBIL", "SELESAI"):
        return jsonify({"ok": False}), 400
    tx = models.get_transaction_by_invoice(inv)
    if not tx:
        return jsonify({"ok": False}), 404
    rank = {"ANTREAN": 1, "PROSES": 2, "SIAP_DIAMBIL": 3, "SELESAI": 3, "SUDAH_DIAMBIL": 4}
    cur_st = (tx["laundry_status"] or "ANTREAN").upper()
    if rank.get(st, 1) < rank.get(cur_st, 1):
        return jsonify({"ok": False, "msg": "Status cucian tidak dapat dimundurkan dari kasir!"}), 400
    models.update_transaction_status(inv, laundry_status=st)
    if st == "SUDAH_DIAMBIL":
        models.update_transaction_rack(inv, "")
    return jsonify({"ok": True, "status": st, "rack_cleared": (st == "SUDAH_DIAMBIL")})

@app.route("/update_rack/<inv>", methods=["POST"])
def update_rack(inv):
    if "user" not in session:
        return jsonify({"ok": False}), 401
    tx = models.get_transaction_by_invoice(inv)
    if tx and (tx["laundry_status"] or "").upper() == "SUDAH_DIAMBIL":
        return jsonify({"ok": False, "msg": "Cucian sudah diambil, lokasi rak terkunci!"}), 400
    rack = (request.form.get("rack_location") or "").strip()
    models.update_transaction_rack(inv, rack)
    return jsonify({"ok": True, "rack": rack})

@app.route("/update/<inv>", methods=["POST"])
def update_tx(inv):
    if "user" not in session: return redirect(url_for("login"))
    ls = request.form.get("laundry_status") or None
    ps = request.form.get("payment_status") or None
    models.update_transaction_status(inv, ls, ps, request.form.get("payment_method", "CASH"), request.form.get("qris_ref", ""))
    if ps == "LUNAS":
        return redirect(url_for("struk", inv=inv, from_transaksi="1"))
    flash(f"Nota {inv} diperbarui!", "success")
    return redirect(url_for("dashboard"))

@app.route("/struk/<inv>")
def struk(inv):
    if "user" not in session: return redirect(url_for("login"))
    tx = models.get_transaction_by_invoice(inv)
    if not tx: return redirect(url_for("dashboard"))
    tx_keys = tx.keys() if hasattr(tx, "keys") else []
    created_dt = tx["created_at"] if "created_at" in tx_keys else (tx["date"] if "date" in tx_keys else None)
    rcp = services.build_thermal_receipt(
        tx["invoice_code"], tx["customer_name"], tx["service_name"],
        tx["weight_or_qty"], tx["unit"], tx["total_amount"],
        tx["payment_status"], session["user"]["username"], tx["payment_method"], tx["paid_at"], tx["customer_phone"], tx["pickup_date"], models.get_transaction_items(inv), (tx["receipt_note"] if "receipt_note" in tx_keys else ""), created_dt,
        (tx["discount_amount"] if "discount_amount" in tx_keys else 0),
        (tx["delivery_fee"] if "delivery_fee" in tx_keys else 0),
        (tx["cash_received"] if "cash_received" in tx_keys else 0)
    )
    return render_template("struk.html", rcp=rcp, inv=inv, is_lunas=(tx["payment_status"] == "LUNAS"), from_pelunasan=(request.args.get("from_pelunasan") == "1"), from_transaksi=(request.args.get("from_transaksi") == "1"))

@app.route("/pengeluaran", methods=["POST"])
def pengeluaran():
    if "user" not in session: return redirect(url_for("login"))
    models.add_expense(request.form["title"], request.form["category"], float(str(request.form["amount"]).replace(".", "").replace(",", "") or 0), session["user"]["username"])
    flash("Pengeluaran tersimpan!", "success")
    return redirect(url_for("dashboard"))

@app.route("/stok", methods=["POST"])
def kelola_stok():
    if "user" not in session: return redirect(url_for("login"))
    sid = int(request.form["service_id"])
    aksi = request.form["aksi"]
    qty = float(request.form["qty"])
    uname = session["user"]["username"]
    if aksi == "MASUK":
        models.adjust_stock(sid, "MASUK", qty, "Pembelian / Restok", uname)
        biaya = float(str(request.form.get("biaya") or "0").replace(".", "").replace(",", "") or 0)
        if biaya > 0:
            models.add_expense(f"Restok Barang ID-{sid} ({qty})", "RESTOK_BARANG", biaya, uname)
        flash("Stok masuk dicatat!", "success")
    elif aksi == "PAKAI_LAUNDRY":
        models.adjust_stock(sid, "PAKAI_LAUNDRY", qty, "Dipakai operasional laundry", uname)
        flash("Pemakaian operasional dicatat!", "success")
    return redirect(url_for("dashboard"))

@app.route("/admin/kontrol-cucian")
def admin_kontrol_cucian():
    if "user" not in session or session["user"]["role"] != "ADMIN":
        return jsonify({"ok": False}), 401
    today = datetime.now().strftime("%Y-%m-%d")
    first_day = datetime.now().strftime("%Y-%m-01")
    sd = (request.args.get("start_date") or first_day).strip()
    ed = (request.args.get("end_date") or today).strip()
    conn = database.get_connection()
    rows = conn.execute("""
        SELECT t.invoice_code, t.created_at, t.total_amount, t.payment_status,
               COALESCE(t.payment_method, 'CASH') AS payment_method,
               COALESCE(t.laundry_status, 'ANTREAN') AS laundry_status,
               COALESCE(t.rack_location, '') AS rack_location,
               c.name AS customer_name, COALESCE(c.phone, '') AS customer_phone,
               s.name AS service_name, t.weight_or_qty, s.unit
        FROM transactions t
        JOIN customers c ON t.customer_id = c.id
        JOIN services s ON t.service_id = s.id
        WHERE date(t.created_at) BETWEEN date(?) AND date(?)
        ORDER BY t.id DESC
    """, (sd, ed)).fetchall()
    conn.close()
    items = []
    for r in rows:
        d = dict(r)
        st = (d["laundry_status"] or "ANTREAN").upper()
        if st == "SELESAI":
            st = "SIAP_DIAMBIL"
        d["laundry_status"] = st
        d["total_fmt"] = services.format_rupiah(d["total_amount"])
        items.append(d)
    return jsonify({"ok": True, "start_date": sd, "end_date": ed, "items": items})

@app.route("/admin/update_laundry_status/<inv>", methods=["POST"])
def admin_update_laundry_status(inv):
    if "user" not in session or session["user"]["role"] != "ADMIN":
        return jsonify({"ok": False}), 401
    st = (request.form.get("laundry_status") or "").strip().upper()
    if st not in ("ANTREAN", "PROSES", "SIAP_DIAMBIL", "SUDAH_DIAMBIL"):
        return jsonify({"ok": False}), 400
    models.update_transaction_status(inv, laundry_status=st)
    if st == "SUDAH_DIAMBIL":
        models.update_transaction_rack(inv, "")
    return jsonify({"ok": True, "status": st})

@app.before_request
def _check_scheduled_auto_backup():
    if request.endpoint == "static":
        return
    try:
        c = database.get_connection()
        rows = dict(c.execute("SELECT key, value FROM settings WHERE key IN ('auto_backup_enabled','auto_backup_time','auto_backup_last_date')").fetchall())
        if rows.get("auto_backup_enabled") == "1":
            sched = (rows.get("auto_backup_time") or "21:00").strip().replace(".", ":")
            now_dt = datetime.now()
            today_s = now_dt.strftime("%Y-%m-%d")
            now_hm = now_dt.strftime("%H:%M")
            if now_hm >= sched and rows.get("auto_backup_last_date") != today_s:
                c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('auto_backup_last_date', ?)", (today_s,))
                c.commit()
                c.close()
                _create_encrypted_backup_file(prefix="Backup_LaundryPro")
                return
        c.close()
    except Exception:
        pass

@app.route("/admin/save_auto_backup", methods=["POST"])
def admin_save_auto_backup():
    if "user" not in session or session["user"]["role"] != "ADMIN":
        return redirect(url_for("login"))
    en = "1" if request.form.get("auto_backup_enabled") == "1" else "0"
    tm = (request.form.get("auto_backup_time") or "21:00").strip()
    c = database.get_connection()
    c.executemany("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", [
        ("auto_backup_enabled", en),
        ("auto_backup_time", tm),
    ])
    c.execute("DELETE FROM settings WHERE key = 'auto_backup_last_date'")
    c.commit(); c.close()
    flash(f"Pengaturan Auto-Backup Terjadwal ({'AKTIF jam ' + tm if en == '1' else 'NONAKTIF'}) disimpan!", "success")
    return redirect(url_for("admin_panel"))

@app.route("/admin/tx/edit", methods=["POST"])
def admin_edit_tx():
    if "user" not in session or session["user"]["role"] != "ADMIN": return redirect(url_for("dashboard"))
    inv = request.form["inv"]
    item_updates = {}
    try:
        for k, v in request.form.items():
            if k.startswith("item_qty_"):
                iid = int(k.split("_")[-1])
                item_updates[iid] = float(v.replace(",", ".").strip())
        raw_qty = (request.form.get("qty") or "0").replace(",", ".").strip()
        qty_val = float(raw_qty)
    except ValueError:
        flash("Format jumlah/berat tidak valid!", "danger")
        return redirect(url_for("admin_panel"))
    models.edit_transaction_admin(inv, qty_val, request.form["payment_status"], session["user"]["username"], item_updates=item_updates or None, laundry_status=request.form.get("laundry_status"))
    flash(f"Invoice {inv} berhasil diperbarui!", "success")
    return redirect(url_for("admin_panel"))

@app.route("/admin/tx/delete", methods=["POST"])
def admin_delete_tx():
    if "user" not in session or session["user"]["role"] != "ADMIN": return redirect(url_for("dashboard"))
    inv = request.form["inv"]
    models.delete_transaction_admin(inv, session["user"]["username"])
    flash(f"Invoice {inv} telah dihapus & stok dikembalikan!", "success")
    return redirect(url_for("admin_panel"))

@app.route("/admin/expense/edit", methods=["POST"])
def admin_edit_expense():
    if "user" not in session or session["user"]["role"] != "ADMIN": return redirect(url_for("dashboard"))
    models.edit_expense_admin(int(request.form["eid"]), request.form["title"], request.form["category"], float(str(request.form["amount"]).replace(".", "").replace(",", "") or 0))
    flash("Pengeluaran berhasil diperbarui!", "success")
    return redirect(url_for("admin_panel"))

@app.route("/admin/expense/delete", methods=["POST"])
def admin_delete_expense():
    if "user" not in session or session["user"]["role"] != "ADMIN": return redirect(url_for("dashboard"))
    models.delete_expense_admin(int(request.form["eid"]))
    flash("Pengeluaran berhasil dihapus!", "success")
    return redirect(url_for("admin_panel"))

@app.route("/admin/stock/edit", methods=["POST"])
def admin_edit_stock():
    if "user" not in session or session["user"]["role"] != "ADMIN": return redirect(url_for("dashboard"))
    models.edit_stock_log_admin(int(request.form["lid"]), float(request.form["qty"]))
    flash("Log stok diperbarui & sisa stok disesuaikan!", "success")
    return redirect(url_for("admin_panel"))

@app.route("/admin/stock/delete", methods=["POST"])
def admin_delete_stock():
    if "user" not in session or session["user"]["role"] != "ADMIN": return redirect(url_for("dashboard"))
    models.delete_stock_log_admin(int(request.form["lid"]))
    flash("Log stok dihapus & sisa stok dikembalikan!", "success")
    return redirect(url_for("admin_panel"))

SHARE_FILE_HANDLER = None

def _create_encrypted_backup_file(prefix="Backup_LaundryPro"):
    import glob
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    raw_tmp = os.path.join(database.DB_DIR, f"_raw_{stamp}.db")
    out_name = f"{prefix}_{stamp}.lpb"
    out_path = os.path.join(database.DB_DIR, out_name)
    s = sqlite3.connect(database.DB_PATH); d = sqlite3.connect(raw_tmp)
    s.backup(d); d.close(); s.close()
    with open(raw_tmp, "rb") as rf: enc = backup_crypto.encrypt_bytes(rf.read())
    if os.path.exists(raw_tmp): os.remove(raw_tmp)
    with open(out_path, "wb") as ef: ef.write(enc)
    for pfx in ("Backup_LaundryPro", "PreRestore_Safety"):
        for d_rot in (database.DB_DIR, "/storage/emulated/0/Download/LaundryPro_Backup"):
            try:
                files = sorted(glob.glob(os.path.join(d_rot, f"{pfx}_*.lpb")), key=os.path.getmtime, reverse=True)
                for old_f in files[2:]:
                    try: os.remove(old_f)
                    except Exception: pass
            except Exception:
                pass
    for d_scan in ("/storage/emulated/0/Download", "/storage/emulated/0/Download/LaundryPro_Backup"):
        try:
            if os.path.isdir(d_scan):
                lpb_files = [
                    os.path.join(d_scan, fn) for fn in os.listdir(d_scan)
                    if fn.lower().endswith(".lpb") and (fn.startswith("Backup_LaundryPro_") or fn.startswith("AutoBackup_Logout_"))
                ]
                for old_f in sorted(lpb_files, key=os.path.getmtime, reverse=True)[3:]:
                    try: os.remove(old_f)
                    except Exception: pass
        except Exception:
            pass
    pub_dir = "/storage/emulated/0/Download/LaundryPro_Backup"
    try:
        if os.path.isdir("/storage/emulated/0/Download"):
            os.makedirs(pub_dir, exist_ok=True)
            shutil.copy2(out_path, os.path.join(pub_dir, out_name))
            for f in sorted(glob.glob(os.path.join(pub_dir, "*.lpb")), key=os.path.getmtime, reverse=True)[2:]:
                try: os.remove(f)
                except Exception: pass
    except Exception:
        pass
    return out_path, out_name

def _find_latest_wa_backup():
    scan_dirs = [
        ("WhatsApp Docs", "/storage/emulated/0/Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Documents"),
        ("WhatsApp Docs", "/storage/emulated/0/WhatsApp/Media/WhatsApp Documents"),
        ("WhatsApp Business", "/storage/emulated/0/Android/media/com.whatsapp.w4b/WhatsApp Business/Media/WhatsApp Business Documents"),
    ]
    latest = None
    for label, dpath in scan_dirs:
        if os.path.isdir(dpath):
            try:
                for fn in os.listdir(dpath):
                    if fn.lower().endswith(".lpb"):
                        fullp = os.path.join(dpath, fn)
                        if os.path.isfile(fullp):
                            mt = os.path.getmtime(fullp)
                            if latest is None or mt > latest["mtime"]:
                                latest = {
                                    "name": fn,
                                    "folder": label,
                                    "path": fullp,
                                    "mtime": mt,
                                    "time_str": datetime.fromtimestamp(mt).strftime("%d/%m/%Y %H:%M")
                                }
            except Exception:
                pass
    return latest

@app.route("/kasir/latest-wa-backup")
def kasir_latest_wa_backup():
    if "user" not in session:
        return jsonify({"ok": False}), 401
    item = _find_latest_wa_backup()
    if not item:
        return jsonify({"ok": False, "msg": "Belum ditemukan file backup (.lpb) dari WhatsApp."})
    return jsonify({"ok": True, "file": item})

@app.route("/kasir/restore-latest-wa", methods=["POST"])
def kasir_restore_latest_wa():
    if "user" not in session:
        return jsonify({"ok": False, "msg": "Unauthorized"}), 401
    item = _find_latest_wa_backup()
    if not item or not os.path.exists(item["path"]):
        return jsonify({"ok": False, "msg": "File backup terakhir tidak ditemukan!"}), 404
    try:
        with open(item["path"], "rb") as f:
            raw = backup_crypto.decrypt_bytes(f.read())
        tmp = os.path.join(database.DB_DIR, "_tmp_kasir_restore.db")
        with open(tmp, "wb") as wf:
            wf.write(raw)
        c = sqlite3.connect(tmp)
        ic = c.execute("PRAGMA integrity_check").fetchone()[0]
        if str(ic).lower() != "ok":
            c.close()
            os.remove(tmp)
            return jsonify({"ok": False, "msg": "File backup rusak (integrity_check gagal)!"}), 400
        tbl = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        c.close()
        if "users" not in tbl or "transactions" not in tbl:
            os.remove(tmp)
            return jsonify({"ok": False, "msg": "Format file backup tidak valid!"}), 400
        added_tx, updated_tx = _smart_merge_from_sqlite(tmp)
        os.remove(tmp)
        deleted = False
        try:
            os.remove(item["path"])
            deleted = True
        except Exception:
            pass
        msg_ok = f"Berhasil gabung {item['name']} (+{added_tx} baru, {updated_tx} diperbarui, transaksi hari ini tetap aman)" + (" & file dihapus!" if deleted else "!")
        flash(msg_ok, "success")
        return jsonify({"ok": True, "name": item["name"]})
    except Exception as e:
        return jsonify({"ok": False, "msg": str(e)}), 500

@app.route("/kasir/backup-file")
def kasir_backup_file():
    if "user" not in session: return redirect(url_for("login"))
    out_path, out_name = _create_encrypted_backup_file()
    return send_file(out_path, as_attachment=True, download_name=out_name)

@app.route("/share_backup_wa", methods=["POST"])
def share_backup_wa():
    if "user" not in session: return jsonify({"ok": False}), 401
    out_path, out_name = _create_encrypted_backup_file()
    pesan = f"Backup database Laundry Pro ({out_name}). Buka di Admin > Backup & Reset."
    if callable(SHARE_FILE_HANDLER):
        SHARE_FILE_HANDLER(out_path, pesan)
        return jsonify({"ok": True, "file": out_name})
    return jsonify({"ok": False})

@app.route("/admin/customer/edit", methods=["POST"])
def admin_edit_customer():
    if "user" not in session or session["user"]["role"] != "ADMIN":
        return redirect(url_for("dashboard"))
    cust_id = (request.form.get("cust_id") or "").strip()
    old_name = (request.form.get("old_name") or "").strip()
    old_phone = (request.form.get("old_phone") or "").strip()
    new_name = (request.form.get("new_name") or "").strip()
    new_phone = (request.form.get("new_phone") or "").strip() or "-"
    if new_name:
        conn = database.get_connection()
        if cust_id.isdigit():
            conn.execute("UPDATE customers SET name = ?, phone = ? WHERE id = ?", (new_name, new_phone, int(cust_id)))
        else:
            conn.execute("UPDATE customers SET name = ?, phone = ? WHERE TRIM(name) = ? AND COALESCE(NULLIF(TRIM(phone), '-'), '') = ?", (new_name, new_phone, old_name, "" if old_phone == "-" else old_phone))
        conn.commit()
        conn.close()
        flash(f"Data pelanggan {new_name} diperbarui!", "success")
    return redirect(url_for("admin_panel"))

@app.route("/admin/customer/delete", methods=["POST"])
def admin_delete_customer():
    if "user" not in session or session["user"]["role"] != "ADMIN":
        return redirect(url_for("dashboard"))
    name = (request.form.get("name") or "").strip()
    phone = (request.form.get("phone") or "").strip()
    conn = database.get_connection()
    conn.execute("DELETE FROM customers WHERE name = ? AND phone = ?", (name, phone))
    conn.commit()
    conn.close()
    flash(f"Pelanggan {name} dihapus!", "success")
    return redirect(url_for("admin_panel"))

@app.route("/admin", methods=["GET", "POST"])
def admin_panel():
    if "user" not in session or session["user"]["role"] != "ADMIN":
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        act = request.form.get("act")
        if act == "harga":
            models.update_service_price(int(request.form["sid"]), float(request.form["price"]))
            flash("Harga diperbarui!", "success")
        elif act == "paket":
            models.add_service(request.form["name"], request.form["unit"], float(request.form["price"]), int(request.form["hours"]))
            flash("Item baru ditambahkan!", "success")
        elif act == "menu_kasir":
            models.update_kasir_menus(
                "m1" in request.form,
                "m2" in request.form,
                "m3" in request.form,
                "m4" in request.form,
                "m5" in request.form,
                "m6" in request.form
            )
            models.update_kasir_feature_opts(
                "opt_cash_calc" in request.form,
                "opt_rack_loc" in request.form,
                "opt_discount" in request.form,
                "opt_delivery" in request.form,
                "opt_laundry_status" in request.form,
                ("warn_and_ref" if request.form.get("opt_qris_ref") == "1" else ("warn_only" if request.form.get("opt_qris_warn") == "1" else "off"))
            )
            set_flash("Tampilan menu & fitur kasir berhasil diperbarui!", "success")
        elif act == "reset_invoice":
            new_seri = (request.form.get("inv_series") or "A").strip().upper()
            start_num = max(1, int(request.form.get("inv_start_num") or 1))
            cfg_now = models.get_receipt_settings()
            pref = (cfg_now.get("invoice_prefix") or "INV").strip().upper()
            tgl_kode = datetime.now().strftime("%Y%m")
            conn = database.get_connection()
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('invoice_series', ?)", (new_seri,))
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('invoice_next_num', ?)", (str(start_num),))
            conn.commit()
            conn.close()
            set_flash(f"Penomoran nota diatur! Nota berikutnya: {pref}-{tgl_kode}-{new_seri}{start_num:03d}", "success")
        elif act == "struk":
            models.update_receipt_settings(request.form["h1"], request.form["h2"], request.form["f1"], request.form["f2"], request.form["f3"], request.form["width"], request.form.get("prefix", "INV"), "1" if request.form.get("show_pickup_date") else "0", "1" if request.form.get("show_pickup_time") else "0")
            set_flash("Setting kertas & teks struk disimpan!", "success")
        elif act == "user":
            ok = models.add_user(request.form["username"].strip(), request.form["password"], request.form["role"])
            set_flash("User dibuat!" if ok else "Username sudah dipakai!", "success" if ok else "danger")
        elif act == "ubah_pw":
            models.update_user_password(int(request.form["uid"]), request.form["new_password"])
            set_flash("Password akun berhasil diperbarui!", "success")
        elif act == "hapus_user":
            ok = models.delete_user(int(request.form["uid"]))
            set_flash("Akun berhasil dihapus!" if ok else "Akun admin utama tidak boleh dihapus!", "success" if ok else "danger")
        elif act == "save_owner_wa":
            raw_wa = "".join(c for c in request.form.get("owner_wa", "") if c.isdigit())
            if raw_wa.startswith("0"):
                raw_wa = "62" + raw_wa[1:]
            conn = database.get_connection()
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('owner_wa', ?)", (raw_wa,))
            conn.commit()
            conn.close()
            set_flash("Nomor WhatsApp Owner penerima backup berhasil disimpan!", "success")
        elif act == "backup":
            raw_name = request.form.get("backup_name", "").strip()
            if not raw_name:
                raw_name = f"backup_laundry_{datetime.now().strftime('%Y%m%d_%H%M')}"
            safe_name = "".join(c for c in raw_name if c.isalnum() or c in ("-", "_", ".")).strip(".")
            if not safe_name:
                safe_name = "backup_laundry"
            if not safe_name.endswith(".db"):
                safe_name += ".db"
            tmp_backup = os.path.join(database.DB_DIR, f"_tmp_{safe_name}")
            src_conn = sqlite3.connect(database.DB_PATH)
            dst_conn = sqlite3.connect(tmp_backup)
            src_conn.backup(dst_conn)
            dst_conn.close()
            src_conn.close()
            if os.getenv("ANDROID_APP_DATA") or os.getenv("FLET_APP_STORAGE_DATA"):
                dl_dir = "/storage/emulated/0/Download"
                try:
                    os.makedirs(dl_dir, exist_ok=True)
                    shutil.copy2(tmp_backup, os.path.join(dl_dir, safe_name))
                    set_flash(f"Backup disimpan ke folder Download: {safe_name}", "success")
                except Exception as ex:
                    set_flash(f"Gagal simpan ke Download: {ex}", "danger")
                return redirect(url_for("admin_panel"))
            return send_file(tmp_backup, as_attachment=True, download_name=safe_name)
        elif act == "restore":
            up_file = request.files.get("db_file")
            if not up_file or not up_file.filename:
                flash("Pilih file backup (.db) terlebih dahulu!", "danger")
            else:
                tmp_restore = os.path.join(database.DB_DIR, "_tmp_restore.db")
                raw_uploaded = up_file.read()
                try:
                    decrypted_db = backup_crypto.decrypt_bytes(raw_uploaded)
                except Exception as dec_err:
                    flash(str(dec_err), "danger")
                    return redirect(url_for("admin_panel"))
                with open(tmp_restore, "wb") as wf:
                    wf.write(decrypted_db)
                try:
                    test_conn = sqlite3.connect(tmp_restore)
                    cur = test_conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
                    valid = cur.fetchone() is not None
                    test_conn.close()
                    if not valid:
                        os.remove(tmp_restore)
                        flash("File tidak valid! Pastikan memilih file backup database Laundry Pro (.db).", "danger")
                    else:
                        added_tx, updated_tx = _smart_merge_from_sqlite(tmp_restore)
                        if os.path.exists(tmp_restore): os.remove(tmp_restore)
                        flash(f"Database berhasil digabung (+{added_tx} nota baru, {updated_tx} diperbarui)!", "success")
                except Exception as e:
                    if os.path.exists(tmp_restore):
                        os.remove(tmp_restore)
                    flash(f"Gagal membaca file database: {e}", "danger")
        elif act == "reset_db":
            if os.path.exists(database.DB_PATH):
                os.remove(database.DB_PATH)
            database.init_db()
            database.init_settings()
            database.init_stock()
            flash("Database berhasil di-reset ke kondisi awal (bersih)!", "success")
        return redirect(url_for("admin_panel"))

    try:
        database.init_db(); database.init_settings(); database.init_stock()
    except Exception:
        pass
    today = datetime.now().strftime("%Y-%m-%d")
    first_day = datetime.now().strftime("%Y-%m-01")
    start_date = request.args.get("start_date", first_day)
    end_date = request.args.get("end_date", today)
    rep = models.get_report_by_date_range(start_date, end_date)
    return render_template(
        "admin.html", menus=models.get_kasir_menus(), feature_opts=models.get_kasir_feature_opts(),
        owner_wa=models.get_receipt_settings().get("owner_wa", ""), user=session["user"], start_date=start_date, end_date=end_date,
        summary=rep["summary"], report_txs=rep["txs"], expenses=rep["exps"],
        services=models.get_all_services(),
        customers=models.get_all_customers(), cfg=models.get_receipt_settings(), stock=models.get_retail_stock_summary(),
        users=models.get_all_users(),
        customers_list=[dict(r) for r in models.get_customers_summary()],
        cust_txs=[dict(r) for r in database.get_connection().execute("SELECT t.customer_id AS cid, COALESCE(c.name, '') AS cname, substr(t.created_at,1,10) AS dt, COALESCE(t.total_amount,0) AS amt FROM transactions t LEFT JOIN customers c ON c.id = t.customer_id").fetchall()], stock_logs=models.get_stock_logs_by_date(start_date, end_date)
    )

@app.errorhandler(500)
def handle_500_error(e):
    import traceback
    tb = traceback.format_exc()
    return f"<div style='font-family:sans-serif;padding:18px;background:#0f172a;color:#f8fafc;min-height:100vh'><h3 style='color:#f87171;margin-top:0'>⚠️ Terjadi Kesalahan Aplikasi</h3><pre style='background:#1e293b;padding:12px;border-radius:10px;font-size:11.5px;color:#fbbf24;white-space:pre-wrap'>{tb}</pre><a href='/' style='display:inline-block;margin-top:14px;padding:10px 16px;background:#2563eb;color:#fff;text-decoration:none;border-radius:10px;font-weight:bold'>⬅️ Kembali ke Kasir</a></div>", 500

OPEN_URL_HANDLER = None
PICK_FILE_HANDLER = None

@app.route("/list_download_backups")
def list_download_backups():
    if "user" not in session or session["user"]["role"] != "ADMIN":
        return jsonify([])
    scan_dirs = [
        ("Documents", "/storage/emulated/0/Documents"),
        ("Internal", "/storage/emulated/0"),
        ("WhatsApp Docs", "/storage/emulated/0/Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Documents"),
        ("WhatsApp Docs", "/storage/emulated/0/WhatsApp/Media/WhatsApp Documents"),
    ]
    files = []
    seen = set()
    for label, dpath in scan_dirs:
        if os.path.isdir(dpath):
            try:
                for fn in sorted(os.listdir(dpath), reverse=True):
                    if fn.lower().endswith((".db", ".lpb")):
                        fullp = os.path.join(dpath, fn)
                        if fullp not in seen and os.path.isfile(fullp):
                            seen.add(fullp)
                            files.append({"name": fn, "folder": label, "path": fullp})
            except Exception:
                pass
    return jsonify(files)

@app.route("/delete_download_backup", methods=["POST"])
def delete_download_backup():
    if "user" not in session or session["user"]["role"] != "ADMIN":
        return jsonify({"ok": False, "msg": "Unauthorized"}), 403
    fpath = (request.json or {}).get("path", "").strip()
    dl_dir = "/storage/emulated/0/Download"
    if not fpath or not os.path.abspath(fpath).startswith("/storage/emulated/0") or not fpath.lower().endswith((".db", ".lpb")) or not os.path.exists(fpath):
        return jsonify({"ok": False, "msg": "File tidak valid atau sudah terhapus"}), 400
    try:
        os.remove(fpath)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "msg": str(e)}), 500

@app.route("/restore_from_path", methods=["POST"])
def restore_from_path():
    if "user" not in session or session["user"]["role"] != "ADMIN":
        return jsonify({"ok": False, "msg": "Unauthorized"}), 403
    fpath = (request.json or {}).get("path", "").strip()
    if not fpath or not os.path.exists(fpath):
        return jsonify({"ok": False, "msg": "File tidak ditemukan"}), 400
    try:
        with open(fpath, "rb") as f:
            raw = f.read()
        raw = backup_crypto.decrypt_bytes(raw)
        tmp = os.path.join(database.DB_DIR, "_tmp_restore.db")
        with open(tmp, "wb") as wf:
            wf.write(raw)
        c = sqlite3.connect(tmp)
        ic = c.execute("PRAGMA integrity_check").fetchone()[0]
        if str(ic).lower() != "ok":
            c.close()
            os.remove(tmp)
            return jsonify({"ok": False, "msg": "File backup rusak (integrity_check gagal)!"}), 400
        tbl = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        c.close()
        if "users" not in tbl or "transactions" not in tbl:
            os.remove(tmp)
            return jsonify({"ok": False, "msg": "Format database tidak valid!"}), 400
        added_tx, updated_tx = _smart_merge_from_sqlite(tmp)
        os.remove(tmp)
        flash(f"Database berhasil digabung (+{added_tx} nota baru, {updated_tx} diperbarui)!", "success")
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "msg": str(e)}), 500

@app.route("/open_wa")
def open_wa():
    u = request.args.get("url", "").strip()
    if u and callable(OPEN_URL_HANDLER):
        OPEN_URL_HANDLER(u)
        return ("OK", 200)
    return ("NO_HANDLER", 200)


@app.route("/pick_backup_file", methods=["POST"])
def pick_backup_file():
    if "user" not in session or session["user"]["role"] != "ADMIN":
        return jsonify({"ok": False, "msg": "Unauthorized"}), 403
    if callable(PICK_FILE_HANDLER):
        PICK_FILE_HANDLER()
        return jsonify({"ok": True})
    return jsonify({"ok": False, "msg": "NO_PICKER"})

if __name__ == "__main__":
    database.init_db(); database.init_settings(); database.init_stock()
    app.run(host="127.0.0.1", port=5000, debug=False)
