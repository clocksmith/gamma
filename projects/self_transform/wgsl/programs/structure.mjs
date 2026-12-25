// 24 tasks on integer data and structure: sorting, packing, text, graphs, grids, rasterising and lists.
const list = (n, make) => Array.from({ length: n }, (_, i) => make(i));
const below = (rand, n) => Math.floor(rand() * n);
const letters = text => [...text].map(x => x.charCodeAt(0));
const packed = (bytes, least = 1) => list(Math.max(least, Math.ceil(bytes.length / 4)), i => list(4, k => (bytes[i * 4 + k] ?? 0) * 256 ** k).reduce((s, x) => s + x, 0)); // lowest byte first
const byteAt = (words, p) => words[p >> 2] >>> 8 * (p & 3) & 255;
const u32 = 'u32', i32 = 'i32', f32 = 'f32';
const buffers = (...all) => all.map(([kind, type], binding) => ({ binding, kind, type }));
const wrong = (good, ...all) => all.map(([why, ...edits]) => { // each edit is a pair: the text to replace, and what replaces it
  let code = good;
  for (const [from, to] of edits) { if (code.split(from).length !== 2) throw Error(`stands ${code.split(from).length - 1} times: ${from}`); code = code.replace(from, () => to); }
  return { why, code };
});
export const tasks = [];

{
  const face = `struct Params { count: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> keys: array<i32>;
@group(0) @binding(2) var<storage, read_write> order: array<u32>;`;
  const good = `${face}
var<workgroup> slots: array<vec2<i32>, 128>;
fn stands_after(a: vec2<i32>, b: vec2<i32>) -> bool {
  return a.x > b.x || (a.x == b.x && a.y > b.y);
}
@compute @workgroup_size(128)
fn main(@builtin(local_invocation_index) l: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let i = w.x * 128u + l;
  slots[l] = vec2<i32>(0x7fffffff, i32(i));
  if (i < params.count) { slots[l].x = keys[i]; }
  workgroupBarrier();
  for (var size = 2u; size <= 128u; size *= 2u) {
    for (var gap = size / 2u; gap > 0u; gap /= 2u) {
      var other = l ^ gap;
      if (gap == size / 2u) { other = l ^ (size - 1u); }
      let mine = slots[l];
      let theirs = slots[other];
      workgroupBarrier();
      if ((l < other) == stands_after(mine, theirs)) { slots[l] = theirs; }
      workgroupBarrier();
    }
  }
  if (i < params.count) { order[i] = u32(slots[l].y); }
}`;
  tasks.push({
    name: 'sort_block_order',
    spec: 'Sort `keys` in blocks of 128 elements, each block by itself, and write the order instead of the keys: `order[b * 128 + r]` is the index in `keys`, counted from the start of the whole array, of the element that comes at place r (from 0) when block b is sorted. Sort in ascending order of the signed keys. Equal keys keep the order in which they stand in `keys`. Any i32 can be a key. Only the first `params.count` keys count, so the last block may be shorter, and elements of `order` from `params.count` on stay as they are. One workgroup of 128 invocations is started for each block, the short one included.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', i32], ['write', u32]),
    cases: rand => [1, 127, 128, 129, 300].map((n, t) => {
      const pick = () => t % 2 ? below(rand, 9) - 4 : [2147483647, -2147483648, below(rand, 40) - 20, below(rand, 2 ** 31)][below(rand, 4)];
      return { 0: [n], 1: [...list(n, pick), ...list(5, () => -99)], 2: list(Math.ceil(n / 128) * 128, () => 4000000000) };
    }),
    groups: c => [Math.ceil(c[0][0] / 128), 1, 1],
    js: c => {
      const [n] = c[0], keys = c[1], out = c[2];
      for (let from = 0; from < n; from += 128) list(Math.min(128, n - from), k => from + k).sort((a, b) => keys[a] - keys[b] || a - b).forEach((x, r) => { out[from + r] = x; });
      return { 2: out };
    },
    good,
    bad: wrong(good,
      ['equal keys change places', ['a.x > b.x || (a.x == b.x && a.y > b.y)', 'a.x > b.x || (a.x == b.x && a.y < b.y)']],
      ['compares the keys as unsigned numbers', ['a.x > b.x ||', 'u32(a.x) > u32(b.x) ||']],
      ['indices count from the start of the block', ['u32(slots[l].y)', 'u32(slots[l].y) % 128u']]),
  });
}

{
  const face = `struct Params { count: u32, mask: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> tags: array<u32>;
@group(0) @binding(2) var<storage, read_write> kept: array<u32>;
@group(0) @binding(3) var<storage, read_write> kept_counts: array<u32>;`;
  const good = `${face}
var<workgroup> places: array<u32, 64>;
@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) l: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let i = w.x * 64u + l;
  var keep = false;
  if (i < params.count) { keep = (tags[i] & params.mask) == params.mask; }
  places[l] = select(0u, 1u, keep);
  workgroupBarrier();
  for (var gap = 1u; gap < 64u; gap *= 2u) {
    var sum = places[l];
    if (l >= gap) { sum += places[l - gap]; }
    workgroupBarrier();
    places[l] = sum;
    workgroupBarrier();
  }
  if (keep) { kept[w.x * 64u + places[l] - 1u] = tags[i]; }
  if (l == 63u) { kept_counts[w.x] = places[l]; }
}`;
  tasks.push({
    name: 'compact_blocks',
    spec: 'Filter `tags` in blocks of 64 elements. An element is kept if every bit that is set in `params.mask` is also set in the element. Write the kept elements of block b, unchanged and in their old order, to `kept[b * 64]`, `kept[b * 64 + 1]` and so on without gaps, and their number to `kept_counts[b]`, which is 0 if the block keeps nothing. Elements of `kept` that receive nothing stay as they are. Only the first `params.count` elements of `tags` count; the last block may be shorter. One workgroup of 64 invocations is started for each block, the short one included.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['write', u32], ['write', u32]),
    cases: rand => [[1, 1], [63, 5], [64, 0], [65, 6], [400, 0x80000001]].map(([n, mask]) => ({
      0: [n, mask], 1: list(n + 9, i => i < n ? (below(rand, 2 ** 32) | (rand() < 0.4 ? mask : 0)) >>> 0 : 0xffffffff), 2: list(Math.ceil(n / 64) * 64, i => 1000000 + i), 3: list(Math.ceil(n / 64), () => 999),
    })),
    groups: c => [c[3].length, 1, 1],
    js: c => {
      const [n, mask] = c[0], out = c[2];
      const counts = c[3].map((_, b) => { const kept = c[1].slice(0, n).slice(b * 64, b * 64 + 64).filter(x => (x & mask) >>> 0 === mask); kept.forEach((x, k) => { out[b * 64 + k] = x; }); return kept.length; });
      return { 2: out, 3: counts };
    },
    good,
    bad: wrong(good,
      ['keeps an element that has any of the bits', ['(tags[i] & params.mask) == params.mask', '(tags[i] & params.mask) != 0u']],
      ['takes elements past count', ['if (i < params.count) { keep', 'if (i < arrayLength(&tags)) { keep']],
      ['writes one place too far', ['places[l] - 1u]', 'places[l]]']]),
  });
}

{
  const face = `struct Params { rows: u32, groups: u32 }
struct Stat { count: atomic<u32>, low: atomic<i32>, high: atomic<i32>, sum: atomic<i32> }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> rows: array<u32>;
@group(0) @binding(2) var<storage, read_write> stats: array<Stat>;
@group(0) @binding(3) var<storage, read_write> rejected: atomic<u32>;`;
  const good = `${face}
@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= params.rows) { return; }
  let row = rows[g.x];
  let key = row >> 20u;
  if (key >= params.groups) {
    atomicAdd(&rejected, 1u);
    return;
  }
  let value = bitcast<i32>(row << 12u) >> 12u;
  atomicAdd(&stats[key].count, 1u);
  atomicMin(&stats[key].low, value);
  atomicMax(&stats[key].high, value);
  atomicAdd(&stats[key].sum, value);
}`;
  tasks.push({
    name: 'group_statistics',
    spec: 'Each of the first `params.rows` elements of `rows` packs a group number in its upper 12 bits and a signed value, in two\'s complement, in its lower 20 bits. Bring every row into `stats[group]`: add 1 to `count`, lower `low` to the value if the value is smaller, raise `high` to the value if it is larger, and add the value to `sum`. `stats` already holds the results of earlier rows, and these stay part of the result. A row whose group number is `params.groups` or more changes nothing in `stats` and adds 1 to `rejected`, which may also hold an earlier count. No sum overflows. The workgroup size is 64, and `params.rows` / 64 workgroups, rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['write', [u32, i32, i32, i32]], ['write', u32]),
    cases: rand => [[1, 1], [64, 3], [100, 7], [1000, 20]].map(([n, groups]) => ({
      0: [n, groups], 1: list(n + 20, () => (below(rand, groups + 3) * 2 ** 20) + below(rand, 2 ** 20)),
      2: list(groups + 3, k => k % 3 ? [0, 2147483647, -2147483648, 0] : [2, -5, 300000, 299995]).flat(), 3: [below(rand, 5)],
    })),
    groups: c => [Math.ceil(c[0][0] / 64), 1, 1],
    js: c => {
      const [n, groups] = c[0], stats = c[2]; let [rejected] = c[3];
      for (const row of c[1].slice(0, n)) {
        const group = Math.floor(row / 2 ** 20), raw = row % 2 ** 20, x = raw < 2 ** 19 ? raw : raw - 2 ** 20;
        if (group >= groups) { rejected++; continue; }
        const [count, low, high, sum] = stats.slice(group * 4, group * 4 + 4);
        stats.splice(group * 4, 4, count + 1, Math.min(low, x), Math.max(high, x), sum + x);
      }
      return { 2: stats, 3: [rejected] };
    },
    good,
    bad: wrong(good,
      ['takes the value as unsigned', ['bitcast<i32>(row << 12u) >> 12u', 'i32(row & 0xfffffu)']],
      ['takes the number of groups from the buffer', ['key >= params.groups', 'key >= arrayLength(&stats)']],
      ['takes rows past the last one', ['g.x >= params.rows', 'g.x >= arrayLength(&rows)']]),
  });
}

