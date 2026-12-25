// 24 tasks on numeric work with arrays and images, written to CONTRACT.md: eight easier ones, eight middling, eight hard.
const swap = (code, a, b) => { if (code.split(a).length !== 2) throw Error('not found exactly once: ' + a); return code.replace(a, () => b); };
const list = (n, f) => Array.from({ length: n }, (_, i) => f(i));
const up = (a, b) => Math.ceil(a / b);

// The easier third
const gemm = `struct Params { rows: u32, cols: u32, inner: u32, stride_a: u32, stride_b: u32, stride_c: u32, alpha: f32, beta: f32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> a: array<f32>;
@group(0) @binding(2) var<storage, read> b: array<f32>;
@group(0) @binding(3) var<storage, read_write> c: array<f32>;`;
const gemmGood = `${gemm}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let row = g.y;
  let col = g.x;
  if (row >= params.rows || col >= params.cols) { return; }
  var sum = 0.0;
  for (var k = 0u; k < params.inner; k++) {
    sum += a[row * params.stride_a + k] * b[col * params.stride_b + k];
  }
  let at = row * params.stride_c + col;
  c[at] = params.alpha * sum + params.beta * c[at];
}`;

const peak = `struct Peak { value: f32, index: u32 }
@group(0) @binding(0) var<uniform> count: u32;
@group(0) @binding(1) var<storage, read> samples: array<f32>;
@group(0) @binding(2) var<storage, read_write> peaks: array<Peak>;`;
const peakGood = `${peak}
var<workgroup> size: array<f32, 128>;
var<workgroup> place: array<u32, 128>;

@compute @workgroup_size(128)
fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {
  let me = l.x;
  let i = w.x * 128u + me;
  size[me] = -1.0;
  place[me] = i;
  if (i < count) { size[me] = abs(samples[i]); }
  workgroupBarrier();
  for (var half = 64u; half > 0u; half /= 2u) {
    if (me < half) {
      let other = me + half;
      if (size[other] > size[me] || (size[other] == size[me] && place[other] < place[me])) {
        size[me] = size[other];
        place[me] = place[other];
      }
    }
    workgroupBarrier();
  }
  if (me == 0u) { peaks[w.x] = Peak(samples[place[0]], place[0]); }
}`;

const median = `struct Size { width: u32, height: u32 }
@group(0) @binding(0) var<uniform> size: Size;
@group(0) @binding(1) var<storage, read> source: array<u32>;
@group(0) @binding(2) var<storage, read_write> result: array<u32>;`;
const medianGood = `${median}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= size.width || g.y >= size.height) { return; }
  let last = vec2<i32>(i32(size.width), i32(size.height)) - 1;
  var around: array<vec3<u32>, 9>;
  for (var n = 0; n < 9; n++) {
    let want = vec2<i32>(g.xy) + vec2<i32>(n % 3, n / 3) - 1;
    let at = vec2<u32>(clamp(want, vec2<i32>(0), last));
    let p = source[at.y * size.width + at.x];
    around[n] = vec3<u32>(p & 255u, (p >> 8u) & 255u, (p >> 16u) & 255u);
  }
  for (var done = 0; done < 5; done++) {
    for (var j = 8; j > done; j--) {
      let low = min(around[j - 1], around[j]);
      around[j] = max(around[j - 1], around[j]);
      around[j - 1] = low;
    }
  }
  let m = around[4];
  let here = g.y * size.width + g.x;
  result[here] = m.x | (m.y << 8u) | (m.z << 16u) | (source[here] & 0xff000000u);
}`;

const biquad = `struct Params { channels: u32, frames: u32 }
struct Coefficients { b0: f32, b1: f32, b2: f32, a1: f32, a2: f32 }
struct History { x1: f32, x2: f32, y1: f32, y2: f32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> coefficients: array<Coefficients>;
@group(0) @binding(2) var<storage, read> audio: array<f32>;
@group(0) @binding(3) var<storage, read_write> history: array<History>;
@group(0) @binding(4) var<storage, read_write> filtered: array<f32>;`;
const biquadGood = `${biquad}

@compute @workgroup_size(4)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let channel = g.x;
  if (channel >= params.channels) { return; }
  let k = coefficients[channel];
  var h = history[channel];
  for (var t = 0u; t < params.frames; t++) {
    let at = t * params.channels + channel;
    let x = audio[at];
    let y = k.b0 * x + k.b1 * h.x1 + k.b2 * h.x2 - k.a1 * h.y1 - k.a2 * h.y2;
    h = History(x, h.x1, y, h.y1);
    filtered[at] = y;
  }
  history[channel] = h;
}`;

const warp = `struct Params { in_size: vec2<u32>, out_size: vec2<u32>, row_x: vec3<f32>, fill: f32, row_y: vec3<f32> }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> source: array<f32>;
@group(0) @binding(2) var<storage, read_write> warped: array<f32>;`;
const warpGood = `${warp}

fn pixel(at: vec2<i32>) -> f32 {
  let size = vec2<i32>(params.in_size);
  if (any(at < vec2<i32>(0)) || any(at >= size)) { return params.fill; }
  return source[at.y * size.x + at.x];
}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (any(g.xy >= params.out_size)) { return; }
  let centre = vec3<f32>(vec2<f32>(g.xy) + 0.5, 1.0);
  let p = vec2<f32>(dot(params.row_x, centre), dot(params.row_y, centre)) - 0.5;
  let corner = floor(p);
  let part = p - corner;
  let i = vec2<i32>(corner);
  let upper = mix(pixel(i), pixel(i + vec2<i32>(1, 0)), part.x);
  let lower = mix(pixel(i + vec2<i32>(0, 1)), pixel(i + vec2<i32>(1, 1)), part.x);
  warped[g.y * params.out_size.x + g.x] = mix(upper, lower, part.y);
}`;

const mip = `struct Size { width: u32, height: u32 }
@group(0) @binding(0) var<uniform> size: Size;
@group(0) @binding(1) var<storage, read> source: array<u32>;
@group(0) @binding(2) var<storage, read_write> smaller: array<u32>;`;
const mipGood = `${mip}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let full = vec2<u32>(size.width, size.height);
  let out = (full + 1u) / 2u;
  if (any(g.xy >= out)) { return; }
  var alpha = 0u;
  var colour = vec3<u32>(0u);
  var present = 0u;
  for (var k = 0u; k < 4u; k++) {
    let at = g.xy * 2u + vec2<u32>(k % 2u, k / 2u);
    if (any(at >= full)) { continue; }
    let p = source[at.y * full.x + at.x];
    let a = p >> 24u;
    alpha += a;
    colour += a * vec3<u32>(p & 255u, (p >> 8u) & 255u, (p >> 16u) & 255u);
    present += 1u;
  }
  var texel = 0u;
  if (alpha > 0u) {
    let c = (2u * colour + alpha) / (2u * alpha);
    let mean = (2u * alpha + present) / (2u * present);
    texel = c.x | (c.y << 8u) | (c.z << 16u) | (mean << 24u);
  }
  smaller[g.y * out.x + g.x] = texel;
}`;

const q4 = `struct Params { rows: u32, cols: u32 }
struct Block { scale: f32, codes: array<u32, 4> }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> blocks: array<Block>;
@group(0) @binding(2) var<storage, read> x: array<f32>;
@group(0) @binding(3) var<storage, read_write> y: array<f32>;`;
const q4Good = `${q4}

@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let row = g.x;
  if (row >= params.rows) { return; }
  let across = (params.cols + 31u) / 32u;
  var sum = 0.0;
  for (var b = 0u; b < across; b++) {
    let at = row * across + b;
    var part = 0.0;
    for (var n = 0u; n < 32u; n++) {
      let col = b * 32u + n;
      if (col >= params.cols) { break; }
      let code = (blocks[at].codes[n / 8u] >> (4u * (n % 8u))) & 15u;
      part += (f32(code) - 8.0) * x[col];
    }
    sum += part * blocks[at].scale;
  }
  y[row] = sum;
}`;

const line = `struct Params { rows: u32, width: u32 }
struct Fit { intercept: f32, slope: f32, mean_square: f32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> values: array<f32>;
@group(0) @binding(2) var<storage, read> weights: array<f32>;
@group(0) @binding(3) var<storage, read_write> fits: array<Fit>;`;
const lineGood = `${line}

@compute @workgroup_size(16)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= params.rows) { return; }
  let start = g.x * params.width;
  var total = 0.0;
  var used = 0u;
  var mean = vec2<f32>(0.0);
  for (var i = 0u; i < params.width; i++) {
    let w = weights[start + i];
    total += w;
    used += select(0u, 1u, w > 0.0);
    mean += w * vec2<f32>(f32(i), values[start + i]);
  }
  if (used == 0u) { fits[g.x] = Fit(0.0, 0.0, 0.0); return; }
  mean /= total;
  var xx = 0.0;
  var xy = 0.0;
  for (var i = 0u; i < params.width; i++) {
    let d = vec2<f32>(f32(i), values[start + i]) - mean;
    xx += weights[start + i] * d.x * d.x;
    xy += weights[start + i] * d.x * d.y;
  }
  var slope = 0.0;
  if (used > 1u) { slope = xy / xx; }
  let intercept = mean.y - slope * mean.x;
  var square = 0.0;
  for (var i = 0u; i < params.width; i++) {
    let miss = values[start + i] - (intercept + slope * f32(i));
    square += weights[start + i] * miss * miss;
  }
  fits[g.x] = Fit(intercept, slope, square / total);
}`;

const rgba = rand => list(4, () => Math.floor(rand() * 256)).reduce((s, x, i) => s + x * 256 ** i, 0);

// The middling third
const softmax = `struct Params { rows: u32, cols: u32, temperature: f32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> scores: array<f32>;
@group(0) @binding(2) var<storage, read> mask: array<u32>;
@group(0) @binding(3) var<storage, read_write> shares: array<f32>;`;
const softmaxGood = `${softmax}
var<workgroup> part: array<f32, 64>;
var<workgroup> top: f32;
var<workgroup> total: f32;

fn kept(row: u32, col: u32) -> bool {
  let words = (params.cols + 31u) / 32u;
  return ((mask[row * words + col / 32u] >> (col % 32u)) & 1u) == 1u;
}

@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) me: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let row = w.x;
  let start = row * params.cols;
  var best = -3e38;
  for (var c = me; c < params.cols; c += 64u) {
    if (kept(row, c)) { best = max(best, scores[start + c] / params.temperature); }
  }
  part[me] = best;
  workgroupBarrier();
  if (me == 0u) {
    for (var i = 1u; i < 64u; i++) { best = max(best, part[i]); }
    top = best;
  }
  workgroupBarrier();
  var sum = 0.0;
  for (var c = me; c < params.cols; c += 64u) {
    if (kept(row, c)) { sum += exp(scores[start + c] / params.temperature - top); }
  }
  part[me] = sum;
  workgroupBarrier();
  if (me == 0u) {
    for (var i = 1u; i < 64u; i++) { sum += part[i]; }
    total = sum;
  }
  workgroupBarrier();
  for (var c = me; c < params.cols; c += 64u) {
    var share = 0.0;
    if (kept(row, c)) { share = exp(scores[start + c] / params.temperature - top) / total; }
    shares[start + c] = share;
  }
}`;

