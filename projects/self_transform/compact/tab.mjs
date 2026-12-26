// FAIR.md's comparison: the original and the 4-bit copy answer the same questions in Chrome, in turns, under one limit for graphics memory. TAB.md's first run used this file as it was at 707520a5e.
// usage: node tab.mjs OUT.jsonl QUESTIONS.jsonl      It needs WORK, a folder with doppler/ (the pinned release), chat-models.json and node_modules' playwright, and WEIGHTS. PRACTICE=1 asks four questions that don't count.
// Each version keeps its weights in a browser profile of its own, WORK/profile-*, as the real tab does. FILL=1 fills both and asks nothing.
// Written after Triangle 2's ink128.mjs. OUT holds times, bytes and counts. The answers go to OUT.answers and are not published, because the questions are Spider's.
import fs from 'node:fs'; import http from 'node:http'; import path from 'node:path'; import os from 'node:os'; import { createRequire } from 'node:module'; import { createHash } from 'node:crypto';

const GiB = 2 ** 30, PORT = 8131; // always the same port, because the browser keeps its storage by address
// The copy's other parts are 2.84 GB smaller. In practice a store that is 1.5 GiB larger kept its peak level with the original's.
export const MODELS = { original: { id: 'inkling-2-mini-text-bf16-af32', cacheBytes: 4 * GiB }, small: { id: 'inkling-2-mini-text-q4k-af32-xnvfp4', cacheBytes: 5.5 * GiB } }, COUNT = 8, SEED = 'compact-tab-1';
// Each block opens the model anew. Every question comes twice for each version, and each version goes first once.
const A = [0, 1, 2, 3], B = [4, 5, 6, 7];
export const BLOCKS = [['small', [8], true], ['original', A], ['small', A], ['small', B], ['original', B], ['small', A], ['original', A], ['original', B], ['small', B]], PRACTICE = [['original', [8, 9, 10, 11]], ['small', [8, 9, 10, 11]]], FILL = [['original', []], ['small', []]];
// Questions that both versions answered with the same 15 to 40 tokens on the processor, by a hash, so that both have the same work.
export const drawn = (rows, count = COUNT) => rows.filter(r => !r.all_differs && r.written >= 15 && r.written <= 40).map(r => [createHash('sha256').update(`${SEED} ${r.id}`).digest('hex'), r]).sort((a, b) => a[0] < b[0] ? -1 : 1).slice(0, count).map(x => x[1]);

