#!/usr/bin/env bash
# Deploy otomatis katalog CariPropertiku.id.
# Menarik manifest dari repo, mengunduh paket zip hanya bila sha256 berubah,
# memverifikasi hash, lalu rsync ke webroot. Gagal di langkah mana pun =
# situs lama tetap jalan (webroot tidak disentuh sebelum paket terverifikasi).
set -u

REPO_DIR="${REPO_DIR:-/opt/caripropertiku-site}"
MANIFEST_REL="${MANIFEST_REL:-caripropertiku-deploy/manifest.json}"
WEBROOT="${WEBROOT:-/var/www/caripropertiku}"
STATE_DIR="${STATE_DIR:-/opt/caripropertiku-deploy}"
LOG_FILE="${LOG_FILE:-/var/log/caripropertiku-deploy.log}"

mkdir -p "$STATE_DIR/releases" "$(dirname "$LOG_FILE")" 2>/dev/null || true
log() { echo "$(date '+%F %T') $*" >> "$LOG_FILE" 2>/dev/null || echo "$(date '+%F %T') $*"; }

exec 9>"$STATE_DIR/deploy.lock" || exit 0
flock -n 9 || { log "deploy lain sedang jalan, lewati"; exit 0; }

# 1. Perbarui manifest dari repo (gagal = berhenti, situs lama aman)
if [ -d "$REPO_DIR/.git" ]; then
  if ! git -C "$REPO_DIR" pull --ff-only --quiet 2>>"$LOG_FILE"; then
    log "git pull gagal, situs lama dipertahankan"; exit 1
  fi
fi
MANIFEST="$REPO_DIR/$MANIFEST_REL"
[ -f "$MANIFEST" ] || { log "manifest tidak ditemukan: $MANIFEST"; exit 1; }

read -r WANT_SHA WANT_URL <<EOF
$(python3 -c "import json,sys; m=json.load(open(sys.argv[1])); print(m['sha256'], m['url'])" "$MANIFEST" 2>/dev/null)
EOF
[ -n "${WANT_SHA:-}" ] && [ -n "${WANT_URL:-}" ] || { log "manifest tidak terbaca"; exit 1; }

# 2. Sudah versi ini? selesai tanpa menyalin apa pun
CURRENT_SHA="$(cat "$STATE_DIR/current.sha256" 2>/dev/null || true)"
if [ "$CURRENT_SHA" = "$WANT_SHA" ]; then
  log "sudah versi $WANT_SHA, tidak ada perubahan"; exit 0
fi

# 3. Unduh + verifikasi paket
TMP_ZIP="$(mktemp "$STATE_DIR/pkg.XXXXXX.zip")"
trap 'rm -f "$TMP_ZIP"' EXIT
if ! curl -fsSL --retry 3 -o "$TMP_ZIP" "$WANT_URL"; then
  log "unduh paket gagal, situs lama dipertahankan"; exit 1
fi
GOT_SHA="$(sha256sum "$TMP_ZIP" | awk '{print $1}')"
if [ "$GOT_SHA" != "$WANT_SHA" ]; then
  log "sha256 tidak cocok (dapat $GOT_SHA), situs lama dipertahankan"; exit 1
fi

# 4. Ekstrak ke folder rilis, cek index.html ada
RELEASE_DIR="$STATE_DIR/releases/${WANT_SHA:0:12}"
rm -rf "$RELEASE_DIR.tmp"
mkdir -p "$RELEASE_DIR.tmp"
if ! unzip -q -o "$TMP_ZIP" -d "$RELEASE_DIR.tmp"; then
  log "unzip gagal, situs lama dipertahankan"; rm -rf "$RELEASE_DIR.tmp"; exit 1
fi
if [ ! -f "$RELEASE_DIR.tmp/index.html" ]; then
  log "index.html tidak ada di paket, situs lama dipertahankan"; rm -rf "$RELEASE_DIR.tmp"; exit 1
fi
rm -rf "$RELEASE_DIR"
mv "$RELEASE_DIR.tmp" "$RELEASE_DIR"

# 5. Terbitkan: rsync hanya di dalam webroot katalog
mkdir -p "$WEBROOT"
# 24 Des 2026: rsync/chmod WAJIB dicek — sebelumnya kegagalan rsync tetap
# ditandai sukses (current.sha256 ditulis) sehingga webroot mixed tidak
# pernah di-retry cron (dugaan kasus foto homepage hilang).
if ! rsync -a --delete "$RELEASE_DIR"/ "$WEBROOT"/; then
  log "rsync GAGAL, current.sha256 TIDAK ditulis, cron akan retry"; exit 1
fi
if ! chmod -R a+rX "$WEBROOT"; then
  log "chmod GAGAL, current.sha256 TIDAK ditulis, cron akan retry"; exit 1
fi
# Verifikasi webroot benar-benar versi ini sebelum tandai sukses
if ! cmp -s "$RELEASE_DIR/index.html" "$WEBROOT/index.html"; then
  log "verifikasi index.html webroot tidak sama dengan rilis, TIDAK ditandai sukses"; exit 1
fi
echo "$WANT_SHA" > "$STATE_DIR/current.sha256"
log "deploy berhasil: $WANT_SHA -> $WEBROOT"

# 6. Simpan 2 rilis terakhir untuk rollback lokal
ls -1dt "$STATE_DIR"/releases/*/ 2>/dev/null | tail -n +3 | while read -r old; do rm -rf "$old"; done
exit 0