const opening = `struct Params { width: u32, height: u32, radius: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> source: array<f32>;
@group(0) @binding(2) var<storage, read_write> opened: array<f32>;`;
const openingWith = (first, second) => `${opening}
var<workgroup> eroded: array<f32, 512>;

@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) me: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let start = w.x * params.width;
  for (var x = me; x < params.width; x += 64u) {
    let left = x - min(x, params.radius);
    let right = min(x + params.radius, params.width - 1u);
    var m = source[start + x];
    for (var n = left; n <= right; n++) { m = ${first}(m, source[start + n]); }
    eroded[x] = m;
  }
  workgroupBarrier();
  for (var x = me; x < params.width; x += 64u) {
    let left = x - min(x, params.radius);
    let right = min(x + params.radius, params.width - 1u);
    var m = eroded[x];
    for (var n = left; n <= right; n++) { m = ${second}(m, eroded[n]); }
    opened[start + x] = m;
  }
}`;
const openingGood = openingWith('min', 'max');

const conv = `struct Params {
  in_width: u32, in_height: u32, in_channels: u32,
  out_width: u32, out_height: u32, out_channels: u32,
  kernel: u32, stride: u32, padding: u32, dilation: u32, groups: u32,
}
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> input: array<f32>;
@group(0) @binding(2) var<storage, read> weights: array<f32>;
@group(0) @binding(3) var<storage, read> bias: array<f32>;
@group(0) @binding(4) var<storage, read_write> output: array<f32>;`;
const convGood = `${conv}

@compute @workgroup_size(4, 4)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= params.out_width || g.y >= params.out_height || g.z >= params.out_channels) { return; }
  let depth = params.in_channels / params.groups;
  let first = g.z / (params.out_channels / params.groups) * depth;
  let size = vec2<i32>(i32(params.in_width), i32(params.in_height));
  let corner = vec2<i32>(g.xy * params.stride) - i32(params.padding);
  var sum = bias[g.z];
  for (var c = 0u; c < depth; c++) {
    for (var ky = 0u; ky < params.kernel; ky++) {
      for (var kx = 0u; kx < params.kernel; kx++) {
        let at = corner + vec2<i32>(vec2<u32>(kx, ky) * params.dilation);
        if (any(at < vec2<i32>(0)) || any(at >= size)) { continue; }
        let weight = weights[((g.z * depth + c) * params.kernel + ky) * params.kernel + kx];
        sum += weight * input[((first + c) * params.in_height + u32(at.y)) * params.in_width + u32(at.x)];
      }
    }
  }
  output[(g.z * params.out_height + g.y) * params.out_width + g.x] = sum;
}`;

const area = `struct Size { width: u32, height: u32 }
@group(0) @binding(0) var<uniform> size: Size;
@group(0) @binding(1) var<storage, read> levels: array<u32>;
@group(0) @binding(2) var<storage, read_write> sums: array<u32>;`;
const areaGood = `${area}
var<workgroup> tile: array<array<u32, 16>, 16>;

@compute @workgroup_size(16, 16)
fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(global_invocation_id) g: vec3<u32>) {
  let inside = g.x < size.width && g.y < size.height;
  var level = 0u;
  if (inside) {
    let word = levels[g.y * ((size.width + 3u) / 4u) + g.x / 4u];
    level = (word >> (8u * (g.x % 4u))) & 255u;
  }
  tile[l.y][l.x] = level;
  workgroupBarrier();
  if (l.x == 0u) {
    for (var x = 1u; x < 16u; x++) { tile[l.y][x] += tile[l.y][x - 1u]; }
  }
  workgroupBarrier();
  if (l.y == 0u) {
    for (var y = 1u; y < 16u; y++) { tile[y][l.x] += tile[y - 1u][l.x]; }
  }
  workgroupBarrier();
  if (inside) { sums[g.y * size.width + g.x] = tile[l.y][l.x]; }
}`;

const symmetric = `struct Entry { row: u32, col: u32, value: f32 }
@group(0) @binding(0) var<uniform> count: u32;
@group(0) @binding(1) var<storage, read> entries: array<Entry>;
@group(0) @binding(2) var<storage, read> x: array<f32>;
@group(0) @binding(3) var<storage, read_write> y: array<atomic<u32>>;`;
const symmetricGood = `${symmetric}

fn add(row: u32, amount: f32) {
  var old = atomicLoad(&y[row]);
  loop {
    let sum = bitcast<u32>(bitcast<f32>(old) + amount);
    let result = atomicCompareExchangeWeak(&y[row], old, sum);
    if (result.exchanged) { break; }
    old = result.old_value;
  }
}

@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= count) { return; }
  let e = entries[g.x];
  add(e.row, e.value * x[e.col]);
  if (e.row != e.col) { add(e.col, e.value * x[e.row]); }
}`;

const kmeans = `struct Params { points: u32, centroids: u32 }
struct Tally { x: atomic<i32>, y: atomic<i32>, members: atomic<u32> }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> points: array<vec2<i32>>;
@group(0) @binding(2) var<storage, read> centroids: array<vec2<i32>>;
@group(0) @binding(3) var<storage, read_write> labels: array<u32>;
@group(0) @binding(4) var<storage, read_write> tallies: array<Tally>;
@group(0) @binding(5) var<storage, read_write> moved: atomic<u32>;`;
const kmeansGood = `${kmeans}

@compute @workgroup_size(32)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= params.points) { return; }
  let p = points[g.x];
  var label = 0u;
  var least = 0x7fffffff;
  for (var k = 0u; k < params.centroids; k++) {
    let d = p - centroids[k];
    let far = d.x * d.x + d.y * d.y;
    if (far < least) {
      least = far;
      label = k;
    }
  }
  atomicAdd(&tallies[label].x, p.x);
  atomicAdd(&tallies[label].y, p.y);
  atomicAdd(&tallies[label].members, 1u);
  if (labels[g.x] != label) { atomicAdd(&moved, 1u); }
  labels[g.x] = label;
}`;

const best = `struct Params { rows: u32, cols: u32, k: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> scores: array<f32>;
@group(0) @binding(2) var<storage, read_write> columns: array<u32>;
@group(0) @binding(3) var<storage, read_write> values: array<f32>;`;
const bestGood = `${best}

@compute @workgroup_size(8)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let row = g.x;
  if (row >= params.rows) { return; }
  var col: array<u32, 16>;
  var val: array<f32, 16>;
  var held = 0u;
  for (var c = 0u; c < params.cols; c++) {
    let score = scores[row * params.cols + c];
    var at = held;
    while (at > 0u && score > val[at - 1u]) {
      if (at < params.k) {
        val[at] = val[at - 1u];
        col[at] = col[at - 1u];
      }
      at--;
    }
    if (at < params.k) {
      val[at] = score;
      col[at] = c;
      held = min(held + 1u, params.k);
    }
  }
  for (var j = 0u; j < params.k; j++) {
    columns[row * params.k + j] = select(0xffffffffu, col[j], j < held);
    values[row * params.k + j] = select(0.0, val[j], j < held);
  }
}`;

const poly = `struct Params { in_count: u32, taps: u32, expand: u32, keep: u32, delay: u32, out_count: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> source: array<f32>;
@group(0) @binding(2) var<storage, read> response: array<f32>;
@group(0) @binding(3) var<storage, read_write> resampled: array<f32>;`;
const polyGood = `${poly}

@compute @workgroup_size(32)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= params.out_count) { return; }
  let at = g.x * params.keep + params.delay;
  var sum = 0.0;
  for (var k = at % params.expand; k < params.taps; k += params.expand) {
    if (k > at) { break; }
    let n = (at - k) / params.expand;
    if (n < params.in_count) { sum += response[k] * source[n]; }
  }
  resampled[g.x] = sum;
}`;

// The hard third
const fft = `struct Params { size: u32, rows: u32, inverse: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read_write> signal: array<vec2<f32>>;`;
const fftGood = `${fft}
var<workgroup> line: array<vec2<f32>, 256>;

@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) me: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let n = params.size;
  let start = w.x * n;
  let shift = countLeadingZeros(n) + 1u;
  for (var i = me; i < n; i += 64u) { line[reverseBits(i) >> shift] = signal[start + i]; }
  workgroupBarrier();
  let turn = select(-3.14159265359, 3.14159265359, params.inverse == 1u);
  for (var span = 1u; span < n; span *= 2u) {
    for (var j = me; j < n / 2u; j += 64u) {
      let k = j % span;
      let top = (j / span) * 2u * span + k;
      let angle = turn * f32(k) / f32(span);
      let t = vec2<f32>(cos(angle), sin(angle));
      let a = line[top];
      let b = line[top + span];
      let turned = vec2<f32>(t.x * b.x - t.y * b.y, t.x * b.y + t.y * b.x);
      line[top] = a + turned;
      line[top + span] = a - turned;
    }
    workgroupBarrier();
  }
  let scale = select(1.0, 1.0 / f32(n), params.inverse == 1u);
  for (var i = me; i < n; i += 64u) { signal[start + i] = line[i] * scale; }
}`;

const solve = `struct Params { size: u32, systems: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> lower: array<f32>;
@group(0) @binding(2) var<storage, read> right: array<f32>;
@group(0) @binding(3) var<storage, read_write> solution: array<f32>;
@group(0) @binding(4) var<storage, read_write> status: array<u32>;`;
const solveGood = `${solve}
var<workgroup> m: array<array<f32, 17>, 16>;
var<workgroup> failed: u32;

@compute @workgroup_size(16)
fn main(@builtin(local_invocation_index) me: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let n = params.size;
  let start = w.x * (n * (n + 1u) / 2u);
  if (me < n) {
    for (var c = 0u; c < n; c++) {
      let i = max(me, c);
      let j = min(me, c);
      m[me][c] = lower[start + i * (i + 1u) / 2u + j];
    }
    m[me][16] = right[w.x * n + me];
  }
  workgroupBarrier();
  for (var k = 0u; k < n; k++) {
    if (me == k && m[k][k] <= 0.0 && failed == 0u) { failed = k + 1u; }
    if (me < n && me != k) {
      let f = m[me][k] / m[k][k];
      for (var c = k; c < n; c++) { m[me][c] -= f * m[k][c]; }
      m[me][16] -= f * m[k][16];
    }
    workgroupBarrier();
  }
  if (me < n) {
    var x = 0.0;
    if (failed == 0u) { x = m[me][16] / m[me][me]; }
    solution[w.x * n + me] = x;
  }
  if (me == 0u) { status[w.x] = failed; }
}`;

const ragged = `@group(0) @binding(0) var<storage, read> starts: array<u32>;
@group(0) @binding(1) var<storage, read_write> numbers: array<i32>;
@group(0) @binding(2) var<storage, read_write> totals: array<i32>;`;
const raggedGood = `${ragged}
var<workgroup> part: array<i32, 64>;

@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) me: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let first = starts[w.x];
  let end = starts[w.x + 1u];
  let chunk = (end - first + 63u) / 64u;
  let low = min(first + me * chunk, end);
  let high = min(low + chunk, end);
  var sum = 0;
  for (var i = low; i < high; i++) { sum += numbers[i]; }
  part[me] = sum;
  workgroupBarrier();
  if (me == 0u) {
    var before = 0;
    for (var p = 0u; p < 64u; p++) {
      let own = part[p];
      part[p] = before;
      before += own;
    }
    totals[w.x] = before;
  }
  workgroupBarrier();
  var run = part[me];
  for (var i = low; i < high; i++) {
    let own = numbers[i];
    numbers[i] = run;
    run += own;
  }
}`;

