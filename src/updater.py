import json
import threading
import urllib.request
import flet as ft

CURRENT_VERSION = "v1.0.0"
API_URL = "https://github.com"

def check_for_updates(page: ft.Page):
    def worker():
        try:
            req = urllib.request.Request(API_URL, headers={"User-Agent": "KasirLaundryApp"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode())
                latest_tag = data.get("tag_name", "")
                assets = data.get("assets", [])
                apk_url = next((a["browser_download_url"] for a in assets if a["name"].endswith(".apk")), None)

                if latest_tag and latest_tag != CURRENT_VERSION and apk_url:
                    def close_upd(e):
                        dlg.open = False
                        page.update()

                    def download_upd(e):
                        page.launch_url(apk_url)

                    dlg = ft.AlertDialog(
                        title=ft.Text("🚀 Update Aplikasi Tersedia!"),
                        content=ft.Text(f"Versi baru ({latest_tag}) telah tersedia.\nVersi saat ini: {CURRENT_VERSION}\n\nUnduh dan instal pembaruan sekarang? (Data transaksi tetap aman)"),
                        actions=[
                            ft.ElevatedButton("Download Update", on_click=download_upd, bgcolor=ft.Colors.GREEN, color=ft.Colors.WHITE),
                            ft.TextButton("Nanti", on_click=close_upd),
                        ],
                    )
                    page.overlay.append(dlg)
                    dlg.open = True
                    page.update()
        except Exception:
            pass

    threading.Thread(target=worker, daemon=True).start()
