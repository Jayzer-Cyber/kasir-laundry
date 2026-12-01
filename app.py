import os
import json
import ssl
import urllib.request
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from src import database, models, services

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
CURRENT_VERSION = "v2.0.2"

@app.context_processor
def inject_helpers():
    return dict(format_rupiah=services.format_rupiah, app_version=CURRENT_VERSION)

@app.route("/api/check-update")
def check_update():
    try:
        ctx = ssl._create_unverified_context()
        req = urllib.request.Request("https://github.com", headers={"User-Agent": "LaundryPro"})
        with urllib.request.urlopen(req, timeout=6, context=ctx) as resp:
            data = json.loads(resp.read().decode())
            tag = data.get("tag_name", "")
            apk = next((a["browser_download_url"] for a in data.get("assets", []) if a["name"].endswith(".apk")), None)
            if tag and tag != CURRENT_VERSION and apk:
                return jsonify({"update": True, "version": tag, "url": apk})
        return jsonify({"update": False, "version": CURRENT_VERSION})
    except Exception:
        return jsonify({"update": False, "version": CURRENT_VERSION})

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
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))

@app.route("/")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    q = request.args.get("q", "")
    bln = request.args.get("bln", "")
    st = request.args.get("st", "")
    return render_template(
        "dashboard.html",
        user=session["user"],
        services=models.get_all_services(),
        q=q, bln=bln, st=st,
        txs=models.search_transactions_kasir(q, bln, st, 50),
        stock=models.get_retail_stock_summary(),
        default_pickup=(datetime.now() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    )

@app.route("/transaksi", methods=["POST"])
def tambah_transaksi():
    if "user" not in session: return redirect(url_for("login"))
    sids = request.form.getlist("service_id[]")
    qtys = request.form.getlist("qty[]")
    srvs = {s["id"]: s for s in models.get_all_services()}

    items = []
    total = 0.0
    all_retail = True
    for sid_str, qty_str in zip(sids, qtys):
        if not sid_str or not qty_str: continue
        sid = int(sid_str)
        qty = float(qty_str)
        sel = srvs.get(sid)
        if not sel or qty <= 0: continue
        sub = qty * float(sel["price"])
        total += sub
        if sel["estimated_hours"] != 0:
            all_retail = False
        items.append({"sid": sid, "qty": qty, "price": float(sel["price"]), "subtotal": sub, "is_retail": sel["estimated_hours"] == 0})

    if not items:
        flash("Pilih minimal 1 item layanan/barang!", "danger")
        return redirect(url_for("dashboard"))

    name = request.form.get("name", "").strip() or ("Pembeli Umum" if all_retail else "Pelanggan")
    phone = request.form.get("phone", "-").strip() or "-"
    pay = request.form["payment_status"]
    pm = request.form.get("payment_method", "CASH")
    pickup = request.form.get("pickup_date", "")

    cid = models.get_or_create_customer(name, phone)
    inv = services.generate_invoice_code()
    models.create_multi_transaction(inv, cid, items, total, pay, "SELESAI" if all_retail else "ANTREAN", pm, pickup)

    for it in items:
        if it["is_retail"]:
            models.adjust_stock(it["sid"], "TERJUAL", it["qty"], f"Nota {inv} ({name})", session["user"]["username"])

    return redirect(url_for("struk", inv=inv))

@app.route("/update/<inv>", methods=["POST"])
def update_tx(inv):
    if "user" not in session: return redirect(url_for("login"))
    ls = request.form.get("laundry_status") or None
    ps = request.form.get("payment_status") or None
    models.update_transaction_status(inv, ls, ps, request.form.get("payment_method", "CASH"))
    if ps == "LUNAS":
        return redirect(url_for("struk", inv=inv))
    flash(f"Nota {inv} diperbarui!", "success")
    return redirect(url_for("dashboard"))

@app.route("/struk/<inv>")
def struk(inv):
    if "user" not in session: return redirect(url_for("login"))
    tx = models.get_transaction_by_invoice(inv)
    if not tx: return redirect(url_for("dashboard"))
    rcp = services.build_thermal_receipt(
        tx["invoice_code"], tx["customer_name"], tx["service_name"],
        tx["weight_or_qty"], tx["unit"], tx["total_amount"],
        tx["payment_status"], session["user"]["username"], tx["payment_method"], tx["paid_at"], tx["customer_phone"], tx["pickup_date"], models.get_transaction_items(inv)
    )
    return render_template("struk.html", rcp=rcp, inv=inv, is_lunas=(tx["payment_status"] == "LUNAS"))

@app.route("/pengeluaran", methods=["POST"])
def pengeluaran():
    if "user" not in session: return redirect(url_for("login"))
    models.add_expense(request.form["title"], request.form["category"], float(request.form["amount"]), session["user"]["username"])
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
        biaya = float(request.form.get("biaya") or 0)
        if biaya > 0:
            models.add_expense(f"Restok Barang ID-{sid} ({qty})", "RESTOK_BARANG", biaya, uname)
        flash("Stok masuk dicatat!", "success")
    elif aksi == "PAKAI_LAUNDRY":
        models.adjust_stock(sid, "PAKAI_LAUNDRY", qty, "Dipakai operasional laundry", uname)
        flash("Pemakaian operasional dicatat!", "success")
    return redirect(url_for("dashboard"))

@app.route("/admin/tx/edit", methods=["POST"])
def admin_edit_tx():
    if "user" not in session or session["user"]["role"] != "ADMIN": return redirect(url_for("dashboard"))
    inv = request.form["inv"]
    models.edit_transaction_admin(inv, float(request.form["qty"]), request.form["payment_status"], session["user"]["username"])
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
    models.edit_expense_admin(int(request.form["eid"]), request.form["title"], request.form["category"], float(request.form["amount"]))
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
        elif act == "struk":
            models.update_receipt_settings(request.form["h1"], request.form["h2"], request.form["f1"], request.form["f2"], request.form["f3"], request.form["width"], request.form.get("prefix", "INV"))
            flash("Setting kertas & teks struk disimpan!", "success")
        elif act == "user":
            ok = models.add_user(request.form["username"].strip(), request.form["password"], request.form["role"])
            flash("User dibuat!" if ok else "Username sudah dipakai!", "success" if ok else "danger")
        elif act == "ubah_pw":
            models.update_user_password(int(request.form["uid"]), request.form["new_password"])
            flash("Password akun berhasil diperbarui!", "success")
        elif act == "hapus_user":
            ok = models.delete_user(int(request.form["uid"]))
            flash("Akun berhasil dihapus!" if ok else "Akun admin utama tidak boleh dihapus!", "success" if ok else "danger")
        return redirect(url_for("admin_panel"))

    today = datetime.now().strftime("%Y-%m-%d")
    first_day = datetime.now().strftime("%Y-%m-01")
    start_date = request.args.get("start_date", first_day)
    end_date = request.args.get("end_date", today)
    rep = models.get_report_by_date_range(start_date, end_date)
    return render_template(
        "admin.html", user=session["user"], start_date=start_date, end_date=end_date,
        summary=rep["summary"], report_txs=rep["txs"], expenses=rep["exps"],
        services=models.get_all_services(), cfg=models.get_receipt_settings(),
        users=models.get_all_users(), stock_logs=models.get_stock_logs_by_date(start_date, end_date)
    )

if __name__ == "__main__":
    database.init_db(); database.init_settings(); database.init_stock()
    app.run(host="127.0.0.1", port=5000, debug=False)
