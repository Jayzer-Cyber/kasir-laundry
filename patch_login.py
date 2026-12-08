with open("templates/login.html", "r", encoding="utf-8") as f:
    src = f.read()

start = src.index("function cekUpdate() {b".replace("{b","{"))
end = src.index("</script>", start)

new_js = '''function bukaLinkUpdate(url){
  fetch("/open_wa?url=" + encodeURIComponent(url))
    .then(r => r.text())
    .then(t => { if(t !== "OK") window.open(url, "_blank"); })
    .catch(() => window.open(url, "_blank"));
}
function cekUpdate(){
  const btn = document.querySelector("button[onclick='cekUpdate()']");
  if(btn){ btn.disabled = true; btn.innerHTML = '<span style="display:inline-block;animation:spinUpd 0.8s linear infinite">⏳</span> Memeriksa pembaruan...'; }
  if(!document.getElementById("updSpinStyle")){
    const st = document.createElement("style");
    st.id = "updSpinStyle";
    st.textContent = "@keyframes spinUpd{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}";
    document.head.appendChild(st);
  }
  fetch("/api/check-update")
    .then(r => r.json())
    .then(d => {
      if(btn){ btn.disabled = false; btn.innerHTML = "&#128397; Cek Update Aplikasi"; }
      let box = document.getElementById("manual-update-box");
      if(!box){
        box = document.createElement("div");
        box.id = "manual-update-box";
        box.style.cssText = "margin-top:12px;text-align:center;";
        if(btn) btn.insertAdjacentElement("afterend", box);
      }
      const verClean = String(d.version || "").replace(/^v+/i, "");
      if(d.update){
        box.innerHTML = '<div style="background:rgba(16,185,129,0.14);border:1px solid rgba(16,185,129,0.45);border-radius:12px;padding:12px;font-size:12.5px">' +
          '<div style="font-weight:800;color:#10b981;margin-bottom:6px">&#127881; Versi Baru v ' + verClean + ' Tersedia!</div>' +
          '<button type="button" onclick="bukaLinkUpdate(\'' + d.url + '\')" class="btn" style="background:#16a34a;color:#fff;font-size:13px;padding:10px 12px">&#11015; Unduh APK v' + verClean + ' di Browser</button></div>';
        bukaLinkUpdate(d.url);
      } else {
        box.innerHTML = '<div style="background:rgba(59,130,246,0.12);border:1px solid rgba(59,130,246,0.35);border-radius:12px;padding:10px;font-size:12.5px;color:#3b82f6;font-weight:700">&#9989; Aplikasi sudah versi terbaru (v' + verClean + ')</div>';
      }
    })
    .catch(() => {
      if(btn){ btn.disabled = false; btn.innerHTML = "&#128397; Cek Update Aplikasi"; }
      alert("Gagal memeriksa update. Pastikan koneksi internet actif.");
    });
}
'''r
with open("templates/login.html", "w", encoding="utf-8") as f:
    f.write(src[:start] + new_js + src[end:])
print("BERHASIL: login.html diperbarui!")
