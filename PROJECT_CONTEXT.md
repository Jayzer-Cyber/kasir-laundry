# PROJECT CONTEXT: Laundry Pro (WebView APK & Flask)

## 1. Status & Arsitektur Terbaru (v2.3.14 - Desember 2026)
- **Folder Proyek:** `~/laundry-cli` (Backup aman di `~/beachlaundry` | GitHub: `Jayzer-Cyber/kasir-laundry`, branch `main`).
- **Arsitektur:** Aplikasi Web **Flask (`app.py`)** dengan CSS offline (`static/style.css`) + HTML (`templates/login.html`, `dashboard.html`, `struk.html`, `admin.html`, `activate.html`) yang dibungkus menjadi APK mandiri lewat **Flet WebView (`main.py`, `flet_webview`, port `18080`)** di GitHub Actions (`.github/workflows/build_apk.yml`).
- **Database SQLite (`data/laundry.db` / `FLET_APP_STORAGE_DATA`):** `users`, `customers`, `services`, `transactions` (mendukung `paid_at`, `payment_method`, `pickup_date`), `transaction_items` (mendukung `note` per item), `expenses`, `settings`, `stock_logs`, dan `app_license`.

## 2. Pembaruan & Fitur yang Sudah Selesai
### A. Core Sistem & Operasional (v2.2.0)
- **Keamanan & Aktivasi Lisensi (`src/license_guard.py`):** Kunci lisensi perangkat berbasis Device ID (`LP-XXXX-XXXX`) dengan dukungan paket voucher `PERM` (Permanen), `2D` (Trial 2 Hari), `30D` (30 Hari), dan `365D` (1 Tahun).
- **Autentikasi Multi-Role (`src/database.py` & `src/models.py`):** Sinkronisasi akun bawaan `admin` (`OwnerLP#2026`) dan `kasir` (`kasir123`), serta manajemen tambah/hapus akun dan ubah sandi di Panel Admin.
- **Tata Letak Struk Presisi (`templates/struk.html`):** Kontainer struk rata tengah otomatis mengikuti lebar kertas thermal (`30`/`32`/`48` karakter) sehingga logo, header alamat, status `LUNAS`/`BELUM LUNAS`, kolom paraf, dan footer sejajar sempurna tanpa mengubah payload ESC/POS RawBT.
- **Opsi Ruang Note Manual per Item (`templates/dashboard.html` & `src/services.py`):** Dropdown pilihan `Note` di bawah jumlah item order; jika dipilih (`Ya`), mencetak 2 baris garis kosong rata kiri di bawah item pada struk untuk catatan tulisan pulpen kasir/pelanggan.

### B. Peningkatan UI/UX, Splash Screen & Navigasi Mobile (v2.3.1)
- **Perbaikan Logo Splash Screen APK (`main.py` & `assets/`):** Menyalin aset logo ke folder `assets/`, mengarahkan `assets_dir="assets"`, dan menggunakan `logo_beach_transparent.png` tanpa kotak putih sehingga menyatu mulus dengan latar biru utama (`#1976D2`) saat dikompilasi ke APK.
- **Navigasi Grid 2 Kolom Modern (`templates/admin.html` & `templates/dashboard.html`):** Mengubah tampilan daftar memanjang di beranda Admin dan beranda Kasir menjadi **Grid Kartu 2 Kolom** dengan ikon besar, judul tebal, dan deskripsi singkat.
- **Sinkronisasi Tombol Back Hardware Android (`history.pushState` / `popstate`):** Menekan tombol **Back (◁) bawaan HP** di sub-menu Admin atau Kasir otomatis kembali ke menu utama masing-masing; tombol `⬅️ Kasir` di Admin memakai `window.location.replace('/')` dan mereset state tab sehingga tombol Back di Kasir tidak terpental kembali ke Admin.
- **Tombol Logout di Topbar Admin (`templates/admin.html`):** Menambahkan tombol **`🚪 Keluar`** di bilah atas Admin berdampingan dengan tombol **`⬅️ Kasir`**, serta membersihkan `sessionStorage` saat logout.
- **Sub-Menu Laporan Keuangan (`templates/admin.html`):** Mempertahankan filter tanggal dan 6 kartu ringkasan keuangan (*Omzet Kotor*, *Piutang Pending*, *Omzet Tunai*, *Omzet Pelunasan*, *Pengeluaran*, *Laba Bersih Kas*) di bagian atas, sementara 3 tabel detail di bawahnya (*Detail Transaksi*, *Detail Pengeluaran*, *Log Stok*) dikemas menjadi tombol kartu interaktif.
- **Tampilan Pengaturan Menu Kasir & 8 Palet Warna Tema (`templates/admin.html` & `static/style.css`):** Mengganti checkbox standar menjadi kartu pilihan dengan **saklar toggle switch** modern, serta menambah palet warna menjadi **8 pilihan** (*Biru Laut, Hijau Segar, Ungu Royal, Teal Tosca, Oranye Sunset, Merah Rose, Indigo Malam, Emas Amber*) yang tersinkronisasi penuh di Mode Terang maupun Mode Gelap.
- **Manajemen Pelanggan Terdaftar + Edit & Hapus (`app.py` & `templates/admin.html`):** Menampilkan daftar pelanggan langsung tanpa accordion tertutup dalam format kartu modern (**7 data per halaman** tanpa perlu scroll), lengkap dengan fitur pencarian, modal **✏️ Edit** (sinkron ke tabel `customers` & `transactions`), dan **🗑️ Hapus** (`/admin/customer/edit` & `/admin/customer/delete`).

