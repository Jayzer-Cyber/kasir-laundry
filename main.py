import os
import threading
import time
import urllib.request
import flet as ft
import flet_webview as ftwv
import app as web_app

APP_DATA = os.getenv("FLET_APP_STORAGE_DATA")
if APP_DATA:
    web_app.database.DB_DIR = APP_DATA
    web_app.database.DB_PATH = os.path.join(APP_DATA, "laundry.db")

def start_flask():
    web_app.database.init_db()
    web_app.database.init_settings()
    web_app.database.init_stock()
    web_app.app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)

def main(page: ft.Page):
    page.title = "Laundry Pro"
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#1976D2"

    threading.Thread(target=start_flask, daemon=True).start()

    for _ in range(40):
        try:
            urllib.request.urlopen("http://127.0.0.1:5000", timeout=1)
            break
        except Exception:
            time.sleep(0.2)

    def on_nav(e):
        url = str(getattr(e, "data", None) or getattr(e, "url", None) or "")
        if url.startswith("rawbt:") or url.startswith("whatsapp:") or url.endswith(".apk") or "github.com" in url or "wa.me" in url:
            page.launch_url(url)

    wv = ftwv.WebView(
        url="http://127.0.0.1:5000",
        expand=True,
        on_page_started=on_nav,
    )
    page.add(ft.SafeArea(content=wv, expand=True))

ft.run(main)
