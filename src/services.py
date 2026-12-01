import random
import subprocess
from datetime import datetime
from src.models import get_receipt_settings

def generate_invoice_code():
    from src.database import get_connection
    cfg = get_receipt_settings()
    prefix = (cfg.get("invoice_prefix") or "INV").strip().upper()
    tgl_kode = datetime.now().strftime("%Y%m")
    base = f"{prefix}-{tgl_kode}-"
    conn = get_connection()
    rows = conn.execute("SELECT invoice_code FROM transactions WHERE invoice_code LIKE ?", (base + "%",)).fetchall()
    max_num = 0
    for r in rows:
        try:
            num = int(r["invoice_code"].split("-")[-1])
            if num > max_num:
                max_num = num
        except Exception:
            pass
    conn.close()
    return f"{base}{max_num + 1:04d}" 

def format_rupiah(amount):
    return f"Rp {int(amount):,}".replace(",", ".")

def format_tgl_indo(dt_str):
    if not dt_str:
        return "-"
    try:
        clean = str(dt_str).replace("T", " ")[:16]
        return datetime.strptime(clean, "%Y-%m-%d %H:%M").strftime("%d/%m/%Y %H:%M")
    except Exception:
        return str(dt_str)[:16]

def build_thermal_receipt(inv, name, srv, qty, unit, total, pay, kasir, pay_method="CASH", paid_at=None, phone="", pickup_date=None, items=None):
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
    pm = (pay_method or "CASH").upper()

    judul_nota = "BUKTI PEMBAYARAN" if is_lunas else "NOTA TAGIHAN"
    lbl_total = "TOTAL"
    val_total = format_rupiah(total)
    spasi_total = max(1, w - len(lbl_total) - len(val_total))
    baris_total = f"{lbl_total}{' ' * spasi_total}{val_total}"

    top_lines = [
        eq,
        cfg.get("header_1", "BEACH LAUNDRY & DRY CLEAN")[:w].center(w),
        cfg.get("header_2", "")[:w].center(w),
        eq,
        judul_nota[:w].center(w),
        dash,
        f"No   : {inv}"[:w],
        f"Tgl  : {tgl}"[:w],
        f"Kasir: {kasir}"[:w],
        f"Plg  : {name}"[:w],
    ]

    hp = (phone or "").strip()
    if hp and hp != "-":
        top_lines.append(f"HP   : {hp}"[:w])

    if pickup_date:
        top_lines.append(f"Ambil: {format_tgl_indo(pickup_date)}"[:w])

    top_lines.append(dash)

    if items and len(items) > 0:
        for it in items:
            top_lines.append(f"{it['service_name']}"[:w])
            kiri = f"{it['qty']} {it['unit']} x {format_rupiah(it['price'])}"
            kanan = format_rupiah(it['subtotal'])
            sp = max(1, w - len(kiri) - len(kanan))
            top_lines.append(f"{kiri}{' ' * sp}{kanan}"[:w])
    else:
        top_lines.append(f"{srv}"[:w])
        top_lines.append(f"{qty} {unit} x {format_rupiah(total/qty)}"[:w])

    top_lines.extend([
        dash,
        baris_total,
    ])

    if is_lunas:
        tgl_bayar = format_tgl_indo(paid_at) if paid_at else tgl
        spasi_pm = max(2, 8 - len(pm))
        baris_pm = f"{pm}{' ' * spasi_pm}{val_total}"
        top_lines.append(tgl_bayar[:w])
        top_lines.append(baris_pm[:w])

    status_big = "*** LUNAS ***" if is_lunas else "! BELUM LUNAS !"
    status_sub = "" if is_lunas else "Harap lunasi saat pengambilan"[:w].center(w)

    bottom_lines = [
        "",
        "",
        "Paraf Customer:".center(w),
        "",
        "",
        "____________________".center(w),
        "",
        eq,
    ]
    for k in ["footer_1", "footer_2", "footer_3"]:
        val = cfg.get(k, "").strip()
        if val:
            bottom_lines.append(val[:w].center(w))
    bottom_lines.append(eq + "\n\n")

    full_lines = top_lines + ["", status_big.center(w)]
    if status_sub:
        full_lines.append(status_sub)
    full_lines += bottom_lines

    return {
        "full": "\n".join(full_lines),
        "top": "\n".join(top_lines),
        "status_big": status_big,
        "status_sub": status_sub,
        "bottom": "\n".join(bottom_lines),
    }

def print_via_bluetooth(receipt_text):
    try:
        subprocess.run(["termux-share", "-a", "send"], input=receipt_text.encode(), check=True)
        return True
    except Exception:
        return False