const wide = `@group(0) @binding(0) var<uniform> count: u32;
@group(0) @binding(1) var<storage, read> a: array<i32>;
@group(0) @binding(2) var<storage, read> b: array<i32>;
@group(0) @binding(3) var<storage, read_write> total: array<atomic<u32>, 2>;`;
const wideGood = `${wide}

fn product(x: i32, y: i32) -> vec2<u32> {
  let p = bitcast<u32>(x);
  let q = bitcast<u32>(y);
  let low = (p & 0xffffu) * (q & 0xffffu);
  let one = (p & 0xffffu) * (q >> 16u);
  let two = (p >> 16u) * (q & 0xffffu);
  let middle = (low >> 16u) + (one & 0xffffu) + (two & 0xffffu);
  var high = (p >> 16u) * (q >> 16u) + (one >> 16u) + (two >> 16u) + (middle >> 16u);
  if (x < 0) { high -= q; }
  if (y < 0) { high -= p; }
  return vec2<u32>(p * q, high);
}

@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= count) { return; }
  let term = product(a[g.x], b[g.x]);
  let old = atomicAdd(&total[0], term.x);
  let carry = select(0u, 1u, old + term.x < old);
  atomicAdd(&total[1], term.y + carry);
}`;

const delta = `struct Block { base: i32, width: u32, offset: u32 }
@group(0) @binding(0) var<uniform> count: u32;
@group(0) @binding(1) var<storage, read> blocks: array<Block>;
@group(0) @binding(2) var<storage, read> stream: array<u32>;
@group(0) @binding(3) var<storage, read_write> values: array<i32>;`;
const deltaGood = `${delta}
var<workgroup> run: array<i32, 64>;

fn code(block: Block, n: u32) -> u32 {
  if (block.width == 0u) { return 0u; }
  let bit = n * block.width;
  let at = block.offset + bit / 32u;
  let shift = bit % 32u;
  var bits = stream[at] >> shift;
  if (shift + block.width > 32u) { bits |= stream[at + 1u] << (32u - shift); }
  return bits & (0xffffffffu >> (32u - block.width));
}

@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) me: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let i = w.x * 64u + me;
  let block = blocks[w.x];
  var step = 0;
  if (i < count) {
    let c = code(block, me);
    step = bitcast<i32>(c >> 1u) ^ -bitcast<i32>(c & 1u);
  }
  run[me] = step;
  workgroupBarrier();
  for (var reach = 1u; reach < 64u; reach *= 2u) {
    var before = 0;
    if (me >= reach) { before = run[me - reach]; }
    workgroupBarrier();
    run[me] += before;
    workgroupBarrier();
  }
  if (i < count) { values[i] = block.base + run[me]; }
}`;

const power = `struct Params { size: u32, matrices: u32, rounds: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> elements: array<f32>;
@group(0) @binding(2) var<storage, read_write> vectors: array<f32>;
@group(0) @binding(3) var<storage, read_write> estimates: array<f32>;`;
const powerGood = `${power}
var<workgroup> v: array<f32, 64>;
var<workgroup> image: array<f32, 64>;
var<workgroup> norm: f32;

fn times(matrix: u32, row: u32) -> f32 {
  var sum = 0.0;
  for (var c = 0u; c < params.size; c++) { sum += elements[(matrix * params.size + row) * params.size + c] * v[c]; }
  return sum;
}

@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) me: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let n = params.size;
  if (me < n) { v[me] = vectors[w.x * n + me]; }
  workgroupBarrier();
  for (var round = 0u; round < params.rounds; round++) {
    if (me < n) { image[me] = times(w.x, me); }
    workgroupBarrier();
    if (me == 0u) {
      var square = 0.0;
      for (var i = 0u; i < n; i++) { square += image[i] * image[i]; }
      norm = sqrt(square);
    }
    workgroupBarrier();
    if (me < n) { v[me] = image[me] / norm; }
    workgroupBarrier();
  }
  if (me < n) {
    image[me] = times(w.x, me);
    vectors[w.x * n + me] = v[me];
  }
  workgroupBarrier();
  if (me == 0u) {
    var sum = 0.0;
    for (var i = 0u; i < n; i++) { sum += v[i] * image[i]; }
    estimates[w.x] = sum;
  }
}`;

const equal = `struct Size { width: u32, height: u32 }
@group(0) @binding(0) var<uniform> size: Size;
@group(0) @binding(1) var<storage, read> source: array<u32>;
@group(0) @binding(2) var<storage, read_write> result: array<u32>;`;
const equalGood = `${equal}
var<workgroup> bins: array<atomic<u32>, 256>;
var<workgroup> upto: array<u32, 256>;
var<workgroup> least: u32;

@compute @workgroup_size(16, 16)
fn main(@builtin(local_invocation_index) me: u32, @builtin(global_invocation_id) g: vec3<u32>) {
  let inside = g.x < size.width && g.y < size.height;
  let here = g.y * size.width + g.x;
  if (inside) { atomicAdd(&bins[source[here]], 1u); }
  workgroupBarrier();
  if (me == 0u) {
    var sum = 0u;
    for (var i = 0u; i < 256u; i++) {
      let own = atomicLoad(&bins[i]);
      if (sum == 0u) { least = own; }
      sum += own;
      upto[i] = sum;
    }
  }
  workgroupBarrier();
  if (!inside) { return; }
  let level = source[here];
  let rest = upto[255] - least;
  if (rest == 0u) {
    result[here] = level;
  } else {
    result[here] = (510u * (upto[level] - least) + rest) / (2u * rest);
  }
}`;

const spear = `struct Params { rows: u32, cols: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> a: array<f32>;
@group(0) @binding(2) var<storage, read> b: array<f32>;
@group(0) @binding(3) var<storage, read_write> correlations: array<f32>;`;
const spearGood = `${spear}
var<workgroup> aa: atomic<i32>;
var<workgroup> bb: atomic<i32>;
var<workgroup> ab: atomic<i32>;

@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) me: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let n = params.cols;
  let start = w.x * n;
  for (var i = me; i < n; i += 64u) {
    var rank = vec2<i32>(-i32(n));
    let own = vec2<f32>(a[start + i], b[start + i]);
    for (var j = 0u; j < n; j++) {
      let other = vec2<f32>(a[start + j], b[start + j]);
      rank += select(vec2<i32>(0), vec2<i32>(2), other < own);
      rank += select(vec2<i32>(0), vec2<i32>(1), other == own);
    }
    atomicAdd(&aa, rank.x * rank.x);
    atomicAdd(&bb, rank.y * rank.y);
    atomicAdd(&ab, rank.x * rank.y);
  }
  workgroupBarrier();
  if (me == 0u) {
    let x = f32(atomicLoad(&aa));
    let y = f32(atomicLoad(&bb));
    var r = 0.0;
    if (x > 0.0 && y > 0.0) { r = f32(atomicLoad(&ab)) / (sqrt(x) * sqrt(y)); }
    correlations[w.x] = r;
  }
}`;

