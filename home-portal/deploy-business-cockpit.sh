#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/home-portal"
PATCH_URL="https://raw.githubusercontent.com/salamakhmad55-afk/SIPRO-MANAGEMENT/main/home-portal/business-cockpit.patch"
PATCH_FILE="$(mktemp)"
trap 'rm -f "$PATCH_FILE"' EXIT

if [ -f src/app/business/page.tsx ] && grep -q '^BUSINESS_ENABLED=1' .env; then
  echo "Kokpit Bisnis sudah terpasang dan aktif."
else
  DIRTY="$(git status --porcelain | grep -vx '?? seed-apps.js' || true)"
  if [ -n "$DIRTY" ]; then
    echo "STOP: working tree ~/home-portal tidak bersih. Kirim output git status --short ke ARNOLD."
    git status --short
    exit 1
  fi
  curl -fsSL "$PATCH_URL" -o "$PATCH_FILE"
  git apply --check "$PATCH_FILE"
  cp .env ".env.bak-business-$(date +%Y%m%d-%H%M%S)"
  git apply "$PATCH_FILE"
  python3 - <<'PY'
from pathlib import Path
path = Path('.env')
lines = path.read_text().splitlines()
values = {
    'BUSINESS_ENABLED': '1',
    'BUSINESS_CATALOG_URL': 'https://caripropertiku.id/',
    'BUSINESS_REPLIZ_URL': 'https://repliz.com/',
    'BUSINESS_PANTAU_URL': 'https://app.pantau-properti.my.id/',
    'BUSINESS_PANTAU_API_URL': 'https://api.pantau-properti.my.id/',
    'BUSINESS_CCTV_URL': 'https://43-173-42-125.sslip.io/live/',
    'BUSINESS_COMMISSION_TARGET': '200000000',
    'BUSINESS_BYD_TARGET': '231000000',
    'BUSINESS_BYD_MONTHLY': '9625000',
}
seen = set()
out = []
for line in lines:
    key = line.split('=', 1)[0].strip() if '=' in line else ''
    if key in values:
        out.append(f'{key}={values[key]}')
        seen.add(key)
    else:
        out.append(line)
for key, value in values.items():
    if key not in seen:
        out.append(f'{key}={value}')
path.write_text('\n'.join(out) + '\n')
PY
  NODE_OPTIONS=--max-old-space-size=2048 npm run build
  systemctl --user restart home-portal.service
fi

sleep 3
systemctl --user is-active home-portal.service
printf 'login: '
curl -sS -o /dev/null -w '%{http_code}\n' --max-time 10 https://portal.pantau-properti.my.id/login
printf 'business: '
curl -sS -o /dev/null -w '%{http_code} -> %{redirect_url}\n' --max-time 10 https://portal.pantau-properti.my.id/business
echo "HASIL: BERES - buka https://portal.pantau-properti.my.id/business"
