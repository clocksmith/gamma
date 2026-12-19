// Compile each candidate with Dawn and run it on held-out inputs against the JavaScript reference.
// usage: node grade.mjs --check | node grade.mjs OUTPUT.jsonl | node grade.mjs --requests
import { createRequire } from 'module';
import { readFileSync } from 'fs';
import { tasks } from './tasks.mjs';

const width = t => { const m = t.match(/^vec(\d)/); return m ? +m[1] : 1; };
const base = t => t.match(/[iuf]32/)[0];
const view = new DataView(new ArrayBuffer(4));
const bits = (t, x) => { ({ f32: () => view.setFloat32(0, x), i32: () => view.setInt32(0, x), u32: () => view.setUint32(0, x) })[base(t)](); return view.getUint32(0); };
const value = (t, u) => { view.setUint32(0, u); return { f32: () => view.getFloat32(0), i32: () => view.getInt32(0), u32: () => u }[base(t)](); };

export function extract(text) {
  const blocks = [...text.matchAll(/```[a-zA-Z]*\n([\s\S]*?)(?:```|$)/g)].map(m => m[1]);
  return (blocks.length ? blocks[blocks.length - 1] : text).trim();
}

function harness(task, code) {
  let at = 0;
  const args = task.params.map(t => { const w = width(t), parts = Array.from({ length: w }, (_, i) => `bitcast<${base(t)}>(grade_in[k + ${at + i}u])`); at += w; return w > 1 ? `${t}(${parts.join(', ')})` : parts[0]; });
  const w = width(task.ret);
  const store = Array.from({ length: w }, (_, i) => `grade_out[g.x * ${w}u + ${i}u] = bitcast<u32>(r${w > 1 ? `[${i}]` : ''});`).join(' ');
  return [at, w, `${code}\n@group(0) @binding(0) var<storage, read> grade_in: array<u32>;\n@group(0) @binding(1) var<storage, read_write> grade_out: array<u32>;\n@compute @workgroup_size(1) fn grade_main(@builtin(global_invocation_id) g: vec3<u32>) { let k = g.x * ${at}u; let r: ${task.ret} = ${task.name}(${args.join(', ')}); ${store} }`];
}

async function run(device, task, code) {
  const [stride, w, source] = harness(task, code);
  device.pushErrorScope('validation');
  const module = device.createShaderModule({ code: source });
  const errors = (await module.getCompilationInfo()).messages.filter(m => m.type === 'error');
  if (errors.length) { await device.popErrorScope(); return { compiled: false, right: 0, error: errors[0].message.split('\n')[0] }; }
  const pipeline = device.createComputePipeline({ layout: 'auto', compute: { module, entryPoint: 'grade_main' } });
  const n = task.inputs.length;
  const data = Uint32Array.from(task.inputs.flatMap(a => a.flatMap((x, i) => [x].flat().map(v => bits(task.params[i], v)))));
  if (data.length !== n * stride) throw Error(task.name + ' inputs');
  const input = device.createBuffer({ size: data.byteLength, usage: 0x80 | 0x8 });
  device.queue.writeBuffer(input, 0, data);
  const out = device.createBuffer({ size: n * w * 4, usage: 0x80 | 0x4 }), read = device.createBuffer({ size: n * w * 4, usage: 0x1 | 0x8 });
  const enc = device.createCommandEncoder(), pass = enc.beginComputePass();
  pass.setPipeline(pipeline);
  pass.setBindGroup(0, device.createBindGroup({ layout: pipeline.getBindGroupLayout(0), entries: [{ binding: 0, resource: { buffer: input } }, { binding: 1, resource: { buffer: out } }] }));
  pass.dispatchWorkgroups(n); pass.end(); enc.copyBufferToBuffer(out, 0, read, 0, n * w * 4);
  device.queue.submit([enc.finish()]);
  const bad = await device.popErrorScope();
  if (bad) return { compiled: false, right: 0, error: bad.message.split('\n')[0] };
  await read.mapAsync(1);
  const got = new Uint32Array(read.getMappedRange().slice(0)); read.unmap();
  let right = 0;
  task.inputs.forEach((a, i) => {
    const want = [task.js(...a)].flat();
    right += want.every((x, j) => { const y = value(task.ret, got[i * w + j]); return base(task.ret) === 'f32' ? Math.abs(y - x) <= (task.tol ?? 1e-5) * Math.max(1, Math.abs(x)) : y === x; });
  });
  return { compiled: true, right, error: null };
}

const mode = process.argv[2];
if (mode === '--requests') {
  for (const t of tasks) console.log(JSON.stringify({ id: t.name, spec: t.spec, code: t.bad }));
} else {
  const { create, globals } = createRequire(process.env.WEBGPU_FROM ?? process.env.HOME + '/deco/doppler/')('webgpu');
  Object.assign(globalThis, globals);
  const warn = console.warn; console.warn = () => {};
  // Dawn's binding crashes if the instance or adapter is collected while the device is in use.
  const keep = globalThis.gradeKeep = { gpu: create([]) };
  keep.adapter = await keep.gpu.requestAdapter();
  const device = keep.device = await keep.adapter.requestDevice();
  const grade = async (t, code) => { const r = await run(device, t, code); return { ...r, total: t.inputs.length, solved: r.compiled && r.right === t.inputs.length }; };
  console.warn = warn;
  if (mode === '--check') {
    let bad = 0;
    for (const t of tasks) {
      const good = await grade(t, t.good), broken = await grade(t, t.bad);
      if (!good.solved || broken.solved) { bad++; console.log(t.name, 'good', good, 'broken', broken); }
    }
    console.log(bad ? `${bad} tasks fail the check` : `OK: ${tasks.length} tasks, every reference solves and every broken version fails`);
    process.exit(bad ? 1 : 0);
  }
  const rows = readFileSync(mode, 'utf8').trim().split('\n').map(JSON.parse);
  for (const r of rows) console.log(JSON.stringify({ id: r.id, ...await grade(tasks.find(t => t.name === r.id), extract(r.answer)) }));
  process.exit(0);
}
