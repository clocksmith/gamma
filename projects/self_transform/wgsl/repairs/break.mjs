// Break each bank function in ways seen in the development failures, keep the versions Dawn confirms are broken, and write fit pairs.
// usage: node break.mjs OUT.jsonl
import { createRequire } from 'module';
import { writeFileSync } from 'fs';
import { createHash } from 'crypto';
import { bank } from './bank.mjs';
import { tasks } from '../tasks.mjs';

let state = 20261219;
const rand = () => { state = Math.imul(state ^ (state >>> 15), state | 1); state ^= state + Math.imul(state ^ (state >>> 7), state | 61); return ((state ^ (state >>> 14)) >>> 0) / 4294967296; };
const pick = a => a[Math.floor(rand() * a.length)];
const body = (s, f) => { const i = s.indexOf('{'); return s.slice(0, i) + f(s.slice(i)); };
const one = (s, re, to) => { const m = [...s.matchAll(re)]; if (!m.length) return s; const x = pick(m); return s.slice(0, x.index) + x[0].replace(new RegExp(re.source), to) + s.slice(x.index + x[0].length); };
const split = s => { const out = []; let d = 0, t = ''; for (const c of s) { if ('(<['.includes(c) && !(c === '<' && t.endsWith(' '))) d++; if (')>]'.includes(c) && !(c === '>' && t.endsWith(' '))) d--; if (c === ',' && d === 0) { out.push(t.trim()); t = ''; } else t += c; } return [...out, t.trim()]; };
function call(s, name, f) {
  const i = s.indexOf(name + '('); if (i < 0) return s;
  let d = 0, j = i + name.length; for (; j < s.length; j++) { if (s[j] === '(') d++; if (s[j] === ')' && --d === 0) break; }
  const args = split(s.slice(i + name.length + 1, j)); return s.slice(0, i) + f(args) + s.slice(j + 1);
}
const rename = { countOneBits: ['bitCount', 'popcount', 'countbits'], firstLeadingBit: ['findMSB', 'firstbithigh'], firstTrailingBit: ['findLSB', 'firstbitlow'], reverseBits: ['bitfieldReverse', 'reversebits'],
  insertBits: ['bitfieldInsert'], countLeadingZeros: ['clz', 'leadingZeros'], fract: ['frac'], mix: ['lerp'], inverseSqrt: ['inversesqrt', 'rsqrt'], atan2: ['atan'], 'bitcast<u32>': ['floatBitsToUint', 'asuint'], 'bitcast<f32>': ['uintBitsToFloat', 'asfloat'] };
