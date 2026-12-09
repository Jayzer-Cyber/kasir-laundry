# PROJECT CONTEXT: Laundry Pro (WebView APK & Flask)

## 1. Status & Arsitektur Terbaru (v2.3.16 - Desember 2026)
- **Folder Proyek:** `~/laundry-cli` (Backup aman di `~/beachlaundry` | GitHub: `Jayzer-Cyber/kasir-laundry`, branch `main`, commit `a240bda`, versi `v2.3.16`).
- **Arsitektur:** Aplikasi Web **Flask (`app.py`)** dengan CSS offline (`static/style.css`) + HTML (`templates/login.html`, `dashboard.html`, `struk.html`, `admin.html`, `activate.html`) yang dibungkus menjadi APK mandiri lewat **Flet WebView (`main.py`, `flet_webview`, port `18080`)** di GitHub Actions (`.github/workflows/build_apk.yml`).
- **Database SQLite (`data/laundry.db` / `FLET_APP_STORAGE_DATA`):** `users`, `customers`, `services`, `transactions` (`paid_at`, `payment_method`, `pickup_date`, `receipt_note`, `discount_amount`, `delivery_fee`, `cash_received`, `rack_location`, `qris_ref`), `transaction_items` (`note`), `expenses`, `settings`, `stock_logs`, dan `app_license`.

## 2. Pembaruan Lengkap Rilis v2.3.16
### A. Keamanan Database, Auto-Backup Terjadwal & Smart Merge Restore
- **Pengaman Database Anti-Korup (`src/database.py` & `app.py`):**
  - Auto-migrasi skema kolom otomatis (`ensure_schema`) saat `get_connection()` dipanggil pada database versi lama.
  - Penulisan WAL checkpoint otomatis (`synchronous=NORMAL`, `wal_autocheckpoint=100`, `busy_timeout=30000`), *auto-recovery* otomatis jika SQLite mendeteksi file rusak, serta pengecekan `PRAGMA integrity_check` sebelum restore.
- **Auto-Backup Terjadwal & Otomatis (`app.py` & `templates/admin.html`):**
  - Saklar geser modern *auto-save* (`auto_backup_enabled`) dan pengaturan jam auto-backup harian (`auto_backup_time`) di **Panel Admin → Backup & Reset**.
  - Auto-backup harian otomatis di latar belakang tiap transaksi/pelunasan serta saat **Keluar (Logout)** ke `Internal Storage / Download / LaundryPro_Backup/` dengan rotasi maksimal **2 file terbaru**.
- **Menu Utama Restore Data Terakhir WA & Smart Merge (`app.py`, `src/models.py`, `templates/admin.html`, `templates/dashboard.html`):**
  - Menjadi kartu menu utama ke-6 di beranda Kasir (`m6`) yang dapat diaktifkan/nonaktifkan lewat saklar di Panel Admin.
  - Hanya mengunci **1 file `.lpb` paling baru** dari WhatsApp Documents agar kasir tidak salah memilih file lama.
  - Menggunakan **Smart Merge + Sync Edit Admin (`_smart_merge_from_sqlite`)** setelah membuat cadangan darurat `PreRestore_Safety_*.lpb`: transaksi baru kasir hari berjalan tetap aman tanpa tertimpa, nota yang dikoreksi Admin otomatis diperbarui item & nominalnya, lisensi perangkat tetap terjaga tanpa input voucher ulang, dan file backup WA terhapus otomatis setelah berhasil dipulihkan.

### B. Kontrol Verifikasi QRIS, Alur Cucian Satu Arah & Kontrol Cucian Admin
- **Kontrol Saklar Verifikasi QRIS (`src/database.py`, `src/models.py`, `app.py`, `templates/admin.html`, `templates/dashboard.html`):**
  - Dua saklar *auto-save* di Panel Admin (**Menu Kasir**): **📱 Peringatan Verifikasi QRIS** (`opt_qris_warn`) dan **🔢 Wajib 4 Digit No. Referensi QRIS** (`opt_qris_ref`).
  - Berlaku pada Transaksi Baru Lunas maupun Pelunasan Piutang, lengkap dengan badge audit **`📱 Ref #XXXX`** di Laporan Keuangan Admin.
- **Alur Status Cucian Satu Arah, Konfirmasi & Auto-Kosong Rak (`app.py`, `templates/dashboard.html`):**
  - Progres status cucian di Kasir (`Antrean` -> `Sedang Proses` -> `Siap Diambil` -> `Sudah Diambil`) bersifat **satu arah** dengan **popup konfirmasi modern**, dan saat berstatus **`📦 Sudah Diambil`** lokasi rak otomatis dikosongkan serta dikunci.
- **Menu Baru `🧺 Kontrol Cucian` di Panel Admin (`app.py`, `templates/admin.html`):**
  - Ditempatkan di baris pertama grid Panel Admin berdampingan dengan **Laporan Keuangan**, dilengkapi filter **Periode Tanggal**, **4 kartu ringkasan status real-time**, pencarian, serta koreksi status cucian (maju/mundur) dengan tombol **💾 Simpan**.

### C. Penyempurnaan UI/UX Kasir, Stok, Pengeluaran & Update APK
- **Kartu Nota Kasir Lebar Penuh (`src/models.py` & `templates/dashboard.html`):** Rincian multi-item per baris lengkap dengan jumlah dan subtotal rupiah per item, garis aksen warna status di sisi kiri (hijau `LUNAS`, oranye `BELUM_LUNAS`), serta selang-seling warna kartu.
- **Alur Pasca-Cetak Struk Bersih (`app.py` & `templates/dashboard.html`):** Form Transaksi Baru otomatis kembali kosong setelah cetak struk dan tombol Back mengarah tepat ke Menu Transaksi Kasir.
- **Kontras LCD Kalkulator Tunai & Pelunasan (`templates/dashboard.html`):** Layar LCD gelap kontras tinggi agar tajam di **Mode Terang (Tema Putih)** maupun **Mode Gelap**, serta aktif baik di Transaksi Baru maupun Pelunasan CASH.
- **Format Ribuan Otomatis & Log Berperiode Default Hari Ini (`app.py`, `templates/dashboard.html`, `templates/admin.html`):** Format ribuan otomatis (`1.000`, `10.000`) pada Catat Pengeluaran Kasir (dengan popup konfirmasi modern + log pengeluaran berperiode), Biaya Beli Stok, dan Edit Pengeluaran Admin. Tabel Ringkasan Stok berada di Panel Admin di atas Riwayat Log Stok, sementara di Kasir tampil Riwayat Log Stok *read-only* dengan default periode hari ini.
- **Popup Konfirmasi Update Aplikasi Modern (`templates/login.html`):** Menampilkan modal perbandingan versi saat pembaruan APK tersedia sebelum membuka tautan unduhan.

## 3. Aturan Teknis & Larangan Penting (Flet v0.80+ / APK)
- **Versi Flet (`flet-build-action@v1`):** Menggunakan API Flet v0.80+ (`ft.run(main)`, `flet_webview.WebView`, port `18080`).
- **DILARANG memasukkan kontrol layanan (`ft.FilePicker`, `ft.Share`, `ft.UrlLauncher`) ke `page.overlay`:** Gunakan pola asinkron langsung (`await ft.FilePicker().pick_files(...)` dan `await ft.Share().share_files(...)`).
- **Jembatan Native Android (`main.py` <-> `app.py`):** Gunakan `web_app.OPEN_URL_HANDLER`, `web_app.PICK_FILE_HANDLER`, dan `web_app.SHARE_FILE_HANDLER`.
