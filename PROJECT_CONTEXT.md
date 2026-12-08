# PROJECT CONTEXT: Laundry Pro (WebView APK & Flask)

## 1. Status & Arsitektur Terbaru (v2.3.15 - Desember 2026)
- **Folder Proyek:** `~/laundry-cli` (Backup aman di `~/beachlaundry` | GitHub: `Jayzer-Cyber/kasir-laundry`, branch `main`, commit terbaru `f419ba5`).
- **Arsitektur:** Aplikasi Web **Flask (`app.py`)** dengan CSS offline (`static/style.css`) + HTML (`templates/login.html`, `dashboard.html`, `struk.html`, `admin.html`, `activate.html`) yang dibungkus menjadi APK mandiri lewat **Flet WebView (`main.py`, `flet_webview`, port `18080`)** di GitHub Actions (`.github/workflows/build_apk.yml`).
- **Database SQLite (`data/laundry.db` / `FLET_APP_STORAGE_DATA`):** `users`, `customers`, `services`, `transactions` (mendukung `paid_at`, `payment_method`, `pickup_date`), `transaction_items` (mendukung `note` per item), `expenses`, `settings`, `stock_logs`, dan `app_license`.

## 2. Pembaruan & Fitur yang Sudah Selesai
### A. Core Sistem & Operasional (v2.2.0)
- **Keamanan & Aktivasi Lisensi (`src/license_guard.py`):** Kunci lisensi perangkat berbasis Device ID (`LP-XXXX-XXXX`) dengan dukungan paket voucher `PERM` (Permanen), `2D` (Trial 2 Hari), `30D` (30 Hari), dan `365D` (1 Tahun).
- **Autentikasi Multi-Role (`src/database.py` & `src/models.py`):** Sinkronisasi akun bawaan `admin` (`OwnerLP#2026`) dan `kasir` (`kasir123`), serta manajemen tambah/hapus akun dan ubah sandi di Panel Admin.
- **Tata Letak Struk Presisi (`templates/struk.html`):** Kontainer struk rata tengah otomatis mengikuti lebar kertas thermal (`30`/`32`/`48` karakter) sehingga logo, header alamat, status `LUNAS`/`BELUM LUNAS`, kolom paraf, dan footer sejajar sempurna tanpa mengubah payload ESC/POS RawBT.
- **Opsi Ruang Note Manual per Item (`templates/dashboard.html` & `src/services.py`):** Dropdown pilihan `Note` di bawah jumlah item order; jika dipilih (`Ya`), mencetak 2 baris garis kosong rata kiri di bawah item pada struk untuk catatan tulisan pulpen kasir/pelanggan.

### B. Peningkatan UI/UX, Splash Screen & Navigasi Mobile (v2.3.1)
- **Perbaikan Logo Splash Screen APK (`main.py` & `assets/`):** Menggunakan `logo_beach_transparent.png` dengan `assets_dir="assets"` agar menyatu mulus dengan latar biru utama (`#1976D2`).
- **Navigasi Grid 2 Kolom & Tombol Back Hardware Android (`templates/admin.html` & `templates/dashboard.html`):** Grid kartu 2 kolom di beranda Admin & Kasir, sinkronisasi `history.pushState` / `popstate`, serta tombol `🚪 Keluar` di topbar Admin.
- **Pengaturan Menu Kasir & 8 Palet Warna Tema (`templates/admin.html` & `static/style.css`):** Toggle switch modern dan 8 pilihan palet warna tema yang sinkron di Mode Terang & Gelap.
- **Manajemen Pelanggan Terdaftar + Edit & Hapus (`app.py` & `templates/admin.html`):** Daftar kartu pelanggan (**7 data per halaman**), pencarian, modal **✏️ Edit**, dan **🗑️ Hapus**.

