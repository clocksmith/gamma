// Two tasks that show the form. They are not part of any test.
const face = `struct Params { count: u32, scale: f32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> source: array<f32>;
@group(0) @binding(2) var<storage, read_write> sums: array<f32>;`;
const good = `${face}
var<workgroup> part: array<f32, 64>;
@compute @workgroup_size(64)
fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {
  let i = w.x * 64u + l.x;
  part[l.x] = select(0.0, source[min(i, params.count - 1u)] * params.scale, i < params.count);
  workgroupBarrier();
  for (var step = 32u; step > 0u; step = step / 2u) {
    if (l.x < step) { part[l.x] = part[l.x] + part[l.x + step]; }
    workgroupBarrier();
  }
  if (l.x == 0u) { sums[w.x] = part[0]; }
}`;
export const tasks = [
  {
    name: 'block_sums',
    spec: 'Add up `source` in blocks of 64 elements, one workgroup for each block, and write the total of block b, times `params.scale`, to `sums[b]`. Only the first `params.count` elements count. The last block may be shorter. Each workgroup must add its block in shared workgroup memory.',
    interface: face,
    buffers: [{ binding: 0, kind: 'uniform', type: ['u32', 'f32'] }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'write', type: 'f32' }],
    cases: rand => [1, 63, 64, 65, 300].map(n => ({ 0: [n, 1 + rand()], 1: Array.from({ length: n }, () => rand() * 2 - 1), 2: Array(Math.ceil(n / 64)).fill(-7) })),
    groups: c => [c[2].length, 1, 1],
    js: c => ({ 2: c[2].map((_, b) => c[1].slice(b * 64, b * 64 + 64).reduce((s, x) => s + x, 0) * c[0][1]) }),
    good,
    bad: [
      { why: 'reads past the end instead of stopping at count', code: good.replace('select(0.0, source[min(i, params.count - 1u)] * params.scale, i < params.count)', 'source[min(i, params.count - 1u)] * params.scale') },
      { why: 'leaves out the last step of the reduction', code: good.replace('step > 0u;', 'step > 1u;') },
      { why: 'every workgroup reads the first block', code: good.replace('w.x * 64u + l.x', 'l.x') },
    ],
  },
  {
    name: 'count_bytes',
    spec: '`words` holds bytes, four to an element, lowest byte first. Count how often each byte value stands in the first `total` bytes and add that to `counts[value]`, which may already hold counts.',
    interface: `@group(0) @binding(0) var<uniform> total: u32;
@group(0) @binding(1) var<storage, read> words: array<u32>;
@group(0) @binding(2) var<storage, read_write> counts: array<atomic<u32>, 256>;`,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'u32' }, { binding: 2, kind: 'write', type: 'u32' }],
    cases: rand => [1, 7, 256, 1023].map(n => ({ 0: [n], 1: Array.from({ length: Math.ceil(n / 4) }, () => Math.floor(rand() * 2 ** 32)), 2: Array.from({ length: 256 }, () => Math.floor(rand() * 9)) })),
    groups: c => [Math.ceil(c[1].length / 16), 1, 1],
    js: c => { const out = [...c[2]]; for (let i = 0; i < c[0][0]; i++) out[c[1][i >> 2] >>> 8 * (i & 3) & 255]++; return { 2: out }; },
    get good() { return this.interface + `
@compute @workgroup_size(16)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= arrayLength(&words)) { return; }
  for (var k = 0u; k < 4u; k++) {
    if (g.x * 4u + k < total) { atomicAdd(&counts[(words[g.x] >> (8u * k)) & 255u], 1u); }
  }
}`; },
    get bad() { return [
      { why: 'highest byte first', code: this.good.replace('(8u * k)', '(24u - 8u * k)') },
      { why: 'counts the padding too', code: this.good.replace('if (g.x * 4u + k < total) {', '{') },
    ]; },
  },
];
