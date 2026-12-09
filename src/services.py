import random
import subprocess
from datetime import datetime
from src.models import get_receipt_settings

def generate_invoice_code():
    from src.database import get_connection
    cfg = get_receipt_settings()
    prefix = (cfg.get("invoice_prefix") or "INV").strip().upper().rstrip("-")
    seri = (cfg.get("invoice_series") or "A").strip().upper()
    tgl_kode = datetime.now().strftime("%Y%m")
    base = f"{prefix}-{tgl_kode}-"

    conn = get_connection()
    row = conn.execute("SELECT value FROM settings WHERE key = 'invoice_next_num'").fetchone()
    if row and str(row["value"]).isdigit():
        next_num = max(1, int(row["value"]))
    else:
        next_num = 1

    pat = f"{base}{seri}"
    max_db = 0
    for tr in conn.execute("SELECT invoice_code FROM transactions WHERE invoice_code LIKE ?", (pat + "%",)).fetchall():
        suf = str(tr["invoice_code"])[len(pat):]
        if suf.isdigit():
            max_db = max(max_db, int(suf))
    if max_db >= next_num:
        next_num = max_db + 1

    while True:
        code = f"{base}{seri}{next_num:03d}"
        exists = conn.execute("SELECT 1 FROM transactions WHERE invoice_code = ?", (code,)).fetchone()
        if not exists:
            break
        next_num += 1

    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('invoice_next_num', ?)", (str(next_num + 1),))
    conn.commit()
    conn.close()
    return code 

def format_rupiah(amount):
    return f"Rp {int(amount):,}".replace(",", ".")

def format_tgl_indo(dt_str):
    if not dt_str:
        return "-"
    s = str(dt_str).strip().replace("T", " ")
    for fmt, out in (("%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M"), ("%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"), ("%Y-%m-%d", "%d/%m/%Y")):
        try:
            limit = 19 if "S" in fmt else (16 if "H" in fmt else 10)
            return datetime.strptime(s[:limit], fmt).strftime(out)
        except Exception:
            continue
    return s[:16]

def build_thermal_receipt(inv, name, srv, qty, unit, total, pay, kasir, pay_method="CASH", paid_at=None, phone="", pickup_date=None, items=None, receipt_note="", created_at=None, discount_amount=0.0, delivery_fee=0.0, cash_received=0.0):
    cfg = get_receipt_settings()
    try:
        w = int(cfg.get("paper_width", 32))
    except ValueError:
        w = 32
    w = max(20, min(w, 64))

    tgl_cetak = datetime.now().strftime("%d/%m/%Y %H:%M")
    tgl = format_tgl_indo(created_at) if created_at else (format_tgl_indo(paid_at) if paid_at else tgl_cetak)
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

    if pickup_date and cfg.get("show_pickup_date", "1") == "1":
        ambil_txt = format_tgl_indo(pickup_date)
        if cfg.get("show_pickup_time") != "1":
            ambil_txt = ambil_txt.split(" ")[0]
        top_lines.append(f"Ambil: {ambil_txt}"[:w])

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

    note_flag = str(receipt_note or "").strip()
    if note_flag in ("1", "2", "3"):
        top_lines.append("Note :"[:w])
        for _ in range(int(note_flag)):
            top_lines.append("")

    extra_lines = [dash]
    disc_v = float(discount_amount or 0)
    deliv_v = float(delivery_fee or 0)
    if disc_v > 0:
        ld, vd = "Diskon", "-" + format_rupiah(disc_v)
        extra_lines.append(f"{ld}{' ' * max(1, w - len(ld) - len(vd))}{vd}"[:w])
    if deliv_v > 0:
        lo, vo = "Ongkir", format_rupiah(deliv_v)
        extra_lines.append(f"{lo}{' ' * max(1, w - len(lo) - len(vo))}{vo}"[:w])
    extra_lines.append(baris_total)
    cash_v = float(cash_received or 0)
    if pay == "LUNAS" and (pay_method or "CASH") == "CASH" and cash_v > 0:
        lt, vt = "Tunai", format_rupiah(cash_v)
        lk, vk = "Kembali", format_rupiah(max(0, cash_v - float(total)))
        extra_lines.append(f"{lt}{' ' * max(1, w - len(lt) - len(vt))}{vt}"[:w])
        extra_lines.append(f"{lk}{' ' * max(1, w - len(lk) - len(vk))}{vk}"[:w])
    top_lines.extend(extra_lines)

    top_lines.append(f"Dicetak: {tgl_cetak}"[:w])
    if is_lunas:
        spasi_pm = max(2, 8 - len(pm))
        baris_pm = f"{pm}{' ' * spasi_pm}{val_total}"
        top_lines.append(baris_pm[:w])

    status_big = "*** LUNAS ***" if is_lunas else "*** BELUM LUNAS ***"
    status_sub = "" if is_lunas else "Harap lunasi saat pengambilan"[:w].center(w)

    bottom_lines = [
        "Paraf Customer:".center(w),
        "",
        "",
        "____________________".center(w),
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
