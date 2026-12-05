# LOG PROYEK: LAUNDRY PRO (`~/laundry-cli`)

- **Versi Terakhir:** `v2.3.9` (`src/version.py` & `pyproject.toml`)
- **Stack:** Python 3.12 + Flask (port `18080` di APK / `5000` di Termux) + Flet WebView (`main.py`) + SQLite3 (`laundry.db`)
- **Repositori GitHub:**
  - Kode Sumber (Private): `Jayzer-Cyber/kasir-laundry` (branch `main`)
  - Rilis APK Publik: `Jayzer-Cyber/laundry-pro-releases` (diunggah otomatis oleh `.github/workflows/build_apk.yml` via `gh release create` + `RELEASE_TOKEN` dengan nama asset `LaundryPro.apk`)
- **Alias Termux:** `jalankan` (`termux-clipboard-get > patch.py && python3 patch.py && rm patch.py`) untuk mengeksekusi skrip Python dari clipboard.

## Struktur File & Fitur Utama
1. **`main.py` (Wrapper Flet Android):**
   - Splash screen logo `logo_beach_white.png`.
   - Handler URL eksternal: `rawbt:`, `whatsapp:`, `wa.me`, `.apk`, `.db`, `.lpb`, `github.com`.
   - Navigasi tombol Back Android (`handle_back`): Back 1x kembali ke halaman sebelumnya di WebView (tanpa layar putih), Back cepat 2x (`<= 0.6s`) memunculkan popup `AlertDialog` konfirmasi keluar (**Batal / OK**).
2. **`app.py` (Routing & API Flask):**
   - Auto-update `/api/check-update`: mengecek tag rilis terbaru dari `https://github.com` dan mengunduh `LaundryPro.apk`.
   - Halaman Aktivasi (`templates/activate.html`): kunci perangkat berbasis Device ID dengan tombol **Salin Device ID** berwarna biru kontras (`#1d4ed8`).
   - Manajemen transaksi multi-item, kontrol stok galon/gas, pengeluaran kasir, laporan keuangan, dan panel admin.
3. **`src/services.py` (Struk Thermal & Penomoran Nota):**
   - Struk thermal (`build_thermal_receipt`): opsi `Note Struk` tunggal (1-3 baris kosong bersih tanpa garis `____`) tepat di atas garis `TOTAL`, dan ruang paraf pelanggan proporsional.
   - Penomoran nota (`generate_invoice_code`): format `INV-YYYYMM-{Seri}{Angka}` (minimal 3 digit `:03d`, tanpa batas digit maksimal), dapat di-reset & diatur seri awalnya oleh Admin kapan saja (`invoice_series` & `invoice_next_num`).
4. **`src/models.py`, `templates/dashboard.html`, & `templates/admin.html`:**
   - Pencarian pelanggan 2 arah (Nama <-> No. WA) dengan dukungan Light/Dark Mode, kebal spasi trailing, dan tidak menimpa input manual.
   - Kartu lipat `6. Data Pelanggan Terdaftar` di Admin dengan pencarian instan & paginasi (`Prev` / `Next` per 10 data).
   - UX anti-scroll reset & notifikasi melayang (*floating toast*).
5. **`src/backup_crypto.py` (Backup Terenkripsi `.lpb`):**
   - Enkripsi database menjadi file `.lpb` (HMAC-SHA256) agar tidak dapat dibuka oleh kasir, dikirim ke WhatsApp Owner (diatur di Admin), dan hanya dapat di-restore melalui akun Admin.

## Pembaruan v2.3.12 (5 Desember 2026) - Navigasi Back Android & Auto-Update
- **Perbaikan Tombol Back Hardware Android (`main.py`):**
  - Menggunakan satu `ft.View` dengan `can_pop=False` dan `on_confirm_pop=handle_back` untuk mencegah layar putih/biru polos dan keluar aplikasi secara tidak sengaja.
  - Mengeksekusi navigasi balik JavaScript melalui `page.run_task(wv.run_javascript, ...)` agar berjalan normal di Flet 0.80+.
  - **Back 1x:** Menutup modal/dialog terbuka, mundur bertahap dari sub-detail laporan (`showLapHub()`), sub-menu Kasir/Admin (`showHub()`), atau halaman lain (`history.back()`), dan diam saat berada di beranda utama.
  - **Back 2x Cepat (≤ 0,6 detik):** Menampilkan dialog konfirmasi keluar aplikasi di halaman mana pun.
- **Perbaikan Unduhan Auto-Update (`main.py` & `templates/login.html`):**
  - Mengarahkan domain `github.com`, `githubusercontent.com`, `releases/download`, dan ekstensi `.apk` ke browser eksternal (`ft.LaunchMode.EXTERNAL_APPLICATION`).
  - Menambahkan tombol cadangan **`⬇️ Unduh APK di Browser`** pada `templates/login.html` saat pembaruan tersedia.