### C. Native Android FilePicker, Share WhatsApp & Waktu Lokal (v2.3.13 – v2.3.14)
- **Jembatan `ft.FilePicker` & `ft.Share` di WebView APK (`main.py` & `app.py`):** Mendukung pemilih file restore `.lpb`/`.db` lewat `POST /pick_backup_file` dan kirim file `.lpb` langsung ke WhatsApp Owner lewat `POST /share_backup_wa` (rotasi maksimal 3 file `.lpb` terbaru), dengan deteksi dual-mode browser & APK (`wv` / port `18080`).
- **Edit Multi-Item per Nota & Hierarki Back (`src/models.py`, `app.py`, `templates/admin.html`):** Kartu transaksi mobile dengan input jumlah per item (`item_qty_<id>`) dan tombol Back HP kembali ke Laporan Keuangan pasca-simpan.
- **Sinkronisasi Jam Lokal WIB & Opsi Tanggal/Jam Ambil (`src/models.py`, `src/services.py`, `templates/admin.html`, `templates/dashboard.html`):** Seluruh `created_at` memakai `datetime('now', 'localtime')`, serta opsi terpisah `show_pickup_date` dan `show_pickup_time`.

### D. Pemolesan UI Kasir, Format WhatsApp & Penggolongan Keuangan (v2.3.15 - Terbaru, commit `f419ba5`)
- **Kalkulator Tunai Tanpa Auto `+` (`templates/dashboard.html`):** Memperbaiki `posQuickCash()` agar tombol nominal cepat (`10rb`, `20rb`, `50rb`, `100rb`) langsung mengganti nominal secara bersih, dan hanya menjumlahkan apabila kasir menekan tombol `+` secara manual.
- **Custom Confirmation & Alert Modal Modern (`templates/dashboard.html`):** Mengganti dialog bawaan browser (`confirm()` dan `alert()`) dengan `#customConfirmModal` bergaya kartu gelap modern (*backdrop blur*, ikon status, ringkasan rincian pembayaran, serta dukungan tombol Back HP).
- **Format Struk Nota & Notifikasi Pengambilan WhatsApp Presisi (`templates/struk.html` & `templates/dashboard.html`):**
  - `kirimWA()` di `struk.html` diatur ke **30 kolom (`waCols = 30`)** agar garis pembatas penuh 1 baris di layar HP, rincian item tidak terpotong ke bawah, serta **Header**, **Judul Nota**, **`*** LUNAS ***`**, **Paraf Customer**, dan **Footer** sejajar rata tengah.
  - `kirimWaSelesai()` di `dashboard.html` dipercantik dengan bingkai header toko, ikon berpoin (*No. Nota*, *Lokasi Rak*, *Status*, *Tagihan*), dan penutup yang ramah.
- **Penggolongan Ringkasan Keuangan Modern (`templates/admin.html`):** Mengelompokkan 10 kartu metrik menjadi **Hero Card Laba Bersih Kas**, **1. Pendapatan & Tagihan** (*Omzet Kotor*, *Piutang Pending*), **2. Arus Kas & Metode Bayar** (*Omzet Tunai*, *Pelunasan Piutang*, *Cash Laci*, *Non-Tunai QRIS*), serta **3. Pengeluaran & Penyesuaian** (*Keluar*, *Diskon*, *Ongkir* sejajar 3 kolom) dengan tema *dark glass card*.

## 3. Langkah Berikutnya
1. Mengunduh dan menguji `.apk` hasil build commit `f419ba5` dari GitHub Actions di perangkat Android.
2. *(Opsional)* Merapikan `.gitignore` agar file sementara SQLite (`*.db-shm`, `*.db-wal`) tidak muncul lagi di `git status`.

## 4. Aturan Teknis & Larangan Penting (Flet v0.80+ / APK)
- **Versi Flet (`flet-build-action@v1`):** Menggunakan API Flet v0.80+ (`ft.run(main)`, `flet_webview.WebView`, port `18080`).
- **DILARANG memasukkan kontrol layanan (`ft.FilePicker`, `ft.Share`, `ft.UrlLauncher`) ke `page.overlay`:** Gunakan pola asinkron langsung (`await ft.FilePicker().pick_files(...)` dan `await ft.Share().share_files(...)`).
- **Jembatan Native Android (`main.py` ↔ `app.py`):** Gunakan `web_app.OPEN_URL_HANDLER`, `web_app.PICK_FILE_HANDLER`, dan `web_app.SHARE_FILE_HANDLER`.
- **Dual-Mode Browser & APK:** Deteksi `navigator.userAgent.includes("wv") || window.location.port === "18080"` sebelum memanggil jembatan native APK agar tetap kompatibel di browser lokal Chrome.
