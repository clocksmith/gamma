// Check every helper in bank.mjs against its JavaScript reference, confirm every broken version is wrong, and write fit pairs.
// usage: node build.mjs OUT.jsonl
import { createRequire } from 'module';
import { writeFileSync } from 'fs';
import { createHash } from 'crypto';
import { bank } from './bank.mjs';
import { tasks } from '../tasks.mjs';
import { bank as repairs } from '../repairs/bank.mjs';

const N = 128, FUEL = 5000;
const width = t => +(t.match(/^vec(\d)/)?.[1] ?? 1), base = t => t.match(/[iuf]32/)[0];
const view = new DataView(new ArrayBuffer(4));
const bits = (t, x) => { ({ f32: () => view.setFloat32(0, x), i32: () => view.setInt32(0, x), u32: () => view.setUint32(0, x) })[t](); return view.getUint32(0); };
const value = (t, w) => { view.setUint32(0, w); return { f32: () => view.getFloat32(0), i32: () => view.getInt32(0), u32: () => w }[t](); };
const sha = s => createHash('sha256').update(s).digest('hex');
const fail = (name, why) => { throw Error(`${name}: ${why}`); };

let state = 20261220;
const rand = () => { state = Math.imul(state ^ (state >>> 15), state | 1); state ^= state + Math.imul(state ^ (state >>> 7), state | 61); return ((state ^ (state >>> 14)) >>> 0) / 4294967296; };
const pick = a => a[Math.floor(rand() * a.length)];
function draw(d, n, edge) {
  const one = () => {
    if (edge) return pick(d.edge);
    if (d.t === 'f32') return d.lo + rand() * (d.hi - d.lo);
    // Half the integers are spread evenly and half evenly by size, so small ones also appear.
    if (rand() < .5) return d.lo + Math.floor(rand() * (d.hi - d.lo + 1));
    const size = Math.floor(2 ** (rand() * Math.log2(Math.max(d.hi, -d.lo) + 1))) - (rand() < .2 ? 1 : 0);
    return Math.min(Math.max(d.lo < 0 && rand() < .5 ? -size : size, d.lo), d.hi);
  };
  return n === 1 ? one() : Array.from({ length: n }, one);
}
// Every edge value of every parameter appears, then mixed edges, then random values, then the entry's own cases.
function inputs(h) {
  const out = [...h.also], most = Math.max(...h.doms.map(d => d.edge.length));
  for (let i = 0; i < most; i++) for (let r = 0; r < 2; r++)
    out.push(h.params.map((t, j) => { const e = h.doms[j].edge, w = width(t), x = e[i % e.length]; return r || w === 1 && rand() < .2 ? draw(h.doms[j], w, true) : w > 1 ? Array(w).fill(x) : x; }));
  h.params.forEach((t, j) => h.doms[j].edge.forEach(x => { const a = h.params.map((t, k) => draw(h.doms[k], width(t), rand() < .5)); a[j] = width(t) > 1 ? a[j].with(0, x) : x; out.push(a); }));
  while (out.length < N) out.push(h.params.map((t, j) => draw(h.doms[j], width(t), rand() < .3)));
  return out.map(a => { const t = h.params, fit = a => a.map((x, i) => Array.isArray(x) ? x.map(y => value(base(t[i]), bits(base(t[i]), y))) : value(base(t[i]), bits(base(t[i]), x))); return fit(h.fix(fit(a))); });
}

const { create, globals } = createRequire(process.env.WEBGPU_FROM ?? process.env.HOME + '/deco/doppler/')('webgpu');
Object.assign(globalThis, globals); console.warn = () => {};
// Dawn's binding crashes if the instance or adapter is collected while the device is in use.
const keep = globalThis.gradeKeep = { gpu: create([]) };
keep.adapter = await keep.gpu.requestAdapter();
const device = keep.device = await keep.adapter.requestDevice();

