from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from src.services import format_rupiah

console = Console()

def show_header():
    console.clear()
    console.print(Panel.fit("[bold cyan]KASIR & PEMBUKUAN LAUNDRY CLI[/bold cyan]", border_style="cyan"))

def show_services_table(services):
    t = Table(title="Paket Layanan", header_style="bold magenta")
    t.add_column("ID", justify="center", style="cyan")
    t.add_column("Layanan")
    t.add_column("Harga", justify="right", style="green")
    t.add_column("Satuan", justify="center")
    for s in services:
        t.add_row(str(s["id"]), s["name"], format_rupiah(s["price"]), s["unit"])
    console.print(t)

def show_transactions_table(txs):
    t = Table(title="Transaksi Terbaru", header_style="bold blue")
    t.add_column("Invoice", style="cyan")
    t.add_column("Pelanggan")
    t.add_column("Layanan")
    t.add_column("Total", justify="right", style="green")
    t.add_column("Bayar", justify="center")
    t.add_column("Status", justify="center")
    for x in txs:
        c = "green" if x["payment_status"] == "LUNAS" else "red"
        t.add_row(x["invoice_code"], x["customer_name"], f"{x['service_name']} ({x['weight_or_qty']}{x['unit']})", format_rupiah(x["total_amount"]), f"[{c}]{x['payment_status']}[/{c}]", x["laundry_status"])
    console.print(t)

def show_receipt(inv, name, srv, qty, unit, total, pay):
    txt = f"Invoice : [cyan]{inv}[/cyan]\nNama    : {name}\nLayanan : {srv} ({qty} {unit})\nTotal   : [bold green]{format_rupiah(total)}[/bold green]\nBayar   : {pay}"
    console.print(Panel(txt, title="Struk Digital", border_style="green"))