{
  const face = `struct Params { text_length: u32, pattern_length: u32 }
struct Summary { count: atomic<u32>, first: atomic<u32> }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> text: array<u32>;
@group(0) @binding(2) var<storage, read> pattern: array<u32>;
@group(0) @binding(3) var<storage, read_write> hits: array<atomic<u32>>;
@group(0) @binding(4) var<storage, read_write> summary: Summary;`;
  const good = `${face}
fn cut(word: u32, p: u32) -> u32 { return (word >> (8u * (p % 4u))) & 255u; }
@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let p = g.x;
  if (p + params.pattern_length > params.text_length) { return; }
  for (var k = 0u; k < params.pattern_length; k++) {
    let wanted = cut(pattern[k / 4u], k);
    let found = cut(text[(p + k) / 4u], p + k);
    if (wanted != 63u && wanted != found) { return; }
  }
  atomicOr(&hits[p / 32u], 1u << (p % 32u));
  atomicAdd(&summary.count, 1u);
  atomicMin(&summary.first, p);
}`;
  tasks.push({
    name: 'find_pattern',
    spec: '`text` and `pattern` hold bytes, four to an element, lowest byte first. Find every position p at which the whole pattern stands in the first `params.text_length` bytes of `text`. A byte 63 (a question mark) in the pattern matches any byte; every other byte matches only itself. Matches may overlap, and each one counts. For each match set bit p % 32 (bit 0 is the lowest) of `hits[p / 32]`, add 1 to `summary.count`, and lower `summary.first` to p if p is smaller. Before the start `hits` and `summary.count` are 0 and `summary.first` is 0xffffffff. The pattern has 1 to 16 bytes and may be longer than the text. The workgroup size is 64, and `params.text_length` / 64 workgroups, rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['read', u32], ['write', u32], ['write', u32]),
    cases: rand => {
      const noise = n => list(n, () => 'ab?'[below(rand, 20) % 3]).join('');
      return [['aaaa', 4, 'aa'], ['b', 1, '?'], ['abcabcab', 7, 'abc?bc?b'], ['xabcab', 5, 'cab'], [noise(65), 63, 'ab?a'], [noise(530), 517, 'b?a?b']].map(([text, n, pattern]) => ({
        0: [n, pattern.length], 1: packed(letters(text)), 2: packed(letters(pattern)), 3: list(Math.ceil(n / 32), () => 0), 4: [0, 0xffffffff],
      }));
    },
    groups: c => [Math.ceil(c[0][0] / 64), 1, 1],
    js: c => {
      const [n, m] = c[0], text = list(n, p => byteAt(c[1], p)), pattern = list(m, p => byteAt(c[2], p)), found = [];
      for (let p = 0; p + m <= n; p++) if (pattern.every((x, k) => x === 63 || x === text[p + k])) found.push(p);
      return { 3: c[3].map((_, w) => found.filter(p => p >> 5 === w).reduce((s, p) => s + 2 ** (p % 32), 0)), 4: [found.length, found[0] ?? 0xffffffff] };
    },
    good,
    bad: wrong(good,
      ['misses a match at the very end', ['params.pattern_length > params.text_length', 'params.pattern_length >= params.text_length']],
      ['lets a match run past the end of the text', ['p + params.pattern_length > params.text_length', 'p >= params.text_length']],
      ['takes the question mark as itself', ['wanted != 63u && ', '']]),
  });
}

{
  const face = `@group(0) @binding(0) var<uniform> field_count: u32;
@group(0) @binding(1) var<storage, read> text: array<u32>;
@group(0) @binding(2) var<storage, read> starts: array<u32>;
@group(0) @binding(3) var<storage, read_write> values: array<i32>;
@group(0) @binding(4) var<storage, read_write> states: array<u32>;`;
  const good = `${face}
fn byte_at(p: u32) -> u32 { return (text[p / 4u] >> (8u * (p % 4u))) & 255u; }
@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= field_count) { return; }
  var p = starts[g.x];
  var end = starts[g.x + 1u];
  while (p < end && byte_at(p) == 32u) { p++; }
  while (end > p && byte_at(end - 1u) == 32u) { end--; }
  var negative = false;
  if (p < end && (byte_at(p) == 43u || byte_at(p) == 45u)) {
    negative = byte_at(p) == 45u;
    p++;
  }
  let limit = select(2147483647u, 2147483648u, negative);
  var state = select(0u, 1u, p == end);
  var size = 0u;
  for (; p < end; p++) {
    let digit = byte_at(p) - 48u;
    if (digit > 9u) { state = 1u; break; }
    if (state == 2u || size > (limit - digit) / 10u) {
      state = 2u;
      size = limit;
    } else {
      size = size * 10u + digit;
    }
  }
  if (state == 1u) { size = 0u; }
  values[g.x] = bitcast<i32>(select(size, 0u - size, negative));
  states[g.x] = state;
}`;
  tasks.push({
    name: 'parse_integers',
    spec: '`text` holds bytes, four to an element, lowest byte first. Field f is the bytes from `starts[f]` up to but not including `starts[f + 1]`; it may be empty. Read each field as a decimal i32. A field is well formed if it consists of any number of spaces (byte 32), at most one sign (`+` or `-`), one or more digits, and any number of spaces, in this order and with nothing else. If it is well formed and the number fits an i32, write the number to `values[f]` and 0 to `states[f]`. If it is well formed but the number does not fit, write the nearest i32 and state 2. If it is not well formed, write value 0 and state 1. Leading zeros are allowed in any number. The workgroup size is 64, and `field_count` / 64 workgroups, rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['read', u32], ['write', i32], ['write', u32]),
    cases: rand => {
      const odd = ['0', '-0', '+7', ' 42 ', '', '   ', '-', '+ 5', '1 2', '12a', '--3', '2147483647', '2147483648', '-2147483648', '-2147483649', '4294967296', '99999999999999', '-99999999999x', '000000000000000123', '3-', ' -17', '4294967295', '10000000000'];
      const any = () => rand() < 0.3 ? odd[below(rand, odd.length)] : (rand() < 0.5 ? '-' : '') + below(rand, 10 ** (1 + below(rand, 11)));
      return [['5'], odd, list(64, any), list(200, any)].map(fields => {
        const starts = [0]; for (const x of fields) starts.push(starts.at(-1) + x.length);
        return { 0: [fields.length], 1: packed(letters(fields.join(''))), 2: starts, 3: fields.map(() => 555), 4: fields.map(() => 9) };
      });
    },
    groups: c => [Math.ceil(c[0][0] / 64), 1, 1],
    js: c => {
      const read = c[3].map((_, f) => {
        const text = String.fromCharCode(...list(c[2][f + 1] - c[2][f], k => byteAt(c[1], c[2][f] + k))), parts = /^ *([+-]?)([0-9]+) *$/.exec(text);
        if (!parts) return [0, 1];
        const exact = BigInt(parts[2]) * (parts[1] === '-' ? -1n : 1n), near = exact > 2147483647n ? 2147483647n : exact < -2147483648n ? -2147483648n : exact;
        return [Number(near), near === exact ? 0 : 2];
      });
      return { 3: read.map(x => x[0]), 4: read.map(x => x[1]) };
    },
    good,
    bad: wrong(good,
      ['calls the smallest i32 out of range', ['select(2147483647u, 2147483648u, negative)', '2147483647u']],
      ['takes a field without digits as 0', ['select(0u, 1u, p == end)', '0u']],
      ['stops at the first wrong byte and keeps the digits before it', ['{ state = 1u; break; }', '{ break; }']]),
  });
}

{
  const face = `@group(0) @binding(0) var<uniform> text_length: u32;
@group(0) @binding(1) var<storage, read> text: array<u32>;
@group(0) @binding(2) var<storage, read_write> line_starts: array<u32>;
@group(0) @binding(3) var<storage, read_write> line_lengths: array<u32>;
@group(0) @binding(4) var<storage, read_write> line_count: u32;`;
  const good = `${face}
var<workgroup> found: array<u32, 64>;
fn ends_line(p: u32) -> bool { return ((text[p / 4u] >> (8u * (p % 4u))) & 255u) == 10u; }
fn starts_line(p: u32) -> bool {
  if (p >= text_length) { return false; }
  if (p == 0u) { return true; }
  return ends_line(p - 1u);
}
@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) l: u32) {
  var mine = 0u;
  for (var k = 0u; k < 64u; k++) {
    if (starts_line(l * 64u + k)) { mine++; }
  }
  found[l] = mine;
  workgroupBarrier();
  var next = 0u;
  var total = 0u;
  for (var j = 0u; j < 64u; j++) {
    if (j < l) { next += found[j]; }
    total += found[j];
  }
  for (var k = 0u; k < 64u; k++) {
    if (starts_line(l * 64u + k)) {
      line_starts[next] = l * 64u + k;
      next++;
    }
  }
  storageBarrier();
  for (var n = l; n < total; n += 64u) {
    var end = text_length;
    if (n + 1u < total) {
      end = line_starts[n + 1u] - 1u;
    } else if (ends_line(text_length - 1u)) {
      end = text_length - 1u;
    }
    line_lengths[n] = end - line_starts[n];
  }
  if (l == 0u) { line_count = total; }
}`;
  tasks.push({
    name: 'index_lines',
    spec: 'The first `text_length` bytes of `text`, at most 4096, four to an element, lowest byte first, are a text. Split it into lines. Each byte 10 ends a line and is not part of it. The bytes after the last byte 10 (all bytes, if there is no byte 10) form one more line, unless there are none: a text that ends in a byte 10 has no further line after it, and an empty text has no lines. For line n, from 0 and in the order of the text, write the position of its first byte to `line_starts[n]` (for an empty line, the position of the byte 10 that ends it) and its length in bytes to `line_lengths[n]`. Write the number of lines to `line_count`. Other elements stay as they are. Exactly one workgroup is started, whatever the length; choose its size yourself.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['write', u32], ['write', u32], ['write', u32]),
    cases: rand => {
      const noise = (n, often) => list(n, () => rand() < often ? '\n' : 'xyz '[below(rand, 4)]).join('');
      return ['', 'a', '\n', 'ab\n\n\ncde', noise(63, 0.2) + '\n', noise(1001, 0.05), noise(4095, 0.3) + 'x'].map(text => ({
        0: [text.length], 1: packed(letters(text + (text.length % 4 ? '\n' : ''))), 2: list(text.length + 2, () => 70000), 3: list(text.length + 2, () => 80000), 4: [90000],
      }));
    },
    groups: () => [1, 1, 1],
    js: c => {
      const text = String.fromCharCode(...list(c[0][0], p => byteAt(c[1], p))), lines = text.split('\n'); let at = 0;
      if (lines.at(-1) === '') lines.pop();
      lines.forEach((x, n) => { c[2][n] = at; c[3][n] = x.length; at += x.length + 1; });
      return { 2: c[2], 3: c[3], 4: [lines.length] };
    },
    good,
    bad: wrong(good,
      ['starts one more line after a last byte 10', ['p >= text_length', 'p > text_length']],
      ['counts the byte 10 as part of the line', ['line_starts[n + 1u] - 1u', 'line_starts[n + 1u]']],
      ['takes a byte from a last line that no byte 10 ends', ['} else if (ends_line(text_length - 1u)) {', '} else {']]),
  });
}

