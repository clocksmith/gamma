// The runner must stop every endless loop, allow barriers inside loops, and judge the examples rightly. usage: node test_run.mjs
import { bounded, extract, load, mark } from './run.mjs';
const [sums, bytes] = await load(new URL('examples.mjs', import.meta.url).pathname), wrong = [];
const probe = async (task, code, right, compiled, why) => { const r = await mark(task, code); if (r.right !== right || r.compiled !== compiled || why && !r.why?.includes(why)) wrong.push([code.slice(0, 3000), r]); };
for (const t of [sums, bytes]) { await probe(t, t.good, true, true); for (const b of t.bad) await probe(t, b.code, false, true); }
const into = (t, extra) => { const at = t.good.lastIndexOf('}'); return t.good.slice(0, at) + extra + '\n}'; };
for (const spin of ['loop { }', 'loop{ workgroupBarrier(); }', 'while true { }', 'while(true){ if (l.x > 3u) { continue; } }', 'for(;;){ }', 'for (var z = 0u; z < 1u; z += 0u) { workgroupBarrier(); }', 'loop { /* } */ }', 'loop { loop { } }',
  'var z = 0u; loop { if (z > 9u) { break; } continuing { z = z & 1u; } }', 'for (var a = 0u; a < 9u; a++) { while (l.x < 99u) { } workgroupBarrier(); }'])
  await probe(sums, into(sums, spin), false, true, 'did not end');
await probe(sums, into(sums, 'for (var a = 0u; a < 40u; a++) { for (var b = 0u; b < 40u; b++) { } workgroupBarrier(); }'), true, true);
await probe(sums, sums.good.replace('@compute', 'fn wait() { workgroupBarrier(); }\n@compute').replace(/workgroupBarrier\(\);\n  \}/, 'wait();\n  }'), true, true);
// A loop whose own condition waits for the workgroup, after a loop that doesn't, and 1,024 rounds at a barrier.
await probe(sums, into(sums, 'for (var a = 0u; a < l.x; a++) { }\n var turns = 0u; while (workgroupUniformLoad(&open) < 3u) { turns++; if (l.x == 0u) { open = turns; } }').replace('@compute', 'var<workgroup> open: u32;\n@compute'), true, true);
await probe(sums, into(sums, 'for (var a = 0u; a < 1024u; a++) { workgroupBarrier(); }'), true, true);
await probe(sums, sums.good.replace('l.x < step', 'l.x < stepp'), false, false);
await probe(sums, sums.good.slice(0, -1), false, false);
await probe(sums, sums.good.replace('fn main', 'fn mean'), false, false);
await probe(sums, sums.good.replace('var<storage, read> source', 'var<storage, read_write> source'), false, false);
await probe(sums, '', false, false);
await probe(sums, sums.good.replace('sums[w.x] = part[0]', 'sums[w.x] = part[0] / 0.0 * f32(l.x)'), false, true, 'NaN');
for (const [text, want] of [['a\n```wgsl  \r\nx\n```\nb', 'x'], ['```\ny', 'y'], ['```wgsl\n1\n```\n```wgsl\n2\n```', '2'], ['In a ```wgsl block:\n```wgsl\nfn main() {}\n```\nIt works because\n```\nx\n```', 'fn main() {}'], ['plain', 'plain'], ['  ```wgsl\n  z\n  ```', 'z']])
  if (extract(text) !== want) wrong.push(['extract', text, extract(text)]);
if (bounded('fn f() { for (') !== null || bounded('fn f() { } while') !== null || bounded('fn f() { for ( }') !== null) wrong.push('brackets');
wrong.forEach(w => console.log(w)); console.log(wrong.length ? 'FAILED' : 'ok'); process.exit(wrong.length ? 1 : 0);