async function main(out, questions) {
  const work = path.resolve(process.env.WORK), weights = path.resolve(process.env.WEIGHTS), { chromium } = createRequire(path.join(work, 'x.js'))('playwright');
  const rows = drawn(fs.readFileSync(questions, 'utf8').trim().split('\n').map(x => JSON.parse(x)), COUNT + 4); if (rows.length !== COUNT + 4 || fs.existsSync(out)) throw Error('twelve questions and a new file');
  const over = (x, y) => ({ ...x, ...Object.fromEntries(Object.entries(y).map(([k, v]) => [k, v && typeof v === 'object' && !Array.isArray(v) && x?.[k] && typeof x[k] === 'object' ? over(x[k], v) : v])) });
  const entry = JSON.parse(fs.readFileSync(path.join(work, 'chat-models.json'))).find(m => m.id === MODELS.original.id), config = over(structuredClone(entry.loadOptions.runtimeConfig), entry.tab.runtimeConfig); // the tab's own settings, for both. Only the store's size differs
  let served = 0; // bytes of weights that came from this server and not from the browser's storage. Only FILL should need any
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
  server.keepAliveTimeout = 0; server.requestTimeout = 0; // Node drops a quiet connection after 5 seconds, and a request can meet that moment
  await new Promise(r => server.listen(PORT, '127.0.0.1', r)); const home = `http://127.0.0.1:${PORT}`, note = x => { fs.appendFileSync(out, JSON.stringify(x) + '\n'); console.log(JSON.stringify(x)); };
  try { for (const [block, [version, asked, throwaway = false]] of (process.env.FILL ? FILL : process.env.PRACTICE ? PRACTICE : BLOCKS).entries()) {
    const profile = path.join(work, 'profile-' + version), ctx = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, args: ['--enable-unsafe-webgpu'] });
    try {
      const page = await ctx.newPage(); await page.goto(home + '/tab.html'); served = 0;
      const opened = await page.evaluate(async ({ id, config, home }) => {
        let live = 0, peak = 0; const make = GPUDevice.prototype.createBuffer, drop = GPUBuffer.prototype.destroy, sizes = new WeakMap();
        GPUDevice.prototype.createBuffer = function (d) { const b = make.call(this, d); sizes.set(b, d.size); live += d.size; peak = Math.max(peak, live); return b; };
        GPUBuffer.prototype.destroy = function () { live -= sizes.get(this) ?? 0; sizes.delete(this); return drop.call(this); }; let again = 0; const get = window.fetch; window.fetch = async (...a) => { for (let i = 0; ; i++) try { return await get(...a); } catch (e) { if (i > 1 || !(e instanceof TypeError)) throw e; again++; } };
        window.gpu = () => ({ now_gb: live / 1e9, peak_gb: peak / 1e9, asked_again: again });
        const { InferencePipeline: P } = await import('/doppler/src/inference/pipelines/text.js'), load = P.prototype.loadModel; P.prototype.loadModel = function (...a) { window.pipe = this; return load.apply(this, a); };
        const { Inkling2ExpertPool: E } = await import('/doppler/src/loader/experts/inkling2-expert-pool.js'), layer = E.prototype.openLayer; E.prototype.openLayer = function (...a) { window.store = this; return layer.apply(this, a); };
        const { load: open } = await import('/doppler/src/client/compat.browser.js'); await navigator.storage.persist?.();
        const room = navigator.storage.estimate.bind(navigator.storage); navigator.storage.estimate = async () => { const e = await room(); return { ...e, quota: e.usage + 40e9 }; }; // Chrome reports 10 GB whatever the disk holds, and Doppler believes it
        const t = performance.now(); window.m = await open({ url: `${home}/weights/${id}` }, { cache: 'opfs', runtimeConfig: config });
        return { ms: performance.now() - t, slots: window.store.getStats().groups.map(g => g.slots), ...window.gpu() };
      }, { id: MODELS[version].id, config: over(structuredClone(config), { loading: { expertCache: { inkling2Pool: { cacheBytes: MODELS[version].cacheBytes } } } }), home });
      note({ block, version, throwaway, opened_ms: Math.round(opened.ms), served_gb: served / 1e9, now_gb: opened.now_gb, slots: opened.slots });
      for (const n of asked) {
        const c = rows[n]; served = 0;
        const r = await page.evaluate(async ids => {
          const tk = window.pipe.tokenizer, stop = ['<|end_message|>', '<|content_model_end_sampling|>'].map(t => [...tk.encode(t)].at(-1)), at = [], before = window.store.getStats().bytesRead, t0 = performance.now(); window.pipe.reset?.();
          const r = await window.pipe.generateTokenIds('', { inputIds: [...ids], useChatTemplate: false, temperature: 0, topK: 1, topP: 1, repetitionPenalty: 1, maxTokens: 300, stopTokens: stop, onToken: () => at.push(performance.now() - t0) });
          const got = [...(r.tokenIds ?? r)], ms = performance.now() - t0; while (stop.includes(got.at(-1))) got.pop(); return { text: tk.decode(got), tokens: got.length, given: at.length, first_ms: at[0], last_ms: at.at(-1), ms, read: window.store.getStats().bytesRead - before, ...window.gpu() };
        }, c.input_ids);
        note({ block, version, throwaway, question: n, asked: c.input_ids.length, tokens: r.tokens, given: r.given, first_ms: Math.round(r.first_ms), last_ms: Math.round(r.last_ms), ms: Math.round(r.ms), read_gb: r.read / 1e9, served_gb: served / 1e9, peak_gb: r.peak_gb, asked_again: r.asked_again, same_text: r.text.trim() === c.answers[version === 'small' ? 'all' : 'original'].trim(), load: os.loadavg()[0] });
        fs.appendFileSync(out + '.answers', JSON.stringify({ block, version, id: c.id, answer: r.text }) + '\n');
      }
    } finally { await ctx.close(); }
  } note({ done: true }); } finally { server.close(); }
}