{
  const face = `struct Costs { gap: u32, change: u32 }
struct Pair { a_start: u32, a_length: u32, b_start: u32, b_length: u32 }
@group(0) @binding(0) var<uniform> costs: Costs;
@group(0) @binding(1) var<storage, read> pairs: array<Pair>;
@group(0) @binding(2) var<storage, read> symbols: array<u32>;
@group(0) @binding(3) var<storage, read_write> distances: array<u32>;`;
  const good = `${face}
var<workgroup> older: array<u32, 64>;
var<workgroup> old: array<u32, 64>;
var<workgroup> fresh: array<u32, 64>;
@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) i: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let pair = pairs[w.x];
  let last = pair.a_length + pair.b_length;
  for (var d = 0u; d <= last; d++) {
    if (i <= pair.a_length && i <= d && d - i <= pair.b_length) {
      let j = d - i;
      if (i == 0u || j == 0u) {
        fresh[i] = d * costs.gap;
      } else {
        let same = symbols[pair.a_start + i - 1u] == symbols[pair.b_start + j - 1u];
        let swapped = older[i - 1u] + select(costs.change, 0u, same);
        fresh[i] = min(swapped, min(old[i - 1u], old[i]) + costs.gap);
      }
    }
    workgroupBarrier();
    older[i] = old[i];
    old[i] = fresh[i];
    workgroupBarrier();
  }
  if (i == pair.a_length) { distances[w.x] = old[i]; }
}`;
  tasks.push({
    name: 'edit_distance_pairs',
    spec: 'For each element of `pairs` find the lowest cost of turning sequence a into sequence b, and write it to `distances` at the same index. Sequence a is the `a_length` elements of `symbols` from `a_start` on, and b likewise. Three edits are allowed, each as often as needed: put in one symbol or take out one symbol, for `costs.gap` each, or replace one symbol by another, for `costs.change`. A symbol that stays costs nothing. A replacement may cost more than taking out and putting in together. Each length is 0 to 63. No cost overflows. One workgroup is started for each pair; choose its size yourself.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['read', u32], ['write', u32]),
    cases: rand => [[1, 1, [[0, 1]]], [3, 2, [[0, 0], [5, 0], [1, 1], [63, 63]]], [2, 7, [[63, 12], [9, 63], [30, 31]]], [5, 4, [[1, 63], [40, 40], [62, 63], [17, 5], [0, 63]]]].map(([gap, change, sizes]) => {
      const symbols = [7], pairs = [];
      for (const [n, m] of sizes) {
        const a = list(n, () => below(rand, 4)), b = list(m, k => rand() < 0.6 ? a[k + 1] ?? 1 : below(rand, 4));
        pairs.push(symbols.length, n, symbols.length + n, m); symbols.push(...a, ...b);
      }
      return { 0: [gap, change], 1: pairs, 2: symbols, 3: sizes.map(() => 12345) };
    }),
    groups: c => [c[3].length, 1, 1],
    js: c => {
      const [gap, change] = c[0];
      return { 3: c[3].map((_, p) => {
        const [from, n, start, m] = c[1].slice(p * 4, p * 4 + 4), a = c[2].slice(from, from + n), b = c[2].slice(start, start + m);
        let row = list(m + 1, k => k * gap);
        a.forEach((x, i) => { const next = [(i + 1) * gap]; b.forEach((y, k) => next.push(Math.min(next[k] + gap, row[k + 1] + gap, row[k] + (x === y ? 0 : change)))); row = next; });
        return row[m];
      }) };
    },
    good,
    bad: wrong(good,
      ['the first row and column cost 1 for each symbol', ['fresh[i] = d * costs.gap;', 'fresh[i] = d;']],
      ['charges for a symbol that stays', ['select(costs.change, 0u, same)', 'costs.change']],
      ['takes the diagonal neighbour from the wrong row', ['older[i - 1u] + select', 'older[i] + select']]),
  });
}

{
  const face = `struct Record { start: u32, length: u32, stored: u32 }
@group(0) @binding(0) var<storage, read> data: array<u32>;
@group(0) @binding(1) var<storage, read> records: array<Record>;
@group(0) @binding(2) var<storage, read_write> checksums: array<u32>;
@group(0) @binding(3) var<storage, read_write> mismatches: atomic<u32>;`;
  const good = `${face}
@compute @workgroup_size(16)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= arrayLength(&records)) { return; }
  let record = records[g.x];
  var state = 0xffffffffu;
  for (var k = 0u; k < record.length; k++) {
    let p = record.start + k;
    state ^= (data[p / 4u] >> (8u * (p % 4u))) & 255u;
    for (var bit = 0u; bit < 8u; bit++) {
      state = (state >> 1u) ^ select(0u, 0xedb88320u, (state & 1u) == 1u);
    }
  }
  state = ~state;
  checksums[g.x] = state;
  if (state != record.stored) { atomicAdd(&mismatches, 1u); }
}`;
  tasks.push({
    name: 'check_record_crcs',
    spec: '`data` holds bytes, four to an element, lowest byte first. Every element of `records` is a record: the `length` bytes from byte position `start` on; `start` need not be a multiple of 4, and `length` may be 0. Write the CRC-32 of each record to `checksums` at the same index: start with 0xffffffff; for each byte in order, xor it into the lowest 8 bits, then 8 times shift right by one and, if the bit shifted out was 1, xor with 0xedb88320; at the end invert all bits. For every record whose checksum differs from its `stored`, add 1 to `mismatches`, which may already hold a count. The workgroup size is 16, and the number of records / 16 workgroups, rounded up, are started.',
    interface: face,
    buffers: buffers(['read', u32], ['read', u32], ['write', u32], ['write', u32]),
    cases: rand => [[0], [1], [9, 0, 4, 7], list(16, k => k), list(37, () => below(rand, 90))].map(sizes => {
      const bytes = [], records = [];
      for (const n of sizes) { records.push([bytes.length, n]); bytes.push(...list(n + below(rand, 3), () => below(rand, 256))); }
      if (sizes[0] === 9) bytes.splice(0, 9, ...letters('123456789'));
      return { 0: packed(bytes), 1: records.flatMap(([from, n], k) => [from, n, sizes[0] === 9 && !k ? 0xcbf43926 : n ? below(rand, 2 ** 32) : 0]), 2: sizes.map(() => 3), 3: [4] };
    }),
    groups: c => [Math.ceil(c[2].length / 16), 1, 1],
    js: c => {
      const table = list(256, x => { for (let k = 0; k < 8; k++) x = x & 1 ? x >>> 1 ^ 0xedb88320 : x >>> 1; return x >>> 0; });
      const sums = c[2].map((_, r) => { const [from, n] = c[1].slice(r * 3); return ~list(n, k => byteAt(c[0], from + k)).reduce((s, x) => table[(s ^ x) & 255] ^ s >>> 8, -1) >>> 0; });
      return { 2: sums, 3: [c[3][0] + sums.filter((x, r) => x !== c[1][r * 3 + 2]).length] };
    },
    good,
    bad: wrong(good,
      ['begins each record at a whole element', ['let p = record.start + k;', 'let p = record.start / 4u * 4u + k;']],
      ['leaves out the inversion at the end', ['state = ~state;', '']],
      ['tests the bit after the shift', ['(state & 1u) == 1u', '(state & 2u) == 2u']]),
  });
}

{
  const face = `struct Edge { a: u32, b: u32, cost: u32 }
@group(0) @binding(0) var<uniform> edge_count: u32;
@group(0) @binding(1) var<storage, read> edges: array<Edge>;
@group(0) @binding(2) var<storage, read> distances: array<u32>;
@group(0) @binding(3) var<storage, read_write> next: array<atomic<u32>>;
@group(0) @binding(4) var<storage, read_write> changed: atomic<u32>;`;
  const good = `${face}
fn relax(start: u32, end: u32, cost: u32) {
  let base = distances[start];
  if (base == 0xffffffffu || cost >= 0xffffffffu - base) { return; }
  let reached = base + cost;
  if (reached < distances[end]) {
    atomicMin(&next[end], reached);
    atomicStore(&changed, 1u);
  }
}
@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= edge_count) { return; }
  let edge = edges[g.x];
  relax(edge.a, edge.b, edge.cost);
  relax(edge.b, edge.a, edge.cost);
}`;
  tasks.push({
    name: 'relax_edges',
    spec: 'Do one round of a shortest-path search. `distances[v]` is the best distance known for vertex v, and 0xffffffff means that v has not been reached. Each of the first `edge_count` edges joins its vertices a and b in both directions at the same `cost`. `next` starts as a copy of `distances`. Set `next[v]` to the smallest of `distances[v]` and, over all edges at v, the distance of the other vertex plus the cost. Take distances only from `distances`, so that a path grows by one edge at most. A vertex that has not been reached gives nothing to others, and a sum of 0xffffffff or more is ignored. If any vertex gets a smaller distance than before, set `changed` to 1, otherwise leave it as it is. The workgroup size is 64, and `edge_count` / 64 workgroups, rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['read', u32], ['write', u32], ['write', u32]),
    cases: rand => {
      const none = 0xffffffff, fixed = [
        { 0: [1], 1: [0, 1, 5, 1, 2, 1], 2: [none, 3, none], 3: [none, 3, none], 4: [0] },
        { 0: [2], 1: [0, 1, 4, 1, 2, 9], 2: [0, 4, 13], 3: [0, 4, 13], 4: [7] },
        { 0: [4], 1: [0, 1, 6, 1, 2, 5, 3, 3, 2, 4, 5, 0], 2: [none - 6, none, none - 1, 8, none, none], 3: [none - 6, none, none - 1, 8, none, none], 4: [0] },
      ];
      return [...fixed, ...[[20, 65], [90, 500]].map(([n, m]) => { const known = list(n, () => rand() < 0.4 ? none : below(rand, 1000)); return { 0: [m], 1: list(m, () => [below(rand, n), below(rand, n), below(rand, 300)]).flat(), 2: known, 3: known, 4: [0] }; })];
    },
    groups: c => [Math.ceil(c[0][0] / 64), 1, 1],
    js: c => {
      const known = c[2], next = [...known];
      for (let e = 0; e < c[0][0]; e++) {
        const [a, b, cost] = c[1].slice(e * 3, e * 3 + 3);
        for (const [from, to] of [[a, b], [b, a]]) if (known[from] < 0xffffffff && known[from] + cost < 0xffffffff) next[to] = Math.min(next[to], known[from] + cost);
      }
      return { 3: next, 4: [next.some((x, v) => x < known[v]) ? 1 : c[4][0]] };
    },
    good,
    bad: wrong(good,
      ['lets a sum wrap round', ['if (base == 0xffffffffu || cost >= 0xffffffffu - base) { return; }', '']],
      ['follows each edge in one direction only', ['  relax(edge.b, edge.a, edge.cost);\n', '']],
      ['reports a change for a distance that is only as good', ['reached < distances[end]', 'reached <= distances[end]']]),
  });
}

