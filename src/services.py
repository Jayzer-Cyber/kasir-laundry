import random
import subprocess
from datetime import datetime
from src.models import get_receipt_settings

def generate_invoice_code():
    return f"INV-{datetime.now().strftime('%Y%m%d')}-{random.randint(1000, 9999)}"

def format_rupiah(amount):
    return f"Rp {int(amount):,}".replace(",", ".")

def build_thermal_receipt(inv, name, srv, qty, unit, total, pay, kasir):
    cfg = get_receipt_settings()
    tgl = datetime.now().strftime("%d/%m/%Y %H:%M")
    lines = [
        "================================",
        cfg.get("header_1", "LAUNDRY BERSIH")[:32].center(32),
        cfg.get("header_2", "")[:32].center(32),
        "================================",
        f"No   : {inv}",
        f"Tgl  : {tgl}",
        f"Kasir: {kasir}",
        f"Plg  : {name[:24]}",
        "--------------------------------",
        f"{srv[:32]}",
        f"{qty} {unit} x {format_rupiah(total/qty)}",
        f"TOTAL: {format_rupiah(total)}",
        f"BAYAR: {pay}",
        "================================",
    ]
    for k in ["footer_1", "footer_2", "footer_3"]:
        val = cfg.get(k, "").strip()
        if val:
            lines.append(val[:32].center(32))
    lines.append("================================\n\n")
    return "\n".join(lines)

def print_via_bluetooth(receipt_text):
    try:
        subprocess.run(["termux-share", "-a", "send"], input=receipt_text.encode(), check=True)
        return True
    except Exception:
        return False
