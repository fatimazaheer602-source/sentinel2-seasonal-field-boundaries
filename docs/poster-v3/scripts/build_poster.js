// node build_poster.js <poster_dir> <katex_node_module_dir>  : prerender $..$ / $$..$$ with KaTeX
const fs = require('fs'), path = require('path');
const [dir, kdir] = process.argv.slice(2);
const katex = require(path.resolve(kdir));
const tex = (t, displayMode) =>
  katex.renderToString(t.replace(/&amp;/g, '&'), {displayMode, output: 'html', throwOnError: true, strict: 'error'});
let s = fs.readFileSync(path.join(dir, 'poster.src.html'), 'utf8');
s = s.replace(/\$\$([\s\S]+?)\$\$/g, (m, t) => tex(t, true));
s = s.replace(/\$([^$\n]+?)\$/g, (m, t) => tex(t, false));
fs.writeFileSync(path.join(dir, 'poster.html'), s);
