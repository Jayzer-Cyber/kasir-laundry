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
    page.title = "Laundry Pro"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(color_scheme_seed=ft.Colors.BLUE)
    page.scroll = ft.ScrollMode.AUTO
    page.padding = 16

    database.init_db()
    database.init_settings()
    database.init_stock()

    current_user = {"username": None, "role": None}

    def toggle_dark(e):
        page.theme_mode = ft.ThemeMode.DARK if page.theme_mode == ft.ThemeMode.LIGHT else ft.ThemeMode.LIGHT
        page.update()

    def set_theme_color(color):
        page.theme = ft.Theme(color_scheme_seed=color)
        page.update()

    def show_snack(msg, color=ft.Colors.GREEN_700):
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
            page.pop_dialog()
        dlg = ft.AlertDialog(
            title=ft.Text(f"Struk {inv}", weight=ft.FontWeight.BOLD),
            content=ft.Container(
                content=ft.Text(teks, font_family="monospace", size=12, color=ft.Colors.BLACK),
                bgcolor=ft.Colors.GREY_100, padding=12, border_radius=8
            ),
            actions=[
                ft.Button("Cetak Bluetooth", icon=ft.Icons.PRINT, on_click=print_bt, bgcolor=ft.Colors.GREEN_700, color=ft.Colors.WHITE),
                ft.OutlinedButton("Salin WA", icon=ft.Icons.COPY, on_click=copy_wa),
                ft.TextButton("Tutup", on_click=close_dlg),
            ],
        )
        page.show_dialog(dlg)

    def show_dashboard():
        page.controls.clear()
        is_admin = (current_user["role"] == "ADMIN")

        page.add(
            ft.Card(
                elevation=2,
                content=ft.Container(
                    padding=12,
                    content=ft.Row([
                        ft.Row([
                            ft.Icon(ft.Icons.LOCAL_LAUNDRY_SERVICE, color=ft.Colors.PRIMARY, size=28),
                            ft.Column([
                                ft.Text(current_user["username"].upper(), size=15, weight=ft.FontWeight.BOLD),
                                ft.Text(f"Role: {current_user['role']}", size=11, color=ft.Colors.GREY_600)
                            ], spacing=1)
                        ]),
                        ft.Row([
                            ft.IconButton(ft.Icons.DARK_MODE, tooltip="Ganti Mode Gelap/Terang", on_click=toggle_dark),
                            ft.IconButton(ft.Icons.LOGOUT, tooltip="Keluar", icon_color=ft.Colors.RED_600, on_click=lambda e: show_login())
                        ], spacing=0)
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
                )
            )
        )

        srvs = models.get_all_services()
        dd_srv = ft.Dropdown(label="Pilih Layanan / Produk", options=[ft.dropdown.Option(str(s["id"]), f"{s['name']} ({services.format_rupiah(s['price'])}/{s['unit']})") for s in srvs], value=str(srvs[0]["id"]) if srvs else None)
        tf_nama = ft.TextField(label="Nama Pelanggan (kosong = Umum)", prefix_icon=ft.Icons.PERSON)
        tf_hp = ft.TextField(label="No. WA (opsional)", prefix_icon=ft.Icons.PHONE)
        tf_qty = ft.TextField(label="Berat / Jumlah", keyboard_type=ft.KeyboardType.NUMBER, value="1")
        dd_pay = ft.Dropdown(label="Status Bayar", options=[ft.dropdown.Option("LUNAS"), ft.dropdown.Option("BELUM_LUNAS")], value="LUNAS")

        def simpan_tx(e):
            if not dd_srv.value or not tf_qty.value:
                show_snack("Lengkapi layanan dan jumlah!", ft.Colors.RED_700)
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

        form_card = ft.Card(
            elevation=2,
            content=ft.Container(
                padding=14,
                content=ft.Column([
                    ft.Text("Transaksi Baru", size=16, weight=ft.FontWeight.BOLD),
                    dd_srv, tf_nama, tf_hp,
                    ft.Row([ft.Container(tf_qty, expand=True), ft.Container(dd_pay, expand=True)]),
                    ft.Button("Simpan & Cetak Struk", icon=ft.Icons.RECEIPT_LONG, on_click=simpan_tx, width=400, height=44)
                ], spacing=10)
            )
        )

        tab_kasir = ft.Column([
            form_card,
            ft.Text("Riwayat Nota Terbaru", size=16, weight=ft.FontWeight.BOLD),
        ], spacing=10)

        for t in models.get_transactions(15):
            def make_lunasi(code):
                return lambda e: (models.update_transaction_status(code, "SELESAI", "LUNAS"), show_dashboard(), show_receipt_dialog(code))
            is_lunas = (t["payment_status"] == "LUNAS")
            badge_bg = ft.Colors.GREEN_100 if is_lunas else ft.Colors.RED_100
            badge_txt = ft.Colors.GREEN_900 if is_lunas else ft.Colors.RED_900
            btn = ft.Button("Lunasi", on_click=make_lunasi(t["invoice_code"]), bgcolor=ft.Colors.GREEN_700, color=ft.Colors.WHITE) if not is_lunas else ft.IconButton(ft.Icons.PRINT, tooltip="Cetak Ulang", on_click=lambda e, c=t["invoice_code"]: show_receipt_dialog(c))

            tab_kasir.controls.append(
                ft.Card(
                    elevation=1,
                    content=ft.Container(
                        padding=12,
                        content=ft.Row([
                            ft.Column([
                                ft.Row([
                                    ft.Text(t["invoice_code"], weight=ft.FontWeight.BOLD, size=13),
                                    ft.Container(ft.Text(t["payment_status"], size=10, weight=ft.FontWeight.BOLD, color=badge_txt), bgcolor=badge_bg, padding=4, border_radius=6)
                                ]),
                                ft.Text(f"{t['customer_name']} • {t['service_name']} ({t['weight_or_qty']} {t['unit']})", size=13),
                                ft.Text(f"{services.format_rupiah(t['total_amount'])} | {t['laundry_status']}", size=12, color=ft.Colors.GREY_600)
                            ], expand=True, spacing=3),
                            btn
                        ])
                    )
                )
            )

        stok_items = models.get_retail_stock_summary()
        dd_stok = ft.Dropdown(label="Pilih Barang", options=[ft.dropdown.Option(str(i["id"]), i["name"]) for i in stok_items], value=str(stok_items[0]["id"]) if stok_items else None)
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
            ft.Card(elevation=2, content=ft.Container(padding=14, content=ft.Column([
                ft.Text("Saldo Stok Galon & Gas", size=16, weight=ft.FontWeight.BOLD),
                *[ft.Text(f"• {i['name']}: Beli {i['masuk']} | Jual {i['terjual']} | Pakai {i['pakai']} → Sisa: {i['sisa_sistem']} {i['unit']}", weight=ft.FontWeight.W_500) for i in stok_items],
                dd_stok, dd_aksi, tf_qstok, tf_bstok,
                ft.Button("Update Stok", icon=ft.Icons.INVENTORY_2, on_click=simpan_stok, width=400)
            ], spacing=8))),
            ft.Card(elevation=2, content=ft.Container(padding=14, content=ft.Column([
                ft.Text("Catat Pengeluaran Kasir", size=16, weight=ft.FontWeight.BOLD),
                tf_ket, tf_nom,
                ft.Button("Simpan Pengeluaran", icon=ft.Icons.MONEY_OFF, on_click=simpan_exp, width=400, bgcolor=ft.Colors.ORANGE_700, color=ft.Colors.WHITE)
            ], spacing=8)))
        ], spacing=10)

        active_tab = {"idx": 0}
        content_box = ft.Container(content=tab_kasir, padding=4)
        def switch_tab(idx):
            active_tab["idx"] = idx
            content_box.content = [tab_kasir, tab_stok, tab_admin][idx] if is_admin else [tab_kasir, tab_stok][idx]
            page.update()

        nav_btns = [
            ft.Button("Kasir", icon=ft.Icons.POINT_OF_SALE, on_click=lambda e: switch_tab(0), expand=True),
            ft.Button("Stok & Biaya", icon=ft.Icons.INVENTORY, on_click=lambda e: switch_tab(1), expand=True),
        ]

        if is_admin:
            bln = datetime.now().strftime("%Y-%m")
            s = models.get_financial_summary(bln)
            cfg = models.get_receipt_settings()
            dd_width = ft.Dropdown(label="Ukuran Kertas Printer", options=[ft.dropdown.Option("32", "Kertas Kecil 58mm (32 huruf)"), ft.dropdown.Option("30", "Kertas Mini 58mm Padat (30 huruf)"), ft.dropdown.Option("48", "Kertas Besar 80mm (48 huruf)")], value=cfg.get("paper_width", "32"))
            tf_h1 = ft.TextField(label="Header 1 (Nama Toko)", value=cfg.get("header_1", ""))
            tf_h2 = ft.TextField(label="Header 2 (Alamat/HP)", value=cfg.get("header_2", ""))
            tf_f1 = ft.TextField(label="Footer 1", value=cfg.get("footer_1", ""))
            tf_f2 = ft.TextField(label="Footer 2", value=cfg.get("footer_2", ""))
            tf_f3 = ft.TextField(label="Footer 3", value=cfg.get("footer_3", ""))

            def simpan_cfg(e):
                models.update_receipt_settings(tf_h1.value, tf_h2.value, tf_f1.value, tf_f2.value, tf_f3.value, dd_width.value)
                show_snack("Pengaturan struk diperbarui!")

            def stat_box(title, val, bg, fg):
                return ft.Container(
                    content=ft.Column([ft.Text(title, size=11, color=fg), ft.Text(val, size=15, weight=ft.FontWeight.BOLD, color=fg)], spacing=2),
                    bgcolor=bg, padding=12, border_radius=10, expand=True
                )

            tab_admin = ft.Column([
                ft.Text(f"Ringkasan Keuangan ({bln})", size=16, weight=ft.FontWeight.BOLD),
                ft.Row([
                    stat_box("Omzet Lunas", services.format_rupiah(s["income_lunas"]), ft.Colors.GREEN_100, ft.Colors.GREEN_900),
                    stat_box("Piutang Pending", services.format_rupiah(s["piutang"]), ft.Colors.ORANGE_100, ft.Colors.ORANGE_900),
                ]),
                ft.Row([
                    stat_box("Pengeluaran", services.format_rupiah(s["expense"]), ft.Colors.RED_100, ft.Colors.RED_900),
                    stat_box("Laba Bersih Kas", services.format_rupiah(s["net_profit"]), ft.Colors.BLUE_100, ft.Colors.BLUE_900),
                ]),
                ft.Card(elevation=2, content=ft.Container(padding=14, content=ft.Column([
                    ft.Text("Pilih Warna Tema Aplikasi", weight=ft.FontWeight.BOLD),
                    ft.Row([
                        ft.Button("Biru", on_click=lambda e: set_theme_color(ft.Colors.BLUE), bgcolor=ft.Colors.BLUE, color=ft.Colors.WHITE),
                        ft.Button("Hijau", on_click=lambda e: set_theme_color(ft.Colors.GREEN), bgcolor=ft.Colors.GREEN, color=ft.Colors.WHITE),
                        ft.Button("Ungu", on_click=lambda e: set_theme_color(ft.Colors.PURPLE), bgcolor=ft.Colors.PURPLE, color=ft.Colors.WHITE),
                        ft.Button("Teal", on_click=lambda e: set_theme_color(ft.Colors.TEAL), bgcolor=ft.Colors.TEAL, color=ft.Colors.WHITE),
                    ], wrap=True)
                ]))),
                ft.Card(elevation=2, content=ft.Container(padding=14, content=ft.Column([
                    ft.Text("Setting Kertas & Teks Struk", size=16, weight=ft.FontWeight.BOLD),
                    dd_width, tf_h1, tf_h2, tf_f1, tf_f2, tf_f3,
                    ft.Button("Simpan Teks Struk", icon=ft.Icons.SAVE, on_click=simpan_cfg, width=400)
                ], spacing=8)))
            ], spacing=10)
            nav_btns.append(ft.Button("Admin", icon=ft.Icons.ADMIN_PANEL_SETTINGS, on_click=lambda e: switch_tab(2), expand=True))

        page.add(ft.Row(nav_btns, spacing=6), content_box)
        page.update()

    def show_login():
        page.controls.clear()
        tf_u = ft.TextField(label="Username", prefix_icon=ft.Icons.PERSON)
        tf_p = ft.TextField(label="Password", password=True, prefix_icon=ft.Icons.LOCK)
        def do_login(e):
            u = models.authenticate_user(tf_u.value.strip(), tf_p.value)
            if u:
                current_user["username"] = u["username"]
                current_user["role"] = u["role"]
                show_dashboard()
            else:
                show_snack("Login gagal! Cek username/password.", ft.Colors.RED_700)
        page.add(ft.Container(
            padding=16,
            content=ft.Card(
                elevation=4,
                content=ft.Container(
                    padding=24,
                    content=ft.Column([
                        ft.Row([ft.IconButton(ft.Icons.DARK_MODE, on_click=toggle_dark)], alignment=ft.MainAxisAlignment.END),
                        ft.Icon(ft.Icons.LOCAL_LAUNDRY_SERVICE, size=60, color=ft.Colors.PRIMARY),
                        ft.Text("LAUNDRY PRO", size=24, weight=ft.FontWeight.BOLD),
                        ft.Text("Sistem Kasir & Pembukuan", size=12, color=ft.Colors.GREY_600),
                        tf_u, tf_p,
                        ft.Button("Masuk", on_click=do_login, width=300, height=45),
                        ft.TextButton("🔄 Cek Update Aplikasi", on_click=lambda e: updater.check_for_updates(page, manual=True))
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12)
                )
            )
        ))
        page.update()

    updater.check_for_updates(page)
    show_login()

ft.run(main)
