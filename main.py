import os
import sys
import socket
import threading
import time
import traceback
import flask.cli
import flet as ft
import flet_webview as ftwv
import app as web_app

flask.cli.show_server_banner = lambda *args, **kwargs: None

class SafeStream:
    def __init__(self, stream):
        self._stream = stream
    def write(self, data):
        if isinstance(data, bytes):
            data = data.decode("utf-8", errors="replace")
        if self._stream:
            return self._stream.write(data)
        return len(data)
    def flush(self):
        if self._stream and hasattr(self._stream, "flush"):
            self._stream.flush()
    def isatty(self):
        return False

sys.stdout = SafeStream(sys.stdout)
sys.stderr = SafeStream(sys.stderr)

PORT = 18080
SERVER_ERROR = None

APP_DATA = os.getenv("FLET_APP_STORAGE_DATA") or os.getenv("ANDROID_APP_DATA")
if APP_DATA:
    os.makedirs(APP_DATA, exist_ok=True)
    web_app.database.DB_DIR = APP_DATA
    web_app.database.DB_PATH = os.path.join(APP_DATA, "laundry.db")

def is_server_running(host="127.0.0.1", port=PORT):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((host, port)) == 0

def start_flask():
    global SERVER_ERROR
    if is_server_running():
        return
    try:
        os.makedirs(web_app.database.DB_DIR, exist_ok=True)
        web_app.database.init_db()
        web_app.database.init_settings()
        web_app.database.init_stock()
        web_app.app.run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False, threaded=True)
    except Exception:
        SERVER_ERROR = traceback.format_exc()
        print("FLASK STARTUP ERROR:\n", SERVER_ERROR)

def ensure_flask_ready():
    global SERVER_ERROR
    SERVER_ERROR = None
    if not is_server_running():
        threading.Thread(target=start_flask, daemon=True).start()
    for _ in range(40):
        if is_server_running():
            return True
        if SERVER_ERROR:
            return False
        time.sleep(0.25)
    return is_server_running()