{
  const face = `struct Params { vertex_count: u32, source: u32 }
struct Summary { reached: u32, depth: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> row_starts: array<u32>;
@group(0) @binding(2) var<storage, read> targets: array<u32>;
@group(0) @binding(3) var<storage, read_write> levels: array<atomic<u32>>;
@group(0) @binding(4) var<storage, read_write> summary: Summary;`;
  const good = `${face}
const none = 0xffffffffu;
var<workgroup> found: atomic<u32>;
var<workgroup> total: u32;
var<workgroup> grew: u32;
@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) l: u32) {
  for (var v = l; v < params.vertex_count; v += 64u) {
    atomicStore(&levels[v], select(none, 0u, v == params.source));
  }
  if (l == 0u) { total = 1u; }
  storageBarrier();
  var level = 0u;
  loop {
    for (var v = l; v < params.vertex_count; v += 64u) {
      if (atomicLoad(&levels[v]) != level) { continue; }
      for (var e = row_starts[v]; e < row_starts[v + 1u]; e++) {
        if (atomicMin(&levels[targets[e]], level + 1u) == none) { atomicAdd(&found, 1u); }
      }
    }
    workgroupBarrier();
    storageBarrier();
    if (l == 0u) {
      grew = atomicExchange(&found, 0u);
      total += grew;
    }
    if (workgroupUniformLoad(&grew) == 0u) { break; }
    level++;
  }
  if (l == 0u) { summary = Summary(total, level); }
}`;
  tasks.push({
    name: 'graph_levels',
    spec: 'A directed graph has `params.vertex_count` vertices, at most 200. The edges that leave vertex v go to `targets[row_starts[v]]` up to but not including `targets[row_starts[v + 1]]`; an edge may lead back to its own vertex or be there more than once. Write to `levels[v]` the smallest number of edges on a path from `params.source` to v: 0 for the source itself, 0xffffffff for a vertex that cannot be reached. `levels` holds old data at the start. Write the number of vertices that can be reached, the source included, to `summary.reached`, and the largest level among them to `summary.depth`. Exactly one workgroup is started, and it has to find all levels; choose its size yourself.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['read', u32], ['write', u32], ['write', u32]),
    cases: rand => {
      const random = (n, m) => list(m, () => [below(rand, n), below(rand, n)]);
      return [[1, 0, [[0, 0]]], [5, 2, [[2, 1], [2, 1], [1, 2], [1, 4], [0, 3], [4, 4]]], [120, 3, list(119, v => [v, v + 1])], [65, 64, random(65, 100)], [150, 17, random(150, 220)], [100, 5, random(100, 700)]].map(([n, source, edges]) => {
        const rows = list(n, v => edges.filter(e => e[0] === v).map(e => e[1])), starts = [0]; for (const x of rows) starts.push(starts.at(-1) + x.length);
        return { 0: [n, source], 1: starts, 2: rows.flat(), 3: list(n, () => below(rand, 4)), 4: [0, 0] };
      });
    },
    groups: () => [1, 1, 1],
    js: c => {
      const [n, source] = c[0], levels = Array(n).fill(0xffffffff), queue = [source]; levels[source] = 0;
      for (const v of queue) for (const t of c[2].slice(c[1][v], c[1][v + 1])) if (levels[t] === 0xffffffff) { levels[t] = levels[v] + 1; queue.push(t); }
      return { 3: levels, 4: [queue.length, levels[queue.at(-1)]] };
    },
    good,
    bad: wrong(good,
      ['stops after 8 levels', ['if (workgroupUniformLoad(&grew) == 0u) { break; }', 'if (workgroupUniformLoad(&grew) == 0u || level == 8u) { break; }']],
      ['counts a vertex again for each edge that finds it in the same round', ['level + 1u) == none', 'level + 1u) > level']],
      ['leaves the old data in place', ['atomicStore(&levels[v], select(none, 0u, v == params.source));', 'if (v == params.source) { atomicStore(&levels[v], 0u); }']]),
  });
}

{
  const face = `@group(0) @binding(0) var<uniform> vertex_count: u32;
@group(0) @binding(1) var<storage, read> row_starts: array<u32>;
@group(0) @binding(2) var<storage, read> neighbours: array<u32>;
@group(0) @binding(3) var<storage, read_write> triangles: array<u32>;
@group(0) @binding(4) var<storage, read_write> total: atomic<u32>;`;
  const good = `${face}
@compute @workgroup_size(32)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let v = g.x;
  if (v >= vertex_count) { return; }
  var twice = 0u;
  var owned = 0u;
  for (var e = row_starts[v]; e < row_starts[v + 1u]; e++) {
    let u = neighbours[e];
    var i = row_starts[v];
    var j = row_starts[u];
    while (i < row_starts[v + 1u] && j < row_starts[u + 1u]) {
      let a = neighbours[i];
      let b = neighbours[j];
      if (a == b) {
        twice++;
        if (v < u && u < a) { owned++; }
      }
      if (a <= b) { i++; }
      if (b <= a) { j++; }
    }
  }
  triangles[v] = twice / 2u;
  atomicAdd(&total, owned);
}`;
  tasks.push({
    name: 'count_triangles',
    spec: 'An undirected graph has `vertex_count` vertices. The neighbours of vertex v are `neighbours[row_starts[v]]` up to but not including `neighbours[row_starts[v + 1]]`, in ascending order. Each edge is there twice, once at each of its ends; no vertex is its own neighbour, and none is listed twice. A triangle is a set of three vertices that are all neighbours of each other. Write the number of triangles that vertex v belongs to into `triangles[v]`. Add the number of triangles in the whole graph, each counted once, to `total`, which may already hold a number. The workgroup size is 32, and `vertex_count` / 32 workgroups, rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['read', u32], ['write', u32], ['write', u32]),
    cases: rand => [[1, 0], [3, 1], [33, 0.3], [64, 0.1], [90, 0.25]].map(([n, often]) => {
      const rows = list(n, () => []);
      for (let a = 0; a < n; a++) for (let b = a + 1; b < n; b++) if (rand() < often) { rows[a].push(b); rows[b].push(a); }
      const starts = [0]; for (const x of rows) starts.push(starts.at(-1) + x.length);
      return { 0: [n], 1: starts, 2: rows.map(x => x.sort((a, b) => a - b)).flat().concat(n), 3: list(n, () => 7777), 4: [below(rand, 3)] };
    }),
    groups: c => [Math.ceil(c[0][0] / 32), 1, 1],
    js: c => {
      const n = c[0][0], near = list(n, v => new Set(c[2].slice(c[1][v], c[1][v + 1]))), each = Array(n).fill(0); let total = c[4][0];
      for (let x = 0; x < n; x++) for (let y = x + 1; y < n; y++) if (near[x].has(y)) for (let z = y + 1; z < n; z++) if (near[x].has(z) && near[y].has(z)) { total++; for (const v of [x, y, z]) each[v]++; }
      return { 3: each, 4: [total] };
    },
    good,
    bad: wrong(good,
      ['counts every triangle twice at each vertex', ['twice / 2u', 'twice']],
      ['counts every triangle three times in the total', ['atomicAdd(&total, owned)', 'atomicAdd(&total, twice / 2u)']],
      ['leaves out the last neighbour of the other vertex', ['j < row_starts[u + 1u]', 'j + 1u < row_starts[u + 1u]']]),
  });
}

{
  const face = `struct Block { base: u32, width: u32, first_word: u32 }
@group(0) @binding(0) var<uniform> count: u32;
@group(0) @binding(1) var<storage, read> blocks: array<Block>;
@group(0) @binding(2) var<storage, read> stream: array<u32>;
@group(0) @binding(3) var<storage, read_write> values: array<u32>;`;
  const good = `${face}
var<workgroup> sums: array<u32, 64>;
fn read_bits(first: u32, width: u32) -> u32 {
  if (width == 0u) { return 0u; }
  let word = first / 32u;
  let shift = first % 32u;
  var x = stream[word] >> shift;
  if (shift + width > 32u) { x |= stream[word + 1u] << (32u - shift); }
  return x & (0xffffffffu >> (32u - width));
}
@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) l: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let block = blocks[w.x];
  let i = w.x * 64u + l;
  sums[l] = 0u;
  if (i < count) {
    let code = read_bits(block.first_word * 32u + l * block.width, block.width);
    sums[l] = (code >> 1u) ^ (0u - (code & 1u));
  }
  workgroupBarrier();
  for (var gap = 1u; gap < 64u; gap *= 2u) {
    var sum = sums[l];
    if (l >= gap) { sum += sums[l - gap]; }
    workgroupBarrier();
    sums[l] = sum;
    workgroupBarrier();
  }
  if (i < count) { values[i] = block.base + sums[l]; }
}`;
  tasks.push({
    name: 'unpack_delta_blocks',
    spec: 'Decode `count` numbers, packed in blocks of 64; the last block may hold fewer. The codes of block b take `width` bits each (0 to 32, and at width 0 every code is 0) and follow each other without gaps from the lowest bit of `stream[first_word]` on. The lowest bit of a code comes first, and a code may go on in the next element. A code c stands for a difference: 0, 1, 2, 3, 4 mean 0, -1, 1, -2, 2, and so on. The first number of a block is `base` plus the first difference; each later one is the number before it plus its own difference. All sums are taken modulo 2^32. Write number k of block b to `values[b * 64 + k]` and leave elements from `count` on as they are. One workgroup of 64 invocations is started for each block.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['read', u32], ['write', u32]),
    cases: rand => [[1, [7]], [64, [0]], [65, [32, 1]], [250, [5, 31, 13, 8]], [380, [17, 0, 32, 3, 29, 11]]].map(([n, widths]) => {
      const stream = [], blocks = [];
      for (const width of widths) { blocks.push(below(rand, 2 ** 32), width, stream.length); stream.push(...list(width * 2 + below(rand, 2), () => below(rand, 2 ** 32))); }
      return { 0: [n], 1: blocks, 2: [...stream, 5], 3: list(widths.length * 64, () => 31) };
    }),
    groups: c => [c[3].length / 64, 1, 1],
    js: c => {
      const out = c[3];
      for (let b = 0; b * 64 < c[0][0]; b++) {
        const [base, width, first] = c[1].slice(b * 3, b * 3 + 3); let bits = 0n, x = BigInt(base);
        for (let k = width * 2; k--;) bits = bits << 32n | BigInt(c[2][first + k]);
        for (let k = 0; k < 64 && b * 64 + k < c[0][0]; k++) {
          const code = bits >> BigInt(k * width) & (1n << BigInt(width)) - 1n;
          x += code % 2n ? -(code + 1n) / 2n : code / 2n;
          out[b * 64 + k] = Number(BigInt.asUintN(32, x));
        }
      }
      return { 3: out };
    },
    good,
    bad: wrong(good,
      ['drops the bits that stand in the next element', ['if (shift + width > 32u) { x |= stream[word + 1u] << (32u - shift); }', '']],
      ['the mask is 0 at width 32', ['0xffffffffu >> (32u - width)', '(1u << (width % 32u)) - 1u']],
      ['takes the codes as plain differences', ['(code >> 1u) ^ (0u - (code & 1u))', 'code']]),
  });
}

{
  const face = `struct Symbol { code: u32, length: u32 }
@group(0) @binding(0) var<uniform> count: u32;
@group(0) @binding(1) var<storage, read> symbols: array<Symbol>;
@group(0) @binding(2) var<storage, read_write> stream: array<atomic<u32>>;
@group(0) @binding(3) var<storage, read_write> bit_counts: array<u32>;`;
  const good = `${face}
var<workgroup> ends: array<u32, 64>;
@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) l: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let first = w.x * 64u;
  var code = 0u;
  var length = 0u;
  if (first + l < count) {
    code = symbols[first + l].code;
    length = symbols[first + l].length;
  }
  ends[l] = length;
  workgroupBarrier();
  for (var gap = 1u; gap < 64u; gap *= 2u) {
    var sum = ends[l];
    if (l >= gap) { sum += ends[l - gap]; }
    workgroupBarrier();
    ends[l] = sum;
    workgroupBarrier();
  }
  if (l * 32u < ends[63]) { atomicStore(&stream[first + l], 0u); }
  if (l == 0u) { bit_counts[w.x] = ends[63]; }
  storageBarrier();
  if (length == 0u) { return; }
  code &= 0xffffffffu >> (32u - length);
  let start = ends[l] - length;
  let word = first + start / 32u;
  let room = 32u - start % 32u;
  if (length <= room) {
    atomicOr(&stream[word], code << (room - length));
  } else {
    atomicOr(&stream[word], code >> (length - room));
    atomicOr(&stream[word + 1u], code << (32u + room - length));
  }
}`;
  tasks.push({
    name: 'pack_bit_codes',
    spec: 'Pack codes of different lengths into bits, in blocks of 64 symbols. Only the first `count` symbols count, so the last block may be shorter. The bits of block b begin at the highest bit of `stream[b * 64]` and go down to the lowest, then on to the highest bit of the next element. Each symbol adds the lowest `length` bits of its `code`, the highest of these first; `length` is 0 to 32, and any higher bits of `code` are left out. The codes of a block follow each other in order without gaps. Write the number of bits of block b to `bit_counts[b]`. `stream` holds old data: in the last element that a block uses, set the bits after its end to 0, and leave elements that no block uses as they are. One workgroup of 64 invocations is started for each block, the short one included.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['write', u32], ['write', u32]),
    cases: rand => [[1, 6], [63, 33], [64, 1], [65, 12], [200, 33]].map(([n, longest]) => ({
      0: [n], 1: list(n + 5, k => [below(rand, 2 ** 32), k % 50 === 7 ? 32 : longest === 6 ? 5 : below(rand, longest)]).flat(), 2: list(Math.ceil(n / 64) * 64, () => below(rand, 2 ** 32)), 3: list(Math.ceil(n / 64), () => 4444),
    })),
    groups: c => [c[3].length, 1, 1],
    js: c => {
      const out = c[2];
      const sizes = c[3].map((_, b) => {
        let bits = '';
        for (let k = b * 64; k < Math.min(c[0][0], b * 64 + 64); k++) { const [code, n] = c[1].slice(k * 2, k * 2 + 2); if (n) bits += code.toString(2).padStart(32, '0').slice(-n); }
        for (let k = 0; k * 32 < bits.length; k++) out[b * 64 + k] = parseInt(bits.slice(k * 32, k * 32 + 32).padEnd(32, '0'), 2);
        return bits.length;
      });
      return { 2: out, 3: sizes };
    },
    good,
    bad: wrong(good,
      ['drops the part of a code that goes on in the next element', ['    atomicOr(&stream[word + 1u], code << (32u + room - length));\n', '']],
      ['leaves the higher bits of the code in', ['  code &= 0xffffffffu >> (32u - length);\n', '']],
      ['mixes the new bits with the old data', ['  if (l * 32u < ends[63]) { atomicStore(&stream[first + l], 0u); }\n', '']]),
  });
}

