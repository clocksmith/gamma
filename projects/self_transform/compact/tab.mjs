// TAB.md's comparison: the original and the 4-bit copy answer the same questions in Chrome on Mars's graphics card, in turns.
// usage: node tab.mjs OUT.jsonl QUESTIONS.jsonl      It needs WORK, a folder with doppler/ (an export of the pinned commit), chat-models.json and node_modules' playwright, and WEIGHTS
// Written after Triangle 2's ink128.mjs. OUT holds times, bytes and counts. The answers go to OUT.answers and are not published, because the questions are Spider's.
import fs from 'node:fs'; import http from 'node:http'; import path from 'node:path'; import os from 'node:os'; import { createRequire } from 'node:module'; import { createHash } from 'node:crypto';

export const MODELS = { original: 'inkling-2-mini-text-bf16-af32', small: 'inkling-2-mini-text-q4k-af32-xnvfp4' }, COUNT = 8, SEED = 'compact-tab-1';
// Each block opens the model anew. Two throwaway questions see to it that every counted block follows one of the other model.
export const BLOCKS = [['small', [7], true], ['original', [0, 1, 2, 3]], ['small', [0, 1, 2, 3]], ['original', [3], true], ['small', [4, 5, 6, 7]], ['original', [4, 5, 6, 7]]];
// Questions that both versions answered with the same 15 to 40 tokens on the processor, by a hash, so that both have the same work.
export const drawn = rows => rows.filter(r => !r.all_differs && r.written >= 15 && r.written <= 40).map(r => [createHash('sha256').update(`${SEED} ${r.id}`).digest('hex'), r]).sort((a, b) => a[0] < b[0] ? -1 : 1).slice(0, COUNT).map(x => x[1]);

async function main(out, questions) {
  const work = path.resolve(process.env.WORK), weights = path.resolve(process.env.WEIGHTS), { chromium } = createRequire(path.join(work, 'x.js'))('playwright');
  const rows = drawn(fs.readFileSync(questions, 'utf8').trim().split('\n').map(x => JSON.parse(x))); if (rows.length !== COUNT || fs.existsSync(out)) throw Error('eight questions and a new file');
  const over = (x, y) => ({ ...x, ...Object.fromEntries(Object.entries(y).map(([k, v]) => [k, v && typeof v === 'object' && !Array.isArray(v) && x?.[k] && typeof x[k] === 'object' ? over(x[k], v) : v])) });
  const entry = JSON.parse(fs.readFileSync(path.join(work, 'chat-models.json'))).find(m => m.id === MODELS.original), config = over(structuredClone(entry.loadOptions.runtimeConfig), entry.tab.runtimeConfig); // the tab's own settings, for both
  let served = 0; // bytes of weights that the page asked for. The browser may keep none of them, or a second reading wouldn't count
  const heads = { 'cache-control': 'no-store', 'cross-origin-opener-policy': 'same-origin', 'cross-origin-embedder-policy': 'require-corp', 'cross-origin-resource-policy': 'same-origin' };
  const types = { '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm', '.html': 'text/html' };
  const server = http.createServer((q, s) => {
    const u = decodeURIComponent(q.url.split('?')[0]), inside = u.startsWith('/weights/'), root = inside ? weights : path.join(work, 'doppler'), f = path.join(root, u.replace(/^\/(weights|doppler)\//, ''));
    if (u === '/tab.html') { s.writeHead(200, { ...heads, 'content-type': 'text/html' }); return s.end('<!doctype html><meta charset="utf-8"><title>tab</title>'); }
    if (!f.startsWith(root + path.sep) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { s.writeHead(404, heads); return s.end(); }
    const size = fs.statSync(f).size, m = /bytes=(\d+)-(\d*)/.exec(q.headers.range ?? ''), a = m ? +m[1] : 0, b = m && m[2] ? Math.min(+m[2], size - 1) : size - 1;
    if (m && a > b) { s.writeHead(416, heads); return s.end(); }
    s.writeHead(m ? 206 : 200, { ...heads, 'content-type': types[path.extname(f)] ?? 'application/octet-stream', 'content-length': b - a + 1, 'accept-ranges': 'bytes', ...m && { 'content-range': `bytes ${a}-${b}/${size}` } });
    if (q.method === 'HEAD' || !size) return s.end(); if (inside) served += b - a + 1; fs.createReadStream(f, { start: a, end: b }).pipe(s);
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r)); const home = `http://127.0.0.1:${server.address().port}`, note = x => { fs.appendFileSync(out, JSON.stringify(x) + '\n'); console.log(JSON.stringify(x)); };
  try { for (const [block, [version, asked, throwaway = false]] of BLOCKS.entries()) {
    const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'tab-')), ctx = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, args: ['--enable-unsafe-webgpu'] });
    try {
      const page = await ctx.newPage(); await page.goto(home + '/tab.html'); served = 0;
      const opened = await page.evaluate(async ({ id, config, home }) => {
        let live = 0, peak = 0; const make = GPUDevice.prototype.createBuffer, drop = GPUBuffer.prototype.destroy, sizes = new WeakMap();
        GPUDevice.prototype.createBuffer = function (d) { const b = make.call(this, d); sizes.set(b, d.size); live += d.size; peak = Math.max(peak, live); return b; };
        GPUBuffer.prototype.destroy = function () { live -= sizes.get(this) ?? 0; sizes.delete(this); return drop.call(this); }; window.gpu = () => ({ now_gb: live / 1e9, peak_gb: peak / 1e9 });
        const { InferencePipeline: P } = await import('/doppler/src/inference/pipelines/text.js'), load = P.prototype.loadModel; P.prototype.loadModel = function (...a) { window.pipe = this; return load.apply(this, a); };
        const { load: open } = await import('/doppler/src/client/compat.browser.js'), t = performance.now(); window.m = await open({ url: `${home}/weights/${id}` }, { cache: false, runtimeConfig: config });
        return { ms: performance.now() - t, ...window.gpu() };
      }, { id: MODELS[version], config, home });
      note({ block, version, throwaway, opened_ms: Math.round(opened.ms), read_gb: served / 1e9, now_gb: opened.now_gb });
      for (const n of asked) {
        const c = rows[n]; served = 0;
        const r = await page.evaluate(async ids => {
          const tk = window.pipe.tokenizer, stop = ['<|end_message|>', '<|content_model_end_sampling|>'].map(t => [...tk.encode(t)].at(-1)), at = [], t0 = performance.now(); window.pipe.reset?.();
          const r = await window.pipe.generateTokenIds('', { inputIds: [...ids], useChatTemplate: false, temperature: 0, topK: 1, topP: 1, repetitionPenalty: 1, maxTokens: 300, stopTokens: stop, onToken: () => at.push(performance.now() - t0) });
          const got = [...(r.tokenIds ?? r)], ms = performance.now() - t0; while (stop.includes(got.at(-1))) got.pop(); return { text: tk.decode(got), tokens: got.length, given: at.length, first_ms: at[0], last_ms: at.at(-1), ms, ...window.gpu() };
        }, c.input_ids);
        note({ block, version, throwaway, question: n, asked: c.input_ids.length, tokens: r.tokens, given: r.given, first_ms: Math.round(r.first_ms), last_ms: Math.round(r.last_ms), ms: Math.round(r.ms), read_gb: served / 1e9, peak_gb: r.peak_gb, same_text: r.text.trim() === c.answers[version === 'small' ? 'all' : 'original'].trim(), load: os.loadavg()[0] });
        fs.appendFileSync(out + '.answers', JSON.stringify({ block, version, id: c.id, answer: r.text }) + '\n');
      }
    } finally { await ctx.close(); fs.rmSync(profile, { recursive: true, force: true }); }
  } note({ done: true }); } finally { server.close(); }
}

