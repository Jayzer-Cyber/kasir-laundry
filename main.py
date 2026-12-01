import os
import urllib.parse
import flet as ft
from datetime import datetime
from src import database, models, services, updater

APP_DATA = os.getenv("FLET_APP_STORAGE_DATA")
if APP_DATA:
    database.DB_DIR = APP_DATA
    database.DB_PATH = os.path.join(APP_DATA, "laundry.db")

def main(page: ft.Page):
    page.title = "Kasir Laundry"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.scroll = ft.ScrollMode.AUTO
    page.padding = 16

    database.init_db()
    database.init_settings()
    database.init_stock()

    current_user = {"username": None, "role": None}

    def show_snack(msg, color=ft.Colors.GREEN):
        sb = ft.SnackBar(ft.Text(msg, color=ft.Colors.WHITE), bgcolor=color)
        page.overlay.append(sb)
        sb.open = True
        page.update()

    def show_receipt_dialog(inv):
        tx = models.get_transaction_by_invoice(inv)
        if not tx:
            return
        teks = services.build_thermal_receipt(
            tx["invoice_code"], tx["customer_name"], tx["service_name"],
            tx["weight_or_qty"], tx["unit"], tx["total_amount"],
            tx["payment_status"], current_user["username"]
        )
        def print_bt(e):
            page.launch_url("rawbt:" + urllib.parse.quote(teks))
        def copy_wa(e):
            page.set_clipboard(teks)
            show_snack("Struk disalin ke clipboard!")
        def close_dlg(e):
            dlg.open = False
            page.update()
        dlg = ft.AlertDialog(
            title=ft.Text(f"Struk {inv}"),
            content=ft.Container(content=ft.Text(teks, font_family="monospace", size=12), bgcolor=ft.Colors.GREY_100, padding=10),
            actions=[
                ft.ElevatedButton("Cetak Bluetooth", on_click=print_bt, bgcolor=ft.Colors.GREEN, color=ft.Colors.WHITE),
                ft.OutlinedButton("Salin WA", on_click=copy_wa),
                ft.TextButton("Tutup", on_click=close_dlg),
            ],
        )
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    def show_dashboard():
        page.controls.clear()
        is_admin = (current_user["role"] == "ADMIN")
        page.add(ft.Row([
            ft.Text(f"🧺 {current_user['username']} ({current_user['role']})", size=18, weight=ft.FontWeight.BOLD),
            ft.IconButton(ft.Icons.LOGOUT, on_click=lambda e: show_login())
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN))

        srvs = models.get_all_services()
        dd_srv = ft.Dropdown(label="Layanan / Produk", options=[ft.dropdown.Option(str(s["id"]), f"{s['name']} ({services.format_rupiah(s['price'])}/{s['unit']})") for s in srvs], value=str(srvs["id"]) if srvs else None)
        tf_nama = ft.TextField(label="Nama Pelanggan (kosong = Umum)")
        tf_hp = ft.TextField(label="No. WA (opsional)")
        tf_qty = ft.TextField(label="Berat / Jumlah", keyboard_type=ft.KeyboardType.NUMBER, value="1")
        dd_pay = ft.Dropdown(label="Pembayaran", options=[ft.dropdown.Option("LUNAS"), ft.dropdown.Option("BELUM_LUNAS")], value="LUNAS")

        def simpan_tx(e):
            if not dd_srv.value or not tf_qty.value:
                show_snack("Lengkapi data!", ft.Colors.RED)
                return
            sid = int(dd_srv.value)
            sel = next((s for s in srvs if s["id"] == sid), None)
            qty = float(tf_qty.value)
            is_retail = (sel["estimated_hours"] == 0)
            nama = tf_nama.value.strip() or ("Pembeli Umum" if is_retail else "Pelanggan")
            cid = models.get_or_create_customer(nama, tf_hp.value.strip() or "-")
            inv = services.generate_invoice_code()
            models.create_transaction(inv, cid, sid, qty, qty * sel["price"], dd_pay.value, "SELESAI" if is_retail else "ANTREAN")
            if is_retail:
                models.adjust_stock(sid, "TERJUAL", qty, f"Nota {inv}", current_user["username"])
            show_dashboard()
            show_receipt_dialog(inv)

        tab_kasir = ft.Column([
            dd_srv, tf_nama, tf_hp,
            ft.Row([ft.Container(tf_qty, expand=True), ft.Container(dd_pay, expand=True)]),
            ft.ElevatedButton("Simpan & Cetak Struk", on_click=simpan_tx, bgcolor=ft.Colors.BLUE, color=ft.Colors.WHITE),
            ft.Divider(),
            ft.Text("Nota Terbaru", weight=ft.FontWeight.BOLD),
        ], spacing=8)

        for t in models.get_transactions(15):
            def make_lunasi(code):
                return lambda e: (models.update_transaction_status(code, "SELESAI", "LUNAS"), show_dashboard(), show_receipt_dialog(code))
            btn = ft.ElevatedButton("Lunasi", on_click=make_lunasi(t["invoice_code"]), bgcolor=ft.Colors.GREEN, color=ft.Colors.WHITE) if t["payment_status"] != "LUNAS" else ft.IconButton(ft.Icons.PRINT, on_click=lambda e, c=t["invoice_code"]: show_receipt_dialog(c))
            tab_kasir.controls.append(ft.Card(ft.Container(ft.Row([
                ft.Column([
                    ft.Text(f"{t['invoice_code']} - {t['customer_name']}", weight=ft.FontWeight.BOLD),
                    ft.Text(f"{t['service_name']} ({t['weight_or_qty']} {t['unit']}) • {services.format_rupiah(t['total_amount'])}"),
                    ft.Text(f"{t['payment_status']} | {t['laundry_status']}", size=12, color=ft.Colors.GREEN if t["payment_status"]=="LUNAS" else ft.Colors.RED)
                ], expand=True), btn
            ]), padding=10)))

        stok_items = models.get_retail_stock_summary()
        dd_stok = ft.Dropdown(label="Barang", options=[ft.dropdown.Option(str(i["id"]), i["name"]) for i in stok_items], value=str(stok_items["id"]) if stok_items else None)
        dd_aksi = ft.Dropdown(label="Jenis", options=[ft.dropdown.Option("MASUK", "+ Beli/Restok"), ft.dropdown.Option("PAKAI_LAUNDRY", "- Pakai Laundry")], value="MASUK")
        tf_qstok = ft.TextField(label="Jumlah", keyboard_type=ft.KeyboardType.NUMBER, value="1")
        tf_bstok = ft.TextField(label="Biaya Beli Rp (opsional)", keyboard_type=ft.KeyboardType.NUMBER, value="0")

        def simpan_stok(e):
            if not dd_stok.value: return
            sid = int(dd_stok.value)
            qty = float(tf_qstok.value or 0)
            models.adjust_stock(sid, dd_aksi.value, qty, "Update via App", current_user["username"])
            biaya = float(tf_bstok.value or 0)
            if dd_aksi.value == "MASUK" and biaya > 0:
                models.add_expense(f"Restok ID-{sid}", "RESTOK_BARANG", biaya, current_user["username"])
            show_snack("Stok diperbarui!")
            show_dashboard()

        tf_ket = ft.TextField(label="Keterangan Pengeluaran")
        tf_nom = ft.TextField(label="Nominal (Rp)", keyboard_type=ft.KeyboardType.NUMBER)
        def simpan_exp(e):
            if not tf_ket.value or not tf_nom.value: return
            models.add_expense(tf_ket.value, "OPERASIONAL", float(tf_nom.value), current_user["username"])
            show_snack("Pengeluaran dicatat!")
            show_dashboard()

        tab_stok = ft.Column([
            ft.Text("Saldo Stok Galon & Gas", weight=ft.FontWeight.BOLD),
            *[ft.Text(f"• {i['name']}: Beli {i['masuk']} | Jual {i['terjual']} | Pakai {i['pakai']} → Sisa: {i['sisa_sistem']} {i['unit']}") for i in stok_items],
            dd_stok, dd_aksi, tf_qstok, tf_bstok,
            ft.ElevatedButton("Update Stok", on_click=simpan_stok, bgcolor=ft.Colors.TEAL, color=ft.Colors.WHITE),
            ft.Divider(),
            ft.Text("Catat Pengeluaran", weight=ft.FontWeight.BOLD),
            tf_ket, tf_nom,
            ft.ElevatedButton("Simpan Pengeluaran", on_click=simpan_exp, bgcolor=ft.Colors.ORANGE, color=ft.Colors.WHITE)
        ], spacing=8)

        tabs_list = [
            ft.Tab(text="Kasir", content=ft.Container(tab_kasir, padding=8)),
            ft.Tab(text="Stok & Biaya", content=ft.Container(tab_stok, padding=8)),
        ]

        if is_admin:
            bln = datetime.now().strftime("%Y-%m")
            s = models.get_financial_summary(bln)
            cfg = models.get_receipt_settings()
            tf_h1 = ft.TextField(label="Header 1", value=cfg.get("header_1", ""))
            tf_h2 = ft.TextField(label="Header 2", value=cfg.get("header_2", ""))
            tf_f1 = ft.TextField(label="Footer 1", value=cfg.get("footer_1", ""))
            tf_f2 = ft.TextField(label="Footer 2", value=cfg.get("footer_2", ""))
            tf_f3 = ft.TextField(label="Footer 3", value=cfg.get("footer_3", ""))
            def simpan_cfg(e):
                models.update_receipt_settings(tf_h1.value, tf_h2.value, tf_f1.value, tf_f2.value, tf_f3.value)
                show_snack("Struk diperbarui!")
            tab_admin = ft.Column([
                ft.Text(f"Laporan ({bln})", weight=ft.FontWeight.BOLD),
                ft.Text(f"Omzet Lunas: {services.format_rupiah(s['income_lunas'])}", color=ft.Colors.GREEN, weight=ft.FontWeight.BOLD),
                ft.Text(f"Piutang: {services.format_rupiah(s['piutang'])}", color=ft.Colors.ORANGE),
                ft.Text(f"Pengeluaran: {services.format_rupiah(s['expense'])}", color=ft.Colors.RED),
                ft.Text(f"Laba Bersih: {services.format_rupiah(s['net_profit'])}", weight=ft.FontWeight.BOLD),
                ft.Divider(),
                tf_h1, tf_h2, tf_f1, tf_f2, tf_f3,
                ft.ElevatedButton("Simpan Teks Struk", on_click=simpan_cfg)
            ], spacing=8)
            tabs_list.append(ft.Tab(text="Admin", content=ft.Container(tab_admin, padding=8)))

        page.add(ft.Tabs(selected_index=0, tabs=tabs_list, expand=True))
        page.update()

    def show_login():
        page.controls.clear()
        tf_u = ft.TextField(label="Username")
        tf_p = ft.TextField(label="Password", password=True)
        def do_login(e):
            u = models.authenticate_user(tf_u.value.strip(), tf_p.value)
            if u:
                current_user["username"] = u["username"]
                current_user["role"] = u["role"]
                show_dashboard()
            else:
                show_snack("Login gagal!", ft.Colors.RED)
        page.add(ft.Container(ft.Column([
            ft.Text("🧺 Kasir Laundry", size=24, weight=ft.FontWeight.BOLD),
            tf_u, tf_p,
            ft.ElevatedButton("Masuk", on_click=do_login, width=300, bgcolor=ft.Colors.BLUE, color=ft.Colors.WHITE)
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12), padding=24))
        page.update()

    updater.check_for_updates(page)
    show_login()

ft.run(main)
