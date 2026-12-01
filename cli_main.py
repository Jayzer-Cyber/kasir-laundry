from datetime import datetime
from src.database import init_db, init_settings, init_stock
from src import models, services, ui
from rich.prompt import Prompt, FloatPrompt, IntPrompt, Confirm
from rich.panel import Panel
from rich.table import Table

def login_screen():
    while True:
        ui.show_header()
        ui.console.print("[bold yellow]Silakan Login Terlebih Dahulu[/bold yellow]\n")
        u = Prompt.ask("Username")
        p = Prompt.ask("Password", password=True)
        user = models.authenticate_user(u.strip(), p)
        if user:
            return user
        Prompt.ask("[red]Username atau password salah![/red] Tekan Enter...")

def menu_baru(user):
    ui.show_header()
    srvs = models.get_all_services()
    ui.show_services_table(srvs)
    sid = IntPrompt.ask("\nID Layanan / Produk")
    sel = next((s for s in srvs if s["id"] == sid), None)
    if not sel:
        Prompt.ask("[red]ID salah![/red] Enter...")
        return

    is_retail = (sel["estimated_hours"] == 0)
    name = Prompt.ask("Nama Pelanggan", default="Pembeli Umum" if is_retail else "")
    phone = Prompt.ask("No. HP", default="-")
    qty = FloatPrompt.ask(f"Jumlah ({sel['unit']})", default=1.0 if is_retail else None)
    total = qty * sel["price"]
    pay = Prompt.ask("Bayar", choices=["LUNAS", "BELUM_LUNAS"], default="LUNAS" if is_retail else "BELUM_LUNAS")

    cid = models.get_or_create_customer(name, phone)
    inv = services.generate_invoice_code()
    init_stat = "SELESAI" if is_retail else "ANTREAN"
    models.create_transaction(inv, cid, sid, qty, total, pay, init_stat)

    if is_retail:
        models.adjust_stock(sid, "TERJUAL", qty, f"Nota {inv} ({name})", user["username"])

    struk = services.build_thermal_receipt(inv, name, sel["name"], qty, sel["unit"], total, pay, user["username"])
    ui.console.print(Panel(struk, title="Preview Struk 58mm", border_style="green"))

    if Confirm.ask("Cetak struk lewat Bluetooth Printer sekarang?", default=True):
        services.print_via_bluetooth(struk)
    Prompt.ask("\nEnter untuk kembali")

def menu_update(user):
    ui.show_header()
    txs = models.get_transactions(30)
    ui.show_transactions_table(txs)
    inv = Prompt.ask("\nKode Invoice (kosongkan = batal)", default="").strip().upper()
    if not inv: return
    ls = Prompt.ask("Status Cucian", choices=["SKIP", "ANTREAN", "PROSES", "SIAP_AMBIL", "SELESAI"], default="SKIP")
    ps = Prompt.ask("Status Bayar", choices=["SKIP", "LUNAS", "BELUM_LUNAS"], default="SKIP")
    ok = models.update_transaction_status(inv, None if ls=="SKIP" else ls, None if ps=="SKIP" else ps)
    if not ok:
        Prompt.ask("[red]Kode Invoice tidak ditemukan![/red] Enter...")
        return

    ui.console.print("[green]Status transaksi diperbarui![/green]")
    tx = models.get_transaction_by_invoice(inv)
    if tx and Confirm.ask("Cetak ulang struk untuk nota ini?", default=(ps == "LUNAS")):
        struk = services.build_thermal_receipt(tx["invoice_code"], tx["customer_name"], tx["service_name"], tx["weight_or_qty"], tx["unit"], tx["total_amount"], tx["payment_status"], user["username"])
        ui.console.print(Panel(struk, title="Preview Struk Pelunasan", border_style="green"))
        services.print_via_bluetooth(struk)
    Prompt.ask("\nEnter untuk kembali")

def menu_keluar(user):
    ui.show_header()
    ui.console.print(f"[bold yellow]Catat Pengeluaran (Oleh: {user['username']})[/bold yellow]\n")
    t = Prompt.ask("Keterangan Pengeluaran")
    c = Prompt.ask("Kategori", choices=["BAHAN_BAKU", "RESTOK_BARANG", "OPERASIONAL", "GAJI", "LAINNYA"], default="OPERASIONAL")
    a = FloatPrompt.ask("Nominal (Rp)")
    models.add_expense(t, c, a, user["username"])
    Prompt.ask("[green]Pengeluaran tersimpan![/green] Enter...")