export const tasks = [
  {
    name: 'strided_gemm_bt',
    spec: 'Compute C = alpha · A · Bᵀ + beta · C. A is `rows` × `inner` and B is `cols` × `inner`, so element (r, c) needs row r of A and row c of B, and C is `rows` × `cols`. All three are stored row by row, with row r starting at element r · `stride_a`, r · `stride_b` or r · `stride_c`. A stride may be longer than its row. The elements of `c` between the end of a row and the start of the next belong to somebody else and must keep their contents. Use `@workgroup_size(8, 8)`. ceil(cols / 8) × ceil(rows / 8) × 1 workgroups are started.',
    interface: gemm,
    buffers: [{ binding: 0, kind: 'uniform', type: ['u32', 'u32', 'u32', 'u32', 'u32', 'u32', 'f32', 'f32'] }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'read', type: 'f32' }, { binding: 3, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 1, 1, 0, 0, 0], [8, 8, 5, 0, 0, 0], [3, 13, 7, 2, 1, 3], [17, 9, 20, 0, 4, 7], [10, 30, 33, 3, 0, 5]].map(([r, c, n, pa, pb, pc], i) => ({
      0: [r, c, n, n + pa, n + pb, c + pc, 0.5 + rand(), i === 1 ? 0 : rand() - 1.5],
      1: list(r * (n + pa), () => rand() * 2 - 1), 2: list(c * (n + pb), () => rand() * 2 - 1), 3: list(r * (c + pc), () => rand() * 4 + 1),
    })),
    groups: c => [up(c[0][1], 8), up(c[0][0], 8), 1],
    js: c => {
      const [rows, cols, inner, sa, sb, sc, alpha, beta] = c[0];
      return { 3: c[3].map((old, i) => { const r = Math.floor(i / sc), k = i % sc; return k < cols && r < rows ? alpha * list(inner, j => c[1][r * sa + j] * c[2][k * sb + j]).reduce((s, x) => s + x, 0) + beta * old : old; }) };
    },
    good: gemmGood,
    bad: [
      { why: 'multiplies by B instead of its transpose', code: swap(gemmGood, 'b[col * params.stride_b + k]', 'b[k * params.stride_b + col]') },
      { why: 'writes into the space after each row', code: swap(gemmGood, 'if (row >= params.rows || col >= params.cols) { return; }', '') },
      { why: 'adds the old C without beta', code: swap(gemmGood, 'params.beta * c[at]', 'c[at]') },
    ],
  },
  {
    name: 'block_peak',
    spec: 'Find the loudest sample in each block of 128 samples. Block b covers `samples[128 * b]` to `samples[128 * b + 127]`, but only the first `count` samples exist, so the last block may be shorter. Loudest means the greatest absolute value. If several samples of a block share it, the one with the lowest index wins, whatever its sign. Write to `peaks[b]` the sample itself with its sign, and its index in the whole of `samples`. Use `@workgroup_size(128)`. ceil(count / 128) × 1 × 1 workgroups are started, one for each block, and its invocations must share the search through workgroup memory.',
    interface: peak,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'write', type: ['f32', 'u32'] }],
    cases: rand => [[1, 9], [127, 9], [128, 1000], [129, 5], [700, 7], [515, 1]].map(([n, levels]) => ({ 0: [n], 1: list(n, () => (Math.floor(rand() * (2 * levels + 1)) - levels) / 4), 2: list(up(n, 128) * 2, i => i % 2 ? 99999 : -77) })),
    groups: c => [up(c[0][0], 128), 1, 1],
    js: c => ({ 2: list(up(c[0][0], 128), b => { const part = c[1].slice(b * 128, b * 128 + 128), most = Math.max(...part.map(Math.abs)), at = part.findIndex(x => Math.abs(x) === most); return [part[at], b * 128 + at]; }).flat() }),
    good: peakGood,
    bad: [
      { why: 'leaves ties to the order of the reduction', code: swap(peakGood, ' || (size[other] == size[me] && place[other] < place[me])', '') },
      { why: 'loses the sign', code: swap(peakGood, 'Peak(samples[place[0]], place[0])', 'Peak(size[0], place[0])') },
      { why: 'gives the index inside the block', code: swap(peakGood, 'Peak(samples[place[0]], place[0])', 'Peak(samples[place[0]], place[0] % 128u)') },
    ],
  },
  {
    name: 'median_3x3_rgba8',
    spec: 'Remove speckles from an image with a 3 × 3 median filter. `source` holds `width` × `height` pixels row by row, one to an element: red in the lowest byte, then green, blue and alpha. For each pixel, and for red, green and blue separately, write the median (the fifth smallest) of the nine values in the 3 × 3 square around it. A neighbour that lies outside the image takes the value of the nearest pixel inside. Alpha is not filtered: copy it from the pixel itself. Write `result` in the same format. Use `@workgroup_size(8, 8)`. ceil(width / 8) × ceil(height / 8) × 1 workgroups are started.',
    interface: median,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'u32' }, { binding: 2, kind: 'write', type: 'u32' }],
    cases: rand => [[1, 1], [2, 9], [8, 8], [19, 5], [21, 17]].map(([w, h]) => ({ 0: [w, h], 1: list(w * h, () => rgba(rand)), 2: list(w * h, () => 0x01020304) })),
    groups: c => [up(c[0][0], 8), up(c[0][1], 8), 1],
    js: c => {
      const [w, h] = c[0], inside = (v, n) => Math.min(n - 1, Math.max(0, v)), byte = (x, y, k) => Math.floor(c[1][inside(y, h) * w + inside(x, w)] / 256 ** k) % 256;
      return { 2: list(w * h, i => { const x = i % w, y = Math.floor(i / w); return [0, 1, 2].reduce((s, k) => s + list(9, n => byte(x + n % 3 - 1, y + Math.floor(n / 3) - 1, k)).sort((p, q) => p - q)[4] * 256 ** k, byte(x, y, 3) * 2 ** 24); }) };
    },
    good: medianGood,
    bad: [
      { why: 'takes neighbours outside the image as black', code: swap(medianGood, 'let p = source[at.y * size.width + at.x];', 'let p = select(0u, source[at.y * size.width + at.x], all(want == vec2<i32>(at)));') },
      { why: 'stops sorting one pass before the middle', code: swap(medianGood, 'done < 5', 'done < 4') },
      { why: 'makes every pixel opaque', code: swap(medianGood, '(source[here] & 0xff000000u)', '0xff000000u') },
    ],
  },
  {
    name: 'biquad_channels',
    spec: 'Run a second-order recursive filter over interleaved audio. Frame t of channel c is `audio[t * channels + c]`, and `filtered` has the same layout. Each channel has its own coefficients, and for t = 0 to `frames` − 1: y[t] = b0·x[t] + b1·x[t−1] + b2·x[t−2] − a1·y[t−1] − a2·y[t−2], where x is the input and y the output of that channel. At the start `history[c]` holds the values from before frame 0: x1 = x[−1], x2 = x[−2], y1 = y[−1], y2 = y[−2]. At the end it must hold the same four values as the next call will need them, for which the last frame of this call is frame −1. `frames` can be 1. Use `@workgroup_size(4)`. ceil(channels / 4) × 1 × 1 workgroups are started.',
    interface: biquad,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'read', type: 'f32' }, { binding: 3, kind: 'write', type: 'f32' }, { binding: 4, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 1], [2, 2], [5, 100], [4, 37], [9, 300]].map(([ch, n]) => ({
      0: [ch, n], 1: list(ch, () => { const r = 0.2 + rand() * 0.65, turn = rand() * 3; return [0.3 + rand(), rand() - 0.5, rand() - 0.5, -2 * r * Math.cos(turn), r * r]; }).flat(),
      2: list(ch * n, () => rand() * 2 - 1), 3: list(ch * 4, () => rand() * 2 - 1), 4: list(ch * n, () => 50),
    })),
    groups: c => [up(c[0][0], 4), 1, 1],
    tol: 1e-3,
    js: c => {
      const [channels, frames] = c[0], out = [], after = [];
      for (let ch = 0; ch < channels; ch++) {
        const [b0, b1, b2, a1, a2] = c[1].slice(ch * 5), old = c[3].slice(ch * 4), x = { '-1': old[0], '-2': old[1] }, y = { '-1': old[2], '-2': old[3] };
        for (let t = 0; t < frames; t++) { x[t] = c[2][t * channels + ch]; y[t] = b0 * x[t] + b1 * x[t - 1] + b2 * x[t - 2] - a1 * y[t - 1] - a2 * y[t - 2]; out[t * channels + ch] = y[t]; }
        after.push(x[frames - 1], x[frames - 2], y[frames - 1], y[frames - 2]);
      }
      return { 3: after, 4: out };
    },
    good: biquadGood,
    bad: [
      { why: 'adds the feedback terms', code: swap(biquadGood, '- k.a1 * h.y1 - k.a2 * h.y2', '+ k.a1 * h.y1 + k.a2 * h.y2') },
      { why: 'never moves y1 on to y2', code: swap(biquadGood, 'y, h.y1);', 'y, h.y2);') },
      { why: 'does not save the history', code: swap(biquadGood, 'history[channel] = h;', '') },
    ],
  },
  {
    name: 'affine_warp',
    spec: 'Warp a grey image. Pixel (i, j) of an image is column i of row j, stored at j · width + i, and its centre lies at (i + 0.5, j + 0.5). `in_size` and `out_size` are (width, height). For the output pixel with centre (x, y), the point to look up in the source, in the same kind of coordinates, is (dot(`row_x`, (x, y, 1)), dot(`row_y`, (x, y, 1))). Interpolate bilinearly between the four source pixels whose centres surround that point. Each of the four that lies outside the source counts with the value `fill`, so the picture fades into `fill` across its border. Write every output pixel to `warped`. Use `@workgroup_size(8, 8)`. ceil(out width / 8) × ceil(out height / 8) × 1 workgroups are started.',
    interface: warp,
    buffers: [{ binding: 0, kind: 'uniform', type: ['u32', 'u32', 'u32', 'u32', 'f32', 'f32', 'f32', 'f32', 'f32', 'f32', 'f32', 'u32'] }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 1, 3, 3, 0.4, 0, 0.1, 0, 0.5, -0.2], [7, 5, 7, 5, 1, 0, 0, 0, 1, 0], [12, 20, 17, 9, 0.8, -0.5, 2.3, 0.4, 0.9, 1.7], [16, 9, 30, 11, -0.6, 0.1, 15.2, 0.05, 1.3, -2.1], [9, 9, 8, 21, 0.2, 0.3, 1, -0.7, 0.25, 6]].map(([iw, ih, ow, oh, ...m]) => ({
      0: [iw, ih, ow, oh, ...m.slice(0, 3), 2 + rand(), ...m.slice(3), 0], 1: list(iw * ih, () => rand()), 2: list(ow * oh, () => -9),
    })),
    groups: c => [up(c[0][2], 8), up(c[0][3], 8), 1],
    tol: 1e-3,
    js: c => {
      const [iw, ih, ow, oh, xx, xy, x1, fill, yx, yy, y1] = c[0], at = (i, j) => i < 0 || j < 0 || i >= iw || j >= ih ? fill : c[1][j * iw + i];
      return { 2: list(ow * oh, n => {
        const x = n % ow + 0.5, y = Math.floor(n / ow) + 0.5, u = xx * x + xy * y + x1, v = yx * x + yy * y + y1; let sum = 0;
        for (let j = Math.floor(v - 0.5); j <= Math.floor(v - 0.5) + 1; j++) for (let i = Math.floor(u - 0.5); i <= Math.floor(u - 0.5) + 1; i++) sum += at(i, j) * (1 - Math.abs(u - i - 0.5)) * (1 - Math.abs(v - j - 0.5));
        return sum;
      }) };
    },
    good: warpGood,
    bad: [
      { why: 'forgets that source pixels have their centres at a half', code: swap(warpGood, 'dot(params.row_y, centre)) - 0.5;', 'dot(params.row_y, centre));') },
      { why: 'repeats the edge instead of using fill', code: swap(warpGood, 'if (any(at < vec2<i32>(0)) || any(at >= size)) { return params.fill; }\n  return source[at.y * size.x + at.x];', 'let near = clamp(at, vec2<i32>(0), size - 1);\n  return source[near.y * size.x + near.x];') },
      { why: 'swaps the two interpolation weights', code: swap(warpGood, 'let part = p - corner;', 'let part = (p - corner).yx;') },
    ],
  },
  {
    name: 'halve_rgba8_alpha',
    spec: 'Make the next smaller level of an image with transparency. A pixel is one u32: red in the lowest byte, then green, blue, alpha. `source` has `width` × `height` pixels row by row, and `smaller` has ceil(width / 2) × ceil(height / 2) in the same order. Output pixel (x, y) covers the source pixels (2x, 2y), (2x + 1, 2y), (2x, 2y + 1) and (2x + 1, 2y + 1), or only those of them that exist when a side is odd. Its alpha is the mean of their alphas. Each colour is the mean of their colours weighted by alpha: Σ(colour · alpha) / Σ alpha. If Σ alpha is 0, write 0 for the whole pixel. Round each result exactly to the nearest whole number, halves up. Use `@workgroup_size(8, 8)`. ceil(output width / 8) × ceil(output height / 8) × 1 workgroups are started.',
    interface: mip,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'u32' }, { binding: 2, kind: 'write', type: 'u32' }],
    cases: rand => [[1, 1], [2, 2], [5, 7], [16, 16], [33, 18], [6, 1]].map(([w, h], n) => ({
      0: [w, h], 1: list(w * h, () => { const p = rgba(rand) % 2 ** 24, a = n % 2 ? Math.floor(rand() * 3) : Math.floor(rand() * 256); return a * 2 ** 24 + p; }), 2: list(up(w, 2) * up(h, 2), () => 0x0a0b0c0d),
    })),
    groups: c => [up(up(c[0][0], 2), 8), up(up(c[0][1], 2), 8), 1],
    js: c => {
      const [w, h] = c[0], ow = up(w, 2), nearest = (p, q) => Math.floor((2 * p + q) / (2 * q));
      return { 2: list(ow * up(h, 2), i => {
        const x = i % ow * 2, y = Math.floor(i / ow) * 2, some = [[x, y], [x + 1, y], [x, y + 1], [x + 1, y + 1]].filter(p => p[0] < w && p[1] < h).map(p => c[1][p[1] * w + p[0]]).map(p => list(4, k => Math.floor(p / 256 ** k) % 256));
        const all = some.reduce((s, p) => s + p[3], 0); if (!all) return 0;
        return [0, 1, 2].reduce((s, k) => s + nearest(some.reduce((t, p) => t + p[k] * p[3], 0), all) * 256 ** k, nearest(all, some.length) * 2 ** 24);
      }) };
    },
    good: mipGood,
    bad: [
      { why: 'averages colours without alpha', code: swap(swap(mipGood, 'colour += a * vec3', 'colour += vec3'), '(2u * colour + alpha) / (2u * alpha)', '(2u * colour + present) / (2u * present)') },
      { why: 'counts missing pixels at an odd edge', code: swap(mipGood, '(2u * alpha + present) / (2u * present)', '(alpha + 2u) / 4u') },
      { why: 'cuts off instead of rounding', code: swap(mipGood, '(2u * colour + alpha) / (2u * alpha)', 'colour / alpha') },
    ],
  },
  {
    name: 'q4_block_matvec',
    spec: 'Multiply a compressed matrix by a vector: y = W · x. W has `rows` rows and `cols` columns. Each row is cut into ceil(cols / 32) blocks of 32 columns, and the blocks lie row after row in `blocks`. A block holds one `scale` and 32 codes of 4 bits, 8 to a word: the first column of the block sits in the lowest 4 bits of `codes[0]`, the ninth in the lowest 4 bits of `codes[1]`. A code q from 0 to 15 stands for the weight `scale` · (q − 8). If `cols` is no multiple of 32, the last block of each row has unused codes with arbitrary contents, which must not count. Use `@workgroup_size(64)`. ceil(rows / 64) × 1 × 1 workgroups are started.',
    interface: q4,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: ['f32', 'u32', 'u32', 'u32', 'u32'] }, { binding: 2, kind: 'read', type: 'f32' }, { binding: 3, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 1], [3, 32], [64, 40], [65, 95], [130, 161]].map(([r, n]) => ({
      0: [r, n], 1: list(r * up(n, 32), () => [0.01 + rand() * 0.2, ...list(4, () => Math.floor(rand() * 2 ** 32))]).flat(), 2: list(n, () => 0.25 + rand()), 3: list(r, () => 1e4),
    })),
    groups: c => [up(c[0][0], 64), 1, 1],
    tol: 1e-3,
    js: c => {
      const [rows, cols] = c[0], wide = up(cols, 32);
      return { 3: list(rows, r => c[2].reduce((s, v, k) => { const block = c[1].slice((r * wide + Math.floor(k / 32)) * 5).slice(0, 5), n = k % 32, q = Math.floor(block[1 + Math.floor(n / 8)] / 16 ** (n % 8)) % 16; return s + block[0] * (q - 8) * v; }, 0)) };
    },
    good: q4Good,
    bad: [
      { why: 'takes the highest 4 bits first', code: swap(q4Good, '(4u * (n % 8u))', '(28u - 4u * (n % 8u))') },
      { why: 'counts the unused codes', code: swap(q4Good, 'if (col >= params.cols) { break; }', '') },
      { why: 'reads the codes as two\'s complement', code: swap(q4Good, '(f32(code) - 8.0)', 'f32(i32(code << 28u) >> 28u)') },
    ],
  },
  {
    name: 'weighted_line_fit',
    spec: 'Fit a straight line to every row by weighted least squares. A row has `width` samples: sample i lies at position i, counted from 0, and has the value `values[row * width + i]` and the weight `weights[row * width + i]`, which is 0 or more. Find the `intercept` (the height of the line at position 0) and the `slope` that make Σ weight · (value − line)² smallest. `mean_square` is that smallest sum divided by the sum of the weights. If only one weight of a row is above 0, the slope is 0 and the line goes through that sample. If none is, write 0 for all three. Use `@workgroup_size(16)`. ceil(rows / 16) × 1 × 1 workgroups are started.',
    interface: line,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'read', type: 'f32' }, { binding: 3, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 1], [16, 2], [17, 20], [5, 130], [35, 9]].map(([r, n]) => ({
      0: [r, n], 1: list(r, () => { const a = rand() * 6 - 3, b = rand() - 0.5; return list(n, i => a + b * i + rand() - 0.5); }).flat(),
      2: list(r, row => { const only = Math.floor(rand() * n); return list(n, i => row % 5 === 3 ? 0 : row % 5 === 4 ? (i === only ? 2 : 0) : [0, 0.5, 1, 2][Math.floor(rand() * 4)]); }).flat(), 3: list(r * 3, () => 1234),
    })),
    groups: c => [up(c[0][0], 16), 1, 1],
    tol: 1e-3,
    js: c => {
      const [rows, n] = c[0];
      return { 3: list(rows, r => {
        const used = list(n, i => ({ i, v: c[1][r * n + i], w: c[2][r * n + i] })).filter(p => p.w > 0), sum = f => used.reduce((s, p) => s + p.w * f(p), 0);
        if (!used.length) return [0, 0, 0];
        if (used.length === 1) return [used[0].v, 0, 0];
        const s0 = sum(() => 1), s1 = sum(p => p.i), s2 = sum(p => p.i * p.i), t0 = sum(p => p.v), t1 = sum(p => p.v * p.i), det = s0 * s2 - s1 * s1, a = (t0 * s2 - t1 * s1) / det, b = (s0 * t1 - s1 * t0) / det;
        return [a, b, sum(p => (p.v - a - b * p.i) ** 2) / s0];
      }).flat() };
    },
    good: lineGood,
    bad: [
      { why: 'forgets the weights in the mean square', code: swap(lineGood, 'square += weights[start + i] * miss * miss;', 'square += miss * miss;') },
      { why: 'divides by zero where no sample counts', code: swap(lineGood, 'if (used == 0u) { fits[g.x] = Fit(0.0, 0.0, 0.0); return; }', '') },
      { why: 'gives the height at the mean position as the intercept', code: swap(lineGood, 'let intercept = mean.y - slope * mean.x;', 'let intercept = mean.y;') },
    ],
  },
  {
    name: 'masked_softmax_rows',
    spec: 'Turn each row of scores into shares that add up to 1. Row r begins at element r · cols of both `scores` and `shares`. In `mask` every row has ceil(cols / 32) words of its own, and column c is bit c % 32 (bit 0 is the lowest) of word c / 32 of its row. Further bits mean nothing. Columns whose bit is 1 take part. The share of such a column is exp(score / temperature), with a temperature above 0, divided by the sum of that expression over all columns of the row that take part. The other columns get 0, and so does a whole row in which none takes part. Scores lie between −500 and 500, and the shares must still come out right. Use `@workgroup_size(64)`. `rows` × 1 × 1 workgroups are started, one for each row, and its invocations must share the work through workgroup memory.',
    interface: softmax,
    buffers: [{ binding: 0, kind: 'uniform', type: ['u32', 'u32', 'f32'] }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'read', type: 'u32' }, { binding: 3, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 1, 1], [4, 31, 1], [5, 64, 60], [3, 65, 200], [6, 200, 450]].map(([r, n, spread]) => {
      const mask = list(r * up(n, 32), i => Math.floor(rand() * 2 ** 32)); if (r === 1) mask[0] = 1; if (r > 3) mask.fill(0, up(n, 32), 2 * up(n, 32));
      const on = i => Math.floor(mask[Math.floor(i / n) * up(n, 32) + Math.floor(i % n / 32)] / 2 ** (i % n % 32)) % 2;
      return { 0: [r, n, 0.75 + rand()], 1: list(r * n, i => on(i) ? (i % 3 ? spread : spread * (rand() * 2 - 1)) - rand() * 4 : 500 - rand()), 2: mask, 3: list(r * n, () => 7) };
    }),
    groups: c => [c[0][0], 1, 1],
    tol: 1e-3,
    js: c => {
      const [rows, cols, t] = c[0], words = up(cols, 32);
      return { 3: list(rows, r => {
        const on = list(cols, k => (c[2][r * words + (k >> 5)] >>> (k & 31)) & 1), row = c[1].slice(r * cols, r * cols + cols).map(s => s / t), most = Math.max(...row.filter((_, k) => on[k])), e = row.map((s, k) => on[k] ? Math.exp(s - most) : 0), sum = e.reduce((s, v) => s + v, 0);
        return e.map(v => sum ? v / sum : 0);
      }).flat() };
    },
    good: softmaxGood,
    bad: [
      { why: 'overflows because it does not subtract the largest score', code: softmaxGood.replaceAll(' - top)', ')') },
      { why: 'lets masked columns set the largest score', code: swap(softmaxGood, 'if (kept(row, c)) { best = max(best, scores[start + c] / params.temperature); }', 'best = max(best, scores[start + c] / params.temperature);') },
      { why: 'rounds the words of a mask row down', code: swap(softmaxGood, 'let words = (params.cols + 31u) / 32u;', 'let words = max(params.cols / 32u, 1u);') },
    ],
  },
  {
    name: 'opening_rows',
    spec: 'Remove narrow bright spots from every row of a grey image by a morphological opening. The window of a pixel at column x is the columns x − radius to x + radius of its own row, both ends included, cut off at the ends of the row. First replace each pixel by the smallest value in its window (erosion). Then replace each pixel of that eroded row by the largest eroded value in its window. Write the outcome to `opened`. Pixel (x, y) is element y · width + x in both images. `width` is at most 512, `radius` may be 0 and may be larger than the row. Use `@workgroup_size(64)`. `height` × 1 × 1 workgroups are started, one for each row, and the eroded row must be kept in workgroup memory.',
    interface: opening,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 1, 3], [64, 2, 1], [65, 3, 4], [10, 5, 12], [300, 3, 7], [512, 1, 0], [512, 2, 20]].map(([w, h, r]) => ({ 0: [w, h, r], 1: list(w * h, () => rand() * 10 - 5), 2: list(w * h, () => 100) })),
    groups: c => [c[0][1], 1, 1],
    js: c => {
      const [w, h, r] = c[0], pass = (row, pick) => row.map((_, x) => pick(...row.slice(Math.max(0, x - r), x + r + 1)));
      return { 2: list(h, y => pass(pass(c[1].slice(y * w, y * w + w), Math.min), Math.max)).flat() };
    },
    good: openingGood,
    bad: [
      { why: 'closes instead of opening', code: openingWith('max', 'min') },
      { why: 'leaves out the right end of the window in the second pass', code: swap(openingGood, 'n <= right; n++) { m = max', 'n < right; n++) { m = max') },
      { why: 'lets the left end wrap below zero', code: openingGood.replaceAll('x - min(x, params.radius)', 'x - params.radius') },
    ],
  },
  {
    name: 'grouped_conv2d',
    spec: 'Compute one 2D convolution layer. `input` and `output` are indexed [channel][y][x], and `weights` [output channel][d][ky][kx] with d from 0 to in_channels / groups − 1. The last index runs fastest. Output channels and input channels are both cut into `groups` equal runs of neighbouring channels, and an output channel only sees the input channels of the run with the same number, d counting from the first of them. output[o][y][x] is `bias[o]` plus the sum over d, ky and kx of the weight times the input at row y · stride + ky · dilation − padding and column x · stride + kx · dilation − padding. The kernel is not flipped. Positions outside the input count as 0. Kernels are square, and `kernel` is the side. Use `@workgroup_size(4, 4)`. ceil(out_width / 4) × ceil(out_height / 4) × out_channels workgroups are started.',
    interface: conv,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'read', type: 'f32' }, { binding: 3, kind: 'read', type: 'f32' }, { binding: 4, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 1, 1, 1, 1, 1, 0, 1, 1], [9, 7, 2, 3, 3, 1, 1, 1, 1], [12, 10, 4, 6, 3, 2, 2, 2, 2], [11, 14, 4, 4, 2, 3, 1, 3, 4], [8, 8, 6, 3, 5, 1, 2, 1, 3]].map(([w, h, ic, oc, k, s, p, d, gr]) => {
      const side = n => Math.floor((n + 2 * p - d * (k - 1) - 1) / s) + 1, ow = side(w), oh = side(h), some = n => list(n, () => rand() * 2 - 0.6);
      return { 0: [w, h, ic, ow, oh, oc, k, s, p, d, gr], 1: some(w * h * ic), 2: some(oc * ic / gr * k * k), 3: some(oc), 4: list(ow * oh * oc, () => 500) };
    }),
    groups: c => [up(c[0][3], 4), up(c[0][4], 4), c[0][5]],
    js: c => {
      const [w, h, ic, ow, oh, oc, k, s, p, d, gr] = c[0], deep = ic / gr, run = oc / gr, out = [];
      const pixel = (ch, y, x) => y < 0 || x < 0 || y >= h || x >= w ? 0 : c[1][ch * w * h + y * w + x];
      for (let o = 0; o < oc; o++) for (let y = 0; y < oh; y++) for (let x = 0; x < ow; x++) {
        let sum = c[3][o];
        for (let n = 0; n < deep * k * k; n++) { const kx = n % k, ky = Math.floor(n / k) % k, q = Math.floor(n / (k * k)); sum += c[2][o * deep * k * k + n] * pixel(Math.floor(o / run) * deep + q, y * s + ky * d - p, x * s + kx * d - p); }
        out.push(sum);
      }
      return { 4: out };
    },
    good: convGood,
    bad: [
      { why: 'reads the first group of input channels for every output', code: swap(convGood, '((first + c) * params.in_height', '(c * params.in_height') },
      { why: 'ignores the dilation', code: swap(convGood, 'vec2<i32>(vec2<u32>(kx, ky) * params.dilation)', 'vec2<i32>(vec2<u32>(kx, ky))') },
      { why: 'repeats the edge instead of counting 0 outside', code: swap(swap(convGood, 'if (any(at < vec2<i32>(0)) || any(at >= size)) { continue; }', ''), 'let at = corner + vec2<i32>(vec2<u32>(kx, ky) * params.dilation);', 'let at = clamp(corner + vec2<i32>(vec2<u32>(kx, ky) * params.dilation), vec2<i32>(0), size - 1);') },
    ],
  },
  {
    name: 'tile_area_sums',
    spec: 'Build a summed-area table for each 16 × 16 tile of an image. `levels` holds one byte for each pixel, four to a word, lowest byte first. Every image row begins with a new word, so a row takes ceil(width / 4) words, and its last word may have unused bytes with arbitrary contents. Tiles start at the pixel (0, 0). Those at the right and lower edge may be cut short. Element y · width + x of `sums` gets the sum of all pixels of the same tile whose column is at most x and whose row is at most y, the pixel (x, y) included. Use `@workgroup_size(16, 16)`. ceil(width / 16) × ceil(height / 16) × 1 workgroups are started, one for each tile. Each must build its table in workgroup memory.',
    interface: area,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'u32' }, { binding: 2, kind: 'write', type: 'u32' }],
    cases: rand => [[1, 1], [16, 16], [17, 15], [35, 40], [50, 7]].map(([w, h]) => ({ 0: [w, h], 1: list(up(w, 4) * h, () => Math.floor(rand() * 2 ** 32)), 2: list(w * h, () => 4e9) })),
    groups: c => [up(c[0][0], 16), up(c[0][1], 16), 1],
    js: c => {
      const [w, h] = c[0], level = (x, y) => Math.floor(c[1][y * up(w, 4) + Math.floor(x / 4)] / 256 ** (x % 4)) % 256;
      return { 2: list(w * h, i => { const x = i % w, y = Math.floor(i / w); let sum = 0; for (let v = y - y % 16; v <= y; v++) for (let u = x - x % 16; u <= x; u++) sum += level(u, v); return sum; }) };
    },
    good: areaGood,
    bad: [
      { why: 'adds along the rows only', code: swap(areaGood, 'tile[y][l.x] += tile[y - 1u][l.x];', '') },
      { why: 'takes the highest byte first', code: swap(areaGood, '(8u * (g.x % 4u))', '(24u - 8u * (g.x % 4u))') },
      { why: 'lets image rows follow each other without filling up the word', code: swap(areaGood, 'let word = levels[g.y * ((size.width + 3u) / 4u) + g.x / 4u];\n    level = (word >> (8u * (g.x % 4u))) & 255u;', 'let i = g.y * size.width + g.x;\n    level = (levels[i / 4u] >> (8u * (i % 4u))) & 255u;') },
    ],
  },
  {
    name: 'symmetric_sparse_matvec',
    spec: 'Add a sparse symmetric matrix times a vector to another vector: y = y + A · x. A is given by the first `count` elements of `entries`, in no particular order; any further elements are to be ignored. An entry with `row` and `col` different stands for two elements of A, (row, col) and (col, row), both with its `value`. An entry with `row` equal to `col` stands for one element. Where several entries name the same element, their values add up, so an entry (2, 5) and another (5, 2) both add to both elements. `y` holds the bit patterns of f32 numbers, both before and after. Many entries may belong to one row, and no contribution may get lost. Use `@workgroup_size(64)`. ceil(count / 64) × 1 × 1 workgroups are started.',
    interface: symmetric,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: ['u32', 'u32', 'f32'] }, { binding: 2, kind: 'read', type: 'f32' }, { binding: 3, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 1], [64, 5], [65, 40], [300, 12], [257, 300]].map(([n, size]) => ({
      0: [n], 1: list(n + 3, i => { const r = Math.floor(rand() * size); return [r, i % 4 ? Math.floor(rand() * size) : r, rand() + 0.1]; }).flat(), 2: list(size, () => rand() + 0.1), 3: list(size, () => rand() * 4 - 2),
    })),
    groups: c => [up(c[0][0], 64), 1, 1],
    tol: 1e-3,
    js: c => {
      const y = [...c[3]];
      for (let i = 0; i < c[0][0]; i++) { const [row, col, value] = c[1].slice(3 * i, 3 * i + 3); y[row] += value * c[2][col]; if (row !== col) y[col] += value * c[2][row]; }
      return { 3: y };
    },
    good: symmetricGood,
    bad: [
      { why: 'counts the diagonal twice', code: swap(symmetricGood, 'if (e.row != e.col) { add', 'if (true) { add') },
      { why: 'adds the bit patterns as whole numbers', code: swap(symmetricGood, symmetricGood.slice(symmetricGood.indexOf('  var old'), symmetricGood.indexOf('}\n\n@compute')), '  atomicAdd(&y[row], bitcast<u32>(amount));\n') },
      { why: 'uses the stored half of the matrix only', code: swap(symmetricGood, 'if (e.row != e.col) { add(e.col, e.value * x[e.row]); }', '') },
    ],
  },
  {
    name: 'kmeans_tally',
    spec: 'Do the first half of a k-means step. For each of the first `points` elements of `points`, find the nearest of the `centroids` centroids by straight-line distance. If several are equally near, take the one with the lowest index. Add the coordinates of the point to `x` and `y` of `tallies[k]`, where k is that centroid, and add 1 to its `members`. The tallies may already hold sums from another batch, which must stay in. `labels[i]` holds the centroid that point i had before. Add to `moved` the number of points whose centroid is now another one, and store the new centroid in `labels[i]`. Coordinates lie between −10000 and 10000. Use `@workgroup_size(32)`. ceil(points / 32) × 1 × 1 workgroups are started.',
    interface: kmeans,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'i32' }, { binding: 2, kind: 'read', type: 'i32' }, { binding: 3, kind: 'write', type: 'u32' }, { binding: 4, kind: 'write', type: ['i32', 'i32', 'u32'] }, { binding: 5, kind: 'write', type: 'u32' }],
    cases: rand => [[1, 1, 5], [32, 4, 3], [33, 7, 10000], [500, 12, 8], [777, 5, 1000]].map(([n, k, far]) => {
      const spot = () => Math.floor(rand() * (2 * far + 1)) - far;
      return { 0: [n, k], 1: list(n * 2, spot), 2: list(k * 2, spot), 3: list(n, () => Math.floor(rand() * (k + 1))), 4: list(k * 3, i => i % 3 === 2 ? Math.floor(rand() * 50) : spot()), 5: [1 + Math.floor(rand() * 9)] };
    }),
    groups: c => [up(c[0][0], 32), 1, 1],
    js: c => {
      const labels = [...c[3]], tallies = [...c[4]]; let moved = c[5][0];
      for (let i = 0; i < c[0][0]; i++) {
        const [x, y] = c[1].slice(2 * i), far = list(c[0][1], k => Math.hypot(x - c[2][2 * k], y - c[2][2 * k + 1]) ** 2).map(Math.round), k = far.indexOf(Math.min(...far));
        tallies[3 * k] += x; tallies[3 * k + 1] += y; tallies[3 * k + 2]++; if (labels[i] !== k) moved++; labels[i] = k;
      }
      return { 3: labels, 4: tallies, 5: [moved] };
    },
    good: kmeansGood,
    bad: [
      { why: 'gives a tie to the last centroid', code: swap(kmeansGood, 'far < least', 'far <= least') },
      { why: 'adds up the distances along the axes', code: swap(kmeansGood, 'd.x * d.x + d.y * d.y', 'abs(d.x) + abs(d.y)') },
      { why: 'compares the label after replacing it', code: swap(kmeansGood, 'if (labels[g.x] != label) { atomicAdd(&moved, 1u); }\n  labels[g.x] = label;', 'labels[g.x] = label;\n  if (labels[g.x] != label) { atomicAdd(&moved, 1u); }') },
    ],
  },
  {
    name: 'top_k_per_row',
    spec: 'Find the `k` highest scores in each row of a table. Row r is `scores[r * cols]` to `scores[r * cols + cols - 1]`. Write the columns of the winners (counted from 0 in the row) to `columns[r * k]` and the following elements, and their scores to the same places in `values`. The highest score comes first. Among equal scores the lower column comes first, and it also wins when only one of them still fits. If a row has fewer than `k` columns, fill the remaining places with 0xffffffff in `columns` and 0 in `values`. `k` is from 1 to 16. Scores may be negative. Use `@workgroup_size(8)`. ceil(rows / 8) × 1 × 1 workgroups are started.',
    interface: best,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'write', type: 'u32' }, { binding: 3, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 1, 1], [8, 3, 5], [9, 40, 16], [20, 100, 4], [3, 500, 7]].map(([r, n, k]) => ({
      0: [r, n, k], 1: list(r * n, () => r === 20 ? rand() * 8 - 9 : Math.floor(rand() * 12) - 14), 2: list(r * k, () => 123456), 3: list(r * k, () => 99) })),
    groups: c => [up(c[0][0], 8), 1, 1],
    js: c => {
      const [rows, cols, k] = c[0], won = list(rows, r => { const all = list(cols, i => [i, c[1][r * cols + i]]).sort((p, q) => q[1] - p[1] || p[0] - q[0]); return list(k, j => all[j] ?? [0xffffffff, 0]); }).flat();
      return { 2: won.map(p => p[0]), 3: won.map(p => p[1]) };
    },
    good: bestGood,
    bad: [
      { why: 'puts the higher column first among equals', code: swap(bestGood, 'score > val[at - 1u]', 'score >= val[at - 1u]') },
      { why: 'fills missing places with column 0', code: swap(bestGood, 'select(0xffffffffu, col[j], j < held)', 'col[j]') },
      { why: 'overwrites a score instead of moving it down', code: swap(bestGood, '        val[at] = val[at - 1u];\n        col[at] = col[at - 1u];\n', '') },
    ],
  },
  {
    name: 'rational_resample',
    spec: 'Change the rate of a signal by the ratio expand / keep. Think of a long signal u in which each sample of `source` is followed by `expand` − 1 zeros: u[n · expand] = source[n] for n from 0 to `in_count` − 1, and u is 0 everywhere else, also before its start and after its end. Filter it with `response`, which has `taps` coefficients, and keep only each `keep`-th value: resampled[m] = Σ response[k] · u[m · keep + delay − k], summed over k from 0 to taps − 1, for m from 0 to `out_count` − 1. An output may lie so far out that nothing reaches it; then it is 0. Use `@workgroup_size(32)`. ceil(out_count / 32) × 1 × 1 workgroups are started.',
    interface: poly,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'read', type: 'f32' }, { binding: 3, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 1, 1, 1, 0, 1], [50, 12, 3, 2, 5, 80], [100, 31, 2, 5, 15, 33], [40, 7, 4, 1, 0, 170], [90, 64, 7, 9, 31, 64]].map(p => ({ 0: p, 1: list(p[0], () => rand() * 2 - 0.8), 2: list(p[1], () => rand() * 2 - 0.8), 3: list(p[5], () => 40) })),
    groups: c => [up(c[0][5], 32), 1, 1],
    js: c => {
      const [n, taps, expand, keep, delay, out] = c[0], u = new Map(c[1].slice(0, n).map((x, i) => [i * expand, x]));
      return { 3: list(out, m => c[2].slice(0, taps).reduce((s, h, k) => s + h * (u.get(m * keep + delay - k) ?? 0), 0)) };
    },
    good: polyGood,
    bad: [
      { why: 'holds each sample instead of putting zeros between', code: swap(swap(polyGood, 'var k = at % params.expand;', 'var k = 0u;'), 'k += params.expand', 'k++') },
      { why: 'runs through the coefficients backwards', code: swap(polyGood, 'response[k]', 'response[params.taps - 1u - k]') },
      { why: 'repeats the last sample past the end', code: swap(polyGood, 'if (n < params.in_count) { sum += response[k] * source[n]; }', 'sum += response[k] * source[min(n, params.in_count - 1u)];') },
    ],
  },
  {
    name: 'fft_rows',
    spec: 'Transform each row of complex numbers (x real, y imaginary) in place by a discrete Fourier transform. A row has `size` numbers, a power of two from 2 to 256, and row r begins at `signal[r * size]`. With `inverse` = 0 the result is X[k] = Σ x[j] · exp(−2πi · j · k / size), summed over j from 0 to size − 1, without any scaling. With `inverse` = 1 the sign in the exponent is plus and the sum is divided by `size`, so that the inverse undoes the forward transform. The results stand in natural order, k = 0 first. Use `@workgroup_size(64)`. `rows` × 1 × 1 workgroups are started, one for each row. Each should use a fast Fourier transform in workgroup memory, with about size · log2(size) operations for a row.',
    interface: fft,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'write', type: 'f32' }],
    cases: rand => [[2, 1, 0], [8, 3, 1], [64, 2, 0], [128, 2, 1], [256, 3, 0], [256, 1, 1]].map(p => ({ 0: p, 1: list(p[0] * p[1] * 2, () => rand() * 2 - 0.9) })),
    groups: c => [c[0][1], 1, 1],
    tol: 2e-3,
    js: c => {
      const [n, rows, inverse] = c[0], out = [];
      for (let r = 0; r < rows; r++) for (let k = 0; k < n; k++) {
        let re = 0, im = 0;
        for (let j = 0; j < n; j++) { const t = (inverse ? 2 : -2) * Math.PI * (j * k % n) / n, x = c[1][2 * (r * n + j)], y = c[1][2 * (r * n + j) + 1]; re += x * Math.cos(t) - y * Math.sin(t); im += x * Math.sin(t) + y * Math.cos(t); }
        out.push(inverse ? re / n : re, inverse ? im / n : im);
      }
      return { 1: out };
    },
    good: fftGood,
    bad: [
      { why: 'leaves the inverse unscaled', code: swap(fftGood, 'line[i] * scale', 'line[i]') },
      { why: 'takes the input in natural order', code: swap(fftGood, 'line[reverseBits(i) >> shift]', 'line[i]') },
      { why: 'has the signs of the exponent the wrong way round', code: swap(fftGood, 'select(-3.14159265359, 3.14159265359,', 'select(3.14159265359, -3.14159265359,') },
    ],
  },
  {
    name: 'solve_spd_systems',
    spec: 'Solve many small systems A · x = b with symmetric matrices of `size` × `size`, `size` at most 16. Only the lower triangle of each A is stored, packed row by row without gaps: row i has its i + 1 elements (i, 0) to (i, i). The triangles of the `systems` matrices follow each other in `lower` without gaps, and the vectors b follow each other in `right`, the solutions x likewise in `solution`. If A is positive definite, write x, and 0 to its `status`. If not, write 0 for all of x, and to `status` the smallest k, counted from 1, for which the upper left k × k part of A is not positive definite. No case is close to the limit. Use `@workgroup_size(16)`. `systems` × 1 × 1 workgroups are started, one for each system, and its invocations must share the work.',
    interface: solve,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'read', type: 'f32' }, { binding: 3, kind: 'write', type: 'f32' }, { binding: 4, kind: 'write', type: 'u32' }],
    cases: rand => [[1, 3], [2, 5], [7, 6], [16, 4], [11, 9]].map(([n, many]) => ({
      0: [n, many],
      1: list(many, s => {
        const h = list(n, () => list(n, () => rand() * 2 - 1)), out = [];
        for (let i = 0; i < n; i++) for (let j = 0; j <= i; j++) out.push(h[i].reduce((t, x, k) => t + x * h[j][k], 0) + (i === j ? 1 : 0));
        if (s % 3 === 1) { const k = Math.floor(rand() * n); out[k * (k + 1) / 2 + k] -= 30; }
        if (s % 3 === 2 && n > 3) { out[2] -= 30; out[9] -= 40; }
        return out;
      }).flat(),
      2: list(n * many, () => rand() * 4 - 2), 3: list(n * many, () => 88), 4: list(many, () => 77),
    })),
    groups: c => [c[0][1], 1, 1],
    tol: 1e-3,
    js: c => {
      const [n, many] = c[0], xs = [], states = [];
      for (let s = 0; s < many; s++) {
        const at = (i, j) => c[1][s * n * (n + 1) / 2 + i * (i + 1) / 2 + j], L = list(n, () => []), z = []; let state = 0;
        for (let i = 0; i < n && !state; i++) for (let j = 0; j <= i; j++) {
          const rest = at(i, j) - list(j, k => L[i][k] * L[j][k]).reduce((t, x) => t + x, 0);
          if (i > j) L[i][j] = rest / L[j][j]; else if (rest <= 0) state = i + 1; else L[i][i] = Math.sqrt(rest);
        }
        const x = list(n, () => 0);
        if (!state) {
          for (let i = 0; i < n; i++) z[i] = (c[2][s * n + i] - list(i, k => L[i][k] * z[k]).reduce((t, v) => t + v, 0)) / L[i][i];
          for (let i = n - 1; i >= 0; i--) x[i] = (z[i] - list(n - 1 - i, k => L[i + 1 + k][i] * x[i + 1 + k]).reduce((t, v) => t + v, 0)) / L[i][i];
        }
        xs.push(...x); states.push(state);
      }
      return { 3: xs, 4: states };
    },
    good: solveGood,
    bad: [
      { why: 'counts the failing step from 0', code: swap(solveGood, 'failed = k + 1u;', 'failed = k;') },
      { why: 'takes the missing upper triangle as 0', code: swap(solveGood, 'm[me][c] = lower[start + i * (i + 1u) / 2u + j];', 'm[me][c] = select(0.0, lower[start + i * (i + 1u) / 2u + j], c <= me);') },
      { why: 'only eliminates downwards and never substitutes back', code: swap(solveGood, 'if (me < n && me != k)', 'if (me < n && me > k)') },
    ],
  },
  {
    name: 'ragged_running_sums',
    spec: '`numbers` holds rows of different lengths, one after another. Row r goes from element `starts[r]` up to but not including element `starts[r + 1]`, so `starts` has one element more than there are rows, and a row may be empty. Replace every number, in place, by the sum of the numbers that stand before it in its own row: the first number of each row becomes 0. Write the sum of the whole row to `totals[r]`, 0 for an empty row. Sums wrap around like i32. Numbers may stand before the first row or after the last, and those must keep their values. Rows can be several thousand long. Use `@workgroup_size(64)`. Workgroups are started as (number of rows) × 1 × 1, one for each row, and all its invocations must share the work of a long row about equally.',
    interface: ragged,
    buffers: [{ binding: 0, kind: 'read', type: 'u32' }, { binding: 1, kind: 'write', type: 'i32' }, { binding: 2, kind: 'write', type: 'i32' }],
    cases: rand => [[0, [1]], [3, [0, 5, 64, 0]], [0, [65, 63, 128, 1]], [2, [3000, 7, 200]], [1, [640, 0, 4097]]].map(([first, lengths], n) => {
      const starts = [first]; for (const x of lengths) starts.push(starts.at(-1) + x);
      return { 0: starts, 1: list(starts.at(-1) + 2, () => n === 3 ? Math.floor((rand() * 2 - 1) * 2 ** 31) : Math.floor(rand() * 200) - 70), 2: list(lengths.length, () => 31415) };
    }),
    groups: c => [c[2].length, 1, 1],
    js: c => {
      const out = [...c[1]], totals = [];
      for (let r = 0; r + 1 < c[0].length; r++) { let sum = 0; for (let i = c[0][r]; i < c[0][r + 1]; i++) { out[i] = sum; sum = (sum + c[1][i]) | 0; } totals.push(sum); }
      return { 1: out, 2: totals };
    },
    good: raggedGood,
    bad: [
      { why: 'includes the number itself', code: swap(raggedGood, 'numbers[i] = run;\n    run += own;', 'run += own;\n    numbers[i] = run;') },
      { why: 'rounds the share of an invocation down and drops the rest', code: swap(raggedGood, '(end - first + 63u) / 64u', '(end - first) / 64u') },
      { why: 'starts each share from the sum of the share before it only', code: swap(raggedGood, 'before += own;', 'before = own;') },
    ],
  },
  {
    name: 'dot_product_i64',
    spec: 'Add the dot product of two vectors of signed 32-bit integers to a 64-bit total: total = total + Σ a[i] · b[i] for i from 0 to `count` − 1. Every product must be formed exactly, with its full 64 bits. The total is a signed 64-bit integer in two\'s complement, with its lower 32 bits in `total[0]` and its upper 32 bits in `total[1]`. It already holds a value when the shader starts. If the sum leaves the range of 64 bits, it wraps around. The result must be exact for all inputs, −2147483648 included, and must not depend on the order in which invocations run. Use `@workgroup_size(64)`. ceil(count / 64) × 1 × 1 workgroups are started, and all of them add to the same total.',
    interface: wide,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'i32' }, { binding: 2, kind: 'read', type: 'i32' }, { binding: 3, kind: 'write', type: 'u32' }],
    cases: rand => [[1, 2 ** 31], [64, 50], [65, 2 ** 31], [1000, 2 ** 31], [333, 70000]].map(([n, far]) => {
      const some = () => list(n, i => i % 50 === 7 ? -far : Math.floor((rand() * 2 - 1) * far));
      return { 0: [n], 1: n === 1 ? [-(2 ** 31)] : some(), 2: n === 1 ? [-(2 ** 31)] : some(), 3: [2 ** 32 - 1 - Math.floor(rand() * 9), Math.floor(rand() * 2 ** 32)] };
    }),
    groups: c => [up(c[0][0], 64), 1, 1],
    js: c => {
      let sum = BigInt(c[3][0]) + (BigInt(c[3][1]) << 32n);
      for (let i = 0; i < c[0][0]; i++) sum += BigInt(c[1][i]) * BigInt(c[2][i]);
      sum = BigInt.asUintN(64, sum);
      return { 3: [Number(sum & 0xffffffffn), Number(sum >> 32n)] };
    },
    good: wideGood,
    bad: [
      { why: 'loses the carry between the two words', code: swap(wideGood, 'term.y + carry', 'term.y') },
      { why: 'multiplies as if the numbers had no sign', code: swap(wideGood, '  if (x < 0) { high -= q; }\n  if (y < 0) { high -= p; }\n', '') },
      { why: 'loses the carry inside the product', code: swap(wideGood, ' + (middle >> 16u);', ';') },
    ],
  },
  {
    name: 'unpack_delta_blocks',
    spec: 'Decode `count` integers that are stored as packed differences. Block b holds the integers 64 · b to 64 · b + 63; the last block may hold fewer. Its codes are `width` bits each, 0 to 32, and follow each other without gaps from the lowest bit of `stream[offset]` upwards. A code may run on into the next word, whose lowest bits then hold its upper part. With width 0 all codes are 0 and `stream` has nothing for the block. A code c stands for the difference c / 2 if c is even and −(c + 1) / 2 if it is odd. An integer is the `base` of its block plus all differences of the block up to and including its own. Sums wrap around like i32. Write the integers to `values`. Use `@workgroup_size(64)`. ceil(count / 64) × 1 × 1 workgroups are started, one for each block.',
    interface: delta,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: ['i32', 'u32', 'u32'] }, { binding: 2, kind: 'read', type: 'u32' }, { binding: 3, kind: 'write', type: 'i32' }],
    cases: rand => [[1, [5]], [64, [0]], [130, [7, 32, 13]], [200, [31, 1, 0, 17]], [320, [3, 8, 29, 16, 11]]].map(([n, widths]) => {
      let end = 0; const blocks = widths.map((width, b) => { const offset = end; end += up(Math.min(64, n - b * 64) * width, 32); return [Math.floor(rand() * 2000) - 1000, width, offset]; }).flat();
      return { 0: [n], 1: blocks, 2: list(Math.max(1, end), () => Math.floor(rand() * 2 ** 32)), 3: list(n, () => -5555) };
    }),
    groups: c => [up(c[0][0], 64), 1, 1],
    js: c => {
      const out = []; let sum = 0;
      for (let i = 0; i < c[0][0]; i++) {
        const [base, width, offset] = c[1].slice(3 * Math.floor(i / 64)); let q = 0;
        for (let k = 0; k < width; k++) { const bit = i % 64 * width + k; if (Math.floor(c[2][offset + Math.floor(bit / 32)] / 2 ** (bit % 32)) % 2) q += 2 ** k; }
        sum = (i % 64 ? sum : base) + (q % 2 ? -(q + 1) / 2 : q / 2);
        out.push(Number(BigInt.asIntN(32, BigInt(sum))));
      }
      return { 3: out };
    },
    good: deltaGood,
    bad: [
      { why: 'cuts off codes at the end of a word', code: swap(deltaGood, 'if (shift + block.width > 32u) { bits |= stream[at + 1u] << (32u - shift); }', '') },
      { why: 'makes an empty mask for 32 bits', code: swap(deltaGood, '(0xffffffffu >> (32u - block.width))', '((1u << block.width) - 1u)') },
      { why: 'takes the lowest bit as a plain minus sign', code: swap(deltaGood, 'bitcast<i32>(c >> 1u) ^ -bitcast<i32>(c & 1u)', 'select(1, -1, (c & 1u) == 1u) * bitcast<i32>(c >> 1u)') },
    ],
  },
  {
    name: 'power_iteration',
    spec: 'Estimate the dominant eigenvalue of several square matrices by power iteration. Matrix m has `size` × `size` elements, `size` at most 64, and need not be symmetric. Its element (r, c) is `elements[(m * size + r) * size + c]`. Its start vector v is the `size` elements of `vectors` from m · size on. Do this `rounds` times (at least once, at most 100): form A · v, then divide it by its Euclidean length to get the next v. Afterwards write the last v back over the start vector, and write v · (A · v), formed with that last v, to `estimates[m]`. A · v never becomes zero. Use `@workgroup_size(64)`. `matrices` × 1 × 1 workgroups are started, one for each matrix. Its invocations must share the work, one row each, and keep v in workgroup memory.',
    interface: power,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'write', type: 'f32' }, { binding: 3, kind: 'write', type: 'f32' }],
    cases: rand => [[1, 2, 1], [5, 3, 1], [17, 4, 2], [64, 2, 6], [30, 3, 40]].map(([n, many, rounds]) => ({
      0: [n, many, rounds], 1: list(n * n * many, i => rand() * 1.5 - 0.3 + (Math.floor(i / n) % n === i % n ? 2 : 0) + (i % n) / n), 2: list(n * many, () => 0.2 + rand()), 3: list(many, () => -300),
    })),
    groups: c => [c[0][1], 1, 1],
    tol: 1e-3,
    js: c => {
      const [n, many, rounds] = c[0], all = [], found = [];
      for (let m = 0; m < many; m++) {
        const times = v => list(n, r => v.reduce((s, x, k) => s + x * c[1][(m * n + r) * n + k], 0)); let v = c[2].slice(m * n, m * n + n);
        for (let i = 0; i < rounds; i++) { const next = times(v), long = Math.hypot(...next); v = next.map(x => x / long); }
        all.push(...v); found.push(times(v).reduce((s, x, i) => s + x * v[i], 0));
      }
      return { 2: all, 3: found };
    },
    good: powerGood,
    bad: [
      { why: 'reads the matrix column by column', code: swap(powerGood, 'elements[(matrix * params.size + row) * params.size + c]', 'elements[(matrix * params.size + c) * params.size + row]') },
      { why: 'gives the last length as the eigenvalue', code: swap(powerGood, 'estimates[w.x] = sum;', 'estimates[w.x] = norm;') },
      { why: 'does one round too many', code: swap(powerGood, 'round < params.rounds', 'round <= params.rounds') },
    ],
  },
  {
    name: 'equalise_tiles',
    spec: 'Spread the grey levels of each 16 × 16 tile of an image over the full range. `source` holds one level from 0 to 255 per element, pixel (x, y) at y · width + x, and `result` has the same layout. Tiles start at the pixel (0, 0). Those at the right and lower edge may be cut short. In a tile with N pixels, let C(v) be the number of its pixels with a level of at most v, and D = C(lowest level in the tile). A pixel of level v becomes 255 · (C(v) − D) / (N − D), rounded exactly to the nearest whole number, halves up. If all pixels of a tile have one level, they keep it. Use `@workgroup_size(16, 16)`. ceil(width / 16) × ceil(height / 16) × 1 workgroups are started, one for each tile, and must count in workgroup memory.',
    interface: equal,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'u32' }, { binding: 2, kind: 'write', type: 'u32' }],
    cases: rand => [[1, 1, 256], [16, 16, 40], [17, 20, 9], [40, 35, 256], [33, 16, 3]].map(([w, h, levels]) => {
      const low = Math.floor(rand() * (257 - levels));
      return { 0: [w, h], 1: list(w * h, i => i % w >= 32 ? 200 : low + Math.floor(rand() * rand() * levels)), 2: list(w * h, () => 999) };
    }),
    groups: c => [up(c[0][0], 16), up(c[0][1], 16), 1],
    js: c => {
      const [w, h] = c[0], tile = i => Math.floor(i % w / 16) + 1000 * Math.floor(Math.floor(i / w) / 16), tiles = new Map();
      c[1].forEach((v, i) => tiles.set(tile(i), [...tiles.get(tile(i)) ?? [], v]));
      return { 2: c[1].map((v, i) => { const all = tiles.get(tile(i)), low = Math.min(...all), D = all.filter(x => x === low).length, M = all.length - D; return M ? Math.floor((2 * 255 * (all.filter(x => x <= v).length - D) + M) / (2 * M)) : v; }) };
    },
    good: equalGood,
    bad: [
      { why: 'takes every tile to have 256 pixels', code: swap(equalGood, 'let rest = upto[255] - least;', 'let rest = 256u - least;') },
      { why: 'does not subtract the count of the lowest level', code: swap(equalGood, 'if (sum == 0u) { least = own; }', '') },
      { why: 'cuts off instead of rounding', code: swap(equalGood, '(510u * (upto[level] - least) + rest) / (2u * rest)', '255u * (upto[level] - least) / rest') },
    ],
  },
  {
    name: 'rank_correlation_rows',
    spec: 'For each row, measure how well two sets of numbers agree in their order (Spearman\'s rank correlation). Row r pairs `a[r * cols + i]` with `b[r * cols + i]`, for i from 0 to `cols` − 1. First give each number its rank among the `cols` numbers of the same row of the same array: the lowest gets rank 1, and equal numbers all get the mean of the ranks they take up together, so 3, 5, 5, 8 have the ranks 1, 2.5, 2.5, 4. Then write to `correlations[r]` the ordinary (Pearson) correlation coefficient of the ranks of `a` with the ranks of `b`. If all numbers of the row are equal in `a` or in `b`, write 0. `cols` is from 1 to 256. Use `@workgroup_size(64)`. `rows` × 1 × 1 workgroups are started, one for each row, and its invocations must share the work.',
    interface: spear,
    buffers: [{ binding: 0, kind: 'uniform', type: 'u32' }, { binding: 1, kind: 'read', type: 'f32' }, { binding: 2, kind: 'read', type: 'f32' }, { binding: 3, kind: 'write', type: 'f32' }],
    cases: rand => [[2, 1, 5], [6, 4, 3], [5, 64, 1000], [4, 65, 6], [7, 256, 20]].map(([rows, n, levels]) => {
      const a = list(rows * n, i => Math.floor(rand() * levels) - 2), b = a.map((x, i) => Math.floor(i / n) % 4 === 3 ? 1.5 : (Math.floor(i / n) % 2 ? -1 : 0.5) * x + Math.floor(rand() * levels) / 2);
      return { 0: [rows, n], 1: a, 2: b, 3: list(rows, () => 9) };
    }),
    groups: c => [c[0][0], 1, 1],
    js: c => {
      const [rows, n] = c[0], ranks = row => { const sorted = [...row].sort((p, q) => p - q); return row.map(x => (sorted.indexOf(x) + sorted.lastIndexOf(x)) / 2 + 1); };
      return { 3: list(rows, r => {
        const [p, q] = [1, 2].map(k => ranks(c[k].slice(r * n, r * n + n)).map(x => x - (n + 1) / 2)), dot = (s, t) => s.reduce((sum, x, i) => sum + x * t[i], 0);
        return dot(p, p) && dot(q, q) ? dot(p, q) / Math.sqrt(dot(p, p) * dot(q, q)) : 0;
      }) };
    },
    good: spearGood,
    bad: [
      { why: 'gives equal numbers the lowest of their ranks', code: swap(spearGood, 'rank += select(vec2<i32>(0), vec2<i32>(1), other == own);', 'rank += select(vec2<i32>(0), vec2<i32>(1), vec2<bool>(j == i));') },
      { why: 'divides by zero in a row of equal numbers', code: swap(spearGood, 'if (x > 0.0 && y > 0.0) {', '{') },
      { why: 'only looks at the first 64 columns', code: swap(spearGood, 'for (var i = me; i < n; i += 64u) {', 'for (var i = me; i < min(n, 64u); i += 64u) {') },
    ],
  },
];
