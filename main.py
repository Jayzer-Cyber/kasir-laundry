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
                        content=ft.Image(src="logo_beach_transparent.png", fit="contain"),
                    ),
                    ft.Text("BEACH LAUNDRY", size=26, weight=ft.FontWeight.BOLD, color="#FFFFFF"),
                    ft.Text("Sistem Kasir, Pembukuan & Stok Offline", size=13, color="#DBEAFE"),
                    ft.Container(height=10),
                    ft.ProgressBar(width=180, color="#FFFFFF", bgcolor="#1E40AF"),
                    ft.Text("Menyiapkan sistem kasir...", size=11, color="#BFDBFE"),
                ],
            ),
        ),
    )
    page.add(splash)
    page.update()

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
                expand=True,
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
            )
        )
        page.update()
        return

    def on_nav(e):
        url = str(getattr(e, "data", None) or getattr(e, "url", None) or "")
        low = url.lower()
        if "wa.me/" in low or "api.whatsapp.com" in low or low.startswith("whatsapp://"):
            target = url
            if low.startswith("whatsapp://send/?"):
                target = "https://api.whatsapp.com/send?" + url.split("whatsapp://send/?", 1)[1]
            elif low.startswith("whatsapp://send?"):
                target = "https://api.whatsapp.com/send?" + url.split("whatsapp://send?", 1)[1]
            elif "wa.me/" in low:
                part = url.split("wa.me/", 1)[1]
                if "?" in part:
                    num, qs = part.split("?", 1)
                    target = f"https://api.whatsapp.com/send?phone={num}&{qs}"
                else:
                    target = f"https://api.whatsapp.com/send?phone={part}"
            async def _open_wa(u=target):
                try:
                    await ft.UrlLauncher().launch_url(u)
                except Exception:
                    pass
            page.run_task(_open_wa)
            try:
                wv.go_back()
            except Exception:
                wv.url = f"http://127.0.0.1:{PORT}"
                wv.reload()
            return

        if (
            url.startswith("rawbt:")
            or any(ext in low for ext in (".apk", ".db", ".lpb"))
            or any(dom in low for dom in ("github.com", "githubusercontent.com", "releases/download"))
        ):
            async def _open_ext(u=url):
                try:
                    await ft.UrlLauncher().launch_url(u)
                except Exception:
                    pass
            page.run_task(_open_ext)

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
            if not is_server_running() and ensure_flask_ready():
                wv.reload()

    last_back_time = {"val": 0.0}

    def close_exit_dialog(e=None):
        exit_dialog.open = False
        try:
            page.pop_dialog()
        except Exception:
            pass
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
        content=ft.Text("Ingin menutup aplikasi Beach Laundry?"),
        actions=[
            ft.TextButton("Batal", on_click=close_exit_dialog),
            ft.TextButton("Keluar", on_click=confirm_exit_app),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )

    async def _exec_js_back(script_code):
        try:
            await wv.run_javascript(script_code)
        except Exception:
            pass

    def handle_back(e=None):
        if exit_dialog.open:
            close_exit_dialog()
            return

        now = time.time()
        elapsed = now - last_back_time["val"]
        last_back_time["val"] = now

        if elapsed <= 0.6:
            last_back_time["val"] = 0.0
            exit_dialog.open = True
            try:
                page.show_dialog(exit_dialog)
            except Exception:
                if exit_dialog not in page.overlay:
                    page.overlay.append(exit_dialog)
                page.update()
            return

        js_back = """
        (function() {
            var modals = document.querySelectorAll('.modal[style*="display: block"], .modal[style*="display: flex"], dialog[open]');
            if (modals.length > 0) {
                modals.forEach(function(m) { if (m.tagName === 'DIALOG') m.close(); else m.style.display = 'none'; });
                return;
            }
            var h = window.location.hash || '';
            if (h.startsWith('#laporan-')) {
                sessionStorage.removeItem('admin_lap_sub');
                history.replaceState({ adminTab: 0 }, '', window.location.pathname + '#menu-0');
                if (typeof showLapHub === 'function') showLapHub();
                else window.history.back();
                return;
            }
            if (h.startsWith('#kasir-') || h.startsWith('#menu-') || sessionStorage.getItem('kasir_active_tab') !== null || sessionStorage.getItem('admin_active_tab') !== null) {
                sessionStorage.removeItem('kasir_active_tab');
                sessionStorage.removeItem('admin_active_tab');
                history.replaceState(null, '', window.location.pathname);
                if (typeof showHub === 'function') showHub();
                else window.history.back();
                return;
            }
            var path = window.location.pathname.replace(/\/+$/, '') || '/';
            if (path !== '/' && path !== '/login' && path !== '/activate' && window.history.length > 1) {
                window.history.back();
            }
        })();
        """
        page.run_task(_exec_js_back, js_back)

    main_view = ft.View(
        route="/",
        padding=0,
        spacing=0,
        can_pop=False,
        on_confirm_pop=handle_back,
        controls=[ft.SafeArea(content=wv, expand=True)],
    )

    page.on_app_lifecycle_state_change = on_lifecycle
    page.views.clear()
    def _direct_open_url(target_url):
        async def _run():
            try:
                if hasattr(page, "launch_url_async"):
                    await page.launch_url_async(target_url)
                elif hasattr(page, "launch_url"):
                    res = page.launch_url(target_url)
                    if hasattr(res, "__await__"):
                        await res
                else:
                    await ft.UrlLauncher().launch_url(target_url)
            except Exception as err:
                try:
                    page.snack_bar = ft.SnackBar(ft.Text(f"Gagal buka WA: {err}"), open=True)
                    page.update()
                except Exception:
                    pass
        page.run_task(_run)

    def _pick():
        async def _run_pick():
            try:
                files = await ft.FilePicker().pick_files(dialog_title="Pilih File Backup")
                if files and len(files) > 0 and files[0].path:
                    fp = files[0].path.replace("\\", "\\\\").replace("'", "\\'")
                    fn = files[0].name.replace("'", "\\'")
                    await wv.run_javascript(f"window.doRestorePath('{fp}', '{fn}');")
            except Exception as err:
                try:
                    page.snack_bar = ft.SnackBar(ft.Text(f"Gagal pilih file: {err}"), open=True)
                    page.update()
                except Exception:
                    pass
        page.run_task(_run_pick)
    def _share_file(file_path, text_msg=""):
        async def _run_share():
            try:
                sf = ft.ShareFile(
                    path=file_path,
                    mime_type="application/octet-stream",
                    name=os.path.basename(file_path),
                )
                await ft.Share().share_files(
                    [sf],
                    title="Backup Database Laundry Pro",
                    text=text_msg or None,
                )
            except Exception as err:
                try:
                    page.snack_bar = ft.SnackBar(ft.Text(f"Gagal bagikan file: {err}"), open=True)
                    page.update()
                except Exception:
                    pass
        page.run_task(_run_share)

    web_app.PICK_FILE_HANDLER = _pick
    web_app.SHARE_FILE_HANDLER = _share_file
    web_app.OPEN_URL_HANDLER = _direct_open_url
    page.views.append(main_view)
    page.update()

ft.run(main, assets_dir="assets")