const kind = s => /-> (vec\d<)?f32|f32/.test(s) ? 'float' : /i32/.test(s) ? 'int' : 'uint';
const syntax = {
  suffix: s => body(s, b => b.replace(/\b(0x[0-9a-f]+|\d+)u\b/g, '$1')),
  suffix_one: s => body(s, b => one(b, /\b(0x[0-9a-f]+|\d+)u\b/g, '$1')),
  ternary: s => call(s, 'select', ([a, b, c]) => `(${c} ? ${b} : ${a})`),
  names: s => { for (const [k, v] of Object.entries(rename)) if (s.includes(k + '(')) return s.replaceAll(k + '(', pick(v) + '('); return s; },
  splat: s => body(s, b => b.replace(/vec\d<[fiu]32>\(([\d.a-z]+)\)/g, '$1')),
  ctype: s => body(s, b => one(b, /\b(let|var) (\w+) = /g, `${kind(s)} $2 = `)),
  loop: s => body(s, b => b.replace(/for \(var (\w+) = (\d+)u?;/g, `for (${pick(['int', 'uint', 'let'])} $1 = $2;`)),
  constant: s => body(s, b => one(b, /\bvar (\w+) = /g, 'let $1 = ')),
  braces: s => body(s, b => b.replace(/if (\(.*\)) \{ (.*;) \}/g, 'if $1 $2')),
  hlsl: s => body(s, b => b.replace(/vec(\d)<f32>/g, 'float$1').replace(/vec(\d)<u32>/g, 'uint$1').replace(/vec(\d)<i32>/g, 'int$1')),
  bare: s => body(s, b => b.replace(/\ball\(([^()]*)\)/g, '$1')),
  cast: s => body(s, b => b.replace(/\bf32\(/g, 'float(').replace(/\bi32\(/g, 'int(').replace(/\bu32\(/g, 'uint(')),
  param: s => { const m = s.match(/\n  var (\w+) = (\w+);/); if (!m || !s.slice(0, s.indexOf('{')).includes(m[2] + ':')) return s; return s.replace(m[0], '').replace(new RegExp(`\\b${m[1]}\\b`, 'g'), m[2]); },
  bool: s => call(s, 'select', ([a, b, c]) => a === '0u' && b === '1u' ? c : `select(${a}, ${b}, ${c})`),
  arrow: s => body(s, b => one(b, /\blet (\w+) = /g, 'const $1 = ')),
};
const logic = {
  select_order: s => call(s, 'select', ([a, b, c]) => `select(${b}, ${a}, ${c})`),
  compare: s => body(s, b => one(b, / (<|>|<=|>=) /g, m => ({ ' < ': ' <= ', ' > ': ' >= ', ' <= ': ' < ', ' >= ': ' > ' }[m]))),
  shift: s => body(s, b => one(b, / (<<|>>) /g, m => m === ' << ' ? ' >> ' : ' << ')),
  off: s => body(s, b => one(b, /\b([1-9]\d?)(u?)\b(?![.>xX(])/g, (m, n, u) => `${+n + pick([1, -1])}${u}`)),
  minmax: s => body(s, b => one(b, /\b(min|max)\(/g, m => m === 'min(' ? 'max(' : 'min(')),
  sign: s => body(s, b => one(b, / (\+|-) /g, m => m === ' + ' ? ' - ' : ' + ')),
  swizzle: s => body(s, b => one(b, /\.(x|y)\b/g, m => m === '.x' ? '.y' : '.x')),
  bits: s => body(s, b => one(b, / (&|\||\^) /g, m => m === ' & ' ? ' | ' : ' & ')),
};
const sha = s => createHash('sha256').update(s).digest('hex');
const devNames = new Set(tasks.map(t => t.name)), devSpecs = new Set(tasks.map(t => t.spec));

const { create, globals } = createRequire(process.env.WEBGPU_FROM ?? process.env.HOME + '/deco/doppler/')('webgpu');
Object.assign(globalThis, globals); console.warn = () => {};
const keep = globalThis.gradeKeep = { gpu: create([]) };
keep.adapter = await keep.gpu.requestAdapter();
const device = keep.device = await keep.adapter.requestDevice();
const width = t => +(t.match(/^vec(\d)/)?.[1] ?? 1), base = t => t.match(/[iuf]32/)[0];
const floats = [0, 1, -1, .25, .5, .75, 1.5, 2, -2.25, 3, -.6, .1, 7.3, -4.5], ints = [0, 1, 2, 3, 4, 5, 7, 8, 15, 16, 31, 33, 100, 255, 1000, 65535, 0x7fffffff, 0x80000000, 0xdeadbeef, 0xffffffff];
const view = new DataView(new ArrayBuffer(4));
const word = t => t === 'f32' ? (view.setFloat32(0, pick(floats)), view.getUint32(0)) : t === 'i32' ? (rand() < .8 ? Math.floor(rand() * 41 - 20) >>> 0 : pick(ints)) : (rand() < .4 ? Math.floor(rand() * 32) : pick(ints));
function signature(code) {
  const m = [...code.matchAll(/fn (\w+)\(([^)]*)\) -> ([\w<>]+)/g)].at(-1);
  return { name: m[1], params: split(m[2]).map(p => p.split(':')[1].trim()), ret: m[3] };
}
async function run(sig, code, data, n, stride) {
  let at = 0; const w = width(sig.ret);
  const args = sig.params.map(t => { const k = width(t), p = Array.from({ length: k }, (_, i) => `bitcast<${base(t)}>(grade_in[k + ${at + i}u])`); at += k; return k > 1 ? `${t}(${p.join(', ')})` : p[0]; });
  const store = Array.from({ length: w }, (_, i) => `grade_out[g.x * ${w}u + ${i}u] = bitcast<u32>(r${w > 1 ? `[${i}]` : ''});`).join(' ');
  // A broken loop may never end, so the executed copy leaves any loop after 5,000 rounds.
  const bounded = code.replace(/((?:while|for) \(.*\) \{)/g, '$1 fuel += 1u; if (fuel > 5000u) { break; }');
  const source = `var<private> fuel: u32;\n${bounded}\n@group(0) @binding(0) var<storage, read> grade_in: array<u32>;\n@group(0) @binding(1) var<storage, read_write> grade_out: array<u32>;\n@compute @workgroup_size(1) fn grade_main(@builtin(global_invocation_id) g: vec3<u32>) { let k = g.x * ${stride}u; let r: ${sig.ret} = ${sig.name}(${args.join(', ')}); ${store} }`;
  device.pushErrorScope('validation');
  const module = device.createShaderModule({ code: source });
  if ((await module.getCompilationInfo()).messages.some(m => m.type === 'error')) { await device.popErrorScope(); return null; }
  const pipeline = device.createComputePipeline({ layout: 'auto', compute: { module, entryPoint: 'grade_main' } });
  const input = device.createBuffer({ size: data.byteLength, usage: 0x88 }); device.queue.writeBuffer(input, 0, data);
  const out = device.createBuffer({ size: n * w * 4, usage: 0x84 }), read = device.createBuffer({ size: n * w * 4, usage: 9 });
  const enc = device.createCommandEncoder(), pass = enc.beginComputePass(); pass.setPipeline(pipeline);
  pass.setBindGroup(0, device.createBindGroup({ layout: pipeline.getBindGroupLayout(0), entries: [{ binding: 0, resource: { buffer: input } }, { binding: 1, resource: { buffer: out } }] }));
  pass.dispatchWorkgroups(n); pass.end(); enc.copyBufferToBuffer(out, 0, read, 0, n * w * 4); device.queue.submit([enc.finish()]);
  if (await device.popErrorScope()) return null;
  await read.mapAsync(1); const got = new Uint32Array(read.getMappedRange().slice(0)); read.unmap(); return got;
}
const differs = (sig, a, b) => a.some((x, i) => {
  if (base(sig.ret) !== 'f32') return x !== b[i];
  view.setUint32(0, x); const p = view.getFloat32(0); view.setUint32(0, b[i]); const q = view.getFloat32(0);
  return Number.isNaN(p) !== Number.isNaN(q) || Math.abs(p - q) > 1e-3 * Math.max(1, Math.abs(p));
});
const rows = [], used = {}; let hopeless = 0;
for (const [spec, good, extra = []] of bank) {
  const sig = signature(good);
  if (devNames.has(sig.name) || devSpecs.has(spec)) throw Error('development task in the bank: ' + sig.name);
  const n = 64, stride = sig.params.reduce((s, t) => s + width(t), 0);
  const data = Uint32Array.from({ length: n * stride }, (_, i) => { let k = i % stride; for (const t of sig.params) { if (k < width(t)) return word(base(t)); k -= width(t); } });
  const want = await run(sig, good, data, n, stride);
  if (!want) throw Error('does not compile: ' + sig.name);
  const seen = new Set([good]), kept = [];
  async function offer(code, how) {
    if (seen.has(code) || /undefined/.test(code)) return;
    seen.add(code);
    const got = await run(sig, code, data, n, stride);
    if (got && !differs(sig, want, got)) return;
    kept.push({ code, how, compiles: !!got });
  }
  for (const code of extra) await offer(code, ['hand']);
  const all = { ...syntax, ...logic }, names = Object.keys(all);
  for (const k of names) await offer(all[k](good), [k]);
  const singles = kept.filter(x => x.how[0] !== 'hand' ).map(x => x.how[0]);
  for (let t = 0; t < 24 && singles.length > 1; t++) {
    const how = [pick(singles), pick(singles), ...(rand() < .4 ? [pick(singles)] : [])];
    if (new Set(how).size === how.length) await offer(how.reduce((s, k) => all[k](s), good), how);
  }
  // Four per function: hand-written ones first, then varied kinds, at most one that only changes the logic.
  const hand = kept.filter(x => x.how[0] === 'hand').slice(0, 2), rest = kept.filter(x => x.how[0] !== 'hand').sort((a, b) => sha(a.code) < sha(b.code) ? -1 : 1);
  const chosen = [...hand];
  for (const want of [x => !x.compiles && x.how.length > 1, x => x.compiles, x => !x.compiles && x.how.length === 1, x => !x.compiles, x => true])
    { const x = rest.filter(x => want(x) && !chosen.includes(x)).sort((a, b) => a.how.reduce((s, k) => s + (used[k] ?? 0), 0) / a.how.length - b.how.reduce((s, k) => s + (used[k] ?? 0), 0) / b.how.length)[0]; if (x && chosen.length < 4) { chosen.push(x); x.how.forEach(k => used[k] = (used[k] ?? 0) + 1); } }
  if (!chosen.length) { hopeless++; console.error('no broken version', sig.name); }
  chosen.forEach((x, i) => rows.push({ case: `${sig.name}-${i}`, spec, code: x.code, answer: good, how: x.how, compiles: x.compiles }));
}
writeFileSync(process.argv[2], rows.map(r => JSON.stringify(r)).join('\n') + '\n');
console.log(JSON.stringify({ functions: bank.length, rows: rows.length, compiles: rows.filter(r => r.compiles).length, used, hopeless, sha: sha(rows.map(r => JSON.stringify(r)).join('\n') + '\n') }));
process.exit(0);