{
  const face = `struct Params { word_count: u32, query_count: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> bits: array<u32>;
@group(0) @binding(2) var<storage, read> ranks: array<u32>;
@group(0) @binding(3) var<storage, read> queries: array<u32>;
@group(0) @binding(4) var<storage, read_write> positions: array<u32>;`;
  const good = `${face}
@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= params.query_count) { return; }
  var low = 0u;
  var high = (params.word_count + 15u) / 16u;
  while (low + 1u < high) {
    let middle = (low + high) / 2u;
    if (ranks[middle] <= queries[g.x]) { low = middle; } else { high = middle; }
  }
  var left = queries[g.x] - ranks[low];
  positions[g.x] = 0xffffffffu;
  for (var i = low * 16u; i < min(low * 16u + 16u, params.word_count); i++) {
    var word = bits[i];
    let ones = countOneBits(word);
    if (left >= ones) {
      left -= ones;
      continue;
    }
    for (; left > 0u; left--) { word &= word - 1u; }
    positions[g.x] = i * 32u + countTrailingZeros(word);
    return;
  }
}`;
  tasks.push({
    name: 'select_set_bits',
    spec: '`bits` is a bit set of `params.word_count` elements; bit p of the set is bit p % 32 (bit 0 is the lowest) of `bits[p / 32]`. To speed up the search, `ranks[b]` holds the number of set bits in all elements before `bits[b * 16]`, for every b with b * 16 < `params.word_count`. For each of the first `params.query_count` queries k, write to `positions`, at the index of the query, the position p of the set bit that has exactly k set bits before it, so k = 0 asks for the first set bit. If the set has k set bits or fewer, write 0xffffffff. Elements of `bits` from `params.word_count` on are not part of the set. The workgroup size is 64, and `params.query_count` / 64 workgroups, rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['read', u32], ['read', u32], ['write', u32]),
    cases: rand => [[1, 1, 1], [16, 40, 0.1], [17, 64, 0.02], [200, 150, 0.5], [333, 200, 0.03]].map(([words, asked, dense]) => {
      const some = k => k % 64 >= 20 && k % 64 < 55 && words > 99 ? 0 : list(32, b => rand() < dense ? 2 ** b : 0).reduce((s, x) => s + x, 0);
      const bits = list(words, some), ranks = []; let ones = 0;
      bits.forEach((x, i) => { if (i % 16 === 0) ranks.push(ones); ones += x.toString(2).replaceAll('0', '').length; });
      return { 0: [words, asked], 1: [...bits, 0xffffffff, 0xffffffff], 2: ranks, 3: list(asked, k => k === 1 ? ones : k === 2 ? ones - 1 : k === 3 ? 0xfffffffe : k % 9 === 4 ? ranks[below(rand, ranks.length)] : below(rand, ones + 1)), 4: list(asked, () => 1e9) };
    }),
    groups: c => [Math.ceil(c[0][1] / 64), 1, 1],
    js: c => { const all = []; for (let p = 0; p < c[0][0] * 32; p++) if (c[1][p >> 5] >>> p % 32 & 1) all.push(p); return { 4: c[3].map(k => all[k] ?? 0xffffffff) }; },
    good,
    bad: wrong(good,
      ['takes k = 1 as the first set bit', ['var left = queries[g.x] - ranks[low];', 'var left = max(queries[g.x], 1u) - 1u - min(ranks[low], max(queries[g.x], 1u) - 1u);']],
      ['reads on behind the end of the set', ['min(low * 16u + 16u, params.word_count)', 'low * 16u + 16u']],
      ['picks the block before when a block starts exactly at k', ['ranks[middle] <= queries[g.x]', 'ranks[middle] < queries[g.x]']]),
  });
}

{
  const face = `struct Params { a_count: u32, b_count: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> a: array<u32>;
@group(0) @binding(2) var<storage, read> b: array<u32>;
@group(0) @binding(3) var<storage, read_write> merged: array<u32>;
@group(0) @binding(4) var<storage, read_write> origins: array<u32>;`;
  const good = `${face}
@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let k = g.x;
  if (k >= params.a_count + params.b_count) { return; }
  var low = 0u;
  if (k > params.b_count) { low = k - params.b_count; }
  var high = min(k, params.a_count);
  while (low < high) {
    let middle = (low + high) / 2u;
    if (a[middle] <= b[k - 1u - middle]) { low = middle + 1u; } else { high = middle; }
  }
  let i = low;
  let j = k - low;
  var from_a = i < params.a_count;
  if (from_a && j < params.b_count) { from_a = a[i] <= b[j]; }
  if (from_a) {
    merged[k] = a[i];
    origins[k] = i;
  } else {
    merged[k] = b[j];
    origins[k] = j | 0x80000000u;
  }
}`;
  tasks.push({
    name: 'merge_sorted_lists',
    spec: 'The first `params.a_count` elements of `a` and the first `params.b_count` elements of `b` are each sorted in ascending order and may hold equal numbers. Merge them into one ascending list and write it to `merged`, from element 0 on. Among equal numbers those from `a` come first, and numbers from the same list keep their order. For each element of `merged`, write where it came from to `origins` at the same index: its index in `a`, or its index in `b` with the highest bit set as well. Either count may be 0, but not both. Elements of `a` and `b` past their counts mean nothing, and those of `merged` and `origins` past the end of the list stay as they are. The workgroup size is 64, and (`a_count` + `b_count`) / 64 workgroups, rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['read', u32], ['write', u32], ['write', u32]),
    cases: rand => [[0, 1, 9], [70, 0, 9], [64, 64, 12], [3, 200, 4000000000], [501, 322, 150]].map(([n, m, most]) => {
      const sorted = size => [...list(size, () => 1 + below(rand, most)).sort((x, y) => x - y), 0, 0];
      return { 0: [n, m], 1: sorted(n), 2: sorted(m), 3: list(n + m + 3, () => 77), 4: list(n + m + 3, () => 88) };
    }),
    groups: c => [Math.ceil((c[0][0] + c[0][1]) / 64), 1, 1],
    js: c => {
      const [n, m] = c[0], all = [...c[1].slice(0, n).map((x, i) => [x, i]), ...c[2].slice(0, m).map((x, i) => [x, 2 ** 31 + i])].sort((x, y) => x[0] - y[0] || x[1] - y[1]);
      return { 3: c[3].map((x, k) => all[k]?.[0] ?? x), 4: c[4].map((x, k) => all[k]?.[1] ?? x) };
    },
    good,
    bad: wrong(good,
      ['puts equal numbers from b first', ['a[middle] <= b[k - 1u - middle]', 'a[middle] < b[k - 1u - middle]'], ['from_a = a[i] <= b[j]', 'from_a = a[i] < b[j]']],
      ['the search may look past the end of b', ['  if (k > params.b_count) { low = k - params.b_count; }\n', '']],
      ['goes on with a when a is used up', ['var from_a = i < params.a_count;', 'var from_a = true;']]),
  });
}

{
  const face = `struct Params { bits: u32, query_count: u32, missing: u32 }
struct Slot { key: u32, value: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> slots: array<Slot>;
@group(0) @binding(2) var<storage, read> queries: array<u32>;
@group(0) @binding(3) var<storage, read_write> answers: array<u32>;
@group(0) @binding(4) var<storage, read_write> found: atomic<u32>;`;
  const good = `${face}
@compute @workgroup_size(32)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= params.query_count) { return; }
  let size = 1u << params.bits;
  let key = queries[g.x];
  var at = (key * 2654435761u) >> (32u - params.bits);
  var answer = params.missing;
  for (var n = 0u; n < size; n++) {
    let slot = slots[at];
    if (slot.key == 0xffffffffu) { break; }
    if (slot.key == key) {
      answer = slot.value;
      atomicAdd(&found, 1u);
      break;
    }
    at = (at + 1u) % size;
  }
  answers[g.x] = answer;
}`;
  tasks.push({
    name: 'look_up_hash_table',
    spec: 'The first 2^`params.bits` elements of `slots` are a hash table; `bits` is 1 to 10. The search for a key begins at the slot whose number is the highest `bits` bits of the 32-bit product key * 2654435761 (overflow is dropped). It goes on slot by slot, with slot 0 after the last one, until it meets the key or an empty slot, or has seen every slot. An empty slot has the `key` 0xffffffff. A deleted slot has 0xfffffffe, and the search goes on past it. No query has either value. For each of the first `params.query_count` queries write to `answers` the `value` of the slot with that key, or `params.missing` if the search ends without it. For every query whose key was met add 1 to `found`, which may already hold a number. The workgroup size is 32, and `query_count` / 32 workgroups, rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['read', u32], ['write', u32], ['write', u32]),
    cases: rand => [[1, 1, 1], [3, 8, 33], [6, 60, 100], [9, 470, 300], [10, 300, 256]].map(([bits, used, asked]) => {
      const size = 2 ** bits, slots = list(size, () => [0xffffffff, 5]), keys = [];
      for (let k = 0; k < used; k++) {
        const key = below(rand, 2 ** 31) * 2 + 1 - below(rand, 2); if (key > 0xfffffffd || keys.includes(key)) continue;
        let at = Math.imul(key, 2654435761) >>> 32 - bits; while (slots[at][0] !== 0xffffffff) at = (at + 1) % size;
        slots[at] = [key, below(rand, 1000)]; keys.push(key);
      }
      if (used > 8) for (const x of slots) if (x[0] !== 0xffffffff && rand() < 0.2) x[0] = 0xfffffffe;
      return { 0: [bits, asked, 1000 + below(rand, 9)], 1: [...slots, [0xffffffff, 6], [0xffffffff, 6]].flat(), 2: list(asked, k => k && rand() < 0.2 ? below(rand, 2 ** 31) : keys[below(rand, keys.length)]), 3: list(asked, () => 123456), 4: [below(rand, 9)] };
    }),
    groups: c => [Math.ceil(c[0][1] / 32), 1, 1],
    js: c => {
      const [bits, , missing] = c[0], size = 2 ** bits; let [found] = c[4];
      const answers = c[2].map(key => {
        const first = Number(BigInt(key) * 2654435761n % 2n ** 32n >> BigInt(32 - bits));
        for (let k = 0; k < size; k++) { const [x, value] = c[1].slice((first + k) % size * 2); if (x === key) { found++; return value; } if (x === 0xffffffff) break; }
        return missing;
      });
      return { 3: answers, 4: [found] };
    },
    good,
    bad: wrong(good,
      ['a deleted slot ends the search', ['if (slot.key == 0xffffffffu)', 'if (slot.key >= 0xfffffffeu)']],
      ['does not go on from the last slot to the first', ['at = (at + 1u) % size;', 'at = at + 1u;']],
      ['gives up after 8 slots', ['n < size;', 'n < min(size, 8u);']]),
  });
}

