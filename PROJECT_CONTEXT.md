# PROJECT CONTEXT: Laundry Pro (Kasir, Pembukuan & Stok APK Android)

## 1. Ringkasan Proyek
Aplikasi Android (`.apk`) & CLI berbasis Python + Flet (`v0.80+`) + SQLite3 yang dirakit otomatis melalui GitHub Actions (`Jayzer-Cyber/kasir-laundry`). Mendukung Dark Mode, tema warna dinamis, cetak struk thermal Bluetooth 58mm/80mm via RawBT (`rawbt:`), omzet berbasis kas (`paid_at`), kontrol stok Galon/Gas, serta auto-update via GitHub Releases.

## 2. Struktur Folder (`~/laundry-cli`)
- `main.py` : UI Android Flet (Login, Kasir, Pelunasan, Kontrol Stok, Admin Laporan, Tema & Setting Struk).
- `cli_main.py` : Versi terminal CLI cadangan.
- `pyproject.toml` : Konfigurasi paket Flet (`product = "Laundry Pro"`).
- `.github/workflows/build_apk.yml` : Workflow otomatis build APK & publish ke GitHub Releases.
- `src/database.py` : Inisialisasi SQLite (`users`, `customers`, `services`, `transactions`, `expenses`, `settings`, `stock_logs`) dengan migrasi kolom aman.
- `src/models.py` : Operasi CRUD, autentikasi SHA-256, hitung omzet berdasarkan `paid_at`, dan log stok.
- `src/services.py` : Generator invoice, format Rupiah, dan generator struk thermal dinamis (stempel `LUNAS` vs `PENDING`, lebar kertas 30/32/48 karakter).
- `src/updater.py` : Pengecek pembaruan otomatis & manual via API GitHub Releases (`CURRENT_VERSION = "v1.1.3"`).

## 3. Akun Default
- Admin: `admin` / `admin123`
- Kasir: `kasir` / `kasir123`
