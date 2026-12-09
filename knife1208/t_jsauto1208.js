// 解剖 JS 自证：造一个假的 CF 挑战页 DOM，要求每个字段都真取到值（不许一片 ERR）。
const fs = require('fs'), vm = require('vm');
const expr = fs.readFileSync('_jsauto_expr.txt', 'utf8');
const qsa = {
  iframe: [{ src: 'https://challenges.cloudflare.com/cdn-cgi/challenge-platform/h/g/turnstile/f/ov0/abc/if1' },
           { src: 'https://challenges.cloudflare.com/challenge/fp/xyz' }],
  script: new Array(7).fill({}),
  'input[type=checkbox],.cb-lb,#challenge-stage,#turnstile-deprecated-abexa': [{}, {}],
};
const doc = {
  title: 'Just a moment...',
  visibilityState: 'visible',
  hidden: false,
  hasFocus: () => true,
  activeElement: { tagName: 'BODY' },
  cookie: 'cf_chl_2=abc; cf_chl_prog=x12; cf_clearance=y',
  querySelectorAll: (s) => qsa[s] || [],
  querySelector: (s) => (qsa[s] && qsa[s].length ? qsa[s][0] : null),
  body: { innerHTML: '<x>'.repeat(500), innerText: 'Verifying you are human. This may take a few seconds.' },
};
const ctx = {
  document: doc,
  location: { href: 'https://www.searchpeoplefree.com/ca/fl/jacksonville/123-main-st' },
  performance: {
    getEntriesByType: (t) => t === 'resource' ? [
      { name: 'https://www.searchpeoplefree.com/cdn-cgi/challenge-platform/h/g/scripts.js', duration: 120 },
      { name: 'https://www.searchpeoplefree.com/cdn-cgi/challenge-platform/h/g/orchestrate/managed/v1?x=1', duration: 3400 },
      { name: 'https://challenges.cloudflare.com/cdn-cgi/challenge-platform/h/g/fo/1', duration: 900 },
    ] : [],
  },
};
ctx.window = ctx;
ctx._cf_chl_opt = { v: 'abc123', ray: '9f00', chlo: 1, cs: 2, ci: 3, fp: 4, sv: 5, e: 6, mw: 7, d: 8, cT: 9, cR: 10 };
vm.createContext(ctx);
const out = JSON.parse(vm.runInContext(expr, ctx));
const keys = ['title','href','vis','hidden','focus','active','chl','chl_v','ck','ifr','ifr_src','scr','res_n','chal_n','chal_last','cbox','blen','text'];
let bad = [];
for (const k of keys) {
  if (!(k in out)) bad.push(k + ' 缺字段');
  else if (typeof out[k] === 'string' && (out[k].startsWith('ERR') || out[k] === '')) bad.push(k + ' 取空/报错=' + out[k]);
}
console.log(JSON.stringify(out, null, 1));
console.log(bad.length ? 'FAIL ' + bad.join('; ') : 'PASS 解剖 JS ' + keys.length + ' 个字段全部取到真值，长度' + JSON.stringify(out).length + '字节');
process.exitCode = bad.length ? 1 : 0;
