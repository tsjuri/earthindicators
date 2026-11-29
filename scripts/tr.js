// Translates English text the way the site does (i18n.js and i18n/<lang>.js), for the preview cards.
// As a module: require('./tr.js')(lang) returns a function text => translated text (unchanged if not in the dictionary).
// From the command line: node scripts/tr.js <lang> < in.json > out.json  (a JSON list of strings, or an object
// whose string values are translated, at any depth)
//   node scripts/tr.js <lang> --missing < in.json   lists the dictionary keys (as the dictionary writes them) still missing
const fs = require('fs'), path = require('path'), vm = require('vm');
const ROOT = path.join(__dirname, '..');
module.exports = (lang, collect) => {
  if (lang === 'en') return s => s;
  const store = {};
  const ctx = {
    location: { search: '?lang=' + lang + (collect ? '&i18n=missing' : ''), href: 'https://earthindicators.org/?lang=' + lang, hash: '' },
    localStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); } },
    navigator: { languages: [], language: '' },
    document: { documentElement: {}, write() {}, addEventListener() {}, querySelectorAll: () => [], readyState: 'loading' },
    URL, URLSearchParams, console, setTimeout, clearTimeout,
    MutationObserver: class { observe() {} disconnect() {} },
    CanvasRenderingContext2D: class { fillText() {} strokeText() {} measureText() { return {}; } },
  };
  ctx.window = ctx; vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(ROOT, 'i18n.js'), 'utf8'), ctx);
  vm.runInContext(fs.readFileSync(path.join(ROOT, 'i18n', lang + '.js'), 'utf8'), ctx);
  const t = s => ctx.EI_T(s);
  t.missing = ctx.EI_MISSING;   // with collect: the dictionary keys that were looked up and not found
  return t;
};
if (require.main === module) {
  const t = module.exports(process.argv[2], process.argv.includes('--missing'));
  const walk = v => typeof v === 'string' ? t(v) : Array.isArray(v) ? v.map(walk)
    : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(x)])) : v;
  const out = walk(JSON.parse(fs.readFileSync(0, 'utf8')));
  process.stdout.write(JSON.stringify(process.argv.includes('--missing') ? [...t.missing] : out, null, 1));
}