def menu_stok(user):
    while True:
        ui.show_header()
        items = models.get_retail_stock_summary()
        t = Table(title="Kontrol Stok & Balance (Galon / Gas)", header_style="bold cyan")
        t.add_column("ID", justify="center")
        t.add_column("Nama Barang")
        t.add_column("Beli (Masuk)", justify="right", style="green")
        t.add_column("Terjual", justify="right", style="yellow")
        t.add_column("Pakai Laundry", justify="right", style="magenta")
        t.add_column("Sisa Sistem", justify="right", style="bold cyan")
        for it in items:
            t.add_row(str(it["id"]), it["name"], f"{it['masuk']} {it['unit']}", f"{it['terjual']} {it['unit']}", f"{it['pakai']} {it['unit']}", f"{it['sisa_sistem']} {it['unit']}")
        ui.console.print(t)

        ui.console.print("\n1. Input Pembelian / Restok Masuk\n2. Catat Pemakaian Gas Laundry\n3. Cek Balance Stok Fisik\n0. Kembali\n")
        aksi = Prompt.ask("Pilih", choices=["1", "2", "3", "0"], default="0")
        if aksi == "0": break
        sid = IntPrompt.ask("Masukkan ID Barang")
        sel = next((x for x in items if x["id"] == sid), None)
        if not sel:
            Prompt.ask("[red]ID Barang tidak valid![/red] Enter...")
            continue

        if aksi == "1":
            qty = FloatPrompt.ask(f"Jumlah beli masuk ({sel['unit']})")
            models.adjust_stock(sid, "MASUK", qty, "Pembelian / Restok", user["username"])
            if Confirm.ask("Catat pembelian ini ke Pengeluaran Kas juga?", default=True):
                biaya = FloatPrompt.ask("Total Harga Beli dari Agen (Rp)")
                models.add_expense(f"Restok {qty} {sel['unit']} {sel['name']}", "RESTOK_BARANG", biaya, user["username"])
            Prompt.ask("[green]Stok masuk berhasil dicatat![/green] Enter...")
        elif aksi == "2":
            qty = FloatPrompt.ask(f"Jumlah dipakai laundry ({sel['unit']})", default=1.0)
            ket = Prompt.ask("Keterangan", default="Dipakai mesin pengering/setrika")
            models.adjust_stock(sid, "PAKAI_LAUNDRY", qty, ket, user["username"])
            Prompt.ask("[green]Pemakaian operasional dicatat![/green] Enter...")
        elif aksi == "3":
            fisik = FloatPrompt.ask(f"Hitung jumlah fisik di toko sekarang ({sel['unit']})")
            selisih = fisik - sel["sisa_sistem"]
            if selisih == 0:
                ui.console.print(f"\n[bold green]STATUS: BALANCE (Cocok 100% = {fisik} {sel['unit']})[/bold green]")
            else:
                tanda = "+" if selisih > 0 else ""
                ui.console.print(f"\n[bold red]STATUS: TIDAK BALANCE! Selisih {tanda}{selisih} {sel['unit']} (Sistem: {sel['sisa_sistem']}, Fisik: {fisik})[/bold red]")
            Prompt.ask("\nTekan Enter...")

def menu_laporan():
    ui.show_header()
    default_m = datetime.now().strftime("%Y-%m")
    f = Prompt.ask("Filter (YYYY-MM misal 2026-12, atau SEMUA)", default=default_m)
    month_param = None if f.upper() == "SEMUA" else f.strip()
    s = models.get_financial_summary(month_param)
    label = month_param if month_param else "SEMUA WAKTU"
    rep = f"Periode         : [bold]{label}[/bold]\nPemasukan Lunas : [green]{services.format_rupiah(s['income_lunas'])}[/green]\nPiutang Pending : [yellow]{services.format_rupiah(s['piutang'])}[/yellow]\nPengeluaran     : [red]{services.format_rupiah(s['expense'])}[/red]\n------------------------------------------\nLaba Bersih Kas : [cyan]{services.format_rupiah(s['net_profit'])}[/cyan]"
    ui.console.print(Panel(rep, title="Laporan Keuangan", border_style="cyan"))
    exps = models.get_recent_expenses(10)
    if exps:
        t = Table(title="10 Pengeluaran Terbaru", header_style="bold red")
        t.add_column("Tanggal"); t.add_column("Keterangan"); t.add_column("Nominal", justify="right"); t.add_column("Oleh", style="cyan")
        for e in exps:
            t.add_row(e["created_at"][:16], e["title"], services.format_rupiah(e["amount"]), e["recorded_by"])
        ui.console.print(t)
    Prompt.ask("\nEnter untuk kembali")

