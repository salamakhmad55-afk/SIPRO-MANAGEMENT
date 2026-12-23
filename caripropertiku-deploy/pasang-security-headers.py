#!/usr/bin/env python3
"""Pasang security headers ke blok caripropertiku.id di Caddyfile. Idempotent.

Jalankan di VPS: sudo python3 pasang-security-headers.py
Backup dulu, sisipkan sesudah baris pembuka blok caripropertiku.id,
lalu caddy validate; gagal validasi = file asli dipulihkan.
Reload caddy tetap langkah terpisah sesudah validasi lolos.
"""
import pathlib
import re
import shutil
import subprocess
import sys

P = pathlib.Path("/etc/caddy/Caddyfile")
MARKER = "# security-headers-caripropertiku (23 Des 2026)"
BLOCK = MARKER + """
	header {
		Strict-Transport-Security "max-age=31536000; includeSubDomains"
		X-Content-Type-Options "nosniff"
		X-Frame-Options "SAMEORIGIN"
		Referrer-Policy "strict-origin-when-cross-origin"
		Permissions-Policy "camera=(), microphone=(), geolocation=(), payment=()"
		Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline' https://www.googletagmanager.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; font-src 'self' data:; connect-src 'self' https://docs.google.com https://www.google-analytics.com https://region1.google-analytics.com https://analytics.google.com https://www.googletagmanager.com; frame-src https://www.google.com https://maps.google.com; object-src 'none'; base-uri 'self'; form-action 'self' https://wa.me https://docs.google.com; frame-ancestors 'self'"
	}
"""

s = P.read_text()
if MARKER in s:
    print("Sudah terpasang, tidak diubah.")
    sys.exit(0)

# Baris pembuka blok situs utama: diawali caripropertiku.id persis
# (bukan www./katalog. — kasus tes sintetis 23 Des 2026 blok www kena duluan)
m = re.search(r"(?m)^(\s*caripropertiku\.id(?:\s|,)[^\n]*\{\s*)$", s)
if not m:
    print("Blok caripropertiku.id tidak ketemu di Caddyfile — berhenti, tidak diubah.")
    sys.exit(1)

backup = P.with_suffix(".bak-security-headers")
shutil.copy2(P, backup)
new = s[: m.end()] + "\n\t" + BLOCK.rstrip() + "\n" + s[m.end():]
P.write_text(new)

r = subprocess.run(
    ["caddy", "validate", "--config", str(P)], capture_output=True, text=True
)
if r.returncode != 0:
    shutil.copy2(backup, P)
    print("Validasi GAGAL, Caddyfile dipulihkan dari backup. Output caddy:")
    print(r.stdout[-2000:], r.stderr[-2000:])
    sys.exit(1)

print(f"Terpasang + validasi lolos. Backup: {backup}")
print("Lanjut: sudo systemctl reload caddy")
