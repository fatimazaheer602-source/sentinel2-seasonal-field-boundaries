// Usage: node build_poster.js <poster_dir> <katex_module_dir> <body_pt> [check]
// Prerenders $...$ / $$...$$ in poster.src.html with KaTeX and writes poster.html (or poster.check.html).
const fs = require('fs'), path = require('path');
const [dir, kdir, bodyPt, check] = process.argv.slice(2);
const figvars = process.env.FIGVARS || '';
const katex = require(path.join(kdir));
let s = fs.readFileSync(path.join(dir, 'poster.src.html'), 'utf8');
s = s.replace(/\$\$([\s\S]+?)\$\$/g, (m, t) => katex.renderToString(t, {displayMode: true, throwOnError: true}));
s = s.replace(/\$([^$\n]+?)\$/g, (m, t) => katex.renderToString(t, {displayMode: false, throwOnError: true}));
const body = parseFloat(bodyPt), k = body / 15;
s = s.replace('<style id="scale"></style>', `<style id="scale">:root{--body:${body}pt;--k:${k};${figvars}}</style>`);
if (check) {
  s = s.replace('</body>', `<script>window.addEventListener('load',()=>{const r=[];for(const id of ['c1','c2','c3','c4']){const e=document.getElementById(id);const lc=e.lastElementChild.getBoundingClientRect(),ec=e.getBoundingClientRect();r.push(id+' content='+((lc.bottom-ec.top)/3.7795).toFixed(0)+'mm ');r.push(id+':'+(e.scrollHeight-e.clientHeight).toFixed(0)+'px='+((e.scrollHeight-e.clientHeight)/3.7795).toFixed(0)+'mm (client '+(e.clientHeight/3.7795).toFixed(0)+'mm)');}
const p=document.querySelector('.page');r.push('pageOverflow:'+(p.scrollHeight-p.clientHeight));
const bad=[...document.images].filter(i=>!i.complete||!i.naturalWidth).map(i=>i.src);r.push('badimg:'+bad.length);
const d=document.createElement('pre');d.id='rep';d.textContent=r.join('\\n');document.body.appendChild(d);});</script></body>`);
}
fs.writeFileSync(path.join(dir, check ? 'poster.check.html' : 'poster.html'), s);
