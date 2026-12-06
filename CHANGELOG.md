# Log Pembaruan — Beach Laundry (APK Kasir)

## v2.3.2 (6 Desember 2026) — Rilis Stabil & Optimalisasi Android
### Fitur & Peningkatan Baru
- **Cetak Struk Thermal (RawBT) dengan Logo & Perataan Presisi:** Konversi otomatis logo toko ke format raster ESC/POS (`GS v 0`) di bagian atas struk dengan jarak rapat, serta perataan tengah presisi untuk status `*** LUNAS ***` dan `*** BELUM LUNAS ***` sejajar header dan footer.
- **Hybrid Background Bridge untuk WhatsApp & RawBT (`/open_wa`):** Pengiriman struk WhatsApp dan payload cetak RawBT melalui jembatan latar belakang sehingga langsung membuka aplikasi tujuan tanpa galat `ERR_UNKNOWN_URL_SCHEME` maupun layar putih.
- **Ekstraksi Nomor Pelanggan Otomatis:** Normalisasi nomor HP tujuan (`08...` ke `628...`) agar tombol kirim WhatsApp langsung masuk ke ruang chat pelanggan.
- **Backup & Restore Multi-Folder Android:** Penyimpanan backup otomatis ke folder `Download` perangkat Android, pemindaian file `.db`/`.lpb` lintas folder (`Download`, `Documents`, `WhatsApp Docs`, `Internal`), serta tombol hapus file backup langsung dari panel Admin.
- **Auto-Sync Kredensial Default:** Dukungan pembaruan sandi bawaan `admin` dan `kasir` langsung dari APK Owner via GitHub API.

### Perbaikan Bug
- Memperbaiki galat `Internal Server Error` saat menyimpan dan mencetak struk pada Kasir maupun Admin.
- Mengatasi `sqlite3.OperationalError: database is locked` saat aktivasi voucher lisensi dengan mode SQLite WAL dan `busy_timeout=30000`.
- Memperbaiki pembaruan data pelanggan pada Panel Admin agar sinkron dengan relasi tabel transaksi.
- Menghapus kontrol overlay `FilePicker` yang memicu kotak merah pada Flet Android terbaru.
