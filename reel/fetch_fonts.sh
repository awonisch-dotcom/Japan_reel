#!/usr/bin/env bash
# Title fonts (all SIL Open Font License): Cormorant Garamond + Shippori Mincho for the serif cards,
# Inter + Noto Sans JP for the plain ones.
# usage: reel/fetch_fonts.sh [target dir]   (default: reel/fonts)
set -euo pipefail
dst="${1:-$(cd "$(dirname "$0")" && pwd)/fonts}"
mkdir -p "$dst"
css="$(curl -fsS -A 'curl/8' 'https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@300;500;600;700&family=Shippori+Mincho:wght@500;600&family=Inter:wght@700&family=Noto+Sans+JP:wght@500')"
echo "$css" | awk '
  /font-family/ { split($0, q, "\047"); fam=q[2]; gsub(/ /, "", fam) }
  /font-weight/ { gsub(/[^0-9]/, "", $2); w=$2 }
  /src: url/    { match($0, /https[^)]+/); print fam "-" w ".ttf", substr($0, RSTART, RLENGTH) }
' | while read -r name url; do
  curl -fsS -o "$dst/$name" "$url" && echo "fetched $name"
done