### C. Integrasi Native Android FilePicker & Dual-Mode Restore (v2.3.13)
- **Jembatan `ft.FilePicker` di WebView APK (`main.py` & `app.py`):** Menghubungkan `web_app.PICK_FILE_HANDLER` dan endpoint `POST /pick_backup_file` dengan `ft.FilePicker` native Android agar tombol **📂 Pilih File Backup** dan **📂 Cari di Folder Lainnya...** dapat memilih file `.lpb` / `.db` dari folder mana pun meski dibatasi *Scoped Storage* Android 11+.
- **Deteksi Lingkungan Dual-Mode (`templates/admin.html`):** Memisahkan alur klik antara lingkungan APK WebView (`wv` / port `18080`) dengan browser Chrome biasa (`127.0.0.1:5050`) secara sinkron agar *user gesture* tetap sah di browser maupun di dalam APK.
- **Edit Multi-Item per Nota & Kartu Detail Transaksi Mobile (`src/models.py`, `app.py`, `templates/admin.html`):** Mengganti tabel horizontal yang terpotong di layar HP menjadi kartu transaksi responsif dengan input jumlah terpisah untuk setiap item dalam nota (`item_qty_<id>`), serta sinkronisasi stok dan total tagihan otomatis.

### D. Native Share Backup WhatsApp, Waktu Lokal & Opsi Tanggal/Jam Ambil (v2.3.14 - Terbaru)
- **Hierarki Tombol Back Pasca-Simpan Detail Transaksi (`templates/admin.html`):** Menyusun ulang tumpukan `history.replaceState` / `history.pushState` saat halaman dimuat ulang pasca-simpan sehingga menekan tombol **Back (◁) HP** dari *Detail Transaksi* langsung kembali ke *Laporan Keuangan*.
- **Kirim File `.lpb` Langsung ke WhatsApp Owner (`app.py`, `main.py`, `templates/dashboard.html`):** Menambahkan jembatan `web_app.SHARE_FILE_HANDLER` dengan `ft.Share().share_files([ft.ShareFile(...)])` pada endpoint `POST /share_backup_wa` agar file backup `.lpb` langsung terlampir ke *Android Share Sheet* menuju WhatsApp Owner, disertai rotasi otomatis maksimal 3 file `.lpb` lokal terbaru.
- **Sinkronisasi Jam Lokal WIB (`src/models.py`):** Memperbarui seluruh query `INSERT` pada `transactions`, `expenses`, dan `stock_logs` agar kolom `created_at` menggunakan `datetime('now', 'localtime')` dan tidak lagi selisih 7 jam UTC.
- **Pengaturan Terpisah Tanggal Ambil & Jam Ambil (`src/models.py`, `src/services.py`, `app.py`, `templates/admin.html`, `templates/dashboard.html`):** Menambahkan 2 opsi terpisah di Panel Admin: `show_pickup_date` (*default*: aktif / `1`) dan `show_pickup_time` (*default*: nonaktif / `0`) yang otomatis menyesuaikan tipe input di form Kasir (`hidden` vs `<input type="date">` vs `<input type="datetime-local">`) dan baris `Ambil:` pada cetakan struk.

## 3. Langkah Berikutnya
1. Mengunduh dan menguji `.apk` hasil build commit `8aaad01` dari GitHub Actions di perangkat Android (khususnya **Tombol Back Detail Transaksi**, **Kirim File `.lpb` ke WhatsApp**, **Jam Lokal Struk**, serta **Opsi Tanggal & Jam Ambil**).
2. *(Opsional)* Merapikan `.gitignore` agar file sementara SQLite (`*.db-shm`, `*.db-wal`) tidak muncul lagi di `git status`.

## 4. Aturan Teknis & Larangan Penting (Flet v0.80+ / APK)
- **Versi Flet (`flet-build-action@v1`):** Menggunakan API Flet v0.80+ (`ft.run(main)`, `flet_webview.WebView`, port `18080`).
- **DILARANG memasukkan kontrol layanan (`ft.FilePicker`, `ft.Share`, `ft.UrlLauncher`) ke `page.overlay`:** Akan memicu error merah `Unknown control` di layar APK. Gunakan pola asinkron langsung: `await ft.FilePicker().pick_files(...)` dan `await ft.Share().share_files(...)`.
- **Jembatan Native Android (`main.py` ↔ `app.py`):** Gunakan `web_app.OPEN_URL_HANDLER` untuk WhatsApp/RawBT/unduhan eksternal, `web_app.PICK_FILE_HANDLER` (`POST /pick_backup_file`) untuk pemilih file restore `.lpb`/`.db`, dan `web_app.SHARE_FILE_HANDLER` (`POST /share_backup_wa`) untuk berbagi file `.lpb` ke WhatsApp.
- **Dual-Mode Browser & APK (`templates/admin.html` & `templates/dashboard.html`):** Deteksi `navigator.userAgent.includes("wv") || window.location.port === "18080"` sebelum memanggil jembatan native APK agar kompatibel dengan browser Chrome standar (`127.0.0.1:5050`).