// The rule. A question's time is the sum of its two runs. For each question the two versions' times stand side by side.
export function verdict(rows) {
  const counted = rows.filter(r => r.question !== undefined && !r.throwaway), of = v => counted.filter(r => r.version === v), sum = (x, k) => x.reduce((t, r) => t + r[k], 0), [o, s] = [of('original'), of('small')];
  const each = x => Array.from({ length: COUNT }, (_, q) => x.filter(r => r.question === q)), [oq, sq] = [each(o), each(s)];
  if (!rows.at(-1)?.done || [oq, sq].some(x => x.some(two => two.length !== 2)) || o.length !== 2 * COUNT || s.length !== 2 * COUNT) throw Error('not a whole run');
  const median = x => { const y = [...x].sort((a, b) => a - b); return (y[(y.length - 1) >> 1] + y[y.length >> 1]) / 2; }, peak = x => Math.max(...x.map(r => r.peak_gb)), same = x => x.filter(r => r.same_text).length;
  const faster = oq.filter((r, i) => sum(sq[i], 'ms') < sum(r, 'ms')).length, slower = oq.filter((r, i) => sum(sq[i], 'ms') > sum(r, 'ms')).length, share = sum(s, 'ms') / sum(o, 'ms');
  const half = n => sum(s.filter(r => (r.block > 4) === n), 'ms') / sum(o.filter(r => (r.block > 4) === n), 'ms'), rounds = [half(false), half(true)], served = Math.max(...rows.filter(r => !r.throwaway && r.served_gb !== undefined).map(r => r.served_gb));
  const said = same(o) < 13 || same(s) < 13 ? 'the answers are not the recorded ones: stop and find out why' : served > .01 ? 'not a fair run: weights came from the server' : peak(s) > peak(o) * 1.02 ? 'not a fair run: the copy used more memory'
    : faster >= 7 && share <= .9 && rounds.every(x => x < 1) ? 'faster' : slower >= 7 && sum(o, 'ms') / sum(s, 'ms') <= .9 && rounds.every(x => x > 1) ? 'slower' : 'no difference in speed that shows';
  const of1 = x => ({ seconds: +(sum(x, 'ms') / 1e3).toFixed(1), median_first_s: +(median(x.map(r => r.first_ms)) / 1e3).toFixed(1), tokens_a_second_after_first: +(median(x.map(r => r.last_ms > r.first_ms ? (r.given - 1) / (r.last_ms - r.first_ms) * 1e3 : 0))).toFixed(2), read_gb: +sum(x, 'read_gb').toFixed(2), peak_gb: +peak(x).toFixed(2), same_text: same(x), of: x.length });
  return { verdict: said, faster_on: faster, slower_on: slower, of: COUNT, time_share: +share.toFixed(3), time_share_by_round: rounds.map(x => +x.toFixed(3)), most_served_gb: served, original: of1(o), small: of1(s), asked_again: sum(Object.values(Object.groupBy(counted, r => r.block)).map(x => x.at(-1)), 'asked_again'), most_load: Math.max(...counted.map(r => r.load)) };
}

if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(new URL(import.meta.url).pathname)) {
  if (process.argv[2] === '--read') console.log(JSON.stringify(verdict(fs.readFileSync(process.argv[3], 'utf8').trim().split('\n').map(x => JSON.parse(x))), null, 1));
  else await main(process.argv[2], process.argv[3]);
}
