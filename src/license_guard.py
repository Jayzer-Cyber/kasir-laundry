import os
import hmac
import hashlib
import uuid
import sqlite3
from datetime import datetime, timedelta
from src import database

# KUNCI RAHASIA MASTER (Harus sama persis dengan yang ada di ~/panel_owner.py)
MASTER_SECRET = b"LAUNDRY_PRO_MASTER_KEY_2026_JAYZER_EXCLUSIVE"

def _get_device_seed_path():
    os.makedirs(database.DB_DIR, exist_ok=True)
    return os.path.join(database.DB_DIR, ".device_uid")

def get_device_id():
    seed_file = _get_device_seed_path()
    if os.path.exists(seed_file):
        with open(seed_file, "r") as f:
            raw = f.read().strip()
            if raw:
                return raw
    # Buat ID unik persisten untuk perangkat ini
    node = str(uuid.getnode())
    rand_hex = uuid.uuid4().hex[:8].upper()
    digest = hashlib.sha256(f"{node}-{rand_hex}".encode()).hexdigest()[:8].upper()
    device_id = f"LP-{digest[:4]}-{digest[4:]}"
    with open(seed_file, "w") as f:
        f.write(device_id)
    return device_id

def _sign_voucher(device_id: str, plan: str) -> str:
    clean_id = device_id.strip().upper()
    clean_plan = plan.strip().upper()
    msg = f"{clean_id}|{clean_plan}".encode("utf-8")
    sig = hmac.new(MASTER_SECRET, msg, hashlib.sha256).hexdigest()[:12].upper()
    return f"{clean_plan}-{sig[:4]}-{sig[4:8]}-{sig[8:12]}"

def verify_and_activate(voucher_code: str):
    code = voucher_code.strip().upper()
    parts = code.split("-")
    if len(parts) != 4:
        return False, "Format voucher tidak valid! Contoh: PERM-XXXX-XXXX-XXXX"

    plan = parts[0]
    if plan not in ("PERM", "2D", "30D", "365D"):
        return False, "Tipe paket voucher tidak dikenali!"

    dev_id = get_device_id()
    expected = _sign_voucher(dev_id, plan)
    if not hmac.compare_digest(code, expected):
        return False, "Kode voucher salah atau bukan untuk Device ID HP ini!"

    now = datetime.now()
    if plan == "PERM":
        exp_str = "PERMANENT"
        label = "Permanen (Seumur Hidup)"
    elif plan == "2D":
        exp_str = (now + timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
        label = "Trial Aktif 2 Hari"
    elif plan == "30D":
        exp_str = (now + timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
        label = "Aktif 30 Hari"
    else:
        exp_str = (now + timedelta(days=365)).strftime("%Y-%m-%d %H:%M:%S")
        label = "Aktif 365 Hari (1 Tahun)"

    conn = database.get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS app_license (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            device_id TEXT NOT NULL,
            voucher_code TEXT NOT NULL,
            plan TEXT NOT NULL,
            activated_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            last_seen TEXT NOT NULL
        )
    """)
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("""
        INSERT OR REPLACE INTO app_license (id, device_id, voucher_code, plan, activated_at, expires_at, last_seen)
        VALUES (1, ?, ?, ?, ?, ?, ?)
    """, (dev_id, code, plan, now_str, exp_str, now_str))
    conn.commit()
    conn.close()
    return True, f"Aktivasi berhasil! Paket: {label}"

def check_license_status():
    dev_id = get_device_id()
    try:
        conn = database.get_connection()
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS app_license (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                device_id TEXT NOT NULL,
                voucher_code TEXT NOT NULL,
                plan TEXT NOT NULL,
                activated_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                last_seen TEXT NOT NULL
            )
        """)
        row = cur.fetchone() if False else cur.execute("SELECT * FROM app_license WHERE id = 1").fetchone()
        if not row:
            conn.close()
            return False, "Aplikasi belum diaktivasi.", None

        if row["device_id"] != dev_id:
            conn.close()
            return False, "Lisensi tidak cocok dengan perangkat ini.", None

        # Verifikasi ulang tanda tangan kriptografi di DB agar tidak bisa dimanipulasi manual
        expected = _sign_voucher(dev_id, row["plan"])
        if not hmac.compare_digest(row["voucher_code"], expected):
            conn.close()
            return False, "Data lisensi tidak valid.", None

        now = datetime.now()
        last_seen = datetime.strptime(row["last_seen"], "%Y-%m-%d %H:%M:%S")
        if now < last_seen - timedelta(hours=6):
            conn.close()
            return False, "Jam/tanggal HP terdeteksi dimundurkan! Perbaiki tanggal HP Anda.", None

        if row["expires_at"] != "PERMANENT":
            exp = datetime.strptime(row["expires_at"], "%Y-%m-%d %H:%M:%S")
            if now > exp:
                conn.close()
                return False, f"Masa aktif voucher berakhir pada {row['expires_at']}. Hubungi Admin untuk perpanjangan.", None

        cur.execute("UPDATE app_license SET last_seen = ? WHERE id = 1", (now.strftime("%Y-%m-%d %H:%M:%S"),))
        conn.commit()
        conn.close()
        return True, "Aktif", dict(row)
    except Exception as e:
        return False, f"Gagal memeriksa lisensi: {e}", None