// A broken loop may never end, so the executed copy leaves every loop once the call has used its fuel.
function bounded(code) {
  let out = '', at = 0;
  for (const m of code.matchAll(/\b(?:for|while) \(|\bloop \{/g)) {
    let j = m.index + m[0].length;
    if (!m[0].startsWith('loop')) { for (let d = 1; d; j++) { if (code[j] === '(') d++; if (code[j] === ')') d--; if (j > code.length) return code; } j = code.indexOf('{', j) + 1; }
    out += code.slice(at, j) + ` fuel += 1u; if (fuel > ${FUEL}u) { break; }`; at = j;
  }
  return out + code.slice(at);
}
async function run(h, code, data, n) {
  let at = 0; const w = width(h.ret), stride = h.params.reduce((s, t) => s + width(t), 0);
  const args = h.params.map(t => { const k = width(t), p = Array.from({ length: k }, (_, i) => `bitcast<${base(t)}>(grade_in[k + ${at + i}u])`); at += k; return k > 1 ? `${t}(${p.join(', ')})` : p[0]; });
  const store = Array.from({ length: w }, (_, i) => `grade_out[g.x * ${w}u + ${i}u] = bitcast<u32>(r${w > 1 ? `[${i}]` : ''});`).join(' ');
  const source = `var<private> fuel: u32;\n${bounded(code)}\n@group(0) @binding(0) var<storage, read> grade_in: array<u32>;\n@group(0) @binding(1) var<storage, read_write> grade_out: array<u32>;\n@compute @workgroup_size(1) fn grade_main(@builtin(global_invocation_id) g: vec3<u32>) { let k = g.x * ${stride}u; let r: ${h.ret} = ${h.name}(${args.join(', ')}); ${store} }`;
  device.pushErrorScope('validation');
  const module = device.createShaderModule({ code: source });
  const error = (await module.getCompilationInfo()).messages.find(m => m.type === 'error');
  if (error) { await device.popErrorScope(); return { error: error.message }; }
  const pipeline = device.createComputePipeline({ layout: 'auto', compute: { module, entryPoint: 'grade_main' } });
  const input = device.createBuffer({ size: data.byteLength, usage: 0x88 }); device.queue.writeBuffer(input, 0, data);
  const out = device.createBuffer({ size: n * w * 4, usage: 0x84 }), read = device.createBuffer({ size: n * w * 4, usage: 9 });
  const enc = device.createCommandEncoder(), pass = enc.beginComputePass(); pass.setPipeline(pipeline);
  pass.setBindGroup(0, device.createBindGroup({ layout: pipeline.getBindGroupLayout(0), entries: [{ binding: 0, resource: { buffer: input } }, { binding: 1, resource: { buffer: out } }] }));
  pass.dispatchWorkgroups(n); pass.end(); enc.copyBufferToBuffer(out, 0, read, 0, n * w * 4); device.queue.submit([enc.finish()]);
  const bad = await device.popErrorScope(); if (bad) return { error: bad.message };
  await read.mapAsync(1); const got = Array.from(new Uint32Array(read.getMappedRange().slice(0)), x => value(base(h.ret), x)); read.unmap();
  for (const b of [input, out, read]) b.destroy();
  return { got };
}
const near = (h, x, y, slack) => base(h.ret) === 'f32' ? Math.abs(y - x) <= h.tol * slack * Math.max(1, Math.abs(x)) : x === y;
// Inputs on which the answer is wrong. `slack` widens the tolerance, so a broken version must miss by more than rounding.
const misses = (h, want, got, slack) => want.flatMap((w, i) => w.every((x, j) => near(h, x, got[i * w.length + j], slack)) ? [] : [i]);

// The places where a and b differ, from the longest common subsequence of their lines. Equal counts are split line by line.
function diff(a, b) {
  const x = a.split('\n'), y = b.split('\n'), L = Array.from({ length: x.length + 1 }, () => Array(y.length + 1).fill(0));
  for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--) L[i][j] = x[i] === y[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const out = []; let i = 0, j = 0;
  while (i < x.length || j < y.length) {
    if (i < x.length && j < y.length && x[i] === y[j]) { i++; j++; continue; }
    const from = i, start = j;
    while ((i < x.length || j < y.length) && !(i < x.length && j < y.length && x[i] === y[j])) if (j >= y.length || i < x.length && L[i + 1][j] >= L[i][j + 1]) i++; else j++;
    const cut = i - from, put = y.slice(start, j);
    if (cut === put.length) put.forEach((line, k) => out.push({ at: from + k, cut: 1, put: [line] })); else out.push({ at: from, cut, put });
  }
  return out.map(d => ({ ...d, size: Math.max(d.cut, d.put.length) }));
}
const lines = d => d.reduce((s, x) => s + x.size, 0);
// The fewest changed lines that already give correct results, so an edit that makes no difference is not counted.
async function needed(h, code, want, data, n) {
  const d = diff(code, h.good); let least = lines(d);
  if (d.length > 8) return least;
  for (let set = 1; set < 2 ** d.length - 1; set++) {
    const some = d.filter((_, k) => set >> k & 1), x = code.split('\n');
    if (lines(some) >= least) continue;
    for (const { at, cut, put } of some.reverse()) x.splice(at, cut, ...put);
    const r = await run(h, x.join('\n'), data, n);
    if (!r.error && !misses(h, want, r.got, 1).length) least = lines(some);
  }
  return least;
}

const plain = s => s.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(), names = new Set(), specs = new Set(), all = new Set();
for (const t of tasks) { names.add(t.name); specs.add(plain(t.spec)); }
for (const [spec, code] of repairs) { names.add([...code.matchAll(/fn (\w+)\(/g)].at(-1)[1]); specs.add(plain(spec)); }
const rows = [], used = {}, shares = [], problems = []; let multi = 0, strict = 0;
for (const h of bank) try {
  if (names.has(h.name) || specs.has(plain(h.spec))) fail(h.name, 'name or spec is already used');
  names.add(h.name); specs.add(plain(h.spec));
  if (h.bad.length < 2 || h.bad.length > 4) fail(h.name, 'needs 2 to 4 broken versions');
  const cases = inputs(h), n = cases.length, data = Uint32Array.from(cases.flatMap(a => a.flatMap((x, i) => [x].flat().map(y => bits(base(h.params[i]), y)))));
  const want = cases.map(a => [h.js(...a)].flat());
  want.forEach((w, i) => { if (w.length !== width(h.ret) || w.some(x => !Number.isFinite(x) || base(h.ret) !== 'f32' && value(base(h.ret), bits(base(h.ret), x)) !== x)) fail(h.name, `reference gives ${w} for ${JSON.stringify(cases[i])}`); });
  const good = await run(h, h.good, data, n);
  if (good.error) fail(h.name, 'does not compile: ' + good.error);
  const off = misses(h, want, good.got, 1);
  if (off.length) fail(h.name, `${off.length} of ${n} wrong, first ${JSON.stringify(cases[off[0]])} wants ${want[off[0]]} got ${good.got.slice(off[0] * width(h.ret), (off[0] + 1) * width(h.ret))}`);
  for (const [i, { how, code }] of h.bad.entries()) {
    const id = `${h.name}-${i}`, head = s => s.match(new RegExp(`fn ${h.name}\\(.*`))?.[0];
    if (all.has(code) || code === h.good || head(code) !== head(h.good) || /\/[/*]/.test(code)) fail(id, 'repeated, commented or changed signature');
    all.add(code);
    const r = await run(h, code, data, n), wrong = r.error ? [] : misses(h, want, r.got, 10);
    if (!r.error && !wrong.length) fail(id, 'is not wrong on any input');
    if (process.env.SHOW && r.error) console.error(id, r.error.split('\n')[0]);
    if (!r.error) shares.push([wrong.length / n, id]);
    if (lines(diff(code, h.good)) > 1) { multi++; const k = await needed(h, code, want, data, n); if (k > 1) strict++; else if (process.env.SHOW) console.error(id, 'one line is enough'); }
    else if (process.env.SHOW) console.error(id, 'one line', how);
    used[how] = (used[how] ?? 0) + 1;
    rows.push({ case: id, spec: h.spec, code, answer: h.good, how, compiles: !r.error });
  }
} catch (e) { problems.push(e.message); }
if (problems.length) throw Error('\n' + problems.join('\n'));
const compiles = rows.filter(r => r.compiles).length, text = rows.map(r => JSON.stringify(r)).join('\n') + '\n', share = x => +(x / rows.length).toFixed(3);
if (share(compiles) < .9 || share(strict) < .6) fail('mix', `${share(compiles)} compile, ${share(strict)} need two or more lines`);
writeFileSync(process.argv[2], text);
shares.sort((a, b) => a[0] - b[0]);
console.log(JSON.stringify({ helpers: bank.length, rows: rows.length, compiles, compile_share: share(compiles), differ_in_two_lines: share(multi), need_two_lines: strict, need_two_lines_share: share(strict),
  wrong_inputs_median: +shares[shares.length >> 1][0].toFixed(3), hardest_to_see: shares.slice(0, 5).map(([s, id]) => `${id} ${s.toFixed(3)}`), longest_chars: Math.max(...rows.map(r => r.spec.length + r.code.length + r.answer.length)), used, sha: sha(text) }, null, 1));
process.exit(0);
