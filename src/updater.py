import json
import ssl
import threading
import urllib.request
import flet as ft

CURRENT_VERSION = "v1.1.2"
API_URL = "https://github.com"

def check_for_updates(page: ft.Page, manual=False):
    def worker():
        try:
            ctx = ssl._create_unverified_context()
            req = urllib.request.Request(API_URL, headers={"User-Agent": "KasirLaundryApp"})
            with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
                data = json.loads(resp.read().decode())
                latest_tag = data.get("tag_name", "")
                assets = data.get("assets", [])
                apk_url = next((a["browser_download_url"] for a in assets if a["name"].endswith(".apk")), None)

                if latest_tag and latest_tag != CURRENT_VERSION and apk_url:
                    dlg = ft.AlertDialog(
                        title=ft.Text("🚀 Update Aplikasi Tersedia!"),
                        content=ft.Text(f"Versi baru ({latest_tag}) telah tersedia.\nVersi saat ini: {CURRENT_VERSION}\n\nUnduh dan instal pembaruan sekarang?"),
                        actions=[
                            ft.Button("Download Update", on_click=lambda e: page.launch_url(apk_url), bgcolor=ft.Colors.GREEN_700, color=ft.Colors.WHITE),
                            ft.TextButton("Nanti", on_click=lambda e: page.pop_dialog()),
                        ],
                    )
                    page.show_dialog(dlg)
                elif manual:
                    sb = ft.SnackBar(ft.Text(f"Aplikasi sudah versi terbaru ({CURRENT_VERSION})", color=ft.Colors.WHITE), bgcolor=ft.Colors.BLUE_700)
                    page.show_dialog(sb)
        except Exception as ex:
            if manual:
                sb = ft.SnackBar(ft.Text(f"Info Update: {str(ex)[:60]}", color=ft.Colors.WHITE), bgcolor=ft.Colors.RED_700)
                page.show_dialog(sb)

    threading.Thread(target=worker, daemon=True).start()
