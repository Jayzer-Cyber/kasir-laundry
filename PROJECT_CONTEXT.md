# PROJECT CONTEXT: Sistem Kasir & Pembukuan Laundry CLI

## 1. Ringkasan Proyek
Aplikasi Kasir, Pembukuan Keuangan (Cash Basis), dan Kontrol Stok berbasis Python CLI & SQLite di Termux Android. Mendukung cetak struk thermal Bluetooth 58mm (via `termux-share` ke RawBT/Bluetooth Print).

## 2. Struktur Folder (`~/laundry-cli`)
- `main.py` : Menu interaktif utama, autentikasi login, alur kasir, pelunasan, kontrol stok, dan pengaturan admin.
- `data/laundry.db` : Database SQLite3.
- `src/database.py` : Koneksi SQLite, inisialisasi tabel (`users`, `customers`, `services`, `transactions`, `expenses`, `settings`, `stock_logs`), dan seeding data awal.
- `src/models.py` : Query CRUD, verifikasi login SHA-256, hitung laba rugi berbasis tanggal lunas (`paid_at`), dan log keluar-masuk stok.
- `src/services.py` : Generator kode invoice (`INV-YYYYMMDD-XXXX`), format Rupiah, template struk thermal 32 karakter (rata tengah), dan cetak via `termux-share`.
- `src/ui.py` : Komponen tampilan tabel dan panel menggunakan library `rich`.

## 3. Skema Database (`data/laundry.db`)
- **`users`**: `id`, `username`, `password` (SHA-256), `role` (`ADMIN` / `KASIR`). Default: `admin`/`admin123`, `kasir`/`kasir123`.
- **`customers`**: `id`, `name`, `phone`, `created_at`.
- **`services`**: `id`, `name`, `unit`, `price`, `estimated_hours` (`0` = barang ritel langsung beli seperti Aqua Galon & Gas 3kg), `stock`.
- **`transactions`**: `id`, `invoice_code`, `customer_id`, `service_id`, `weight_or_qty`, `total_amount`, `payment_status` (`LUNAS`/`BELUM_LUNAS`), `laundry_status`, `created_at`, `paid_at` (pencatatan omzet masuk).
- **`expenses`**: `id`, `title`, `category`, `amount`, `recorded_by`, `created_at`.
- **`stock_logs`**: `id`, `service_id`, `type` (`MASUK`/`TERJUAL`/`PAKAI_LAUNDRY`), `qty`, `note`, `recorded_by`, `created_at`.
- **`settings`**: `key` (`header_1`, `header_2`, `footer_1`, `footer_2`, `footer_3`), `value`.

## 4. Pembagian Hak Akses
- **KASIR & ADMIN**: Menu `1` (Transaksi Baru & Cetak Struk), Menu `2` (Daftar, Pelunasan & Cetak Ulang Struk), Menu `3` (Catat Pengeluaran), Menu `8` (Kontrol Stok & Cek Balance Galon/Gas).
- **KHUSUS ADMIN**: Menu `4` (Laporan Keuangan & Laba Rugi), Menu `5` (Tambah Akun User), Menu `6` (Setting Paket, Barang & Harga), Menu `7` (Setting Header & Footer Struk).