{
  const face = `struct Params { words_per_row: u32, rows: u32, birth: u32, survive: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> cells: array<u32>;
@group(0) @binding(2) var<storage, read_write> next_cells: array<u32>;`;
  const good = `${face}
fn alive(x: u32, y: u32) -> u32 {
  return (cells[y * params.words_per_row + x / 32u] >> (x % 32u)) & 1u;
}
@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= params.words_per_row || g.y >= params.rows) { return; }
  let width = params.words_per_row * 32u;
  let y = g.y;
  let up = (y + params.rows - 1u) % params.rows;
  let down = (y + 1u) % params.rows;
  var word = 0u;
  for (var bit = 0u; bit < 32u; bit++) {
    let x = g.x * 32u + bit;
    let left = (x + width - 1u) % width;
    let right = (x + 1u) % width;
    var near = alive(left, up) + alive(x, up) + alive(right, up);
    near += alive(left, y) + alive(right, y);
    near += alive(left, down) + alive(x, down) + alive(right, down);
    let rule = select(params.birth, params.survive, alive(x, y) == 1u);
    word |= ((rule >> near) & 1u) << bit;
  }
  next_cells[y * params.words_per_row + g.x] = word;
}`;
  tasks.push({
    name: 'step_packed_life',
    spec: 'Compute one step of a cellular automaton on a grid of `params.words_per_row` * 32 columns and `params.rows` rows. The cell at column x of row y is bit x % 32 (bit 0 lowest) of `cells[y * words_per_row + x / 32]`; 1 means alive. The grid wraps round at all four edges. A cell has eight neighbours: left, right, and three each in the rows above and below (in a grid of one row, both are that row itself). Let n of the eight be alive. A dead cell comes to life if bit n of `params.birth` is set; a living cell stays alive if bit n of `params.survive` is set; otherwise the cell is dead. Write the new grid to `next_cells` in the same form. The workgroup size is 8 x 8, and `words_per_row` / 8 by `rows` / 8 workgroups, both rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['write', u32]),
    cases: rand => [[1, 1, 8, 12], [1, 9, 8, 12], [2, 2, 72, 12], [3, 40, 8, 12], [9, 17, 328, 510]].map(([words, rows, birth, survive]) => ({
      0: [words, rows, birth, survive], 1: list(words * rows, () => (below(rand, 2 ** 32) & below(rand, 2 ** 32)) >>> 0), 2: list(words * rows, () => 0xdeadbeef),
    })),
    groups: c => [Math.ceil(c[0][0] / 8), Math.ceil(c[0][1] / 8), 1],
    js: c => {
      const [words, rows, birth, survive] = c[0], width = words * 32, grid = list(rows, y => list(width, x => c[1][y * words + (x >> 5)] >>> x % 32 & 1)), out = Array(words * rows).fill(0);
      grid.forEach((row, y) => row.forEach((live, x) => {
        let n = -live;
        for (const dy of [-1, 0, 1]) for (const dx of [-1, 0, 1]) n += grid[(y + dy + rows) % rows][(x + dx + width) % width];
        if ((live ? survive : birth) >> n & 1) out[y * words + (x >> 5)] += 2 ** (x % 32);
      }));
      return { 2: out };
    },
    good,
    bad: wrong(good,
      ['wraps round at the edges of each element', ['(x + width - 1u) % width', 'g.x * 32u + (bit + 31u) % 32u'], ['(x + 1u) % width', 'g.x * 32u + (bit + 1u) % 32u']],
      ['counts the cell among its neighbours', ['near += alive(left, y) + alive(right, y);', 'near += alive(left, y) + alive(x, y) + alive(right, y);']],
      ['does not wrap round from the first row to the last', ['(y + params.rows - 1u) % params.rows', 'max(y, 1u) - 1u']]),
  });
}

{
  const face = `struct Params { width: u32, height: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> kinds: array<u32>;
@group(0) @binding(2) var<storage, read_write> labels: array<u32>;`;
  const good = `${face}
var<workgroup> kind: array<u32, 256>;
var<workgroup> best: array<u32, 256>;
var<workgroup> changes: atomic<u32>;
var<workgroup> again: u32;
@compute @workgroup_size(16, 16)
fn main(@builtin(global_invocation_id) g: vec3<u32>, @builtin(local_invocation_id) p: vec3<u32>, @builtin(local_invocation_index) l: u32) {
  let at = g.y * params.width + g.x;
  let inside = g.x < params.width && g.y < params.height;
  kind[l] = 0u;
  if (inside) { kind[l] = kinds[at]; }
  best[l] = select(0xffffffffu, at, kind[l] != 0u);
  loop {
    workgroupBarrier();
    var low = best[l];
    if (kind[l] != 0u) {
      if (p.x > 0u && kind[l - 1u] == kind[l]) { low = min(low, best[l - 1u]); }
      if (p.x < 15u && kind[l + 1u] == kind[l]) { low = min(low, best[l + 1u]); }
      if (p.y > 0u && kind[l - 16u] == kind[l]) { low = min(low, best[l - 16u]); }
      if (p.y < 15u && kind[l + 16u] == kind[l]) { low = min(low, best[l + 16u]); }
    }
    workgroupBarrier();
    if (low != best[l]) { atomicAdd(&changes, 1u); }
    best[l] = low;
    workgroupBarrier();
    if (l == 0u) { again = atomicExchange(&changes, 0u); }
    if (workgroupUniformLoad(&again) == 0u) { break; }
  }
  if (inside) { labels[at] = best[l]; }
}`;
  tasks.push({
    name: 'label_tile_regions',
    spec: '`kinds` is a grid of `params.width` x `params.height` cells, row by row: cell (x, y) has the number y * width + x. Cut it into tiles of 16 x 16 cells from cell (0, 0) on; tiles at the right and bottom edges may be cut off. Find the regions of each tile by itself: two cells are in the same region if a chain of direct neighbours (left, right, above or below, not diagonal) inside the tile joins them, and all cells of the chain, both ends included, have the same kind. Write to `labels`, for each cell, the smallest cell number in its region. A cell of kind 0 belongs to no region and gets 0xffffffff. One workgroup is started for each tile, `width` / 16 by `height` / 16 of them, both rounded up; choose its size yourself.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', u32], ['write', u32]),
    cases: rand => [[1, 1], [16, 16], [17, 5], [40, 33], [30, 50]].map(([w, h]) => ({
      0: [w, h], 1: list(w * h, i => { const x = i % w, y = Math.floor(i / w); return w === 16 || w === 30 && y < 16 ? (y % 2 === 0 || x % 16 === (y % 4 === 1 ? 15 : 0) ? 7 : 0) : w === 1 ? 3 : [0, 1, 1, 2, 2][below(rand, 5)]; }), 2: list(w * h, () => 65535),
    })),
    groups: c => [Math.ceil(c[0][0] / 16), Math.ceil(c[0][1] / 16), 1],
    js: c => {
      const [w, h] = c[0], out = Array(w * h).fill(0xffffffff);
      for (let i = 0; i < w * h; i++) if (c[1][i] && out[i] === 0xffffffff) for (const todo = [i]; todo.length;) {
        const k = todo.pop(), x = k % w, y = (k - x) / w; if (out[k] === i) continue; out[k] = i;
        for (const [u, v] of [[x - 1, y], [x + 1, y], [x, y - 1], [x, y + 1]]) if (u >= 0 && v >= 0 && u < w && v < h && u >> 4 === x >> 4 && v >> 4 === y >> 4 && c[1][v * w + u] === c[1][i]) todo.push(v * w + u);
      }
      return { 2: out };
    },
    good,
    bad: wrong(good,
      ['joins the end of a tile row to the start of the next', ['p.x > 0u && kind[l - 1u]', 'l > 0u && kind[l - 1u]'], ['p.x < 15u && kind[l + 1u]', 'l < 255u && kind[l + 1u]']],
      ['joins cells of different kinds', ['kind[l - 1u] == kind[l]', 'kind[l - 1u] != 0u'], ['kind[l + 1u] == kind[l]', 'kind[l + 1u] != 0u'], ['kind[l - 16u] == kind[l]', 'kind[l - 16u] != 0u'], ['kind[l + 16u] == kind[l]', 'kind[l + 16u] != 0u']],
      ['stops after one round', ['workgroupUniformLoad(&again) == 0u', 'workgroupUniformLoad(&again) < 256u']]),
  });
}

{
  const face = `struct Params { width: u32, height: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read_write> grains: array<u32>;
@group(0) @binding(2) var<storage, read_write> toppled: u32;`;
  const good = `${face}
var<workgroup> pile: array<u32, 256>;
var<workgroup> given: array<u32, 256>;
var<workgroup> moves: atomic<u32>;
var<workgroup> total: u32;
var<workgroup> busy: u32;
@compute @workgroup_size(16, 16)
fn main(@builtin(local_invocation_id) p: vec3<u32>, @builtin(local_invocation_index) l: u32) {
  let inside = p.x < params.width && p.y < params.height;
  let at = p.y * params.width + p.x;
  if (inside) { pile[l] = grains[at]; }
  loop {
    given[l] = pile[l] / 4u;
    atomicAdd(&moves, given[l]);
    workgroupBarrier();
    if (l == 0u) {
      busy = atomicExchange(&moves, 0u);
      total += busy;
    }
    if (workgroupUniformLoad(&busy) == 0u) { break; }
    var got = 0u;
    if (p.x > 0u) { got += given[l - 1u]; }
    if (p.x < 15u) { got += given[l + 1u]; }
    if (p.y > 0u) { got += given[l - 16u]; }
    if (p.y < 15u) { got += given[l + 16u]; }
    if (inside) { pile[l] = pile[l] % 4u + got; }
    workgroupBarrier();
  }
  if (inside) { grains[at] = pile[l]; }
  if (l == 0u) { toppled = total; }
}`;
  tasks.push({
    name: 'settle_sandpile',
    spec: '`grains` holds the number of grains, at most 16 at the start, on each cell of a grid of `params.width` x `params.height` cells; width and height are 1 to 16. Cell (x, y) is element y * width + x. A cell with 4 grains or more can topple: it loses 4 grains, and each of its direct neighbours (left, right, above and below) gets one. Grains that would leave the grid are gone. Go on until no cell can topple; the final grid and the number of topplings do not depend on the order. Write the final grid back to `grains`. Write to `toppled` how many topplings of a single cell there were in all, where a cell that loses 8 grains has toppled twice. Exactly one workgroup is started for the whole grid; choose its size yourself.',
    interface: face,
    buffers: buffers(['uniform', u32], ['write', u32], ['write', u32]),
    cases: rand => [[1, 1, 9], [16, 1, 12], [5, 7, 10], [16, 16, 5], [11, 16, 6]].map(([w, h, most]) => ({
      0: [w, h], 1: list(w * h, k => k === w * h >> 1 ? 4 + most : below(rand, most + 1)), 2: [55555],
    })),
    groups: () => [1, 1, 1],
    js: c => {
      const [w, h] = c[0], pile = c[1]; let count = 0;
      for (let k; (k = pile.findIndex(x => x > 3)) >= 0; count++) {
        const x = k % w, y = (k - x) / w; pile[k] -= 4;
        if (x) pile[k - 1]++; if (x < w - 1) pile[k + 1]++; if (y) pile[k - w]++; if (y < h - 1) pile[k + w]++;
      }
      return { 1: pile, 2: [count] };
    },
    good,
    bad: wrong(good,
      ['cells outside the grid collect grains and give them back', ['if (inside) { pile[l] = pile[l] % 4u + got; }', 'pile[l] = pile[l] % 4u + got;']],
      ['a cell gives one grain to each side however many it loses', ['given[l] = pile[l] / 4u;', 'given[l] = min(pile[l] / 4u, 1u);']],
      ['a cell topples only from 5 grains on', ['given[l] = pile[l] / 4u;', 'given[l] = select(pile[l] / 4u, 0u, pile[l] == 4u);']]),
  });
}

