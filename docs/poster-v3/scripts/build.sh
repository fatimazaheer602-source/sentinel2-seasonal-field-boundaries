#!/bin/bash
# usage: scripts/build.sh   Renders poster.src.html -> poster.html -> poster.pdf + poster-preview.png
set -e
P="$(cd "$(dirname "$0")/.." && pwd)"
node "$P/scripts/build_poster.js" "$P" "$P/../../node_modules/katex"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
URL="file://$("$P/../../.venv/bin/python" -I -B -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1]))' "$P/poster.html")"
(cd "$T" && timeout 180 google-chrome --headless=new --no-sandbox --disable-gpu --no-pdf-header-footer \
  --user-data-dir="$T/profile" --print-to-pdf="$P/poster.pdf" "$URL" 2>/dev/null)
"$P/../../.venv/bin/python" -I -B "$P/scripts/set_author.py" "$P/poster.pdf" "Fatimah Zaheer"
pdfinfo "$P/poster.pdf" | grep -E "Title|Author|Pages|Page size"
pdftoppm -r 24 -png -singlefile "$P/poster.pdf" "$P/poster-preview"
