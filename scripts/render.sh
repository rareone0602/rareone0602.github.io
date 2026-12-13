#!/usr/bin/env bash
# Preview the site: check that a local server serves every page and asset, then draw the pages
# with headless Chrome. QA screenshots and a print PDF go to _preview/ (git-ignored); the committed
# built images (og.png, apple-touch-icon.png) are redrawn from their sources in scripts/.
# Usage: scripts/render.sh
#
# The pages link the house kit from the site's root (/phy_friends/lib/style/site/), as the kit's
# README asks of a page on rareone0602.github.io. _preview/root mirrors that layout: this
# checkout's files are linked in, and the kit's six files are downloaded from the published site,
# or copied from a phy_friends checkout named by $PHY_FRIENDS (which is only read). Setting it
# previews a kit that is not published yet, and works offline.
#
# Chrome draws from file:// copies in _preview/file, whose only change is that root-relative
# addresses are made relative, because headless Chrome in some sandboxes cannot open network
# connections, even to 127.0.0.1. The HTTP check below still runs against the real files.
set -euo pipefail
cd "$(dirname "$0")/.."
CHROME="${CHROME:-google-chrome}"
OUT=_preview
mkdir -p "$OUT"

# 1. The served layout.
ROOTDIR="$OUT/root"
rm -rf "$ROOTDIR"
mkdir -p "$ROOTDIR/phy_friends/lib/style/site/fonts"
# Only tracked files are served, as on GitHub Pages; ignored local notes stay out.
for f in $(git ls-files | cut -d/ -f1 | sort -u); do ln -s "$PWD/$f" "$ROOTDIR/$f"; done
KIT_URL=https://rareone0602.github.io/phy_friends/lib/style/site
KIT_DIR="$ROOTDIR/phy_friends/lib/style/site"
KIT_FILES=(phy.css notebook.css pencil.css graphite.js fonts/ShantellSans-Latin.woff2 fonts/PhyPrint-Latin.woff2)
for f in "${KIT_FILES[@]}"; do
  if [[ -n "${PHY_FRIENDS:-}" ]]; then
    cp "$PHY_FRIENDS/lib/style/site/$f" "$KIT_DIR/$f"
  elif ! curl -fsS --max-time 20 -o "$KIT_DIR/$f" "$KIT_URL/$f"; then
    echo "kit: $f not reachable; set PHY_FRIENDS to a phy_friends checkout" >&2; exit 1
  fi
done
echo "kit: from ${PHY_FRIENDS:-$KIT_URL}"