def menu_tambah_user():
    ui.show_header()
    u = Prompt.ask("Username Baru")
    p = Prompt.ask("Password Baru", password=True)
    r = Prompt.ask("Role", choices=["KASIR", "ADMIN"], default="KASIR")
    ok = models.add_user(u.strip(), p, r)
    Prompt.ask("[green]User berhasil dibuat![/green] Enter..." if ok else "[red]Username sudah dipakai![/red] Enter...")

def menu_layanan():
    ui.show_header()
    ui.show_services_table(models.get_all_services())
    ui.console.print("\n1. Ubah Harga Layanan/Barang\n2. Tambah Paket/Barang Baru\n0. Kembali")
    aksi = Prompt.ask("Pilih", choices=["1", "2", "0"], default="0")
    if aksi == "1":
        sid = IntPrompt.ask("ID yang diubah")
        harga = FloatPrompt.ask("Harga Baru (Rp)")
        ok = models.update_service_price(sid, harga)
        Prompt.ask("[green]Harga diperbarui![/green] Enter..." if ok else "[red]ID tidak ditemukan![/red] Enter...")
    elif aksi == "2":
        nama = Prompt.ask("Nama Layanan / Barang Baru")
        unit = Prompt.ask("Satuan (kg/pcs/galon/tabung)", default="pcs")
        harga = FloatPrompt.ask("Harga (Rp)")
        jam = IntPrompt.ask("Estimasi Selesai jam (0 jika barang langsung beli)", default=0)
        models.add_service(nama, unit, harga, jam)
        Prompt.ask("[green]Item baru ditambahkan![/green] Enter...")

def menu_setting_struk():
    ui.show_header()
    cfg = models.get_receipt_settings()
    h1 = Prompt.ask("Header Baris 1 (Nama Laundry)", default=cfg.get("header_1", ""))
    h2 = Prompt.ask("Header Baris 2 (Alamat / HP)", default=cfg.get("header_2", ""))
    f1 = Prompt.ask("Footer Baris 1", default=cfg.get("footer_1", ""))
    f2 = Prompt.ask("Footer Baris 2", default=cfg.get("footer_2", ""))
    f3 = Prompt.ask("Footer Baris 3", default=cfg.get("footer_3", ""))
    models.update_receipt_settings(h1, h2, f1, f2, f3)
    Prompt.ask("\n[green]Teks struk berhasil diperbarui![/green] Enter...")

def main():
    init_db(); init_settings(); init_stock()
    while True:
        user = login_screen()
        while True:
            ui.show_header()
            ui.console.print(f"Login sebagai: [bold green]{user['username']}[/bold green] ([cyan]{user['role']}[/cyan])\n")
            ui.console.print("1. Transaksi Baru (Laundry / Galon / Gas)\n2. Daftar, Pelunasan & Cetak Ulang Struk\n3. Catat Pengeluaran\n8. Kontrol Stok & Cek Balance (Galon / Gas)")
            if user["role"] == "ADMIN":
                ui.console.print("4. Laporan Keuangan & Laba Rugi\n5. Tambah Akun Kasir/Admin\n6. Setting Paket, Barang & Harga\n7. Setting Header & Footer Struk")
            ui.console.print("9. Logout\n0. Keluar Aplikasi\n")
            valid = ["1", "2", "3", "8", "9", "0"] + (["4", "5", "6", "7"] if user["role"] == "ADMIN" else [])
            c = Prompt.ask("Pilih", choices=valid)
            if c == "1": menu_baru(user)
            elif c == "2": menu_update(user)
            elif c == "3": menu_keluar(user)
            elif c == "8": menu_stok(user)
            elif c == "4": menu_laporan()
            elif c == "5": menu_tambah_user()
            elif c == "6": menu_layanan()
            elif c == "7": menu_setting_struk()
            elif c == "9": break
            elif c == "0": return

if __name__ == "__main__":
    main()
