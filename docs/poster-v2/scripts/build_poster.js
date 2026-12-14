// node build_poster.js <poster_dir> <katex_node_module_dir>  : prerender $..$ / $$..$$ with KaTeX
const fs = require('fs'), path = require('path');
const [dir, kdir] = process.argv.slice(2);
const katex = require(kdir);
let s = fs.readFileSync(path.join(dir, 'poster.src.html'), 'utf8');
s = s.replace(/\$\$([\s\S]+?)\$\$/g, (m, t) => katex.renderToString(t, {displayMode: true, throwOnError: true}));
s = s.replace(/\$([^$\n]+?)\$/g, (m, t) => katex.renderToString(t, {displayMode: false, throwOnError: true}));
fs.writeFileSync(path.join(dir, 'poster.html'), s);
