#!/bin/bash
# usage: scripts/measure.sh   (after build.sh). Prints, in mm: row tops and heights, the bottom of the
# content of every cell in a row, boxes whose content is larger than the box, and the content height.
set -e
P="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
"$P/../../.venv/bin/python" -I -B - "$P" "$T/check.html" <<'PY'
import sys, pathlib
p = pathlib.Path(sys.argv[1])
js = r"""<script>addEventListener("load",()=>{const k=96/25.4,r=[],mm=v=>(v/k).toFixed(1);
let sum=0;document.querySelectorAll(".page>*").forEach(e=>{const b=e.getBoundingClientRect();sum+=b.height/k;
r.push(e.id+" top="+mm(b.top)+" h="+mm(b.height));});
r.push("content="+(sum+10*9).toFixed(0));
const bottom=c=>mm(Math.max(...[...c.children].map(x=>x.getBoundingClientRect().bottom)));
["#R5","#R6","#R9","#R8 .trio:not(.second)","#R8 .trio.second",".cards",".start",".datapair"].forEach(s=>{
document.querySelectorAll(s).forEach(row=>r.push(s+" cell bottoms: "+[...row.children].map(bottom).join(" / ")));});
document.querySelectorAll(".card").forEach(c=>{const w=c.querySelector(".work");const kids=[...w.children];
const used=kids.reduce((a,x)=>a+x.getBoundingClientRect().height,0);
r.push(c.id+" h="+mm(c.clientHeight)+" side="+mm(c.querySelector(".side").scrollHeight)+" work-used="+mm(used));
c.querySelectorAll(".katex-display").forEach((d,i)=>{const h=d.querySelector(".katex-html");
const l=d.getBoundingClientRect().left;const right=Math.max(...[...h.querySelectorAll(".base")].map(b=>b.getBoundingClientRect().right));
r.push(c.id+" line"+i+" width="+mm(right-l)+" of "+mm(d.clientWidth));});});
document.querySelectorAll(".ndviline .katex-display").forEach(d=>{const l=d.getBoundingClientRect().left;
r.push("ndvi width="+mm(Math.max(...[...d.querySelectorAll(".base")].map(b=>b.getBoundingClientRect().right))-l)+" of "+mm(d.clientWidth));});
document.querySelectorAll(".page div,.page section,.page table,.page p,.page figcaption").forEach(e=>{
if(e.closest(".katex"))return;if(e.scrollWidth>e.clientWidth+2)r.push("WIDE "+(e.id||e.className)+" "+mm(e.scrollWidth)+">"+mm(e.clientWidth))});
const d=document.createElement("pre");d.id="rep";d.textContent=r.join("\n");document.body.appendChild(d)})</script></body>"""
s = (p / "poster.html").read_text()
s = s.replace("<head>", '<head><base href="%s/">' % p.as_uri()).replace("</body>", js)
pathlib.Path(sys.argv[2]).write_text(s)
PY
(cd "$T" && timeout 120 google-chrome --headless=new --no-sandbox --disable-gpu --user-data-dir="$T/profile" \
  --window-size=3780,7200 --virtual-time-budget=5000 --dump-dom "file://$T/check.html" 2>/dev/null) \
  | sed -n '/<pre id="rep">/,/<\/pre>/p' | sed 's/<[^>]*>//g'
