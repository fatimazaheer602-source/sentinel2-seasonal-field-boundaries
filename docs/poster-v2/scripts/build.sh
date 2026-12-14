#!/bin/bash
# usage: scripts/build.sh   (run from anywhere). Renders poster.src.html -> poster.html -> poster.pdf + poster-preview.png
set -e
P="$(cd "$(dirname "$0")/.." && pwd)"
node "$P/scripts/build_poster.js" "$P" "$P/../../node_modules/katex"
(cd /tmp && timeout 180 google-chrome --headless=new --no-sandbox --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$P/poster.pdf" "file://$P/poster.html" 2>/dev/null)
pdfinfo "$P/poster.pdf" | grep -E "Pages|Page size"
pdftoppm -r 24 -png -singlefile "$P/poster.pdf" "$P/poster-preview"
