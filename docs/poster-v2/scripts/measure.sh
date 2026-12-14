#!/bin/bash
# prints, per column, content height vs available height (mm) and overflowing elements
P="$(cd "$(dirname "$0")/.." && pwd)"
sed 's#</body>#<script>addEventListener("load",()=>{const r=[];document.querySelectorAll(".col").forEach((c,i)=>{const k=3.7795;const fb=document.querySelector("footer").getBoundingClientRect().top;r.push("col"+(i+1)+" bottom="+(c.lastElementChild.getBoundingClientRect().bottom/k).toFixed(0)+"mm limit="+((fb-8*k)/k).toFixed(0)+"mm");});document.querySelectorAll(".katex-display,.box,.flow,table,.cmp").forEach(e=>{if(e.scrollWidth>e.clientWidth+2)r.push("WIDE "+e.className+" "+e.scrollWidth+">"+e.clientWidth)});const d=document.createElement("pre");d.id="rep";d.textContent=r.join("|");document.body.appendChild(d)})</script></body>#' "$P/poster.html" > "$P/poster.check.html"
(cd /tmp && timeout 120 google-chrome --headless=new --no-sandbox --disable-gpu --virtual-time-budget=5000 --dump-dom "file://$P/poster.check.html" 2>/dev/null | grep -o 'id="rep">[^<]*' )
rm -f "$P/poster.check.html"
