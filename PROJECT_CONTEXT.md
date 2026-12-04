# PROJECT CONTEXT: Laundry Pro (WebView APK & Flask)

## 1. Status & Arsitektur Terbaru (v2.2.0 - Desember 2026)
- **Folder Proyek:** `~/laundry-cli` (GitHub: `Jayzer-Cyber/kasir-laundry`, branch `main`).
- **Arsitektur:** Aplikasi Web **Flask (`app.py`)** dengan CSS offline (`static/style.css`) + HTML (`templates/login.html`, `dashboard.html`, `struk.html`, `admin.html`, `activate.html`) yang dibungkus menjadi APK mandiri lewat **Flet WebView (`main.py`)** di GitHub Actions (`.github/workflows/build_apk.yml`).
- **Database SQLite (`data/laundry.db` / `FLET_APP_STORAGE_DATA`):** `users`, `customers`, `services`, `transactions` (mendukung `paid_at`, `payment_method`, `pickup_date`), `transaction_items` (mendukung `note` per item), `expenses`, `settings`, `stock_logs`, dan `app_license`.

## 2. Pembaruan & Fitur yang Sudah Selesai (v2.2.0)
- **Keamanan & Aktivasi Lisensi (`src/license_guard.py`):** Kunci lisensi perangkat berbasis Device ID (`LP-XXXX-XXXX`) dengan dukungan paket voucher `PERM` (Permanen), `2D` (Trial 2 Hari), `30D` (30 Hari), dan `365D` (1 Tahun).
- **Autentikasi Multi-Role (`src/database.py` & `src/models.py`):** Sinkronisasi akun bawaan `admin` (`OwnerLP#2026`) dan `kasir` (`kasir123`), serta manajemen tambah/hapus akun dan ubah sandi di Panel Admin.
- **Tata Letak Struk Presisi (`templates/struk.html`):** Kontainer struk rata tengah otomatis mengikuti lebar kertas thermal (`30`/`32`/`48` karakter) sehingga logo, header alamat, status `LUNAS`/`BELUM LUNAS`, kolom paraf, dan footer sejajar sempurna tanpa mengubah payload ESC/POS RawBT.
- **Opsi Ruang Note Manual per Item (`templates/dashboard.html` & `src/services.py`):** Dropdown pilihan `Note` di bawah jumlah item order; jika dipilih (`Ya`), mencetak 2 baris garis kosong rata kiri di bawah item pada struk untuk catatan tulisan pulpen kasir/pelanggan (dan tersembunyi jika `Tidak`).
- **Operasional Kasir & Admin Lengkap:** Transaksi multi-item (laundry & ritel Galon/Gas), kontrol stok, pencatatan pengeluaran, laporan rentang tanggal, edit/hapus transaksi & pengeluaran, Dark Mode + tema warna, dan auto-update checker GitHub Releases.

## 3. Langkah Berikutnya
Melakukan `git commit` dan `git push origin main` untuk memicu perakitan `.apk` rilis terbaru di GitHub Actions.
