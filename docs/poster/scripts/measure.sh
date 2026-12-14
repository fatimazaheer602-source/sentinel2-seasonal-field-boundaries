#!/bin/bash
# usage: measure.sh <body_pt> ; env FIGVARS   (needs `npm install` at the repository root first)
P="$(cd "$(dirname "$0")/.." && pwd)"; K="$P/../../node_modules/katex"
node "$P/scripts/build_poster.js" "$P" "$K" $1 check && (cd /tmp && timeout 120 google-chrome --headless=new --no-sandbox --disable-gpu --virtual-time-budget=8000 --dump-dom "file://$P/poster.check.html" 2>/dev/null | grep -A9 'id="rep"' | grep -v "^c.:0px")
