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
    try:
        w = int(cfg.get("paper_width", 32))
    except ValueError:
        w = 32
    w = max(20, min(w, 64))

    tgl = datetime.now().strftime("%d/%m/%Y %H:%M")
    eq = "=" * w
    dash = "-" * w
    is_lunas = (pay == "LUNAS")
    judul_nota = "BUKTI PEMBAYARAN LUNAS" if is_lunas else "*** NOTA TAGIHAN PENDING ***"

    lines = [
        eq,
        cfg.get("header_1", "LAUNDRY BERSIH")[:w].center(w),
        cfg.get("header_2", "")[:w].center(w),
        eq,
        judul_nota[:w].center(w),
        dash,
        f"No   : {inv}"[:w],
        f"Tgl  : {tgl}"[:w],
        f"Kasir: {kasir}"[:w],
        f"Plg  : {name}"[:w],
        dash,
        f"{srv}"[:w],
        f"{qty} {unit} x {format_rupiah(total/qty)}"[:w],
        f"TOTAL: {format_rupiah(total)}"[:w],
        dash,
    ]
    if is_lunas:
        lines.append("[ *** LUNAS *** ]"[:w].center(w))
    else:
        lines.append("! BELUM LUNAS (PENDING) !"[:w].center(w))
        lines.append("Harap lunasi saat pengambilan"[:w].center(w))
    lines.append(eq)
    for k in ["footer_1", "footer_2", "footer_3"]:
        val = cfg.get(k, "").strip()
        if val:
            lines.append(val[:w].center(w))
    lines.append(eq + "\n\n")
    return "\n".join(lines)

def print_via_bluetooth(receipt_text):
    try:
        subprocess.run(["termux-share", "-a", "send"], input=receipt_text.encode(), check=True)
        return True
    except Exception:
        return False
