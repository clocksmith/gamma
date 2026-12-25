// Runs whole compute shaders and compares what they write with a JavaScript reference. CONTRACT.md says what a task holds.
// usage: node run.mjs --check TASKS.mjs | node run.mjs MARKS.json TASKS.mjs ARM=ANSWERS.jsonl...
import { createRequire } from 'module';
import { readFileSync, writeFileSync } from 'fs';
import { pathToFileURL } from 'url';

const STEPS = 100000, ROUNDS = 2048; // the most loop steps for one invocation, and the most rounds of a loop that waits at a barrier
const { create, globals } = createRequire(process.env.WEBGPU_FROM ?? process.env.HOME + '/deco/doppler/')('webgpu');
Object.assign(globalThis, globals); console.warn = () => {};
const keep = globalThis.gradeKeep = { gpu: create([]) }; // Dawn's binding crashes if the instance or adapter is collected while the device is in use
keep.adapter = await keep.gpu.requestAdapter();
const device = keep.device = await keep.adapter.requestDevice();
device.lost.then(x => { if (x.reason !== 'destroyed') { console.error('the graphics device was lost: ' + x.message); process.exit(3); } });

// The last code block with an entry point, or else the last one. Fences stand at the start of a line, so that ```wgsl inside a sentence is none.
export const extract = text => { const b = [...(text + '\n').matchAll(/^[ \t]*```[^\n`]*\n([\s\S]*?)(?:^[ \t]*```|(?![\s\S]))/gm)].map(m => m[1]); return (b.findLast(x => /\bfn\s+main\b/.test(x)) ?? b.at(-1) ?? text).trim(); };
function bare(code) { // without comments, which nest in WGSL
  let out = '', depth = 0;
  for (let i = 0; i < code.length; i++) {
    const two = code.slice(i, i + 2);
    if (two === '/*') { depth++; i++; } else if (two === '*/' && depth) { depth--; i++; out += ' '; } else if (depth) continue;
    else if (two === '//') { while (i < code.length && code[i] !== '\n') i++; out += '\n'; } else out += code[i];
  }
  return out;
}
const close = (code, i, a, b) => { let d = 0; for (; i < code.length; i++) { if (code[i] === a) d++; if (code[i] === b && !--d) return i; } return -1; };
// Every loop gets a limit. A loop that waits at a barrier counts in a variable of its own, because WGSL only lets a barrier stand where all invocations take the same path.
export function bounded(text) {
  let code = bare(text);
  const waits = new Set(['workgroupBarrier', 'storageBarrier', 'textureBarrier', 'workgroupUniformLoad']), calls = body => [...waits].some(w => new RegExp(`\\b${w}\\s*[(<]`).test(body));
  const functions = [...code.matchAll(/\bfn\s+(\w+)/g)].map(m => { const open = code.indexOf('{', m.index); return [m[1], code.slice(open, close(code, open, '{', '}') + 1)]; });
  for (let grew = true; grew;) { grew = false; for (const [name, body] of functions) if (!waits.has(name) && calls(body)) { waits.add(name); grew = true; } }
  for (const m of [...code.matchAll(/\b(?:for|while|loop)\b/g)].reverse()) {
    const open = code.indexOf('{', m[0] === 'for' ? close(code, code.indexOf('(', m.index), '(', ')') : m.index), end = close(code, open, '{', '}');
    if (open < m.index || end < 0) return null;
    const body = code.slice(open + 1, end), own = calls(code.slice(m.index, end)), n = `grade_n${m.index}`, spent = own ? `${n} += 1u; if (${n} > ${ROUNDS}u)` : `grade_fuel += 1u; if (grade_fuel > ${STEPS}u)`;
    code = code.slice(0, m.index) + (own ? `{ var ${n} = 0u; ` : '') + code.slice(m.index, open + 1) + ` ${spent} { atomicStore(&grade_spent, 1u); break; }` + body + '}' + (own ? ' }' : '') + code.slice(end + 1);
  }
  return code + '\nvar<private> grade_fuel: u32;\n@group(1) @binding(0) var<storage, read_write> grade_spent: atomic<u32>;\n';
}

const word = new DataView(new ArrayBuffer(4)), kind = (b, i) => Array.isArray(b.type) ? b.type[i % b.type.length] : b.type;
const pack = (t, x) => { if (!Number.isFinite(x) || t !== 'f32' && !Number.isInteger(x)) throw Error(`not a ${t}: ${x}`); ({ f32: () => word.setFloat32(0, x), i32: () => word.setInt32(0, x), u32: () => word.setUint32(0, x) })[t](); return word.getUint32(0); };
const value = (t, w) => { word.setUint32(0, w); return { f32: () => word.getFloat32(0), i32: () => word.getInt32(0), u32: () => w }[t](); };
const words = (b, list) => { const out = new Uint32Array(b.kind === 'uniform' ? Math.ceil(list.length / 4) * 4 : list.length); list.forEach((x, i) => { out[i] = pack(kind(b, i), x); }); return out; };
const layouts = task => [task.buffers.map(b => ({ binding: b.binding, visibility: 4, buffer: { type: { uniform: 'uniform', read: 'read-only-storage', write: 'storage' }[b.kind] } })), [{ binding: 0, visibility: 4, buffer: { type: 'storage' } }]].map(entries => device.createBindGroupLayout({ entries }));

export async function mark(task, text) { // { right, compiled, why }
  const code = bounded(text), no = why => ({ right: false, compiled: false, why: why.split('\n')[0] });
  if (code === null) return no('unbalanced brackets');
  device.pushErrorScope('validation');
  const module = device.createShaderModule({ code }), error = (await module.getCompilationInfo()).messages.find(m => m.type === 'error');
  if (error) { await device.popErrorScope(); return no(error.message); }
  const groups = layouts(task), pipeline = device.createComputePipeline({ layout: device.createPipelineLayout({ bindGroupLayouts: groups }), compute: { module, entryPoint: 'main' } });
  const broken = await device.popErrorScope(); if (broken) return no(broken.message);
  let wrong = 0, first = null;
  for (const [n, c] of task.made.entries()) {
    device.pushErrorScope('validation');
    const all = [], buffer = (size, usage) => { all.push(device.createBuffer({ size, usage })); return all.at(-1); };
    const held = task.buffers.map(b => { const data = words(b, c[b.binding]), x = buffer(data.byteLength, b.kind === 'uniform' ? 0x4c : 0x8c); device.queue.writeBuffer(x, 0, data); return x; }), spent = buffer(4, 0x8c);
    const enc = device.createCommandEncoder(), pass = enc.beginComputePass(); pass.setPipeline(pipeline);
    pass.setBindGroup(0, device.createBindGroup({ layout: groups[0], entries: task.buffers.map((b, i) => ({ binding: b.binding, resource: { buffer: held[i] } })) }));
    pass.setBindGroup(1, device.createBindGroup({ layout: groups[1], entries: [{ binding: 0, resource: { buffer: spent } }] }));
    pass.dispatchWorkgroups(...task.groups(c)); pass.end();
    const reads = [spent, ...held].map(x => { const r = buffer(x.size, 9); enc.copyBufferToBuffer(x, 0, r, 0, x.size); return r; }); // uniforms are never read below
    device.queue.submit([enc.finish()]);
    const bad = await device.popErrorScope(); if (bad) return no(bad.message);
    const got = []; for (const r of reads) { await r.mapAsync(1); got.push(new Uint32Array(r.getMappedRange().slice(0))); r.unmap(); }
    let why = got[0][0] ? 'a loop did not end' : null;
    for (const [i, b] of task.buffers.entries()) for (const [k, x] of (task.want[n][b.binding] ?? []).entries()) {
      const y = value(kind(b, k), got[i + 1][k]);
      if (!why && !(kind(b, k) === 'f32' ? Math.abs(y - x) <= (task.tol ?? 1e-4) * Math.max(1, Math.abs(x)) : x === y)) why = `case ${n}, binding ${b.binding}, element ${k}: ${y} for ${x}`;
    }
    all.forEach(x => x.destroy());
    if (why) { wrong++; first ??= why; }
  }
  return { right: !wrong, compiled: true, why: first };
}

export async function load(path) { // draws each task's cases from a stream of its own, so that tasks can be added without changing the others
  const { tasks } = await import(pathToFileURL(path));
  for (const t of tasks) {
    let s = [...t.name].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619), 2166136261) >>> 0;
    const rand = () => { s = (s + 0x6d2b79f5) >>> 0; let x = Math.imul(s ^ (s >>> 15), s | 1); x ^= x + Math.imul(x ^ (x >>> 7), x | 61); return ((x ^ (x >>> 14)) >>> 0) / 4294967296; };
    t.made = t.cases(rand);
    for (const c of t.made) for (const b of t.buffers) c[b.binding] = Array.from(words(b, c[b.binding])).slice(0, c[b.binding].length).map((w, i) => value(kind(b, i), w)); // the reference sees what the shader sees
    t.want = t.made.map(c => t.js(structuredClone(c)));
    t.want.forEach((w, n) => { const outs = Object.keys(w); if (!outs.length || outs.some(o => !w[o].length || t.buffers.find(b => b.binding === +o)?.kind !== 'write' || w[o].length > t.made[n][o].length)) throw Error(t.name + ': the reference names no output, or a wrong one'); });
  }
  if (new Set(tasks.map(t => t.name)).size !== tasks.length) throw Error('two tasks have one name');
  return tasks;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const late = setTimeout(() => { console.error('took too long'); process.exit(4); }, 1200000);
  if (process.argv[2] === '--check') {
    const tasks = await load(process.argv[3]), wrong = []; let good = 0, bad = 0;
    for (const t of tasks) {
      if (t.made.length < 4) wrong.push(`${t.name}: fewer than 4 cases`);
      if (!t.good.replace(/\s+/g, ' ').includes(t.interface.replace(/\s+/g, ' ').trim())) wrong.push(`${t.name}: the good answer does not start from the interface as given`);
      const g = await mark(t, extract('Here it is.\n```wgsl\n' + t.good + '\n```')); if (g.right) good++; else wrong.push(`${t.name}: the good answer fails: ${g.why}`);
      if ((await mark(t, t.interface + '\n@compute @workgroup_size(1) fn main() { }')).right) wrong.push(`${t.name}: a shader that writes nothing passes`);
      for (const b of t.bad) { const r = await mark(t, b.code); if (!r.right && r.compiled) bad++; else wrong.push(`${t.name}: broken answer (${b.why}) ${r.right ? 'passes' : 'does not compile: ' + r.why}`); }
    }
    console.log(wrong.join('\n') + `\n${good} of ${tasks.length} good answers pass, ${bad} of ${tasks.reduce((s, t) => s + t.bad.length, 0)} broken ones compile and fail`);
    clearTimeout(late); process.exit(wrong.length ? 1 : 0);
  }
  const [out, path, ...arms] = process.argv.slice(2), tasks = new Map((await load(path)).map(t => [t.name, t])), report = {};
  for (const [arm, file] of arms.map(x => x.split('='))) {
    report[arm] = {};
    for (const r of readFileSync(file, 'utf8').trim().split('\n').map(x => JSON.parse(x))) report[arm][r.id] = await mark(tasks.get(r.id), extract(r.answer));
    const all = Object.values(report[arm]); console.log(arm, 'right', all.filter(m => m.right).length, 'compiled', all.filter(m => m.compiled).length, 'of', all.length);
  }
  writeFileSync(out, JSON.stringify(report, null, 1) + '\n'); clearTimeout(late); process.exit(0);
}