{
  const face = `struct Params { pull: vec2<f32>, rest: f32, count: u32, rounds: u32 }
struct Point { place: vec2<f32>, before: vec2<f32> }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read_write> points: array<Point>;`;
  const good = `${face}
var<workgroup> places: array<vec2<f32>, 64>;
@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) l: u32, @builtin(workgroup_id) w: vec3<u32>) {
  let i = w.x * params.count + l;
  var start = vec2<f32>(0.0);
  if (l < params.count) {
    start = points[i].place;
    places[l] = start;
    if (l > 0u) { places[l] = start + (start - points[i].before) + params.pull; }
  }
  workgroupBarrier();
  for (var pass_number = 0u; pass_number < params.rounds * 2u; pass_number++) {
    if (l % 2u == pass_number % 2u && l + 1u < params.count) {
      let link = places[l + 1u] - places[l];
      let size = length(link);
      let fix = link * ((size - params.rest) / size);
      if (l == 0u) {
        places[1] -= fix;
      } else {
        places[l] += 0.5 * fix;
        places[l + 1u] -= 0.5 * fix;
      }
    }
    workgroupBarrier();
  }
  if (l < params.count) { points[i] = Point(places[l], start); }
}`;
  tasks.push({
    name: 'step_ropes',
    spec: 'Move ropes by one time step. Each rope is `params.count` points (1 to 64) in a row in `points`; rope r begins at element r * count. First every point except point 0 of its rope moves to place + (place - before) + `params.pull`. Then do `params.rounds` rounds. Each round corrects the pairs (0, 1), (2, 3), ... of the rope and after them, from the corrected places, the pairs (1, 2), (3, 4), .... To correct a pair, move both points by the same amount along the line between them so that their distance becomes `params.rest`; in a pair with point 0, only the other point moves. The points of a pair never coincide. At the end store the new `place`, and in `before` the place at the start of the step, for point 0 too. One workgroup is started for each rope; choose its size yourself.',
    interface: face,
    buffers: buffers(['uniform', [f32, f32, f32, u32, u32]], ['write', f32]),
    cases: rand => [[1, 1, 3], [2, 3, 1], [7, 2, 4], [64, 2, 10], [33, 3, 0]].map(([n, ropes, rounds]) => ({
      0: [0.02, 0.1 + rand() / 10, 1, n, rounds],
      1: list(ropes, () => { let x = rand() * 5, y = rand() * 5; return list(n, () => { const turn = rand() * 2 - 1; x += Math.cos(turn); y += Math.sin(turn); return [x, y, x + rand() - 0.5, y + rand() - 0.5]; }); }).flat(2),
    })),
    groups: c => [c[1].length / 4 / c[0][3], 1, 1],
    js: c => {
      const [px, py, rest, n, rounds] = c[0], out = [];
      for (let from = 0; from < c[1].length; from += n * 4) {
        const old = list(n, k => c[1].slice(from + k * 4, from + k * 4 + 4)), now = old.map(([x, y, u, v], k) => k ? [2 * x - u + px, 2 * y - v + py] : [x, y]);
        for (let r = 0; r < rounds; r++) for (const first of [0, 1]) for (let k = first; k + 1 < n; k += 2) {
          const [p, q] = [now[k], now[k + 1]], dx = q[0] - p[0], dy = q[1] - p[1], size = Math.hypot(dx, dy), off = (size - rest) / size, share = k ? 0.5 : 0;
          now[k] = [p[0] + dx * off * share, p[1] + dy * off * share]; now[k + 1] = [q[0] - dx * off * (1 - share), q[1] - dy * off * (1 - share)];
        }
        now.forEach((p, k) => out.push(...p, old[k][0], old[k][1]));
      }
      return { 1: out };
    },
    tol: 3e-4,
    good,
    bad: wrong(good,
      ['point 0 moves with its pair', ['if (l == 0u) {\n        places[1] -= fix;', 'if (l == 64u) {\n        places[1] -= fix;']],
      ['corrects the odd pairs first', ['l % 2u == pass_number % 2u', 'l % 2u != pass_number % 2u']],
      ['stores the moved place as the one before', ['start = points[i].place;\n    places[l] = start;\n    if (l > 0u) { places[l] = start + (start - points[i].before) + params.pull; }', 'start = points[i].place;\n    if (l > 0u) { start += start - points[i].before + params.pull; }\n    places[l] = start;']]),
  });
}

{
  const face = `struct Params { width: u32, height: u32, count: u32 }
struct Triangle { a: vec2<i32>, b: vec2<i32>, c: vec2<i32>, depth: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> triangles: array<Triangle>;
@group(0) @binding(2) var<storage, read_write> nearest: array<atomic<u32>>;`;
  const good = `${face}
fn side(a: vec2<i32>, b: vec2<i32>, p: vec2<i32>) -> i32 {
  return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x);
}
fn within(a: vec2<i32>, b: vec2<i32>, p: vec2<i32>) -> bool {
  let s = side(a, b, p);
  return s > 0 || (s == 0 && b.y < a.y);
}
@compute @workgroup_size(16)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= params.count) { return; }
  let t = triangles[g.x];
  let a = t.a * 2;
  var b = t.b * 2;
  var c = t.c * 2;
  let area = side(a, b, c);
  if (area == 0) { return; }
  if (area < 0) { b = t.c * 2; c = t.b * 2; }
  let low = max(min(t.a, min(t.b, t.c)), vec2<i32>(0));
  let high = min(max(t.a, max(t.b, t.c)), vec2<i32>(i32(params.width), i32(params.height)));
  for (var y = low.y; y < high.y; y++) {
    for (var x = low.x; x < high.x; x++) {
      let p = vec2<i32>(2 * x + 1, 2 * y + 1);
      if (within(a, b, p) && within(b, c, p) && within(c, a, p)) {
        atomicMin(&nearest[u32(y) * params.width + u32(x)], t.depth * 65536u + g.x);
      }
    }
  }
}`;
  tasks.push({
    name: 'rasterise_triangles',
    spec: 'Draw the first `params.count` triangles into a grid of `params.width` x `params.height` pixels; pixel (x, y) is element y * width + x of `nearest`, and its centre is at (x + 0.5, y + 0.5). The corners are whole numbers from -100 to 100, in either turning direction, and can lie off the grid. A triangle covers a pixel if the centre lies on the segment that the triangle cuts out of the horizontal line through this centre, left end (smaller x) included, right end excluded; decide this exactly. A triangle without area covers nothing. The key of triangle t is `depth` * 65536 + t, with `depth` below 65536. Each element of `nearest` ends up as the smallest of its old content and the keys of all triangles that cover the pixel. The workgroup size is 16, and `params.count` / 16 workgroups, rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', [i32, i32, i32, i32, i32, i32, u32, u32]], ['write', u32]),
    cases: rand => {
      const none = 0xffffffff, corner = (w, h) => [below(rand, w * 2) - (w >> 1), below(rand, h * 2) - (h >> 1)];
      return [
        { 0: [1, 1, 1], 1: [0, 0, 1, 1, 0, 1, 3, 0], 2: [none] },
        { 0: [8, 8, 4], 1: [0, 0, 8, 0, 8, 8, 5, 0, 0, 0, 0, 8, 8, 8, 6, 0, 1, 7, 7, 1, 7, 7, 5, 0, 2, 2, 4, 4, 6, 6, 0, 0], 2: list(64, k => k % 5 ? none : 6 * 65536) },
        ...[[20, 13, 17, 4], [37, 30, 40, 100], [48, 48, 5, 65535]].map(([w, h, n, deep]) => ({ 0: [w, h, n], 1: list(n, k => [...corner(w, h), ...corner(w, h), ...corner(w, h), k === 1 ? 65535 : below(rand, deep), 0]).flat(), 2: list(w * h, () => rand() < 0.1 ? 65536 : none) })),
        { 0: [10, 6, 2], 1: [-100, -99, 100, 100, -100, 100, 9, 0, -100, -100, 100, -100, 100, 100, 9, 0], 2: Array(60).fill(none) },
      ];
    },
    groups: c => [Math.ceil(c[0][2] / 16), 1, 1],
    js: c => {
      const [w, h, n] = c[0];
      for (let t = 0; t < n; t++) {
        const f = c[1].slice(t * 8, t * 8 + 8), corners = [[f[0], f[1]], [f[2], f[3]], [f[4], f[5]]];
        for (let y = 0; y < h; y++) {
          const cuts = []; corners.forEach(([ax, ay], k) => { const [bx, by] = corners[(k + 1) % 3]; if (ay > y !== by > y) cuts.push(ax + (y + 0.5 - ay) * (bx - ax) / (by - ay)); });
          if (cuts.length) for (let x = 0; x < w; x++) if (x + 0.5 >= Math.min(...cuts) && x + 0.5 < Math.max(...cuts)) c[2][y * w + x] = Math.min(c[2][y * w + x], f[6] * 65536 + t);
        }
      }
      return { 2: c[2] };
    },
    good,
    bad: wrong(good,
      ['leaves out triangles that turn the other way', ['  if (area < 0) { b = t.c * 2; c = t.b * 2; }\n', '']],
      ['covers centres on every edge', ['s > 0 || (s == 0 && b.y < a.y)', 's >= 0']],
      ['pixels left of the grid end up in the row before', ['let low = max(min(t.a, min(t.b, t.c)), vec2<i32>(0));', 'let low = max(min(t.a, min(t.b, t.c)), vec2<i32>(-100, 0));']]),
  });
}

