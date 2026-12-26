// Opens the original or the 4-bit copy of Inkling in Chrome with the settings of Reploid's browser tab. FAIR.md's and quality/PLAN.md's scripts share it.
// WORK is a folder with doppler/ (the pinned release), chat-models.json and node_modules' playwright. WEIGHTS holds both models. Each version keeps its weights in a browser profile of its own, WORK/profile-*, as the real tab does.
import fs from 'node:fs'; import http from 'node:http'; import path from 'node:path'; import { createRequire } from 'node:module';

const GiB = 2 ** 30, PORT = 8131; // always the same port, because the browser keeps its storage by address
// The copy's other parts are 2.84 GB smaller. In practice a store that is 1.5 GiB larger kept its peak level with the original's.
export const MODELS = { original: { id: 'inkling-2-mini-text-bf16-af32', cacheBytes: 4 * GiB }, small: { id: 'inkling-2-mini-text-q4k-af32-xnvfp4', cacheBytes: 5.5 * GiB } };

export async function browser(work, weights) {
  const { chromium } = createRequire(path.join(work, 'x.js'))('playwright');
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
  await new Promise(r => server.listen(PORT, '127.0.0.1', r)); const home = `http://127.0.0.1:${PORT}`, gb = () => served / 1e9;
  return { close: () => server.close(), async open(version) {
    const ctx = await chromium.launchPersistentContext(path.join(work, 'profile-' + version), { channel: 'chrome', headless: true, args: ['--enable-unsafe-webgpu'] });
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
      const facts = { opened_ms: Math.round(opened.ms), served_gb: gb(), now_gb: opened.now_gb, slots: opened.slots };
      // input is { ids } or { messages }. With ids it may name its own stop tokens, and with `after` and `end` the text is what stands between the first `after` and the next `end`, such as an answer after its thought.
      // Messages go through the model's own chat template, without a thought, as in the tab.
      const ask = async (input, maxTokens) => { served = 0; const r = await page.evaluate(async ([input, maxTokens]) => {
        const ids = input.ids ?? [...window.pipe.generator._resolvePromptOrInputIds({ messages: input.messages }, true, 'ask', null, undefined)];
        const tk = window.pipe.tokenizer, stop = input.stop ?? ['<|end_message|>', '<|content_model_end_sampling|>'].map(t => [...tk.encode(t)].at(-1)), at = [], before = window.store.getStats().bytesRead, t0 = performance.now(); window.pipe.reset?.();
        const r = await window.pipe.generateTokenIds('', { inputIds: [...ids], useChatTemplate: false, temperature: 0, topK: 1, topP: 1, repetitionPenalty: 1, maxTokens, stopTokens: stop, onToken: () => at.push(performance.now() - t0) });
        const got = [...(r.tokenIds ?? r)], ms = performance.now() - t0; let ended = false; while (stop.includes(got.at(-1))) { got.pop(); ended = true; } const closed = input.after === undefined ? undefined : got.includes(input.after); return { text: tk.decode(closed ? (x => x.includes(input.end) ? x.slice(0, x.indexOf(input.end)) : x)(got.slice(got.indexOf(input.after) + 1)) : got), closed, ended, asked: ids.length, tokens: got.length, given: at.length, first_ms: at[0], last_ms: at.at(-1), ms, read: window.store.getStats().bytesRead - before, ...window.gpu() };
      }, [input, maxTokens]);
        return { text: r.text, ended: r.ended, closed: r.closed, row: { asked: r.asked, tokens: r.tokens, given: r.given, first_ms: Math.round(r.first_ms), last_ms: Math.round(r.last_ms), ms: Math.round(r.ms), read_gb: r.read / 1e9, served_gb: gb(), peak_gb: r.peak_gb, asked_again: r.asked_again } }; };
      return { facts, ask, close: () => ctx.close() };
    } catch (e) { await ctx.close(); throw e; }
  } };
}
