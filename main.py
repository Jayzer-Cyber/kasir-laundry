import os
import socket
import threading
import time
import flet as ft
import flet_webview as ftwv
import app as web_app

APP_DATA = os.getenv("FLET_APP_STORAGE_DATA")
if APP_DATA:
    web_app.database.DB_DIR = APP_DATA
    web_app.database.DB_PATH = os.path.join(APP_DATA, "laundry.db")

def is_server_running(host="127.0.0.1", port=5000):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0

def start_flask():
    if is_server_running():
        return
    try:
        web_app.database.init_db()
        web_app.database.init_settings()
        web_app.database.init_stock()
        web_app.app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False, threaded=True)
    except Exception as e:
        print("Flask error:", e)

def ensure_flask_ready():
    if not is_server_running():
        threading.Thread(target=start_flask, daemon=True).start()
    for _ in range(60):
        if is_server_running():
            return True
        time.sleep(0.25)
    return False

def main(page: ft.Page):
    page.title = "Laundry Pro"
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#1976D2"

    ensure_flask_ready()

    def on_nav(e):
        url = str(getattr(e, "data", None) or getattr(e, "url", None) or "")
        if url.startswith("rawbt:") or url.startswith("whatsapp:") or url.endswith(".apk") or "github.com" in url or "wa.me" in url:
            page.launch_url(url)

    def on_web_error(e):
        if ensure_flask_ready():
            wv.reload()

    wv = ftwv.WebView(
        url="http://127.0.0.1:5000",
        expand=True,
        on_page_started=on_nav,
        on_web_resource_error=on_web_error,
    )

    def on_lifecycle(e):
        if str(getattr(e, "data", "")).lower() == "resumed":
            if not is_server_running():
                ensure_flask_ready()
                wv.reload()

    page.on_app_lifecycle_state_change = on_lifecycle
    page.add(ft.SafeArea(content=wv, expand=True))

ft.run(main)
