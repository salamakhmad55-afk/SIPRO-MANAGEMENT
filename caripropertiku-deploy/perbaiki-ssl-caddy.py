#!/usr/bin/env python3
# Perbaiki TLS caripropertiku.id di Caddy VPS (24 Des 2026).
# Aman: backup Caddyfile dulu, hanya menyentuh blok caripropertiku.id,
# tidak menghapus sertifikat, restore otomatis bila validasi gagal.
import os, re, shutil, subprocess, sys, time, datetime

CF = "/etc/caddy/Caddyfile"
DOMAIN = "caripropertiku.id"
URLS = ["/", "/sw.js", "/assets/foto/756-card-20261213.webp"]

def run(cmd, **kw):
    print("+", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    out = (r.stdout + r.stderr).strip()
    if out:
        print(out[-4000:])
    return r

def https_status(path):
    r = subprocess.run(
        ["curl", "-sk", "-o", "/dev/null", "-w", "%{http_code}",
         "--resolve", f"{DOMAIN}:443:127.0.0.1", f"https://{DOMAIN}{path}"],
        capture_output=True, text=True)
    return r.stdout.strip() or "000"

def verify(label):
    ok = True
    for u in URLS:
        code = https_status(u)
        print(f"[{label}] https://{DOMAIN}{u} -> {code}")
        ok = ok and code == "200"
    r = subprocess.run(["curl", "-sk", "-o", "/dev/null", "-w", "%{http_code}",
                        f"https://{DOMAIN}/"], capture_output=True, text=True)
    print(f"[{label}] publik https://{DOMAIN}/ -> {r.stdout.strip()}")
    return ok

print("=== 1. Diagnosis awal (SNI domain, bukan IP) ===")
if verify("awal"):
    print("HASIL: BERES - TLS origin sudah 200, masalah bukan di Caddy.")
    sys.exit(0)

print("=== 2. Blok caripropertiku.id + log sertifikat ===")
lines = open(CF).read().splitlines()
start = next((i for i, l in enumerate(lines)
              if re.match(rf"^{re.escape(DOMAIN)}\s*\{{", l.strip())), None)
if start is None:
    print("Blok caripropertiku.id tidak ketemu, berhenti tanpa mengubah apa pun.")
    sys.exit(1)
depth, end = 0, None
for i in range(start, len(lines)):
    depth += lines[i].count("{") - lines[i].count("}")
    if i > start and depth == 0:
        end = i
        break
print("\n".join(f"{i+1}: {lines[i]}" for i in range(start, end + 1)))
run(["bash", "-c",
     "journalctl -u caddy --no-pager -n 200 | grep -iE 'cert|tls|acme|error|obtain|renew' | tail -n 30"])
run(["caddy", "validate", "--config", CF])

print("=== 3. Backup + perbaikan terbatas blok ini ===")
bak = CF + ".bak-ssl-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
shutil.copy2(CF, bak)
print("Backup:", bak)
block = lines[start:end + 1]
removed = [l.strip() for l in block if re.match(r"\s*tls\b", l)]
new_block = [l for l in block if not re.match(r"\s*tls\b", l)]
if removed:
    print("Baris tls di dalam blok dibuang (kembali ke ACME otomatis):", removed)
global_text = "\n".join(lines[:start])
if re.search(r"auto_https\s+off", global_text):
    new_block.insert(1, "\ttls salam.akhmad55@gmail.com")
    print("auto_https off global terdeteksi: tls ACME eksplisit ditambah di blok ini saja.")
lines[start:end + 1] = new_block
open(CF, "w").write("\n".join(lines) + "\n")

# Izin storage sertifikat (tanpa menghapus sertifikat apa pun)
if os.path.isdir("/var/lib/caddy"):
    run(["chown", "-R", "caddy:caddy", "/var/lib/caddy"])

print("=== 4. Validasi + restart ===")
if run(["caddy", "validate", "--config", CF]).returncode != 0:
    shutil.copy2(bak, CF)
    print("Validasi gagal, Caddyfile dikembalikan dari backup. BELUM BERES.")
    sys.exit(1)
run(["systemctl", "restart", "caddy"])

print("=== 5. Verifikasi (tunggu ACME maks 90 detik) ===")
for attempt in range(9):
    time.sleep(10)
    if verify(f"cek{attempt+1}"):
        print("HASIL: BERES - TLS 200 untuk /, /sw.js, aset foto. Reload HP/laptop.")
        sys.exit(0)
run(["bash", "-c",
     "journalctl -u caddy --no-pager -n 100 | grep -iE 'cert|tls|acme|error|obtain|renew' | tail -n 30"])
print(f"HASIL: BELUM BERES - kirim output ini ke ARNOLD. Backup di {bak}")