{
  const face = `struct Params { width: u32, height: u32, count: u32 }
struct Line { start: vec2<i32>, end: vec2<i32>, weight: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> lines: array<Line>;
@group(0) @binding(2) var<storage, read_write> hits: array<atomic<u32>>;`;
  const good = `${face}
fn round_quotient(a: i32, n: i32) -> i32 {
  let top = 2 * a + n;
  let low = top / (2 * n);
  return low - select(0, 1, top % (2 * n) < 0);
}
@compute @workgroup_size(16)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= params.count) { return; }
  let line = lines[g.x];
  let way = line.end - line.start;
  let steps = max(abs(way.x), abs(way.y));
  for (var t = 0; t <= steps; t++) {
    var p = line.start;
    if (steps > 0) { p += vec2<i32>(round_quotient(t * way.x, steps), round_quotient(t * way.y, steps)); }
    if (p.x < 0 || p.y < 0 || p.x >= i32(params.width) || p.y >= i32(params.height)) { continue; }
    atomicAdd(&hits[u32(p.y) * params.width + u32(p.x)], line.weight);
  }
}`;
  tasks.push({
    name: 'draw_weighted_lines',
    spec: 'Draw the first `params.count` lines into a grid of `params.width` x `params.height` counters; counter (x, y) is `hits[y * width + x]`. Let (dx, dy) be `end` - `start`, and n the larger of |dx| and |dy|. The line has n + 1 pixels, for t = 0 to n: x is `start.x` + t * dx / n and y is `start.y` + t * dy / n, computed exactly and rounded to the nearest whole number, halves up (2.5 to 3, -2.5 to -2). If n is 0, the line is the pixel `start`. Add the `weight` of the line to the counter of each of its pixels; `hits` already holds counts, which stay part of the sum. Coordinates are between -1000 and 1000; pixels off the grid are left out. No sum overflows. The workgroup size is 16, and `params.count` / 16 workgroups, rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', [i32, i32, i32, i32, u32, u32]], ['write', u32]),
    cases: rand => [[1, 1, 1, 0], [9, 7, 16, 0], [40, 25, 50, 15], [64, 64, 33, 400], [31, 3, 17, 6]].map(([w, h, n, off]) => {
      const end = () => [below(rand, w + 2 * off) - off, below(rand, h + 2 * off) - off];
      const fixed = off ? [[0, 0, 8, 4, 1, 0], [8, 4, 0, 0, 10, 0], [2, 1, -4, -2, 100, 0]] : [[0, 0, 0, 0, 3, 0]];
      return { 0: [w, h, n], 1: list(n, k => fixed[k] ?? [...end(), ...end(), 1 + below(rand, 50), 0]).flat(), 2: list(w * h, () => below(rand, 9)) };
    }),
    groups: c => [Math.ceil(c[0][2] / 16), 1, 1],
    js: c => {
      const [w, h, count] = c[0];
      for (let k = 0; k < count; k++) {
        const [x0, y0, x1, y1, weight] = c[1].slice(k * 6, k * 6 + 5), n = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0));
        for (let t = 0; t <= n; t++) {
          const x = x0 + Math.floor((n && t * (x1 - x0) / n) + 0.5), y = y0 + Math.floor((n && t * (y1 - y0) / n) + 0.5);
          if (x >= 0 && y >= 0 && x < w && y < h) c[2][y * w + x] += weight;
        }
      }
      return { 2: c[2] };
    },
    good,
    bad: wrong(good,
      ['rounds towards zero on the negative side', ['return low - select(0, 1, top % (2 * n) < 0);', 'return low;']],
      ['leaves out the last pixel', ['t <= steps', 't < max(steps, 1)']],
      ['pixels off the right edge end up in the next row', ['p.x >= i32(params.width) || p.y >= i32(params.height)', 'p.y * i32(params.width) + p.x >= i32(params.width * params.height)']]),
  });
}

{
  const face = `struct Params { tiles_x: u32, tiles_y: u32, disc_count: u32 }
struct Disc { x: i32, y: i32, radius: i32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> discs: array<Disc>;
@group(0) @binding(2) var<storage, read_write> counts: array<u32>;
@group(0) @binding(3) var<storage, read_write> entries: array<u32>;
@group(0) @binding(4) var<storage, read_write> dropped: atomic<u32>;`;
  const good = `${face}
@compute @workgroup_size(4, 4)
fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= params.tiles_x || g.y >= params.tiles_y) { return; }
  let tile = g.y * params.tiles_x + g.x;
  let low = vec2<i32>(g.xy) * 16;
  var count = 0u;
  for (var k = 0u; k < params.disc_count; k++) {
    let middle = vec2<i32>(discs[k].x, discs[k].y);
    let off = middle - clamp(middle, low, low + 16);
    if (off.x * off.x + off.y * off.y > discs[k].radius * discs[k].radius) { continue; }
    if (count < 8u) {
      entries[tile * 8u + count] = k;
      count++;
    } else {
      atomicAdd(&dropped, 1u);
    }
  }
  counts[tile] = count;
}`;
  tasks.push({
    name: 'list_discs_by_tile',
    spec: 'Tile (i, j) of `params.tiles_x` x `params.tiles_y` tiles is the square from (16 i, 16 j) to (16 i + 16, 16 j + 16), edges included, and has the number T = j * tiles_x + i. A disc touches a tile if the distance from its centre (x, y) to the nearest point of the tile is at most `radius`, which may be 0. For each tile write the indices of the discs that touch it, in ascending order, to `entries[T * 8]` and after, but only the 8 lowest; for every further disc add 1 to `dropped`, which may already hold a number. Write how many indices the tile got to `counts[T]`; unused places in `entries` stay as they are. Only the first `params.disc_count` discs count. The workgroup size is 4 x 4, and `tiles_x` / 4 by `tiles_y` / 4 workgroups, both rounded up, are started.',
    interface: face,
    buffers: buffers(['uniform', u32], ['read', i32], ['write', u32], ['write', u32], ['write', u32]),
    cases: rand => [[1, 1, 1, 0], [3, 2, 4, 5], [4, 5, 30, 20], [9, 6, 60, 40], [5, 5, 100, 9]].map(([w, h, n, most]) => {
      const fixed = [[24, 8, 8], [40, 25, 9], [-3, -4, 5], [16, 16, 0]];
      return { 0: [w, h, n], 1: [...list(n, k => n === 1 ? [16, 5, 0] : fixed[k] ?? [below(rand, w * 16 + 20) - 10, below(rand, h * 16 + 20) - 10, below(rand, most + 1)]), [8, 8, 50]].flat(), 2: list(w * h, () => 333), 3: list(w * h * 8, () => 444), 4: [below(rand, 10)] };
    }),
    groups: c => [Math.ceil(c[0][0] / 4), Math.ceil(c[0][1] / 4), 1],
    js: c => {
      const [w, h, n] = c[0], away = (x, low) => x < low ? low - x : x > low + 16 ? x - low - 16 : 0; let [lost] = c[4];
      const counts = c[2].map((_, tile) => {
        const i = tile % w, j = (tile - i) / w, all = list(n, k => k).filter(k => { const [x, y, r] = c[1].slice(k * 3, k * 3 + 3); return away(x, i * 16) ** 2 + away(y, j * 16) ** 2 <= r * r; });
        all.slice(0, 8).forEach((k, at) => { c[3][tile * 8 + at] = k; }); lost += Math.max(0, all.length - 8);
        return Math.min(all.length, 8);
      });
      return { 2: counts, 3: c[3], 4: [lost] };
    },
    good,
    bad: wrong(good,
      ['tests the square around the disc', ['off.x * off.x + off.y * off.y > discs[k].radius * discs[k].radius', 'max(abs(off.x), abs(off.y)) > discs[k].radius']],
      ['leaves out a disc that only just touches', ['off.y * off.y > discs[k]', 'off.y * off.y >= discs[k]']],
      ['takes discs past the last one', ['k < params.disc_count', 'k < arrayLength(&discs)']]),
  });
}

{
  const face = `struct Params { columns: u32, rows: u32, cell_size: i32, count: u32 }
@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> positions: array<vec2<i32>>;
@group(0) @binding(2) var<storage, read_write> cell_starts: array<u32>;
@group(0) @binding(3) var<storage, read_write> members: array<u32>;`;
  const good = `${face}
var<workgroup> home: array<u32, 256>;
var<workgroup> sizes: array<atomic<u32>, 256>;
@compute @workgroup_size(64)
fn main(@builtin(local_invocation_index) l: u32) {
  let cells = params.columns * params.rows;
  let last = vec2<i32>(i32(params.columns), i32(params.rows)) - 1;
  for (var p = l; p < params.count; p += 64u) {
    let at = vec2<u32>(clamp(positions[p] / params.cell_size, vec2<i32>(0), last));
    home[p] = at.y * params.columns + at.x;
    atomicAdd(&sizes[home[p]], 1u);
  }
  workgroupBarrier();
  for (var c = l; c <= cells; c += 64u) {
    var before = 0u;
    for (var k = 0u; k < c; k++) { before += atomicLoad(&sizes[k]); }
    cell_starts[c] = before;
  }
  storageBarrier();
  for (var p = l; p < params.count; p += 64u) {
    var rank = 0u;
    for (var q = 0u; q < p; q++) {
      if (home[q] == home[p]) { rank++; }
    }
    members[cell_starts[home[p]] + rank] = p;
  }
}`;
  tasks.push({
    name: 'build_cell_lists',
    spec: 'Sort points into the cells of a grid with `params.columns` x `params.rows` cells, at most 256 in all. Only the first `params.count` positions count; there are 0 to 256 of them. The column of a point is x / `params.cell_size` and its row is y / `cell_size`, both rounded down; a column or row off the grid is replaced by the nearest one on the grid. Cell (column, row) has the number row * columns + column. Write to `members` the indices of all points, first those in cell 0, then those in cell 1, and so on, and within a cell in ascending order. Write to `cell_starts[c]` where the list of cell c begins in `members`, also for empty cells, and to `cell_starts[columns * rows]` the number of points. Exactly one workgroup is started and does everything; choose its size yourself.',
    interface: face,
    buffers: buffers(['uniform', [u32, u32, i32, u32]], ['read', i32], ['write', u32], ['write', u32]),
    cases: rand => [[1, 1, 5, 1], [3, 2, 10, 0], [4, 7, 10, 65], [16, 16, 3, 256], [6, 5, 7, 200]].map(([w, h, size, n]) => ({
      0: [w, h, size, n], 1: list(n + 2, () => [below(rand, w * size + 20) - 10, below(rand, h * size + 20) - 10]).flat(), 2: list(w * h + 1, () => 5555), 3: list(n + 2, () => 6666),
    })),
    groups: () => [1, 1, 1],
    js: c => {
      const [w, h, size, n] = c[0], cells = list(w * h, () => []), on = (x, most) => Math.min(Math.max(Math.floor(x / size), 0), most - 1);
      for (let p = 0; p < n; p++) cells[on(c[1][p * 2 + 1], h) * w + on(c[1][p * 2], w)].push(p);
      return { 2: [...cells, []].map((_, k) => cells.slice(0, k).flat().length), 3: [...cells.flat(), ...c[3].slice(n)] };
    },
    good,
    bad: wrong(good,
      ['points right of the grid go to the next row', ['vec2<i32>(0), last)', 'vec2<i32>(0), vec2<i32>(100000, last.y))']],
      ['lists the points of a cell backwards', ['for (var q = 0u; q < p; q++)', 'for (var q = p + 1u; q < params.count; q++)']],
      ['gives the end of each cell instead of its start', ['cell_starts[c] = before;', 'cell_starts[c] = before + atomicLoad(&sizes[min(c, cells - 1u)]);']]),
  });
}
