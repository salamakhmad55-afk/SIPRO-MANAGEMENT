#!/usr/bin/env python3
"""Perbaiki deploy CariPropertiku.id di VPS (kasus 24 Des 2026: HP tampil
HTML lama 232 listing + foto alt-text padahal manifest sudah 234).

Jalankan di VPS:
  curl -fsSL https://raw.githubusercontent.com/salamakhmad55-afk/SIPRO-MANAGEMENT/main/caripropertiku-deploy/perbaiki-deploy.py | sudo python3

Yang dilakukan: git pull repo manifest, pasang deploy.sh versi repo ke
/opt/caripropertiku-deploy/deploy.sh, hapus current.sha256 (paksa deploy
ulang), jalankan deploy, lalu verifikasi webroot: index.html memuat angka
listing manifest, sw.js versi terbaru, sampel aset foto ada. Cetak log
deploy terakhir. Gagal di langkah mana pun dicetak jelas, tidak diam.
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys

REPO = pathlib.Path("/opt/caripropertiku-site")
STATE = pathlib.Path("/opt/caripropertiku-deploy")
WEBROOT = pathlib.Path("/var/www/caripropertiku")
LOG = pathlib.Path("/var/log/caripropertiku-deploy.log")


def run(cmd):
    print("+", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.stdout.strip():
        print(r.stdout.strip()[-2000:])
    if r.stderr.strip():
        print(r.stderr.strip()[-2000:], file=sys.stderr)
    return r.returncode


if run(["git", "-C", str(REPO), "pull", "--ff-only"]) != 0:
    print("GAGAL git pull repo manifest — cek koneksi/izin repo di VPS.")
    sys.exit(1)

manifest = json.loads((REPO / "caripropertiku-deploy/manifest.json").read_text())
print("Manifest:", manifest["version"], "| listing:", manifest["listings"])

src = REPO / "caripropertiku-deploy/deploy.sh"
dst = STATE / "deploy.sh"
shutil.copy2(src, dst)
dst.chmod(0o755)
print("deploy.sh versi repo terpasang ke", dst)

cur = STATE / "current.sha256"
if cur.exists():
    print("current.sha256 lama:", cur.read_text().strip()[:12], "-> dihapus, paksa deploy ulang")
    cur.unlink()

rc = run([str(dst)])
print("deploy.sh exit:", rc)

ok = True
index = (WEBROOT / "index.html").read_text(encoding="utf-8", errors="ignore") \
    if (WEBROOT / "index.html").exists() else ""
m = re.search(r"(\d+) listing", index)
print("Webroot index.html:", (m.group(0) if m else "TIDAK ADA angka listing"))
if not m or int(m.group(1)) != manifest["listings"]:
    ok = False
sw = (WEBROOT / "sw.js").read_text(errors="ignore") if (WEBROOT / "sw.js").exists() else ""
print("Webroot sw.js:", (re.search(r"cp-static-v\d+", sw).group(0)
                         if re.search(r"cp-static-v\d+", sw) else "TIDAK ADA"))
if "cp-static-v3" not in sw:
    ok = False
asset = re.search(r"assets/foto/[\w.\-]+\.webp", index)
print("Sampel aset foto:", asset.group(0) if asset else "-",
      "| ada di webroot:", bool(asset and (WEBROOT / asset.group(0)).exists()))
if not asset or not (WEBROOT / asset.group(0)).exists():
    ok = False

if LOG.exists():
    print("--- 15 baris terakhir", LOG, "---")
    print("\n".join(LOG.read_text(errors="ignore").splitlines()[-15:]))

print("HASIL:", "BERES — webroot versi manifest, foto + SW v3 ada. Reload HP."
      if ok and rc == 0 else
      "BELUM BERES — kirim output ini ke Muse, jangan diutak-atik lagi.")
sys.exit(0 if ok and rc == 0 else 1)
