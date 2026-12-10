# Deploy otomatis CariPropertiku.id

Manifest + skrip deploy katalog https://caripropertiku.id ke VPS Salam.

Alur: tiap sinkron katalog, Muse mengunggah paket zip situs terbaru lalu
memperbarui `manifest.json` (url + sha256) di folder ini. Cron di VPS
menjalankan `deploy.sh` tiap 5 menit: git pull manifest, unduh paket hanya
bila sha256 berubah, verifikasi hash, rsync ke `/var/www/caripropertiku`.
Bila unduhan/hash gagal, situs lama tetap jalan.

Rollback: di VPS, rsync folder rilis sebelumnya dari
`/opt/caripropertiku-deploy/releases/<sha12>/` ke `/var/www/caripropertiku/`,
atau revert commit manifest di repo ini (url paket lama bisa kedaluwarsa,
rilis lokal di VPS lebih aman).