def main(page: ft.Page):
    page.title = "Beach Laundry"
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#1976D2"

    # 1. Tampilkan Logo Pembuka (Splash Screen) langsung saat app terbuka
    splash = ft.SafeArea(
        expand=True,
        content=ft.Container(
            expand=True,
            bgcolor="#1976D2",
            alignment=ft.alignment.Alignment(0, 0),
            content=ft.Column(
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=14,
                controls=[
                    ft.Container(
                        width=230,
                        height=105,
                        alignment=ft.alignment.Alignment(0, 0),
                        content=ft.Image(
                            src="logo_beach_transparent.png",
                            fit="contain",
                        ),
                    ),
                    ft.Text(
                        "BEACH LAUNDRY",
                        size=26,
                        weight=ft.FontWeight.BOLD,
                        color="#FFFFFF",
                    ),
                    ft.Text(
                        "Sistem Kasir, Pembukuan & Stok Offline",
                        size=13,
                        color="#DBEAFE",
                    ),
                    ft.Container(height=10),
                    ft.ProgressBar(
                        width=180,
                        color="#FFFFFF",
                        bgcolor="#1E40AF",
                    ),
                    ft.Text(
                        "Menyiapkan sistem kasir...",
                        size=11,
                        color="#BFDBFE",
                    ),
                ],
            ),
        ),
    )
    page.add(splash)
    page.update()

    # 2. Jalankan server Flask sambil memberi jeda 0.9 detik agar logo terlihat mulus
    t0 = time.time()
    ready = ensure_flask_ready()
    elapsed = time.time() - t0
    if elapsed < 0.9:
        time.sleep(0.9 - elapsed)

    page.controls.clear()

    if not ready:
        err_msg = SERVER_ERROR or f"Server Flask tidak merespons di port {PORT} setelah 10 detik."
        page.add(
            ft.SafeArea(
                content=ft.Container(
                    padding=20,
                    expand=True,
                    content=ft.Column(
                        scroll=ft.ScrollMode.AUTO,
                        controls=[
                            ft.Text("Gagal Menjalankan Server Lokal", size=18, weight=ft.FontWeight.BOLD, color="red"),
                            ft.Text("Detail Error Python:", weight=ft.FontWeight.BOLD, color="black"),
                            ft.Text(err_msg, size=12, selectable=True, color="black"),
                        ],
                    ),
                ),
                expand=True,
            )
        )
        page.update()
        return

    def on_nav(e):
        url = str(getattr(e, "data", None) or getattr(e, "url", None) or "")
        if (
            url.startswith("rawbt:")
            or url.startswith("whatsapp:")
            or url.endswith(".apk")
            or url.endswith(".db")
            or url.endswith(".lpb")
            or "github.com" in url
            or "wa.me" in url
        ):
            page.launch_url(url)

    def on_web_error(e):
        if ensure_flask_ready():
            wv.reload()

    wv = ftwv.WebView(
        url=f"http://127.0.0.1:{PORT}",
        expand=True,
        on_page_started=on_nav,
        on_web_resource_error=on_web_error,
    )

    def on_lifecycle(e):
        if str(getattr(e, "data", "")).lower() == "resumed":
            if not is_server_running():
                if ensure_flask_ready():
                    wv.reload()

    current_url = {"val": f"http://127.0.0.1:{PORT}/"}
    last_back_time = {"val": 0.0}

    def close_exit_dialog(e=None):
        exit_dialog.open = False
        page.update()

    def confirm_exit_app(e=None):
        try:
            page.window.close()
        except Exception:
            pass
        os._exit(0)

    exit_dialog = ft.AlertDialog(
        modal=False,
        title=ft.Text("Konfirmasi Keluar", weight=ft.FontWeight.BOLD),
        content=ft.Text("Ingin menutup aplikasi?"),
        actions=[
            ft.TextButton("Batal", on_click=close_exit_dialog),
            ft.ElevatedButton(
                "OK",
                bgcolor="#dc2626",
                color="#ffffff",
                on_click=confirm_exit_app,
            ),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    page.overlay.append(exit_dialog)

    def track_page_ended(e):
        u = str(getattr(e, "data", None) or getattr(e, "url", None) or "")
        if u:
            current_url["val"] = u

    wv.on_page_ended = track_page_ended

    def handle_back(e=None):
        # 1. Jika popup keluar sedang terbuka, tekan Back lagi menutup popup
        if exit_dialog.open:
            exit_dialog.open = False
            if len(page.views) < 2:
                page.views.append(
                    ft.View(route="/app", padding=0, spacing=0, controls=[ft.SafeArea(content=wv, expand=True)])
                )
            page.update()
            return

        # 2. Cek apakah sedang di halaman utama (/, /login, /activate) atau sub-halaman
        u = current_url["val"].split("?")[0].rstrip("/")
        root_urls = {
            f"http://127.0.0.1:{PORT}",
            f"http://127.0.0.1:{PORT}/login",
            f"http://127.0.0.1:{PORT}/activate",
        }
        is_root = u in root_urls

        if not is_root:
            try:
                wv.go_back()
            except Exception:
                try:
                    wv.run_javascript("if (window.history.length > 1) { window.history.back(); }")
                except Exception:
                    pass
        else:
            now = time.time()
            if now - last_back_time["val"] <= 2.5:
                last_back_time["val"] = 0.0
                exit_dialog.open = True
            else:
                last_back_time["val"] = now
                page.snack_bar = ft.SnackBar(
                    content=ft.Text("Tekan Back sekali lagi untuk menutup aplikasi"),
                    duration=2000,
                )
                page.snack_bar.open = True

        # 3. Pertahankan stack view agar tombol Back HP tidak langsung menutup app
        if len(page.views) < 2:
            page.views.append(
                ft.View(
                    route="/app",
                    padding=0,
                    spacing=0,
                    controls=[ft.SafeArea(content=wv, expand=True)],
                )
            )
        page.update()

    page.on_view_pop = handle_back
    page.on_app_lifecycle_state_change = on_lifecycle
    page.views.clear()
    page.views.append(ft.View(route="/base", padding=0, spacing=0, controls=[]))
    page.views.append(
        ft.View(
            route="/app",
            padding=0,
            spacing=0,
            controls=[ft.SafeArea(content=wv, expand=True)],
        )
    )
    page.update()

ft.run(main, assets_dir="assets")
