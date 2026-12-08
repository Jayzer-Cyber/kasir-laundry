# PROJECT CONTEXT: Laundry Pro (WebView APK & Flask)

## 1. Status & Arsitektur Terbaru (v2.3.16 - Desember 2026)
- **Folder Proyek:** `~/laundry-cli` (Backup aman di `~/beachlaundry` | GitHub: `Jayzer-Cyber/kasir-laundry`, branch `main`, commit `eceb601`, versi `v2.3.16`).
- **Arsitektur:** Aplikasi Web **Flask (`app.py`)** dengan CSS offline (`static/style.css`) + HTML (`templates/login.html`, `dashboard.html`, `struk.html`, `admin.html`, `activate.html`) yang dibungkus menjadi APK mandiri lewat **Flet WebView (`main.py`, `flet_webview`, port `18080`)** di GitHub Actions (`.github/workflows/build_apk.yml`).
- **Database SQLite (`data/laundry.db` / `FLET_APP_STORAGE_DATA`):** `users`, `customers`, `services`, `transactions` (mendukung `paid_at`, `payment_method`, `pickup_date`, `rack_location`, `qris_ref`), `transaction_items` (mendukung `note` per item), `expenses`, `settings`, `stock_logs`, dan `app_license`.

## 2. Pembaruan & Fitur Terbaru (v2.3.16)
- **Kontrol Saklar Verifikasi Pembayaran QRIS (`src/database.py`, `src/models.py`, `app.py`, `templates/admin.html`, `templates/dashboard.html`):**
  - Dua saklar *auto-save* baru di Panel Admin (**Menu Kasir**): **📱 Peringatan Verifikasi QRIS** (`opt_qris_warn`) dan **🔢 Wajib 4 Digit No. Referensi QRIS** (`opt_qris_ref`).
  - Saat metode bayar **QRIS** dipilih di Kasir (Transaksi Baru Lunas maupun Pelunasan Piutang), modal konfirmasi menampilkan kotak peringatan kuning cek layar HP pelanggan dan kolom wajib isi minimal 4 digit terakhir No. Referensi/RRN (`qris_ref`).
  - Badge audit **`📱 Ref #XXXX`** tampil pada kartu Detail Transaksi di Laporan Keuangan Admin.
- **Alur Status Cucian Satu Arah, Konfirmasi & Auto-Kosong Rak (`app.py`, `templates/dashboard.html`):**
  - Progres status cucian di Kasir (`Antrean` -> `Sedang Proses` -> `Siap Diambil` -> `Sudah Diambil`) bersifat **satu arah**, dilengkapi **popup konfirmasi modern** sebelum berubah.
  - Saat status diubah menjadi **`📦 Sudah Diambil`**, lokasi rak (`rack_location`) otomatis dikosongkan di database dan baris input rak dikunci/disembunyikan.
  - Tata letak kartu nota di **Cari Nota & Pelunasan** dirapikan menjadi *full-width stacked*.
- **Menu Baru `🧺 Kontrol Cucian` & Koreksi Status di Panel Admin (`app.py`, `templates/admin.html`):**
  - Ditempatkan di baris pertama grid Panel Admin berdampingan dengan **Laporan Keuangan**, dilengkapi filter **Periode Tanggal** (`Dari` - `Sampai` + pintasan *Hari Ini* & *Bulan Ini*), **4 kartu ringkasan status real-time**, pencarian nama/nota, serta dropdown koreksi status cucian (maju/mundur) dengan tombol **💾 Simpan**.

## 3. Aturan Teknis & Larangan Penting (Flet v0.80+ / APK)
- **Versi Flet (`flet-build-action@v1`):** Menggunakan API Flet v0.80+ (`ft.run(main)`, `flet_webview.WebView`, port `18080`).
- **DILARANG memasukkan kontrol layanan (`ft.FilePicker`, `ft.Share`, `ft.UrlLauncher`) ke `page.overlay`:** Gunakan pola asinkron langsung (`await ft.FilePicker().pick_files(...)` dan `await ft.Share().share_files(...)`).
- **Jembatan Native Android (`main.py` <-> `app.py`):** Gunakan `web_app.OPEN_URL_HANDLER`, `web_app.PICK_FILE_HANDLER`, dan `web_app.SHARE_FILE_HANDLER`.
- **Dual-Mode Browser & APK:** Deteksi `navigator.userAgent.includes("wv") || window.location.port === "18080"` sebelum memanggil jembatan native APK agar tetap kompatibel di browser lokal Chrome.