// The rule. For each question the two versions' times stand side by side.
export function verdict(rows) {
  const of = v => rows.filter(r => r.question !== undefined && !r.throwaway && r.version === v).sort((a, b) => a.question - b.question), [o, s] = [of('original'), of('small')];
  if (!rows.at(-1)?.done || o.length !== COUNT || s.length !== COUNT || o.some((r, i) => r.question !== i || s[i].question !== i)) throw Error('not a whole run');
  const sum = (x, k) => x.reduce((t, r) => t + r[k], 0), median = x => { const y = [...x].sort((a, b) => a - b); return (y[(y.length - 1) >> 1] + y[y.length >> 1]) / 2; };
  const faster = o.filter((r, i) => s[i].ms < r.ms).length, slower = o.filter((r, i) => s[i].ms > r.ms).length, share = sum(s, 'ms') / sum(o, 'ms'), same = { original: o.filter(r => r.same_text).length, small: s.filter(r => r.same_text).length };
  const said = same.small < same.original - 1 ? 'the copy answers differently here: stop and find out why' : faster >= 7 && share <= .9 ? 'faster' : slower >= 7 && sum(o, 'ms') / sum(s, 'ms') <= .9 ? 'slower' : 'no difference in speed that shows';
  const of1 = x => ({ seconds: +(sum(x, 'ms') / 1e3).toFixed(1), median_first_s: +(median(x.map(r => r.first_ms)) / 1e3).toFixed(1), tokens_a_second_after_first: +(median(x.map(r => r.last_ms > r.first_ms ? (r.given - 1) / (r.last_ms - r.first_ms) * 1e3 : 0))).toFixed(2), read_gb: +sum(x, 'read_gb').toFixed(2), peak_gb: +Math.max(...x.map(r => r.peak_gb)).toFixed(2), same_text: x.filter(r => r.same_text).length });
  return { verdict: said, faster_on: faster, slower_on: slower, of: COUNT, time_share: +share.toFixed(3), original: of1(o), small: of1(s), most_load: Math.max(...rows.filter(r => r.load).map(r => r.load)) };
}

if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(new URL(import.meta.url).pathname)) {
  if (process.argv[2] === '--read') console.log(JSON.stringify(verdict(fs.readFileSync(process.argv[3], 'utf8').trim().split('\n').map(x => JSON.parse(x))), null, 1));
  else await main(process.argv[2], process.argv[3]);
}