# 2. Serve it and check that every local address the pages use answers 200.
PORT="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')"
python3 -m http.server "$PORT" --bind 127.0.0.1 --directory "$ROOTDIR" >/dev/null 2>&1 &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT
for _ in $(seq 50); do curl -fsS "http://127.0.0.1:$PORT/" >/dev/null 2>&1 && break; sleep 0.1; done
kill -0 "$SERVER_PID" 2>/dev/null || { echo "local server failed to start on port $PORT" >&2; exit 1; }
curl -fsS "http://127.0.0.1:$PORT/index.html" | cmp -s - index.html || { echo "port $PORT is not serving this checkout" >&2; exit 1; }
paths=$(grep -ohE '(href|src)="[^"#:]+"' index.html 404.html | sed -E 's/^(href|src)="//; s/"$//' | sort -u)
bad=0
for p in $paths; do
  [[ "$p" == /* ]] || p="/$p"
  code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT$p")
  [[ "$code" == 200 ]] || { echo "http $code for $p" >&2; bad=1; }
done
# The kit's own imports, and the files that only crawlers and link previews ask for.
for p in /phy_friends/lib/style/site/notebook.css /phy_friends/lib/style/site/pencil.css \
         /robots.txt /sitemap.xml /favicon.svg /og.png /apple-touch-icon.png /cv.pdf; do
  code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT$p")
  [[ "$code" == 200 ]] || { echo "http $code for $p" >&2; bad=1; }
done
[[ "$bad" == 0 ]] && echo "http: every local address on the pages answers 200 (port $PORT)"

# 3. The file:// copies Chrome draws.
FILEDIR="$PWD/$OUT/file"
rm -rf "$FILEDIR"
mkdir -p "$FILEDIR/scripts"
cp -rL "$ROOTDIR/phy_friends" "$FILEDIR/"
cp favicon.svg site.css cv.pdf apple-touch-icon.png og.png "$FILEDIR/"
for f in index.html 404.html; do
  sed -E 's#(href|src)="/phy_friends/#\1="phy_friends/#g; s#href="/favicon.svg"#href="favicon.svg"#; s#href="/"#href="index.html"#' "$f" > "$FILEDIR/$f"
done
sed -E 's#(href|src)="/phy_friends/#\1="../phy_friends/#g' scripts/og.html > "$FILEDIR/scripts/og.html"
cp scripts/apple-touch-icon.html "$FILEDIR/scripts/"
mkdir -p "$FILEDIR/_templates"
for f in _templates/*.html; do
  sed -E 's#(href|src)="/phy_friends/#\1="../phy_friends/#g; s#href="/favicon.svg"#href="../favicon.svg"#; s#href="/"#href="../index.html"#g' "$f" > "$FILEDIR/$f"
done

PROFILE="$(mktemp -d)"
trap 'kill "$SERVER_PID" 2>/dev/null || true; rm -rf "$PROFILE"' EXIT
shot() {  # shot <output> <width> <height> <url> [extra chrome flags...]
  local out="$1" w="$2" h="$3" url="$4"; shift 4
  timeout 90 "$CHROME" --headless=new --disable-gpu --hide-scrollbars --no-first-run --user-data-dir="$PROFILE" \
    --allow-file-access-from-files --virtual-time-budget=5000 --window-size="$w,$h" --screenshot="$out" "$@" "$url" >/dev/null 2>&1
  echo "wrote $out"
}
URL="file://$FILEDIR"
shot "$OUT/desktop-1280.png" 1280 "${DESKTOP_H:-2900}" "$URL/index.html"
shot "$OUT/desktop-1280-fold.png" 1280 800 "$URL/index.html"
shot "$OUT/mobile-390.png" 390 "${MOBILE_H:-4700}" "$URL/index.html"
shot "$OUT/mobile-390-fold.png" 390 844 "$URL/index.html"
shot "$OUT/desktop-1280-dark.png" 1280 "${DESKTOP_H:-2900}" "$URL/index.html" --force-dark-mode --blink-settings=preferredColorScheme=0
shot "$OUT/404-390.png" 390 844 "$URL/404.html"

# The templates, as they look before they are filled in.
shot "$OUT/template-note-1280.png" 1280 2000 "$URL/_templates/note.html"
shot "$OUT/template-note-390.png" 390 2600 "$URL/_templates/note.html"
shot "$OUT/template-paper-1280.png" 1280 1900 "$URL/_templates/paper-page.html"
shot "$OUT/template-paper-390.png" 390 2600 "$URL/_templates/paper-page.html"
shot "$OUT/template-slides-1280.png" 1280 800 "$URL/_templates/slides.html"
timeout 90 "$CHROME" --headless=new --disable-gpu --no-first-run --user-data-dir="$PROFILE" --allow-file-access-from-files \
  --virtual-time-budget=5000 --no-pdf-header-footer --print-to-pdf="$OUT/template-slides.pdf" "$URL/_templates/slides.html" >/dev/null 2>&1
rm -f "$OUT"/template-slides-page-*.png
pdftoppm -r 40 -png "$OUT/template-slides.pdf" "$OUT/template-slides-page"
echo "wrote $OUT/template-slides.pdf ($(pdfinfo "$OUT/template-slides.pdf" | awk '/^Pages/ {print $2}') pages, $(pdfinfo "$OUT/template-slides.pdf" | awk -F': *' '/^Page size/ {print $2}'))"

# Full-length shots cut into screen-sized parts at full resolution, for reviewing detail.
slice() {  # slice <tall png> <width> <part height> <parts>
  local src="$1" w="$2" h="$3" n="$4" i
  rm -f "${src%.png}"-part*.png
  for ((i = 0; i < n; i++)); do
    printf '<!doctype html><style>html,body{margin:0;overflow:hidden}img{display:block;margin-top:-%dpx}</style><img src="%s">' \
      "$((i * h))" "$PWD/$src" > "$FILEDIR/slice.html"
    shot "${src%.png}-part$((i + 1)).png" "$w" "$h" "$URL/slice.html"
  done
}
slice "$OUT/desktop-1280.png" 1280 860 3
slice "$OUT/mobile-390.png" 390 900 6

timeout 90 "$CHROME" --headless=new --disable-gpu --no-first-run --user-data-dir="$PROFILE" --allow-file-access-from-files \
  --virtual-time-budget=5000 --no-pdf-header-footer --print-to-pdf="$OUT/print.pdf" "$URL/index.html" >/dev/null 2>&1
echo "wrote $OUT/print.pdf ($(pdfinfo "$OUT/print.pdf" | awk '/^Pages/ {print $2}') pages)"
rm -f "$OUT"/print-*.png
pdftoppm -r 80 -png "$OUT/print.pdf" "$OUT/print"

shot og.png 1200 630 "$URL/scripts/og.html"
shot apple-touch-icon.png 180 180 "$URL/scripts/apple-touch-icon.html"
for f in og.png apple-touch-icon.png; do
  [[ -s "$f" ]] && file "$f" | grep -q "PNG image data" || { echo "failed to draw $f" >&2; bad=1; }
done
exit "$bad"
