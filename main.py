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

# 1. Cegah crash "write() argument must be str, not bytes" pada runtime Android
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
    page.title = "Laundry Pro"
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#1976D2"

    ready = ensure_flask_ready()

    if not ready:
        err_msg = SERVER_ERROR or f"Server Flask tidak merespons di port {PORT} setelah 10 detik."
        page.add(
            ft.SafeArea(
                content=ft.Container(
                    bgcolor="#FFFFFF",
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
        return

    def on_nav(e):
        url = str(getattr(e, "data", None) or getattr(e, "url", None) or "")
        if url.startswith("rawbt:") or url.startswith("whatsapp:") or (url.endswith(".apk") or url.endswith(".db")) or "github.com" in url or "wa.me" in url:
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

    page.on_app_lifecycle_state_change = on_lifecycle
    page.add(ft.SafeArea(content=wv, expand=True))

ft.run(main)
