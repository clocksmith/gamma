// Correct WGSL helpers, each with an independent JavaScript reference and hand-written broken versions.
// None shares a name or a task with ../tasks.mjs or ../repairs/bank.mjs. The last function in the code is the one asked for.
// add(spec, code, domains, reference, broken, options). A broken version is [label, from, to, ...], replacing text that
// occurs once in the code, or [label, code] when it is written out in full.
export const bank = [];
const dom = t => (lo, hi, ...edge) => ({ t, lo, hi, edge: [lo, hi, ...edge] });
const u = dom('u32'), i = dom('i32'), f = dom('f32');
const ANY = u(0, 0xffffffff, 1, 2, 3, 0x7fffffff, 0x80000000, 0x80000001, 0xfffffffe, 0xffff, 0x10000, 0xdeadbeef);
const INT = i(-2147483648, 2147483647, 0, 1, -1, 2, -2, -2147483647, 2147483646, 65536, -65536), SMALL = i(-9, 9, 0, 1, -1, 2), UNIT = f(0, 1);
function add(spec, good, doms, js, broken, { tol = 1e-4, also = [], fix = a => a } = {}) {
  const [, name, list, ret] = [...good.matchAll(/fn (\w+)\((.*)\) -> ([\w<>]+) \{/g)].at(-1);
  const params = list.split(/, (?=\w+:)/).map(p => p.split(': ')[1]);
  if (params.length !== doms.length) throw Error(name + ': one domain per parameter');
  const bad = broken.map(([how, ...parts]) => ({ how, code: parts.length === 1 ? parts[0] : edit(name + ' ' + how, good, parts) }));
  bank.push({ name, spec, params, ret, good, doms, js, bad, tol, also, fix });
}
function edit(id, code, parts) {
  // All places are found in the correct code first, so two texts can be exchanged.
  const spots = [];
  for (let k = 0; k < parts.length; k += 2) {
    if (code.split(parts[k]).length !== 2) throw Error(`${id}: "${parts[k]}" does not occur once`);
    spots.push([code.indexOf(parts[k]), parts[k].length, parts[k + 1]]);
  }
  spots.sort((a, b) => b[0] - a[0]);
  spots.forEach(([at, n], k) => { if (k && at + n > spots[k - 1][0]) throw Error(id + ': edits overlap'); });
  return spots.reduce((s, [at, n, to]) => s.slice(0, at) + to + s.slice(at + n), code);
}
// Plain arithmetic for the references: exact integers through BigInt, vectors as arrays.
const B = BigInt, N = Number, W = 2 ** 32, MAX = 2147483647, MIN = -2147483648;
const u32 = x => N(B.asUintN(32, B(x)));
const bin = (x, n = 32) => x.toString(2).padStart(n, '0'), low = (x, n = 32) => [...bin(x, n)].reverse().map(N);
const clamp = (x, a, b) => Math.min(Math.max(x, a), b), range = n => Array.from({ length: n }, (_, k) => k);
const dot = (a, b) => a.reduce((s, x, k) => s + x * b[k], 0), len = a => Math.hypot(...a), sub = (a, b) => a.map((x, k) => x - b[k]);
const plus = (a, b, s = 1) => a.map((x, k) => x + s * b[k]), unit = a => a.map(x => x / len(a)), mix = (a, b, t) => a + (b - a) * t;
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const sum = a => a.reduce((s, x) => s + x, 0), up = a => [...a].sort((x, y) => x - y);

// Bits
add('Return the smallest integer larger than x that has the same number of 1 bits as x. Return 0 if x is 0 or no larger u32 has that many.', `fn next_same_count(x: u32) -> u32 {
  if (x == 0u) { return 0u; }
  let low = x & (~x + 1u);
  let carry = x + low;
  if (carry < x) { return 0u; }
  let ones = ((x ^ carry) >> 2u) / low;
  return carry | ones;
}`, [u(0, 0xffffffff, 1, 2, 3, 6, 0x80000000, 0xc0000000, 0x7fffffff, 0xfffffffe, 0xbfffffff)], x => { const b = '0' + bin(x), k = b.lastIndexOf('01'); if (!x || k <= 0 && b[0] + b[1] === '01') return 0; const t = [...b.slice(k + 2)].sort().join(''); return parseInt(b.slice(0, k) + '10' + t, 2); }, [
  ['wrong formula', 'let ones = ((x ^ carry) >> 2u) / low;\n', '', 'return carry | ones;', 'return carry | (low - 1u);'],
  ['overflow', '  if (carry < x) { return 0u; }\n', '', '((x ^ carry) >> 2u) / low', '((x ^ carry) / low) >> 1u'],
  ['wrong shift', '((x ^ carry) >> 2u) / low', '(x ^ carry) >> 2u', 'carry | ones', 'carry + ones / 2u'],
]);
add('Return the length of the longest run of consecutive 1 bits in x. Return 0 for x = 0 and 32 when every bit is 1.', `fn longest_run(x: u32) -> u32 {
  var best = 0u;
  var now = 0u;
  for (var k = 0u; k < 32u; k++) {
    if (((x >> k) & 1u) == 1u) {
      now += 1u;
      best = max(best, now);
    } else {
      now = 0u;
    }
  }
  return best;
}`, [ANY], x => Math.max(...bin(x).split('0').map(s => s.length)), [
  ['state not reset', '    } else {\n      now = 0u;\n', ''],
  ['last element', '      best = max(best, now);\n', '', '      now = 0u;', '      best = max(best, now);\n      now = 0u;'],
  ['wrong initial value', 'var best = 0u', 'var best = 1u', 'k < 32u', 'k < 31u'],
]);
add('Return the position of the 1 bit of x that has exactly n other 1 bits below it. Return 32 if x has n or fewer 1 bits.', `fn nth_one(x: u32, n: u32) -> u32 {
  var left = n;
  for (var k = 0u; k < 32u; k++) {
    if (((x >> k) & 1u) == 1u) {
      if (left == 0u) { return k; }
      left -= 1u;
    }
  }
  return 32u;
}`, [ANY, u(0, 33, 1, 2, 7, 15, 31, 32)], (x, n) => low(x).flatMap((b, k) => b ? [k] : [])[n] ?? 32, [
  ['update order', '      if (left == 0u) { return k; }\n      left -= 1u;', '      left -= 1u;\n      if (left == 0u) { return k; }'],
  ['loop bound', `fn nth_one(x: u32, n: u32) -> u32 {
  var rest = x;
  for (var k = 1u; k < n; k++) {
    rest = rest & (rest - 1u);
  }
  return firstTrailingBit(rest);
}`],
  ['wrong direction', '(x >> k)', '(x >> (31u - k))', 'return k;', 'return 31u - k;'],
]);
add('Count the places where two neighbouring bits of x differ. There are 31 neighbouring pairs; bit 31 and bit 0 are not neighbours.', `fn bit_changes(x: u32) -> u32 {
  let d = x ^ (x >> 1u);
  return countOneBits(d & 0x7fffffffu);
}`, [ANY], x => (bin(x).match(/(?=01|10)/g) ?? []).length, [
  ['missing mask', 'd & 0x7fffffffu', 'd'],
  ['missing mask', `fn bit_changes(x: u32) -> u32 {
  let turned = (x >> 1u) | (x << 31u);
  return countOneBits(x ^ turned);
}`],
  ['loop bound', `fn bit_changes(x: u32) -> u32 {
  var n = 0u;
  var last = 0u;
  for (var k = 0u; k < 31u; k++) {
    let b = (x >> k) & 1u;
    if (b != last) { n += 1u; }
    last = b;
  }
  return n;
}`],
]);
add('Return 1 if the 32 bits of x read the same from both ends, otherwise 0.', `fn bit_palindrome(x: u32) -> u32 {
  for (var k = 0u; k < 16u; k++) {
    let a = (x >> k) & 1u;
    let b = (x >> (31u - k)) & 1u;
    if (a != b) { return 0u; }
  }
  return 1u;
}`, [ANY], x => +([...bin(x)].reverse().join('') === bin(x)), [
  ['off by one', '31u - k', '32u - k', 'var k = 0u', 'var k = 1u'],
  ['stale value', '  for', '  var same = 1u;\n  for', 'if (a != b) { return 0u; }', 'same = select(0u, 1u, a == b);', 'return 1u', 'return same'],
  ['wrong algorithm', `fn bit_palindrome(x: u32) -> u32 {
  let low = x & 0xffffu;
  let high = x >> 16u;
  return select(0u, 1u, low == high);
}`],
], { also: [0x80000001, 0xf00ff00f, 0x12344c48 >>> 0, 0x12342c48, 0xabcdabcd, 0x18000018, 0xff0000ff, 0x40000002].map(x => [x]) });
add('Exchange bit i and bit j of x and return the result. i and j are from 0 to 31 and may be equal.', `fn swap_bits(x: u32, i: u32, j: u32) -> u32 {
  let a = (x >> i) & 1u;
  let b = (x >> j) & 1u;
  let d = a ^ b;
  return x ^ ((d << i) | (d << j));
}`, [ANY, u(0, 31, 1, 7, 16), u(0, 31, 2, 7, 15)], (x, i, j) => { const b = low(x); [b[i], b[j]] = [b[j], b[i]]; return parseInt(b.reverse().join(''), 2); }, [
  ['equal inputs', '(d << i) | (d << j)', '(1u << i) ^ (1u << j)', 'let d = a ^ b;\n', ''],
  ['wrong formula', '  let d = a ^ b;\n', '', 'x ^ ((d << i) | (d << j))', 'x | (b << i) | (a << j)'],
  ['stale value', `fn swap_bits(x: u32, i: u32, j: u32) -> u32 {
  var r = x;
  r = (r & ~(1u << i)) | (((r >> j) & 1u) << i);
  r = (r & ~(1u << j)) | (((r >> i) & 1u) << j);
  return r;
}`],
]);
add('Reverse the order of the low n bits of x and clear all higher bits. n is from 0 to 32, and the result is 0 for n = 0.', `fn reverse_low(x: u32, n: u32) -> u32 {
  if (n == 0u) { return 0u; }
  return reverseBits(x) >> (32u - n);
}`, [ANY, u(0, 32, 1, 8, 31)], (x, n) => n ? parseInt(low(x).slice(0, n).join(''), 2) : 0, [
  ['missing zero case', '  if (n == 0u) { return 0u; }\n', ''],
  ['loop bound', `fn reverse_low(x: u32, n: u32) -> u32 {
  var r = 0u;
  for (var k = 0u; k < n; k++) {
    r = r | (((x >> k) & 1u) << (n - k));
  }
  return r;
}`],
  ['missing mask', `fn reverse_low(x: u32, n: u32) -> u32 {
  var r = x;
  for (var k = 0u; k < n / 2u; k++) {
    let d = ((x >> k) ^ (x >> (n - 1u - k))) & 1u;
    r = r ^ ((d << k) | (d << (n - 1u - k)));
  }
  return r;
}`],
]);
add('Collect the bits of x at the positions where mask has a 1 and pack them together into the lowest bits of the result, keeping their order. All other result bits are 0.', `fn gather_bits(x: u32, mask: u32) -> u32 {
  var r = 0u;
  var n = 0u;
  for (var k = 0u; k < 32u; k++) {
    if (((mask >> k) & 1u) == 1u) {
      r |= ((x >> k) & 1u) << n;
      n += 1u;
    }
  }
  return r;
}`, [ANY, ANY], (x, m) => parseInt('0' + [...bin(x)].filter((_, k) => bin(m)[k] === '1').join(''), 2), [
  ['wrong direction', '      r |= ((x >> k) & 1u) << n;\n      n += 1u;', '      r = (r << 1u) | ((x >> k) & 1u);', '  var n = 0u;\n', ''],
  ['update order', '      n += 1u;\n    }', '    }\n    n += 1u;'],
  ['wrong condition', '    if (((mask >> k) & 1u) == 1u) {\n      r |= ((x >> k) & 1u) << n;', '    if ((((mask & x) >> k) & 1u) == 1u) {\n      r |= 1u << n;'],
]);
add('Place the lowest bits of x, in order, at the positions where mask has a 1. The first 1 of mask from the low end receives bit 0 of x. All other result bits are 0.', `fn scatter_bits(x: u32, mask: u32) -> u32 {
  var r = 0u;
  var rest = mask;
  for (var n = 0u; rest != 0u; n++) {
    let spot = rest & (~rest + 1u);
    if (((x >> n) & 1u) == 1u) { r |= spot; }
    rest ^= spot;
  }
  return r;
}`, [ANY, ANY], (x, m) => { const b = low(x); return parseInt(low(m).map(v => v ? b.shift() : 0).reverse().join(''), 2); }, [
  ['wrong formula', 'if (((x >> n) & 1u) == 1u)', 'if ((x & spot) != 0u)', '    rest ^= spot;', '    rest &= ~spot;'],
  ['update order', '    if (((x >> n) & 1u) == 1u) { r |= spot; }\n    rest ^= spot;', '    if (((x >> n) & 1u) == 1u) {\n      r |= spot;\n      rest ^= spot;\n    }'],
  ['wrong direction', 'let spot = rest & (~rest + 1u);', 'let spot = 1u << firstLeadingBit(rest);'],
]);
add('Return the power of two nearest to x. When x is exactly halfway between two powers return the larger one. Return 1 for x = 0. x is at most 2147483648.', `fn nearest_pow2(x: u32) -> u32 {
  if (x <= 1u) { return 1u; }
  let low = 1u << firstLeadingBit(x);
  if (x - low < low / 2u || low == 1u) { return low; }
  return select(low, low << 1u, x != low);
}`, [u(0, 0x80000000, 1, 2, 3, 5, 6, 7, 11, 12, 0x60000000, 0x5fffffff, 0x7fffffff)], x => { let b = 1; for (let p = 1; p <= W / 2; p *= 2) if (Math.abs(p - x) <= Math.abs(b - x)) b = p; return b; }, [
  ['ties', 'x - low < low / 2u', 'x - low <= low / 2u'],
  ['missing case', '  if (x - low < low / 2u || low == 1u) { return low; }\n', ''],
  ['overflow', `fn nearest_pow2(x: u32) -> u32 {
  var p = 1u;
  while (p * 2u <= x) {
    p = p * 2u;
  }
  if (x * 2u > p * 3u) { p = p * 2u; }
  return p;
}`],
]);
add('Spread the low 10 bits of x so that bit k moves to bit 3k. Ignore higher bits of x. All other result bits are 0.', `fn spread3(x: u32) -> u32 {
  var n = x & 0x3ffu;
  n = (n | (n << 16u)) & 0x030000ffu;
  n = (n | (n << 8u)) & 0x0300f00fu;
  n = (n | (n << 4u)) & 0x030c30c3u;
  n = (n | (n << 2u)) & 0x09249249u;
  return n;
}`, [u(0, 0xffffffff, 1, 2, 512, 1023, 1024, 341, 682)], x => sum(low(x).slice(0, 10).map((b, k) => b * 8 ** k)), [
  ['wrong mask', '0x0300f00fu', '0x030f00f0u', '0x030c30c3u', '0x03c30c30u'],
  ['wrong mask', 'x & 0x3ffu', 'x & 0xffu', '0x030000ffu', '0x000000ffu'],
  ['wrong formula', `fn spread3(x: u32) -> u32 {
  var r = 0u;
  for (var k = 0u; k < 10u; k++) {
    r |= (x & (1u << k)) << k;
  }
  return r;
}`],
]);
add('Take the bits of x at even positions and close them up: bit 2k of x becomes bit k of the result. Ignore odd positions.', `fn even_bits(x: u32) -> u32 {
  var n = x & 0x55555555u;
  n = (n | (n >> 1u)) & 0x33333333u;
  n = (n | (n >> 2u)) & 0x0f0f0f0fu;
  n = (n | (n >> 4u)) & 0x00ff00ffu;
  n = (n | (n >> 8u)) & 0x0000ffffu;
  return n;
}`, [ANY], x => parseInt([...bin(x)].filter((_, k) => k % 2).join(''), 2), [
  ['wrong mask', 'x & 0x55555555u', 'x & 0xaaaaaaaau', '  return n;', '  return n >> 1u;'],
  ['wrong shift', 'n >> 1u', 'n >> 2u', 'n >> 2u)) & 0x0f', 'n >> 4u)) & 0x0f', 'n >> 4u)) & 0x00', 'n >> 8u)) & 0x00', 'n >> 8u)) & 0x0000', 'n >> 16u)) & 0x0000'],
  ['loop bound', `fn even_bits(x: u32) -> u32 {
  var r = 0u;
  for (var k = 0u; k < 16u; k += 2u) {
    r |= ((x >> k) & 1u) << (k / 2u);
  }
  return r;
}`],
]);
add('Return the sum of the four bytes of x.', `fn byte_total(x: u32) -> u32 {
  let pairs = (x & 0x00ff00ffu) + ((x >> 8u) & 0x00ff00ffu);
  return (pairs & 0xffffu) + (pairs >> 16u);
}`, [ANY], x => sum(x.toString(16).padStart(8, '0').match(/../g).map(s => parseInt(s, 16))), [
  ['overflow', `fn byte_total(x: u32) -> u32 {
  return (x * 0x01010101u) >> 24u;
}`],
  ['lost carry', '((x >> 8u) & 0x00ff00ffu)', '(x >> 8u)', 'pairs & 0xffffu', 'pairs & 0xffu'],
  ['last element', `fn byte_total(x: u32) -> u32 {
  var s = 0u;
  var v = x;
  while (v > 0xffu) {
    s += v & 0xffu;
    v = v >> 8u;
  }
  return s;
}`],
]);
add('Return 1 if at least one of the four bytes of x is zero, otherwise 0.', `fn has_zero_byte(x: u32) -> u32 {
  for (var k = 0u; k < 32u; k += 8u) {
    if (((x >> k) & 0xffu) == 0u) { return 1u; }
  }
  return 0u;
}`, [ANY], x => +/^(..)*00/.test(x.toString(16).padStart(8, '0')), [
  ['wrong condition', `fn has_zero_byte(x: u32) -> u32 {
  let t = (x - 0x01010101u) & 0x80808080u;
  return select(0u, 1u, t != 0u);
}`],
  ['missing zero case', `fn has_zero_byte(x: u32) -> u32 {
  var v = x;
  while (v != 0u) {
    if ((v & 0xffu) == 0u) { return 1u; }
    v = v >> 8u;
  }
  return 0u;
}`],
  ['loop step', 'k += 8u', 'k += 4u', '0xffu', '0xfu'],
], { also: [[0x11223344], [0x11002233], [0x80818283], [0x01010101], [0x10101010], [0x00112233], [0x11223300]] });
add('Add a and b as four separate bytes. Each byte wraps modulo 256 and no carry passes into the next byte.', `fn add_bytes(a: u32, b: u32) -> u32 {
  let low = (a & 0x7f7f7f7fu) + (b & 0x7f7f7f7fu);
  return low ^ ((a ^ b) & 0x80808080u);
}`, [ANY, ANY], (a, b) => sum([0, 8, 16, 24].map(k => ((a >>> k & 255) + (b >>> k & 255)) % 256 * 2 ** k)), [
  ['lost carry', `fn add_bytes(a: u32, b: u32) -> u32 {
  let even = (a & 0x00ff00ffu) + (b & 0x00ff00ffu);
  let odd = (a & 0xff00ff00u) + (b & 0xff00ff00u);
  return even | odd;
}`],
  ['lost carry', 'low ^ ((a ^ b) & 0x80808080u)', 'low & 0x7f7f7f7fu'],
  ['wrong operator', 'let low = (a & 0x7f7f7f7fu) + (b & 0x7f7f7f7fu);\n  return low ^ ((a ^ b) & 0x80808080u);', 'let top = (a | b) & 0x80808080u;\n  return ((a & 0x7f7f7f7fu) + (b & 0x7f7f7f7fu)) | top;'],
]);
add('Add a and b as four separate bytes. A byte whose sum is above 255 becomes 255.', `fn add_bytes_sat(a: u32, b: u32) -> u32 {
  var r = 0u;
  for (var k = 0u; k < 32u; k += 8u) {
    let s = ((a >> k) & 0xffu) + ((b >> k) & 0xffu);
    r |= min(s, 255u) << k;
  }
  return r;
}`, [ANY, ANY], (a, b) => sum([0, 8, 16, 24].map(k => Math.min(255, (a >>> k & 255) + (b >>> k & 255)) * 2 ** k)), [
  ['wrong algorithm', `fn add_bytes_sat(a: u32, b: u32) -> u32 {
  let s = a + b;
  if (s < a) { return 0xffffffffu; }
  return s;
}`],
  ['order of operations', '+ ((b >> k) & 0xffu);', '+ ((b >> k) & 0xffu);\n    r = min(r, 255u << k);', 'r |= min(s, 255u) << k', 'r |= s << k'],
  ['missing clamp', 'let s = ((a >> k) & 0xffu) + ((b >> k) & 0xffu)', 'let s = ((a >> k) + (b >> k)) & 0xffu'],
]);
add('Return the number of 1 bits below the lowest 0 bit of x. Return 32 when every bit is 1.', `fn trailing_ones(x: u32) -> u32 {
  if (x == 0xffffffffu) { return 32u; }
  return firstTrailingBit(~x);
}`, [ANY], x => bin(x).match(/1*$/)[0].length, [
  ['missing case', '  if (x == 0xffffffffu) { return 32u; }\n', ''],
  ['wrong algorithm', `fn trailing_ones(x: u32) -> u32 {
  var n = 0u;
  for (var k = 0u; k < 32u; k++) {
    n += (x >> k) & 1u;
  }
  return n;
}`],
  ['loop bound', `fn trailing_ones(x: u32) -> u32 {
  var n = 0u;
  while (n < 31u && ((x >> n) & 1u) == 1u) {
    n += 1u;
  }
  return n;
}`],
  ['wrong condition', '0xffffffffu) { return 32u; }', '0u) { return 32u; }', 'firstTrailingBit(~x)', 'firstTrailingBit(x)'],
]);
add('Divide x by 2^k and round to the nearest integer, with exact halves rounded up. k is from 0 to 31. It must be right for every u32 value of x.', `fn round_shift(x: u32, k: u32) -> u32 {
  if (k == 0u) { return x; }
  return (x >> k) + ((x >> (k - 1u)) & 1u);
}`, [ANY, u(0, 31, 1, 2, 16)], (x, k) => N((B(x) * 2n + (1n << B(k))) >> B(k + 1)), [
  ['overflow', `fn round_shift(x: u32, k: u32) -> u32 {
  if (k == 0u) { return x; }
  let half = 1u << (k - 1u);
  return (x + half) >> k;
}`],
  ['missing zero case', '  if (k == 0u) { return x; }\n', ''],
  ['ties', `fn round_shift(x: u32, k: u32) -> u32 {
  let rest = x & ((1u << k) - 1u);
  let half = (1u << k) / 2u;
  return (x >> k) + select(0u, 1u, rest > half);
}`],
]);
add('Divide x by 2^k and round to the nearest integer, with exact halves rounded to the even neighbour. k is from 1 to 31.', `fn shift_half_even(x: u32, k: u32) -> u32 {
  let q = x >> k;
  let rest = x & ((1u << k) - 1u);
  let half = 1u << (k - 1u);
  if (rest > half || (rest == half && (q & 1u) == 1u)) { return q + 1u; }
  return q;
}`, [ANY, u(1, 31, 2, 3, 16)], (x, k) => { const p = 1n << B(k), q = B(x) / p, r = 2n * (B(x) % p); return N(q + (r > p || r === p ? r > p ? 1n : q & 1n : 0n)); }, [
  ['ties', 'rest > half || (rest == half && (q & 1u) == 1u)', 'rest >= half'],
  ['wrong variable', '(q & 1u) == 1u', '(x & 1u) == 1u'],
  ['ties', '(1u << k) - 1u', '(1u << (k - 1u)) - 1u', '(q & 1u) == 1u', '(q & 1u) == 0u'],
], { also: [[2, 2], [6, 2], [10, 2], [1, 1], [3, 1], [5, 1], [12, 3], [20, 3], [0xfffffffe, 2], [0x18000, 16]] });

// Whole numbers
const WORDS = u(0, 0xffffffff, 1, 2, 0x7fffffff, 0x80000000, 0xfffffffe), big = v => B(v[0]) + (B(v[1]) << 32n), pair = n => [N(n & 0xffffffffn), N((n >> 32n) & 0xffffffffn)];
const gcd = (a, b) => b ? gcd(b, a % b) : a;
add('a and b are 64-bit unsigned numbers with the low word in x and the high word in y. Return their sum in the same form, wrapping modulo 2^64.', `fn add64(a: vec2<u32>, b: vec2<u32>) -> vec2<u32> {
  let lo = a.x + b.x;
  let carry = select(0u, 1u, lo < a.x);
  return vec2<u32>(lo, a.y + b.y + carry);
}`, [WORDS, WORDS], (a, b) => pair(big(a) + big(b)), [
  ['lost carry', '  let carry = select(0u, 1u, lo < a.x);\n', '', 'a.y + b.y + carry', 'a.y + b.y'],
  ['wrong condition', 'lo < a.x', 'lo <= a.x'],
  ['wrong condition', `fn add64(a: vec2<u32>, b: vec2<u32>) -> vec2<u32> {
  let lo = a.x + b.x;
  let carry = (a.x & b.x) >> 31u;
  return vec2<u32>(lo, a.y + b.y + carry);
}`],
]);
add('a and b are 64-bit unsigned numbers with the low word in x and the high word in y. Return a - b in the same form, wrapping modulo 2^64.', `fn sub64(a: vec2<u32>, b: vec2<u32>) -> vec2<u32> {
  let lo = a.x - b.x;
  let borrow = select(0u, 1u, a.x < b.x);
  return vec2<u32>(lo, a.y - b.y - borrow);
}`, [WORDS, WORDS], (a, b) => pair(B.asUintN(64, big(a) - big(b))), [
  ['wrong condition', 'a.x < b.x', 'lo < a.x'],
  ['lost carry', `fn sub64(a: vec2<u32>, b: vec2<u32>) -> vec2<u32> {
  let n = ~b + vec2<u32>(1u, 1u);
  let lo = a.x + n.x;
  let carry = select(0u, 1u, lo < a.x);
  return vec2<u32>(lo, a.y + n.y + carry);
}`],
  ['sign', 'a.x < b.x', 'a.x <= b.x', 'a.y - b.y - borrow', 'a.y - b.y + borrow'],
]);
add('Shift the 64-bit number v left by s places and drop bits above bit 63. v.x is the low word and v.y the high word. s is from 0 to 63.', `fn shl64(v: vec2<u32>, s: u32) -> vec2<u32> {
  if (s == 0u) { return v; }
  if (s >= 32u) { return vec2<u32>(0u, v.x << (s - 32u)); }
  return vec2<u32>(v.x << s, (v.y << s) | (v.x >> (32u - s)));
}`, [WORDS, u(0, 63, 1, 31, 32, 33)], (v, s) => pair(B.asUintN(64, big(v) << B(s))), [
  ['missing zero case', '  if (s == 0u) { return v; }\n', ''],
  ['missing case', '  if (s >= 32u) { return vec2<u32>(0u, v.x << (s - 32u)); }\n', '', 'if (s == 0u)', 'if (s == 0u || s == 32u)'],
  ['lost carry', 'vec2<u32>(0u, v.x << (s - 32u))', 'vec2<u32>(0u, v.y << (s - 32u))', '(v.y << s) | (v.x >> (32u - s))', 'v.y << s'],
]);
add('a and b are 64-bit two\'s complement numbers with the low word in x and the high word in y. Return 1 if a is less than b, otherwise 0.', `fn less64(a: vec2<u32>, b: vec2<u32>) -> u32 {
  let ah = bitcast<i32>(a.y);
  let bh = bitcast<i32>(b.y);
  if (ah != bh) { return select(0u, 1u, ah < bh); }
  return select(0u, 1u, a.x < b.x);
}`, [WORDS, WORDS], (a, b) => +(B.asIntN(64, big(a)) < B.asIntN(64, big(b))), [
  ['signedness', 'let ah = bitcast<i32>(a.y);', 'let ah = a.y;', 'let bh = bitcast<i32>(b.y);', 'let bh = b.y;'],
  ['signedness', 'return select(0u, 1u, a.x < b.x);', 'return select(0u, 1u, bitcast<i32>(a.x) < bitcast<i32>(b.x));'],
  ['missing case', '  if (ah != bh) { return select(0u, 1u, ah < bh); }\n  return select(0u, 1u, a.x < b.x);', '  return select(0u, 1u, ah < bh || a.x < b.x);'],
  ['equal inputs', '  if (ah != bh) { return select(0u, 1u, ah < bh); }\n  return select(0u, 1u, a.x < b.x);', '  return select(0u, 1u, ah <= bh && a.x < b.x);'],
], { also: [[[1, 5], [2, 5]], [[2, 5], [1, 5]], [[0x80000000, 7], [1, 7]], [[1, 7], [0x80000000, 7]], [[3, 3], [3, 3]], [[9, 1], [2, 4]], [[0, W - 1], [0, 0]]] });
add('Multiply a and b. Return 4294967295 if the true product does not fit in a u32.', `fn mul_sat(a: u32, b: u32) -> u32 {
  if (a != 0u && b > 0xffffffffu / a) {
    return 0xffffffffu;
  }
  return a * b;
}`, [WORDS, WORDS], (a, b) => N(B(a) * B(b) > 0xffffffffn ? 0xffffffffn : B(a) * B(b)), [
  ['overflow', `fn mul_sat(a: u32, b: u32) -> u32 {
  let p = a * b;
  if (p < a || p < b) {
    return 0xffffffffu;
  }
  return p;
}`],
  ['comparison', 'b > 0xffffffffu / a', 'b >= 0xffffffffu / a'],
  ['overflow', `fn mul_sat(a: u32, b: u32) -> u32 {
  let bits = countLeadingZeros(a) + countLeadingZeros(b);
  if (bits < 32u) {
    return 0xffffffffu;
  }
  return a * b;
}`],
], { also: [[65536, 65535], [65535, 65537], [65536, 65536], [3, 0x55555555], [3, 0x55555556], [0x10001, 0xffff], [0x12345, 0x54321], [1, 0xffffffff], [2, 0x7fffffff]] });
add('Return a - b. If the true difference does not fit in an i32, return the nearest i32 limit.', `fn sub_sat_i(a: i32, b: i32) -> i32 {
  let d = a - b;
  if (((a ^ b) & (a ^ d)) < 0) {
    return select(2147483647, -2147483648, a < 0);
  }
  return d;
}`, [INT, INT], (a, b) => clamp(a - b, MIN, MAX), [
  ['overflow', `fn sub_sat_i(a: i32, b: i32) -> i32 {
  let d = a - b;
  return clamp(d, -2147483648, 2147483647);
}`],
  ['wrong condition', '(a ^ b) & (a ^ d)', '~(a ^ b) & (a ^ d)', 'a < 0', 'd < 0'],
  ['sign', `fn sub_sat_i(a: i32, b: i32) -> i32 {
  let n = -b;
  let d = a + n;
  if (a > 0 && n > 0 && d < 0) { return 2147483647; }
  if (a < 0 && n < 0 && d >= 0) { return -2147483648; }
  return d;
}`],
]);
add('Shift x left by k places. If x * 2^k does not fit in an i32, return the nearest i32 limit. k is from 0 to 31.', `fn shl_sat(x: i32, k: u32) -> i32 {
  if (x > (2147483647 >> k)) { return 2147483647; }
  if (x < (-2147483648 >> k)) { return -2147483648; }
  return x << k;
}`, [INT, u(0, 31, 1, 2, 15, 16, 30)], (x, k) => clamp(x * 2 ** k, MIN, MAX), [
  ['overflow', `fn shl_sat(x: i32, k: u32) -> i32 {
  let r = x << k;
  if (x > 0 && r < 0) { return 2147483647; }
  if (x < 0 && r > 0) { return -2147483648; }
  return r;
}`],
  ['missing case', '  if (x < (-2147483648 >> k)) { return -2147483648; }\n', '', 'if (x > (2147483647 >> k))', 'if (abs(x) > (2147483647 >> k))'],
]);
add('Return a * b modulo m, using the full product. m is from 1 to 2147483648. a and b can be any u32.', `fn mul_mod(a: u32, b: u32, m: u32) -> u32 {
  var r = 0u;
  var x = a % m;
  var y = b;
  while (y != 0u) {
    if ((y & 1u) == 1u) { r = (r + x) % m; }
    x = (x + x) % m;
    y = y >> 1u;
  }
  return r;
}`, [ANY, ANY, u(1, 0x80000000, 2, 3, 7, 1000000007, 0x7fffffff)], (a, b, m) => N(B(a) * B(b) % B(m)), [
  ['overflow', `fn mul_mod(a: u32, b: u32, m: u32) -> u32 {
  let x = a % m;
  let y = b % m;
  return (x * y) % m;
}`],
  ['wrong initial value', 'var r = 0u', 'var r = 1u', 'r = (r + x) % m', 'r = (r * x) % m'],
  ['overflow', 'var x = a % m;', 'var x = a;', 'r = (r + x) % m', 'r = r + x', 'return r;', 'return r % m;'],
  ['update order', '    if ((y & 1u) == 1u) { r = (r + x) % m; }\n    x = (x + x) % m;', '    x = (x + x) % m;\n    if ((y & 1u) == 1u) { r = (r + x) % m; }'],
]);
add('Return b^e modulo m. b^0 is 1, so the result is 1 % m for e = 0. b can be any u32 and m is from 1 to 65536.', `fn pow_mod(b: u32, e: u32, m: u32) -> u32 {
  var r = 1u % m;
  var x = b % m;
  var n = e;
  while (n != 0u) {
    if ((n & 1u) == 1u) { r = (r * x) % m; }
    x = (x * x) % m;
    n = n >> 1u;
  }
  return r;
}`, [ANY, u(0, 1000000, 1, 2, 3, 16), u(1, 65536, 2, 7, 97, 65535, 65521)], (b, e, m) => { let r = 1n; for (const c of e.toString(2)) r = r * r * (c === '1' ? B(b) : 1n) % B(m); return N(r % B(m)); }, [
  ['overflow', 'var x = b % m;', 'var x = b;', 'r = (r * x) % m', 'r = r * x % m', 'var r = 1u % m', 'var r = 1u'],
  ['missing case', 'var r = 1u % m', 'var r = 1u', 'n != 0u', 'n > 1u', 'return r;', 'return (r * x) % m;'],
  ['loop bound', `fn pow_mod(b: u32, e: u32, m: u32) -> u32 {
  var r = b % m;
  let x = b % m;
  for (var k = 0u; k < min(e, 4000u); k++) {
    r = (r * x) % m;
  }
  return r;
}`],
]);
add('a is odd. Return the u32 number x for which a * x is 1 modulo 2^32.', `fn inverse_odd(a: u32) -> u32 {
  var x = a;
  for (var k = 0u; k < 5u; k++) {
    x = x * (2u - a * x);
  }
  return x;
}`, [u(1, 0xffffffff, 3, 5, 7, 0x80000001, 0xfffffffd, 0x10001)], a => { let r = 0n, p = 1n; for (let k = 0n; k < 32n; k++) if ((r * B(a) ^ 1n) & (p << k)) r |= p << k; return N(r); }, [
  ['loop bound', 'k < 5u', 'k < 2u'],
  ['sign', '  var x = a;', '  var x = ~a;', '2u - a * x', '2u + a * x'],
  ['wrong initial value', 'var x = a;', 'var x = 1u;', 'k < 5u', 'k < 4u'],
], { fix: ([a]) => [(a | 1) >>> 0] });
add('Return the least common multiple of a and b. Return 0 if either is 0. Both are at most 65535.', `fn lcm(a: u32, b: u32) -> u32 {
  if (a == 0u || b == 0u) { return 0u; }
  var x = a;
  var y = b;
  while (y != 0u) {
    let t = x % y;
    x = y;
    y = t;
  }
  return a / x * b;
}`, [u(0, 65535, 1, 6, 12, 60000, 65534), u(0, 65535, 1, 4, 18, 45000)], (a, b) => a && b ? N(B(a) * B(b) / B(gcd(a, b))) : 0, [
  ['stale value', '    let t = x % y;\n    x = y;\n    y = t;', '    x = y;\n    y = x % y;'],
  ['missing zero case', '  if (a == 0u || b == 0u) { return 0u; }\n', '  if (a == 0u) { return b; }\n', 'return a / x * b', 'return (a * b) / x'],
]);
add('Return the largest k for which 3^k is at most x. x is not 0.', `fn log3_floor(x: u32) -> u32 {
  var k = 0u;
  var v = x;
  while (v >= 3u) {
    v = v / 3u;
    k += 1u;
  }
  return k;
}`, [u(1, 0xffffffff, 2, 3, 8, 9, 26, 27, 28, 3486784400, 3486784401)], x => x.toString(3).length - 1, [
  ['overflow', `fn log3_floor(x: u32) -> u32 {
  var k = 0u;
  var p = 3u;
  while (p <= x) {
    p = p * 3u;
    k += 1u;
  }
  return k;
}`],
  ['rounding', `fn log3_floor(x: u32) -> u32 {
  let r = log2(f32(x)) / log2(3.0);
  return u32(r + 0.5);
}`],
  ['comparison', 'v >= 3u', 'v > 3u'],
  ['wrong initial value', 'var k = 0u', 'var k = 1u', 'v >= 3u', 'v > 0u'],
]);
add('Return how many positive divisors n has, including 1 and n. n is from 1 to 4000.', `fn count_divisors(n: u32) -> u32 {
  var c = 0u;
  for (var d = 1u; d * d <= n; d++) {
    if (n % d == 0u) {
      c += select(2u, 1u, d * d == n);
    }
  }
  return c;
}`, [u(1, 4000, 2, 4, 6, 9, 12, 36, 97, 3600, 3721)], n => range(n).filter(d => n % (d + 1) === 0).length, [
  ['equal inputs', 'select(2u, 1u, d * d == n)', '2u'],
  ['loop bound', 'd * d <= n', 'd * d < n', 'select(2u, 1u, d * d == n)', '2u'],
  ['wrong initial value', 'var c = 0u', 'var c = 2u', 'var d = 1u', 'var d = 2u'],
]);
add('Return the smallest prime factor of n. A prime returns itself. n is from 2 to 65535.', `fn smallest_factor(n: u32) -> u32 {
  for (var d = 2u; d * d <= n; d++) {
    if (n % d == 0u) { return d; }
  }
  return n;
}`, [u(2, 65535, 3, 4, 9, 25, 49, 63001, 65521, 35)], n => { let d = 2; while (n % d) d++; return d; }, [
  ['last element', 'return d; }', 'break; }', 'return n;', 'return 1u;'],
  ['wrong algorithm', `fn smallest_factor(n: u32) -> u32 {
  if (n % 2u == 0u) { return 2u; }
  for (var d = 3u; d <= 11u; d += 2u) {
    if (n % d == 0u) { return d; }
  }
  return n;
}`],
  ['stale value', `fn smallest_factor(n: u32) -> u32 {
  var found = n;
  for (var d = 2u; d * d <= n; d++) {
    if (n % d == 0u) { found = d; }
  }
  return found;
}`],
]);
add('Return how many integers from 1 to n share no factor above 1 with n. The result for n = 1 is 1. n is from 1 to 2000.', `fn totient(n: u32) -> u32 {
  var r = n;
  var m = n;
  for (var p = 2u; p * p <= m; p++) {
    if (m % p != 0u) { continue; }
    r -= r / p;
    while (m % p == 0u) { m = m / p; }
  }
  if (m > 1u) { r -= r / m; }
  return r;
}`, [u(1, 2000, 2, 3, 4, 9, 36, 97, 1024, 1997, 1155)], n => range(n).filter(k => gcd(k + 1, n) === 1).length, [
  ['last element', '  if (m > 1u) { r -= r / m; }\n', ''],
  ['state not reset', '    while (m % p == 0u) { m = m / p; }', '    m = m / p;'],
  ['wrong variable', 'r -= r / p', 'r -= n / p', 'r -= r / m', 'r -= n / m'],
]);
add('Write the decimal digits of x in reverse order and return the number they form, so 120 gives 21. x is at most 999999999.', `fn reverse_digits(x: u32) -> u32 {
  var r = 0u;
  var v = x;
  while (v != 0u) {
    r = r * 10u + v % 10u;
    v = v / 10u;
  }
  return r;
}`, [u(0, 999999999, 1, 10, 120, 1001, 987654321, 100000000)], x => +[...String(x)].reverse().join(''), [
  ['update order', '    r = r * 10u + v % 10u;\n    v = v / 10u;', '    v = v / 10u;\n    r = r * 10u + v % 10u;'],
  ['loop bound', 'v != 0u', 'v > 9u'],
  ['order of operations', 'r * 10u + v % 10u', '(r + v % 10u) * 10u'],
  ['wrong direction', `fn reverse_digits(x: u32) -> u32 {
  var r = 0u;
  var v = x;
  var p = 1u;
  while (v != 0u) {
    r = r + (v % 10u) * p;
    p = p * 10u;
    v = v / 10u;
  }
  return r;
}`],
]);
add('Add the decimal digits of x, then the digits of that sum, and so on until one digit is left. Return it. 0 gives 0.', `fn digital_root(x: u32) -> u32 {
  if (x == 0u) { return 0u; }
  return 1u + (x - 1u) % 9u;
}`, [u(0, 0xffffffff, 1, 8, 9, 10, 18, 19, 99, 199, 999999999)], x => { while (x > 9) x = sum([...String(x)].map(N)); return x; }, [
  ['wrong formula', '  if (x == 0u) { return 0u; }\n', '', '1u + (x - 1u) % 9u', 'x % 9u'],
  ['wrong algorithm', `fn digital_root(x: u32) -> u32 {
  var s = 0u;
  var v = x;
  while (v != 0u) {
    s += v % 10u;
    v = v / 10u;
  }
  return s;
}`],
  ['missing zero case', '  if (x == 0u) { return 0u; }\n', ''],
]);
add('Convert x to packed decimal: each group of four bits holds one decimal digit, with the ones digit in the lowest group. x is at most 99999999.', `fn to_bcd(x: u32) -> u32 {
  var r = 0u;
  var v = x;
  for (var s = 0u; s < 32u; s += 4u) {
    r |= (v % 10u) << s;
    v = v / 10u;
  }
  return r;
}`, [u(0, 99999999, 1, 9, 10, 15, 16, 12345678, 10000000)], x => parseInt(String(x), 16), [
  ['wrong direction', '    r |= (v % 10u) << s;', '    r = (r << 4u) | (v % 10u);'],
  ['units', 'v % 10u', 'v % 16u', 'v / 10u', 'v / 16u'],
  ['loop step', 's += 4u', 's += 3u'],
  ['last element', `fn to_bcd(x: u32) -> u32 {
  var r = 0u;
  var v = x;
  var s = 0u;
  while (v >= 10u) {
    r |= (v % 10u) << s;
    v = v / 10u;
    s += 4u;
  }
  return r;
}`],
]);
add('x holds eight decimal digits of four bits each, with the ones digit in the lowest four bits. Return the number they stand for. Every group is 0 to 9.', `fn from_bcd(x: u32) -> u32 {
  var r = 0u;
  for (var k = 0u; k < 8u; k++) {
    let digit = (x >> (28u - 4u * k)) & 0xfu;
    r = r * 10u + digit;
  }
  return r;
}`, [u(0, 99999999, 1, 9, 10, 99, 12345678, 10000000)], x => +x.toString(16), [
  ['wrong direction', '28u - 4u * k', '4u * k'],
  ['wrong initial value', `fn from_bcd(x: u32) -> u32 {
  var r = 0u;
  var p = 10u;
  for (var s = 0u; s < 32u; s += 4u) {
    r += ((x >> s) & 0xfu) * p;
    p *= 10u;
  }
  return r;
}`],
  ['loop bound', 'k < 8u', 'k < 7u', '28u - 4u * k', '24u - 4u * k'],
  ['units', '0xfu', '0xffu', 'r * 10u', 'r * 16u'],
], { fix: ([x]) => [parseInt(String(Math.min(x, 99999999)), 16)] });
add('Return the decimal digit of x at position k, where position 0 is the ones digit. Return 0 for positions past the first digit. k can be any u32.', `fn digit_at(x: u32, k: u32) -> u32 {
  if (k > 9u) { return 0u; }
  var v = x;
  for (var n = 0u; n < k; n++) {
    v = v / 10u;
  }
  return v % 10u;
}`, [u(0, 0xffffffff, 7, 10, 1234567890), u(0, 0xffffffff, 1, 2, 8, 9, 10, 11, 32)], (x, k) => +([...String(x)].reverse()[k] ?? 0), [
  ['overflow', `fn digit_at(x: u32, k: u32) -> u32 {
  var p = 1u;
  for (var n = 0u; n < min(k, 12u); n++) {
    p = p * 10u;
  }
  return (x / p) % 10u;
}`],
  ['wrong direction', '  if (k > 9u) { return 0u; }\n', '', '  var v = x;', '  var v = x;\n  var d = 0u;', '    v = v / 10u;', '    d = v % 10u;\n    v = v / 10u;', 'return v % 10u', 'return d'],
  ['off by one', 'k > 9u', 'k > 8u', 'var n = 0u', 'var n = 1u'],
]);
add('Count how often the decimal digit d appears when x is written without leading zeros. The number 0 is written with one 0. d is 0 to 9.', `fn count_digit(x: u32, d: u32) -> u32 {
  var c = 0u;
  var v = x;
  loop {
    if (v % 10u == d) { c += 1u; }
    v = v / 10u;
    if (v == 0u) { break; }
  }
  return c;
}`, [u(0, 0xffffffff, 10, 100, 1001, 777, 1000000000), u(0, 9, 1, 7)], (x, d) => String(x).split(String(d)).length - 1, [
  ['missing zero case', `fn count_digit(x: u32, d: u32) -> u32 {
  var c = 0u;
  var v = x;
  while (v != 0u) {
    if (v % 10u == d) { c += 1u; }
    v = v / 10u;
  }
  return c;
}`],
  ['wrong algorithm', `fn count_digit(x: u32, d: u32) -> u32 {
  var c = 0u;
  var v = x;
  for (var k = 0u; k < 10u; k++) {
    if (v % 10u == d) { c += 1u; }
    v = v / 10u;
  }
  return c;
}`],
  ['update order', '    if (v % 10u == d) { c += 1u; }\n    v = v / 10u;\n    if (v == 0u) { break; }', '    v = v / 10u;\n    if (v == 0u) { break; }\n    if (v % 10u == d) { c += 1u; }'],
]);
add('Return the integer part of the cube root of x, exactly, for every u32.', `fn cube_root(x: u32) -> u32 {
  var r = 0u;
  for (var b = 1024u; b != 0u; b = b >> 1u) {
    let t = r | b;
    if (t <= 1625u && t * t * t <= x) { r = t; }
  }
  return r;
}`, [u(0, 0xffffffff, 1, 7, 8, 26, 27, 999, 1000, 4291015624, 4291015625, 4173281, 1367631000)], x => { let r = 0; while ((r + 1) ** 3 <= x) r++; return r; }, [
  ['overflow', 't <= 1625u && t * t * t <= x', 't * t * t <= x'],
  ['rounding', `fn cube_root(x: u32) -> u32 {
  let r = pow(f32(x), 1.0 / 3.0);
  return u32(round(r));
}`],
  ['comparison', 't * t * t <= x', 't * t * t < x', 'var b = 1024u', 'var b = 512u'],
  ['loop bound', `fn cube_root(x: u32) -> u32 {
  var r = 0u;
  while (r * r * r < x && r < 1625u) {
    r += 1u;
  }
  return r;
}`],
]);
add('Return the number of ways to choose k items out of n. Return 0 when k is larger than n. n is at most 30.', `fn binomial(n: u32, k: u32) -> u32 {
  if (k > n) { return 0u; }
  var r = 1u;
  for (var j = 0u; j < k; j++) {
    r = r * (n - j) / (j + 1u);
  }
  return r;
}`, [u(0, 30, 1, 2, 5, 29), u(0, 32, 1, 2, 15, 30, 31)], (n, k) => { let row = [1]; for (let j = 0; j < n; j++) row = [1, ...row.map((x, i) => x + (row[i + 1] ?? 0))]; return row[k] ?? 0; }, [
  ['integer division', 'r * (n - j) / (j + 1u)', 'r * ((n - j) / (j + 1u))'],
  ['missing case', 'if (k > n) { return 0u; }', 'if (k >= n) { return 1u; }'],
  ['overflow', `fn binomial(n: u32, k: u32) -> u32 {
  if (k > n) { return 0u; }
  var top = 1u;
  var bottom = 1u;
  for (var j = 0u; j < k; j++) {
    top *= n - j;
    bottom *= j + 1u;
  }
  return top / bottom;
}`],
  ['off by one', 'var j = 0u; j < k', 'var j = 1u; j <= k', '(n - j) / (j + 1u)', '(n - j) / j'],
]);
add('Return a / b rounded to the nearest integer, with exact halves rounded up. It must be right for every u32 value of a and every b except 0.', `fn div_nearest(a: u32, b: u32) -> u32 {
  let q = a / b;
  let r = a % b;
  return q + select(0u, 1u, r >= b - r);
}`, [ANY, u(1, 0xffffffff, 2, 3, 4, 5, 10, 0x80000000, 0x7fffffff)], (a, b) => N((2n * B(a) + B(b)) / (2n * B(b))), [
  ['overflow', `fn div_nearest(a: u32, b: u32) -> u32 {
  let half = b / 2u;
  return (a + half) / b;
}`],
  ['ties', 'r >= b - r', 'r > b - r'],
  ['integer division', '  let r = a % b;\n', '  let r = a - q * b;\n', 'r >= b - r', 'r >= b / 2u'],
  ['rounding', `fn div_nearest(a: u32, b: u32) -> u32 {
  let q = f32(a) / f32(b);
  return u32(round(q));
}`],
]);

// Fixed point and packing
const BYTE = u(0, 255, 1, 127, 128, 254), HALF = u(0, 0xffff, 1, 0x3ff, 0x400, 0x3c00, 0x7bff, 0x8000, 0x8001, 0xbc00, 0xfbff, 0x83ff);
const bytes = x => [0, 8, 16, 24].map(k => x >>> k & 255), tiny = (e, m, bits, bias) => e ? (1 + m / 2 ** bits) * 2 ** (e - bias) : m / 2 ** bits * 2 ** (1 - bias);
add('a and b are signed numbers with 8 fraction bits, from -32768 to 32767. Return their product in the same form, rounded to nearest with halves going up, and limited to -32768 through 32767.', `fn q8_mul(a: i32, b: i32) -> i32 {
  let p = (a * b + 128) >> 8u;
  return clamp(p, -32768, 32767);
}`, [i(-32768, 32767, 1, -1, 128, -128, 256, 384), i(-32768, 32767, 1, -1, 128, -128, 255, 257)], (a, b) => clamp(Math.floor((a * b + 128) / 256), -32768, 32767), [
  ['rounding', '(a * b + 128) >> 8u', '(a * b + 128) / 256'],
  ['missing clamp', 'let p = (a * b + 128) >> 8u', 'let p = (a * b) >> 8u', 'return clamp(p, -32768, 32767)', 'return p'],
  ['order of operations', '(a * b + 128) >> 8u', 'clamp(a * b, -32768, 32767) + 128', 'clamp(p, -32768, 32767)', 'p >> 8u'],
]);
add('Return a / b as a number with 16 fraction bits, rounded down. a is below 65536 and b is not 0.', `fn q16_ratio(a: u32, b: u32) -> u32 {
  return (a << 16u) / b;
}`, [u(0, 65535, 1, 2, 3, 100), u(1, 0xffffffff, 2, 3, 7, 65535, 65536)], (a, b) => N(B(a) * 65536n / B(b)), [
  ['integer division', '(a << 16u) / b', '(a / b) << 16u'],
  ['overflow', `fn q16_ratio(a: u32, b: u32) -> u32 {
  let whole = a / b;
  let part = a % b;
  return (whole << 16u) + (part << 16u) / (b << 16u);
}`],
  ['rounding', `fn q16_ratio(a: u32, b: u32) -> u32 {
  let half = b >> 1u;
  let n = a << 16u;
  return (n + half) / b;
}`],
]);
add('Convert x to a signed number with 15 fraction bits: limit x to -1 through 1, multiply by 32768, round to the nearest integer, and limit the result to at most 32767.', `fn to_q15(x: f32) -> i32 {
  let v = floor(clamp(x, -1.0, 1.0) * 32768.0 + 0.5);
  return min(i32(v), 32767);
}`, [f(-1.5, 1.5, 0, 1, -1, .5, -.5, .25, .99999)], x => Math.min(32767, Math.floor(clamp(x, -1, 1) * 32768 + .5)), [
  ['wrong constant', '32768.0 + 0.5', '32767.0 + 0.5', '  return min(i32(v), 32767);', '  return i32(v);'],
  ['rounding', '  let v = floor(clamp(x, -1.0, 1.0) * 32768.0 + 0.5);\n  return min(i32(v), 32767);', '  let v = i32(clamp(x, -1.0, 1.0) * 32768.0 + 0.5);\n  return min(v, 32767);'],
  ['missing clamp', 'return min(i32(v), 32767)', 'return i32(v)'],
  ['order of operations', 'floor(clamp(x, -1.0, 1.0) * 32768.0 + 0.5)', 'floor(x * 32768.0 + 0.5)', 'min(i32(v), 32767)', 'clamp(i32(v), -32767, 32767)'],
]);
add('Read the lowest byte of x as a signed 8-bit number, divide it by 127, and return the result, but never less than -1. Ignore the other bytes.', `fn snorm8_to_float(x: u32) -> f32 {
  let s = bitcast<i32>(x << 24u) >> 24u;
  return max(f32(s) / 127.0, -1.0);
}`, [u(0, 0xffffffff, 1, 127, 128, 129, 255, 0x180, 0x7f80)], x => Math.max(new Int8Array([x])[0] / 127, -1), [
  ['signedness', 'bitcast<i32>(x << 24u) >> 24u', 'i32(x & 0xffu)', 'f32(s) / 127.0', 'f32(s) / 127.0 - 1.0'],
  ['signedness', `fn snorm8_to_float(x: u32) -> f32 {
  let b = x & 0xffu;
  if (b > 128u) { return -f32(b - 128u) / 127.0; }
  return f32(b) / 127.0;
}`],
  ['missing clamp', 'return max(f32(s) / 127.0, -1.0)', 'return f32(s) / 127.0'],
]);
add('c holds red in bits 11 to 15, green in bits 5 to 10 and blue in bits 0 to 4. Return red, green and blue as 8-bit numbers, filling the new low bits with the highest bits of the same channel.', `fn expand_565(c: u32) -> vec3<u32> {
  let r = (c >> 11u) & 31u;
  let g = (c >> 5u) & 63u;
  let b = c & 31u;
  return vec3<u32>((r << 3u) | (r >> 2u), (g << 2u) | (g >> 4u), (b << 3u) | (b >> 2u));
}`, [u(0, 0xffffffff, 31, 32, 0x7e0, 0x800, 0xf800, 0xffff, 0x10000)], c => { const s = bin(c).slice(16); return [s.slice(0, 5), s.slice(5, 11), s.slice(11)].map(p => parseInt((p + p).slice(0, 8), 2)); }, [
  ['wrong formula', '(r << 3u) | (r >> 2u)', 'r << 3u', '  let b = c & 31u;', '  let b = c & 63u;'],
  ['missing mask', 'let r = (c >> 11u) & 31u', 'let r = c >> 11u', 'let g = (c >> 5u) & 63u', 'let g = (c >> 5u) & 31u'],
  ['wrong shift', '(g << 2u) | (g >> 4u)', '(g << 3u) | (g >> 2u)', 'let g = (c >> 5u) & 63u', 'let g = (c >> 5u) & 31u'],
  ['swapped channels', 'let r = (c >> 11u) & 31u', 'let r = c & 31u', 'let b = c & 31u', 'let b = (c >> 11u) & 31u'],
]);
add('Pack c into one u32: x in bits 0 to 9, y in bits 10 to 19, z in bits 20 to 29, w in bits 30 and 31. Limit x, y and z to 1023 and w to 3 before packing.', `fn pack_10_10_10_2(c: vec4<u32>) -> u32 {
  let v = min(c, vec4<u32>(1023u, 1023u, 1023u, 3u));
  return v.x | (v.y << 10u) | (v.z << 20u) | (v.w << 30u);
}`, [u(0, 4000, 1, 2, 3, 4, 512, 1023, 1024, 5000000)], c => sum(c.map((x, k) => Math.min(x, k < 3 ? 1023 : 3) * 2 ** (10 * k))), [
  ['wrong operator', 'min(c, vec4<u32>(1023u, 1023u, 1023u, 3u))', 'c & vec4<u32>(1023u, 1023u, 1023u, 3u)'],
  ['wrong direction', 'let v = min(c, vec4<u32>(1023u, 1023u, 1023u, 3u));', 'let v = min(c, vec4<u32>(1023u));', 'v.x | (v.y << 10u) | (v.z << 20u) | (v.w << 30u)', '(v.x << 22u) | (v.y << 12u) | (v.z << 2u) | (v.w & 3u)'],
  ['wrong shift', 'vec4<u32>(1023u, 1023u, 1023u, 3u)', 'vec4<u32>(1023u)', '(v.y << 10u) | (v.z << 20u) | (v.w << 30u)', '(v.y << 8u) | (v.z << 16u) | (v.w << 24u)'],
  ['wrong type', 'min(c, vec4<u32>(1023u, 1023u, 1023u, 3u))', 'min(c, vec4<u32>(1023, 1023, 1023, 3))', 'v.x | (v.y << 10u) | (v.z << 20u) | (v.w << 30u)', 'v.x + v.y * 1024.0 + (v.z << 20u) + (v.w << 30u)'],
]);
add('The low 16 bits of x hold four 4-bit numbers. Widen each to 8 bits by writing it twice, so 0x1234 becomes 0x11223344. Ignore the high 16 bits.', `fn expand_4444(x: u32) -> u32 {
  var n = x & 0xffffu;
  n = (n | (n << 8u)) & 0x00ff00ffu;
  n = (n | (n << 4u)) & 0x0f0f0f0fu;
  return n | (n << 4u);
}`, [u(0, 0xffffffff, 0x1234, 0xffff, 0x10000, 0xf, 0xf000)], x => parseInt((x & 0xffff).toString(16).padStart(4, '0').replace(/./g, '$&$&'), 16), [
  ['wrong formula', '  return n | (n << 4u);', '  return n << 4u;'],
  ['wrong direction', `fn expand_4444(x: u32) -> u32 {
  var r = 0u;
  for (var k = 0u; k < 4u; k++) {
    let d = (x >> (4u * k)) & 0xfu;
    r = (r << 8u) | (d * 17u);
  }
  return r;
}`],
  ['wrong constant', `fn expand_4444(x: u32) -> u32 {
  var r = 0u;
  for (var k = 0u; k < 4u; k++) {
    let d = (x >> (4u * k)) & 0xfu;
    r |= (d * 16u) << (8u * k);
  }
  return r;
}`],
]);
add('Decode a 16-bit half float held in the low 16 bits of h: 1 sign bit, 5 exponent bits with bias 15, 10 fraction bits. Exponent 0 means a subnormal number. Exponent 31 does not occur.', `fn half_decode(h: u32) -> f32 {
  let e = i32((h >> 10u) & 31u);
  let m = f32(h & 1023u) / 1024.0;
  let s = select(1.0, -1.0, (h & 0x8000u) != 0u);
  if (e == 0) { return s * m * exp2(-14.0); }
  return s * (1.0 + m) * exp2(f32(e - 15));
}`, [HALF], h => (h >> 15 ? -1 : 1) * tiny(h >> 10 & 31, h & 1023, 10, 15), [
  ['missing case', '  if (e == 0) { return s * m * exp2(-14.0); }\n', '', 'e - 15', 'e - 16'],
  ['wrong constant', 'f32(e - 15)', 'f32(e - 16)', 'exp2(-14.0)', 'exp2(-15.0)'],
  ['missing mask', 'let e = i32((h >> 10u) & 31u)', 'let e = i32(h >> 10u)', 'let s = select(1.0, -1.0, (h & 0x8000u) != 0u)', 'let s = select(1.0, -1.0, h >= 0x8000u)'],
  ['missing case', 's * (1.0 + m) * exp2', 's * m * exp2', '  let m = f32(h & 1023u) / 1024.0;', '  let m = f32(h & 1023u) / 512.0;'],
], { tol: 1e-6, also: [[0x7800], [0x77ff]], fix: ([h]) => [(h >> 10 & 31) === 31 ? h ^ 0x400 : h] });
add('Convert x to a 16-bit half float: 1 sign bit, 5 exponent bits with bias 15, 10 fraction bits. Cut off extra fraction bits. x is 0 or has a size from 2^-14 to 65504. Zero gives 0.', `fn half_encode(x: f32) -> u32 {
  if (x == 0.0) { return 0u; }
  let b = bitcast<u32>(x);
  let e = ((b >> 23u) & 255u) - 112u;
  return ((b >> 16u) & 0x8000u) | (e << 10u) | ((b >> 13u) & 1023u);
}`, [f(-65504, 65504, 0, 1, -1, 1.5, -2, .25, 2 ** -14, .1, 65503, 3.14159)], x => { if (!x) return 0; const a = Math.abs(x), e = Math.floor(Math.log2(a)); return (x < 0 ? 32768 : 0) + (e + 15) * 1024 + Math.floor((a / 2 ** e - 1) * 1024); }, [
  ['missing mask', '(b >> 23u) & 255u', 'b >> 23u', '(b >> 13u) & 1023u', 'b & 1023u'],
  ['missing zero case', '  if (x == 0.0) { return 0u; }\n', ''],
], { fix: ([x]) => [x && Math.abs(x) < 2 ** -14 ? .5 : x] });
add('Decode a shared-exponent colour. Red, green and blue are bytes 0, 1 and 2 of x and e is byte 3. Each channel is its byte times 2^(e - 136). If e is 0 the colour is black.', `fn rgbe_decode(x: u32) -> vec3<f32> {
  let e = x >> 24u;
  if (e == 0u) { return vec3<f32>(0.0); }
  let m = vec3<f32>(f32(x & 255u), f32((x >> 8u) & 255u), f32((x >> 16u) & 255u));
  return m * exp2(f32(e) - 136.0);
}`, [u(0, 0xffffffff, 0x80ff8040, 0x00ffffff, 0x81010203, 0x90ff00ff)], x => bytes(x).slice(0, 3).map(b => x >>> 24 ? b * 2 ** ((x >>> 24) - 136) : 0), [
  ['wrong constant', 'f32(e) - 136.0', 'f32(e) - 128.0'],
  ['swapped channels', 'vec3<f32>(f32(x & 255u), f32((x >> 8u) & 255u), f32((x >> 16u) & 255u))', 'vec3<f32>(f32((x >> 24u) & 255u), f32((x >> 16u) & 255u), f32((x >> 8u) & 255u))', 'let e = x >> 24u', 'let e = x & 255u'],
], { fix: ([x]) => [x >>> 24 ? ((x & 0xffffff) + (110 + (x >>> 24) % 40) * 2 ** 24) : x], also: [[0x8800ff01], [0x88102030]] });
add('Decode the 11-bit unsigned float in the low 11 bits of x: 5 exponent bits with bias 15 above 6 fraction bits. Exponent 0 means a subnormal number. Exponent 31 does not occur. Ignore higher bits.', `fn decode_float11(x: u32) -> f32 {
  let e = (x >> 6u) & 31u;
  let m = f32(x & 63u);
  if (e == 0u) { return m * exp2(-20.0); }
  return (64.0 + m) * exp2(f32(e) - 21.0);
}`, [u(0, 0xffffffff, 1, 63, 64, 960, 0x3c1, 0x7bf, 0x800)], x => tiny(x >>> 6 & 31, x & 63, 6, 15), [
  ['missing mask', 'let e = (x >> 6u) & 31u', 'let e = x >> 6u', 'let m = f32(x & 63u)', 'let m = f32(x & 127u)'],
  ['wrong formula', '(64.0 + m) * exp2(f32(e) - 21.0)', '(1.0 + m) * exp2(f32(e) - 15.0)'],
  ['wrong constant', 'x >> 6u', 'x >> 10u', 'x & 63u', 'x & 1023u'],
], { tol: 1e-6, also: [[0x780], [0x3ff]], fix: ([x]) => [(x >>> 6 & 31) === 31 ? x - 0x400 : x] });
add('Project the unit vector n onto the octahedron |x| + |y| + |z| = 1 and return its x and y. Where n.z is negative fold them: x becomes (1 - |y|) with the sign of x, y becomes (1 - |x|) with the sign of y. Zero counts as positive.', `fn oct_encode(n: vec3<f32>) -> vec2<f32> {
  let p = n.xy / (abs(n.x) + abs(n.y) + abs(n.z));
  if (n.z >= 0.0) { return p; }
  let s = select(vec2<f32>(-1.0), vec2<f32>(1.0), p >= vec2<f32>(0.0));
  return (1.0 - abs(p.yx)) * s;
}`, [f(-1, 1, 0, .5, -.5)], n => { const t = sum(n.map(Math.abs)), x = n[0] / t, y = n[1] / t, g = v => v >= 0 ? 1 : -1; return n[2] >= 0 ? [x, y] : [(1 - Math.abs(y)) * g(x), (1 - Math.abs(x)) * g(y)]; }, [
  ['swapped roles', 'abs(p.yx)', 'abs(p.xy)'],
  ['wrong formula', 'n.xy / (abs(n.x) + abs(n.y) + abs(n.z))', 'n.xy / length(n)'],
  ['equal inputs', '  let s = select(vec2<f32>(-1.0), vec2<f32>(1.0), p >= vec2<f32>(0.0));\n  return (1.0 - abs(p.yx)) * s;', '  let s = sign(p);\n  return s - p.yx * s;'],
  ['missing case', '  if (n.z >= 0.0) { return p; }\n  let s', '  let q = p * sign(n.z);\n  let s', 'abs(p.yx)', 'abs(q)'],
], { fix: ([n]) => [len(n) < .1 ? [0, 0, -1] : unit(n)], also: [[[0, 0, -1]], [[1, 0, 0]], [[0, -.6, -.8]]] });
add('p holds octahedral coordinates from -1 to 1. Let z = 1 - |p.x| - |p.y|. Where z is negative, replace x by (1 - |y|) with the sign of x and y by (1 - |x|) with the sign of y, both from the old values. Return (x, y, z) scaled to length 1.', `fn oct_decode(p: vec2<f32>) -> vec3<f32> {
  let z = 1.0 - abs(p.x) - abs(p.y);
  let t = max(-z, 0.0);
  let x = p.x - select(-t, t, p.x >= 0.0);
  let y = p.y - select(-t, t, p.y >= 0.0);
  return normalize(vec3<f32>(x, y, z));
}`, [f(-1, 1, .5, -.25, .75)], p => { const z = 1 - Math.abs(p[0]) - Math.abs(p[1]), g = v => v >= 0 ? 1 : -1; return unit(z < 0 ? [(1 - Math.abs(p[1])) * g(p[0]), (1 - Math.abs(p[0])) * g(p[1]), z] : [...p, z]); }, [
  ['stale value', '  let t = max(-z, 0.0);\n  let x = p.x - select(-t, t, p.x >= 0.0);\n  let y = p.y - select(-t, t, p.y >= 0.0);', '  var x = p.x;\n  var y = p.y;\n  if (z < 0.0) {\n    x = (1.0 - abs(y)) * select(-1.0, 1.0, x >= 0.0);\n    y = (1.0 - abs(x)) * select(-1.0, 1.0, y >= 0.0);\n  }'],
  ['sign', 'p.x - select(-t, t, p.x >= 0.0)', 'p.x + select(-t, t, p.x >= 0.0)', 'p.y - select(-t, t, p.y >= 0.0)', 'p.y + select(-t, t, p.y >= 0.0)'],
  ['missing clamp', 'let t = max(-z, 0.0)', 'let t = -z'],
  ['wrong formula', '  let z = 1.0 - abs(p.x) - abs(p.y);\n  let t = max(-z, 0.0);', '  let z = sqrt(max(1.0 - dot(p, p), 0.0));\n  let t = 0.0;'],
]);
add('a and b each hold four signed 8-bit numbers. Multiply matching bytes and return the sum of the four products.', `fn dot_bytes(a: u32, b: u32) -> i32 {
  var s = 0;
  for (var k = 0u; k < 4u; k++) {
    let x = bitcast<i32>(a << (24u - 8u * k)) >> 24u;
    let y = bitcast<i32>(b << (24u - 8u * k)) >> 24u;
    s += x * y;
  }
  return s;
}`, [ANY, ANY], (a, b) => dot([...new Int8Array(new Uint32Array([a]).buffer)], [...new Int8Array(new Uint32Array([b]).buffer)]), [
  ['signedness', 'bitcast<i32>(a << (24u - 8u * k)) >> 24u', 'i32((a >> (8u * k)) & 255u)', 'bitcast<i32>(b << (24u - 8u * k)) >> 24u', 'i32((b >> (8u * k)) & 255u)'],
  ['swapped roles', 'b << (24u - 8u * k)', 'b << (8u * k)'],
  ['signedness', 'bitcast<i32>(a << (24u - 8u * k)) >> 24u', 'i32((a << (24u - 8u * k)) >> 24u)', 'bitcast<i32>(b << (24u - 8u * k)) >> 24u', 'i32((b << (24u - 8u * k)) >> 24u)'],
]);
add('Map signed numbers to unsigned ones in the order 0, -1, 1, -2, 2, ...: x gives 2x when x is at least 0 and -2x - 1 when x is negative. It must be right for every i32.', `fn zigzag_encode(x: i32) -> u32 {
  return bitcast<u32>((x << 1u) ^ (x >> 31u));
}`, [INT], x => x >= 0 ? 2 * x : -2 * x - 1, [
  ['off by one', `fn zigzag_encode(x: i32) -> u32 {
  if (x < 0) {
    return u32(-x) * 2u + 1u;
  }
  return u32(x) * 2u;
}`],
  ['swapped roles', `fn zigzag_encode(x: i32) -> u32 {
  if (x > 0) {
    return u32(x) * 2u - 1u;
  }
  return u32(-x) * 2u;
}`],
  ['signedness', `fn zigzag_encode(x: i32) -> u32 {
  let v = bitcast<u32>(x);
  return (v << 1u) ^ (v >> 31u);
}`],
]);
add('Undo zigzag coding: even n gives n / 2 and odd n gives -(n + 1) / 2, so 0, 1, 2, 3 give 0, -1, 1, -2. It must be right for every u32.', `fn zigzag_decode(n: u32) -> i32 {
  let half = bitcast<i32>(n >> 1u);
  return select(half, -half - 1, (n & 1u) == 1u);
}`, [ANY], n => n % 2 ? -(n + 1) / 2 : n / 2, [
  ['off by one', '-half - 1', '-half'],
  ['overflow', `fn zigzag_decode(n: u32) -> i32 {
  if ((n & 1u) == 1u) {
    return -i32((n + 1u) / 2u);
  }
  return i32(n / 2u);
}`],
  ['swapped roles', '-half - 1, (n & 1u) == 1u', '-half, (n & 1u) == 0u'],
  ['signedness', '  let half = bitcast<i32>(n >> 1u);\n', '  let s = bitcast<i32>(n);\n  let half = s >> 1u;\n'],
]);
add('A number is stored as groups of 7 bits with leading empty groups left out, but always at least one group. Return how many groups x needs.', `fn varint_groups(x: u32) -> u32 {
  var n = 1u;
  var v = x >> 7u;
  while (v != 0u) {
    v = v >> 7u;
    n += 1u;
  }
  return n;
}`, [u(0, 0xffffffff, 1, 127, 128, 16383, 16384, 2097151, 2097152, 268435455, 268435456)], x => Math.max(1, Math.ceil(x.toString(2).replace(/^0$/, '').length / 7)), [
  ['missing zero case', 'var n = 1u', 'var n = 0u', 'x >> 7u', 'x'],
  ['units', 'x >> 7u', 'x >> 8u', 'v >> 7u', 'v >> 8u'],
  ['comparison', `fn varint_groups(x: u32) -> u32 {
  var n = 1u;
  var top = 128u;
  while (x > top && n < 5u) {
    top = top << 7u;
    n += 1u;
  }
  return n;
}`],
]);
add('b holds the bits of a finite 32-bit float. Return the bits of the next larger float. Both 0 and -0 give the smallest positive float, whose bits are 1. The largest negative float gives -0.', `fn next_up_bits(b: u32) -> u32 {
  if ((b & 0x7fffffffu) == 0u) { return 1u; }
  if ((b >> 31u) == 1u) { return b - 1u; }
  return b + 1u;
}`, [u(0, 0xff7fffff, 1, 0x80000000, 0x80000001, 0x3f800000, 0xbf800000, 0x7f7fffff, 0x807fffff, 0x7fffff)], b => { if (b % 2 ** 31 === 0) return 1; return b >= 2 ** 31 ? b - 1 : b + 1; }, [
  ['sign', '  if ((b >> 31u) == 1u) { return b - 1u; }\n', ''],
  ['missing zero case', '  if ((b & 0x7fffffffu) == 0u) { return 1u; }\n', ''],
  ['sign', 'if ((b >> 31u) == 1u) { return b - 1u; }', 'if (b == 0x80000000u) { return 0u; }', '(b & 0x7fffffffu) == 0u', 'b == 0u'],
], { fix: ([b]) => [(b & 0x7f800000) === 0x7f800000 ? (b & 0xbfffffff) >>> 0 : b] });
add('Return how many steps from one 32-bit float to the next lie between a and b. Equal numbers give 0, and 0 and -0 count as equal. a and b are finite.', `fn ulps_apart(a: f32, b: f32) -> u32 {
  let x = bitcast<i32>(a);
  let y = bitcast<i32>(b);
  let p = select(x, -2147483648 - x, x < 0);
  let q = select(y, -2147483648 - y, y < 0);
  return bitcast<u32>(max(p, q) - min(p, q));
}`, [f(-100, 100, 0, -0, 1, -1, 1 + 2 ** -23, 1 - 2 ** -24, 2), f(-100, 100, 0, -0, 1, -1, 1 - 2 ** -23, 2 ** -20)], (a, b) => { const k = x => { const v = new Uint32Array(new Float32Array([Math.abs(x)]).buffer)[0]; return x < 0 ? -v : v; }; return Math.abs(k(a) - k(b)); }, [
  ['sign', 'select(x, -2147483648 - x, x < 0)', 'x', 'select(y, -2147483648 - y, y < 0)', 'y'],
  ['sign', 'select(x, -2147483648 - x, x < 0)', 'abs(x)', 'select(y, -2147483648 - y, y < 0)', 'abs(y)'],
  ['off by one', 'select(x, -2147483648 - x, x < 0)', 'select(x, ~x, x < 0)', 'select(y, -2147483648 - y, y < 0)', 'select(y, ~y, y < 0)'],
]);
add('Limit x and y to -1 through 1, multiply by 32767 and round to the nearest integer. Return both as 16-bit two\'s complement numbers in one u32, x in the low half.', `fn pack_two_snorm(v: vec2<f32>) -> u32 {
  let s = vec2<i32>(floor(clamp(v, vec2<f32>(-1.0), vec2<f32>(1.0)) * 32767.0 + 0.5));
  let n = bitcast<vec2<u32>>(s);
  return (n.x & 0xffffu) | (n.y << 16u);
}`, [f(-1.3, 1.3, 0, 1, -1, .25, -.25, -.00004)], v => { const [x, y] = v.map(a => Math.floor(Math.fround(clamp(a, -1, 1) * 32767) + .5) & 0xffff); return x + y * 65536; }, [
  ['missing mask', '(n.x & 0xffffu) | (n.y << 16u)', 'n.x | (n.y << 16u)'],
  ['rounding', '  let s = vec2<i32>(floor(clamp(v, vec2<f32>(-1.0), vec2<f32>(1.0)) * 32767.0 + 0.5));', '  let s = vec2<i32>(clamp(v, vec2<f32>(-1.0), vec2<f32>(1.0)) * 32767.0 + 0.5);'],
  ['signedness', '  let s = vec2<i32>(floor(clamp(v, vec2<f32>(-1.0), vec2<f32>(1.0)) * 32767.0 + 0.5));\n  let n = bitcast<vec2<u32>>(s);', '  let s = floor(clamp(v, vec2<f32>(-1.0), vec2<f32>(1.0)) * 32767.0 + 0.5);\n  let n = vec2<u32>(s);'],
  ['wrong constant', 'vec2<f32>(-1.0), vec2<f32>(1.0)) * 32767.0 + 0.5)', 'vec2<f32>(0.0), vec2<f32>(1.0)) * 65535.0 + 0.5)', '(n.x & 0xffffu) | (n.y << 16u)', '(n.x << 16u) | (n.y & 0xffffu)'],
]);
add('Red, green and blue are bytes 0, 1 and 2 of c. Return the grey level (77 red + 150 green + 29 blue + 128) / 256, rounded down.', `fn grey_level(c: u32) -> u32 {
  let r = c & 255u;
  let g = (c >> 8u) & 255u;
  let b = (c >> 16u) & 255u;
  return (77u * r + 150u * g + 29u * b + 128u) >> 8u;
}`, [ANY], c => Math.floor((dot(bytes(c), [77, 150, 29, 0]) + 128) / 256), [
  ['swapped channels', 'let r = c & 255u', 'let r = (c >> 16u) & 255u', 'let b = (c >> 16u) & 255u', 'let b = c & 255u'],
  ['integer division', '(77u * r + 150u * g + 29u * b + 128u) >> 8u', '77u * r / 256u + 150u * g / 256u + 29u * b / 256u'],
  ['missing mask', '(c >> 8u) & 255u', '(c >> 8u)', '(c >> 16u) & 255u', '(c >> 16u)'],
]);
add('Mix the 8-bit numbers a and b with weight w from 0 to 255: compute (a * (255 - w) + b * w) / 255 rounded to the nearest integer.', `fn mix_bytes(a: u32, b: u32, w: u32) -> u32 {
  let s = a * (255u - w) + b * w;
  return (s + 127u) / 255u;
}`, [BYTE, BYTE, BYTE], (a, b, w) => Math.round((a * (255 - w) + b * w) / 255), [
  ['wrong constant', '255u - w', '256u - w', '(s + 127u) / 255u', '(s + 128u) >> 8u'],
  ['rounding', '(s + 127u) / 255u', 's / 255u'],
  ['overflow', `fn mix_bytes(a: u32, b: u32, w: u32) -> u32 {
  let d = (b - a) * w;
  return a + (d + 127u) / 255u;
}`],
  ['swapped roles', 'a * (255u - w) + b * w', 'a * w + b * (255u - w)', '(s + 127u) / 255u', 's / 255u'],
]);

// Hashing and noise
add('Mix the bits of x: exclusive-or with x >> 16, multiply by 0x85ebca6b, exclusive-or with itself >> 13, multiply by 0xc2b2ae35, exclusive-or with itself >> 16.', `fn mix32(x: u32) -> u32 {
  var h = x;
  h = (h ^ (h >> 16u)) * 0x85ebca6bu;
  h = (h ^ (h >> 13u)) * 0xc2b2ae35u;
  return h ^ (h >> 16u);
}`, [ANY], x => { x ^= x >>> 16; x = Math.imul(x, 0x85ebca6b); x ^= x >>> 13; x = Math.imul(x, 0xc2b2ae35); return (x ^ x >>> 16) >>> 0; }, [
  ['order of operations', '(h ^ (h >> 16u)) * 0x85ebca6bu', 'h ^ ((h >> 16u) * 0x85ebca6bu)', '(h ^ (h >> 13u)) * 0xc2b2ae35u', 'h ^ ((h >> 13u) * 0xc2b2ae35u)'],
  ['missing step', 'return h ^ (h >> 16u)', 'return h'],
  ['swapped roles', '0x85ebca6bu', '0xc2b2ae35u', '(h ^ (h >> 13u)) * 0xc2b2ae35u', '(h ^ (h >> 13u)) * 0x85ebca6bu'],
  ['signedness', 'var h = x;', 'var h = bitcast<i32>(x);', '* 0x85ebca6bu', '* -2048144789', '* 0xc2b2ae35u', '* -1028477387', 'return h ^ (h >> 16u);', 'return bitcast<u32>(h ^ (h >> 16u));'],
]);
add('Hash the four bytes of x, lowest byte first. Start from 2166136261. For each byte, exclusive-or it into the hash and then multiply by 16777619.', `fn hash_bytes(x: u32) -> u32 {
  var h = 2166136261u;
  for (var k = 0u; k < 4u; k++) {
    h = h ^ ((x >> (8u * k)) & 255u);
    h = h * 16777619u;
  }
  return h;
}`, [ANY], x => N(bytes(x).reduce((h, b) => (h ^ B(b)) * 16777619n & 0xffffffffn, 2166136261n)), [
  ['order of operations', '    h = h ^ ((x >> (8u * k)) & 255u);\n    h = h * 16777619u;', '    h = h * 16777619u;\n    h = h ^ ((x >> (8u * k)) & 255u);'],
  ['missing mask', '((x >> (8u * k)) & 255u)', '(x >> (8u * k))'],
  ['wrong initial value', 'var h = 2166136261u', 'var h = 0u', '8u * k', '24u - 8u * k'],
]);
add('Let s = 747796405 x + 2891336453. Let w = ((s >> ((s >> 28) + 4)) ^ s) * 277803737. Return (w >> 22) ^ w. All arithmetic wraps modulo 2^32.', `fn permute32(x: u32) -> u32 {
  let s = x * 747796405u + 2891336453u;
  let w = ((s >> ((s >> 28u) + 4u)) ^ s) * 277803737u;
  return (w >> 22u) ^ w;
}`, [ANY], x => { const m = v => v & 0xffffffffn, s = m(B(x) * 747796405n + 2891336453n), w = m((s >> (s >> 28n) + 4n ^ s) * 277803737n); return N(w >> 22n ^ w); }, [
  ['wrong variable', '(s >> 28u) + 4u', '(x >> 28u) + 4u', '(w >> 22u) ^ w', '(w >> 22u) ^ s'],
  ['order of operations', 'x * 747796405u + 2891336453u', '(x + 2891336453u) * 747796405u', '(s >> 28u) + 4u', 's >> 28u'],
]);
add('Fold v into the running hash s: return s exclusive-or (v + 0x9e3779b9 + (s << 6) + (s >> 2)), wrapping modulo 2^32.', `fn fold_hash(s: u32, v: u32) -> u32 {
  let t = v + 0x9e3779b9u + (s << 6u) + (s >> 2u);
  return s ^ t;
}`, [ANY, ANY], (s, v) => u32(B(s) ^ B.asUintN(32, B(v) + 0x9e3779b9n + (B(s) << 6n) + (B(s) >> 2n))), [
  ['order of operations', 'let t = v + 0x9e3779b9u + (s << 6u) + (s >> 2u);', 'let t = (s ^ v) + 0x9e3779b9u;', 'return s ^ t;', 'return t + (s << 6u) + (s >> 2u);'],
  ['swapped roles', '(s << 6u) + (s >> 2u)', '(v << 6u) + (v >> 2u)', 'return s ^ t', 'return v ^ t'],
  ['wrong shift', '(s << 6u) + (s >> 2u)', '(s << 2u) + (s >> 6u)'],
]);
add('Advance a 16-bit shift register held in the low 16 bits of s. The new bit is the exclusive or of bits 0, 2, 3 and 5. Shift right by one and place the new bit at bit 15. Ignore the high 16 bits of s and return them as 0.', `fn shift_register16(s: u32) -> u32 {
  let v = s & 0xffffu;
  let b = (v ^ (v >> 2u) ^ (v >> 3u) ^ (v >> 5u)) & 1u;
  return (v >> 1u) | (b << 15u);
}`, [u(0, 0xffffffff, 1, 4, 8, 32, 0xace1, 0xffff, 0x10000)], s => { const b = low(s).slice(0, 16); return parseInt([...b.slice(1), (b[0] + b[2] + b[3] + b[5]) % 2].reverse().join(''), 2); }, [
  ['missing mask', 'let v = s & 0xffffu', 'let v = s', 'b << 15u', 'b << 16u'],
  ['wrong direction', '  return (v >> 1u) | (b << 15u);', '  return ((v << 1u) | b) & 0xffffu;'],
]);
add('Compute the 8-bit checksum of the four bytes of x, highest byte first. Start from 0. For each byte, exclusive-or it in, then repeat 8 times: shift left by one, and if a 1 left bit 7, exclusive-or with 7. Keep 8 bits.', `fn crc8_word(x: u32) -> u32 {
  var c = 0u;
  for (var k = 0u; k < 4u; k++) {
    c = c ^ ((x >> (24u - 8u * k)) & 255u);
    for (var j = 0u; j < 8u; j++) {
      c = (c << 1u) ^ select(0u, 7u, (c & 128u) != 0u);
    }
    c = c & 255u;
  }
  return c;
}`, [ANY], x => { let v = B(x) << 8n; for (let k = 39n; k >= 8n; k--) if (v >> k & 1n) v ^= 0x107n << (k - 8n); return N(v); }, [
  ['state not reset', '    c = c & 255u;\n', '', '  return c;', '  return c & 255u;', '(c & 128u) != 0u', 'c >= 128u'],
  ['wrong direction', '24u - 8u * k', '8u * k'],
  ['update order', '      c = (c << 1u) ^ select(0u, 7u, (c & 128u) != 0u);', '      c = c << 1u;\n      if ((c & 128u) != 0u) { c = c ^ 7u; }'],
]);
add('Write i in the given base and mirror its digits behind the point, so in base 3 the number 5 = 12 gives 0.21 = 7/9. i = 0 gives 0. base is 2 to 10 and i is below 100000.', `fn mirror_digits(i: u32, base: u32) -> f32 {
  var r = 0.0;
  var w = 1.0;
  var v = i;
  while (v != 0u) {
    w = w / f32(base);
    r += w * f32(v % base);
    v = v / base;
  }
  return r;
}`, [u(0, 99999, 1, 2, 3, 5, 9, 1024), u(2, 10, 3, 5, 7)], (i, b) => [...i.toString(b)].reduce((s, c, k) => s + c * b ** k, 0) / b ** i.toString(b).length, [
  ['update order', '    w = w / f32(base);\n    r += w * f32(v % base);', '    r += w * f32(v % base);\n    w = w / f32(base);'],
  ['integer division', 'w = w / f32(base);', 'w = w * f32(1u / base);', 'var w = 1.0', 'var w = 0.5'],
  ['wrong constant', 'v % base', 'v % 2u', 'v / base', 'v / 2u'],
  ['wrong direction', 'r += w * f32(v % base);', 'r = r * f32(base) + f32(v % base);', 'return r;', 'return r * w * w;'],
]);
add('Map the random word h evenly onto 0 to n - 1: return h * n / 2^32 rounded down, using the full product. n is from 1 to 65536.', `fn scale_random(h: u32, n: u32) -> u32 {
  let hi = (h >> 16u) * n;
  let lo = (h & 0xffffu) * n;
  return (hi + (lo >> 16u)) >> 16u;
}`, [ANY, u(1, 65536, 2, 3, 6, 100, 65535)], (h, n) => N(B(h) * B(n) >> 32n), [
  ['overflow', `fn scale_random(h: u32, n: u32) -> u32 {
  let p = h * n;
  return p >> 16u;
}`],
  ['wrong algorithm', `fn scale_random(h: u32, n: u32) -> u32 {
  return h % n;
}`],
  ['lost carry', '  let lo = (h & 0xffffu) * n;\n', '', '(hi + (lo >> 16u)) >> 16u', 'hi >> 16u'],
  ['rounding', `fn scale_random(h: u32, n: u32) -> u32 {
  let t = f32(h) / 4294967296.0;
  return u32(t * f32(n) + 0.5);
}`],
], { also: [[0x5555ffff, 3], [0xaaaaffff, 3], [0x55555556, 3], [0xffffffff, 65536], [0x0000ffff, 65536], [0x3fffffff, 65535]] });
add('Compute a two-part checksum of the four bytes of x, lowest byte first. Start with a = 1 and b = 0. For each byte add it to a, then add a to b, both modulo 65521. Return b * 65536 + a.', `fn adler_word(x: u32) -> u32 {
  var a = 1u;
  var b = 0u;
  for (var k = 0u; k < 32u; k += 8u) {
    a = (a + ((x >> k) & 255u)) % 65521u;
    b = (b + a) % 65521u;
  }
  return (b << 16u) | a;
}`, [ANY], x => { const d = bytes(x); return (4 + dot(d, [4, 3, 2, 1])) * 65536 + 1 + sum(d); }, [
  ['update order', '    a = (a + ((x >> k) & 255u)) % 65521u;\n    b = (b + a) % 65521u;', '    b = (b + a) % 65521u;\n    a = (a + ((x >> k) & 255u)) % 65521u;'],
  ['wrong initial value', 'var a = 1u', 'var a = 0u'],
  ['swapped roles', '(b << 16u) | a', '(a << 16u) | b', 'var a = 1u', 'var a = 0u', 'var b = 0u', 'var b = 1u'],
]);
add('Smooth noise on a line. The value at whole number n is (n * 1597334677 mod 2^32) / 2^32. Between n and n + 1 blend the two values with weight 3f^2 - 2f^3, where f is the fraction of x. x is from 0 to 100.', `fn line_value(n: u32) -> f32 {
  return f32(n * 1597334677u) / 4294967296.0;
}
fn line_noise(x: f32) -> f32 {
  let n = u32(floor(x));
  let f = fract(x);
  let w = f * f * (3.0 - 2.0 * f);
  return mix(line_value(n), line_value(n + 1u), w);
}`, [f(0, 100, 1, .5, 7, 7.25, 12.75)], x => { const v = n => N(B(n) * 1597334677n % 4294967296n) / W, n = Math.floor(x), t = x - n; return mix(v(n), v(n + 1), t * t * (3 - 2 * t)); }, [
  ['swapped roles', 'mix(line_value(n), line_value(n + 1u), w)', 'mix(line_value(n + 1u), line_value(n), w)'],
  ['wrong variable', 'let w = f * f * (3.0 - 2.0 * f)', 'let w = x * x * (3.0 - 2.0 * x)', 'let f = fract(x)', 'let f = x'],
  ['rounding', 'u32(floor(x))', 'u32(round(x))', 'let f = fract(x)', 'let f = abs(x - round(x))'],
  ['wrong formula', 'f * f * (3.0 - 2.0 * f)', 'f', 'line_value(n + 1u)', 'line_value(n) + 1.0'],
]);

// Colour
const RGB = f(0, 1, .5, .25, .75);
add('Return the hue of c from 0 up to 1: 0 for red, 1/3 for green, 2/3 for blue, changing evenly between them. Greys give 0.', `fn rgb_hue(c: vec3<f32>) -> f32 {
  let v = max(c.r, max(c.g, c.b));
  let d = v - min(c.r, min(c.g, c.b));
  if (d == 0.0) { return 0.0; }
  var h = (c.g - c.b) / d;
  if (v == c.g) { h = 2.0 + (c.b - c.r) / d; }
  else if (v == c.b) { h = 4.0 + (c.r - c.g) / d; }
  return fract(h / 6.0);
}`, [RGB], c => { const v = Math.max(...c), d = v - Math.min(...c), k = c.indexOf(v); return d ? (6 + 2 * k + (c[(k + 1) % 3] - c[(k + 2) % 3]) / d) % 6 / 6 : 0; }, [
  ['missing wrap', 'fract(h / 6.0)', 'h / 6.0'],
  ['sign', '2.0 + (c.b - c.r) / d', '2.0 + (c.r - c.b) / d', '4.0 + (c.r - c.g) / d', '4.0 + (c.g - c.r) / d'],
  ['wrong constant', 'h = 2.0 +', 'h = 1.0 +', 'h = 4.0 +', 'h = 2.0 +', 'fract(h / 6.0)', 'fract(h / 3.0)'],
  ['wrong type', 'if (d == 0.0)', 'if (d == 0u)', 'if (v == c.g) { h = 2.0 + (c.b - c.r) / d; }', 'if (v == c.g) { h = 2u + (c.b - c.r) / d; }'],
]);
add('Convert (hue, saturation, lightness), each 0 to 1, to rgb. The colour spread is (1 - |2 * lightness - 1|) * saturation, centred on the lightness. Hue 0 is red, 1/3 green, 2/3 blue, and hue 1 is red again.', `fn hsl_to_rgb(c: vec3<f32>) -> vec3<f32> {
  let spread = (1.0 - abs(2.0 * c.z - 1.0)) * c.y;
  let k = fract(c.xxx + vec3<f32>(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0;
  let pure = clamp(abs(k - 3.0) - 1.0, vec3<f32>(0.0), vec3<f32>(1.0));
  return c.z + spread * (pure - 0.5);
}`, [RGB], ([h, s, l]) => [0, 8, 4].map(n => { const k = (n + h * 12) % 12; return l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1)); }), [
  ['wrong formula', 'let spread = (1.0 - abs(2.0 * c.z - 1.0)) * c.y', 'let spread = c.z * c.y', 'c.z + spread * (pure - 0.5)', 'c.z - spread + spread * pure'],
  ['swapped roles', 'abs(2.0 * c.z - 1.0)) * c.y', 'abs(2.0 * c.y - 1.0)) * c.z', 'return c.z + spread', 'return c.y + spread'],
  ['missing offset', 'abs(k - 3.0) - 1.0', 'abs(k - 3.0)', 'pure - 0.5', 'pure - 1.0'],
]);
add('Convert rgb to (Y, Cb, Cr) with Y = 0.299 r + 0.587 g + 0.114 b, Cb = 0.5 + (b - Y) / 1.772 and Cr = 0.5 + (r - Y) / 1.402.', `fn rgb_to_ycbcr(c: vec3<f32>) -> vec3<f32> {
  let y = dot(c, vec3<f32>(0.299, 0.587, 0.114));
  let cb = 0.5 + (c.b - y) / 1.772;
  let cr = 0.5 + (c.r - y) / 1.402;
  return vec3<f32>(y, cb, cr);
}`, [RGB], ([r, g, b]) => [.299 * r + .587 * g + .114 * b, .5 - .168735892 * r - .331264108 * g + .5 * b, .5 + .5 * r - .418687589 * g - .081312411 * b], [
  ['swapped roles', '(c.b - y) / 1.772', '(c.r - y) / 1.402', '(c.r - y) / 1.402', '(c.b - y) / 1.772'],
  ['missing offset', '0.5 + (c.b - y) / 1.772', '(c.b - y) / 1.772', '0.5 + (c.r - y) / 1.402', '(c.r - y) / 1.402'],
  ['wrong constant', '1.772', '1.402', '1.402', '1.772'],
  ['order of operations', '0.5 + (c.b - y) / 1.772', '(0.5 + c.b - y) / 1.772', '0.5 + (c.r - y) / 1.402', '(0.5 + c.r - y) / 1.402'],
]);
add('Apply the lossless colour step to integers (r, g, b): co = r - b, t = b + floor(co / 2), cg = g - t, y = t + floor(cg / 2). Return (y, co, cg).', `fn to_ycocg(c: vec3<i32>) -> vec3<i32> {
  let co = c.r - c.b;
  let t = c.b + (co >> 1u);
  let cg = c.g - t;
  return vec3<i32>(t + (cg >> 1u), co, cg);
}`, [i(0, 255, 1, 2, 127, 128)], ([r, g, b]) => { const co = r - b, t = b + Math.floor(co / 2), cg = g - t; return [t + Math.floor(cg / 2), co, cg]; }, [
  ['rounding', 'co >> 1u', 'co / 2', 'cg >> 1u', 'cg / 2'],
  ['wrong variable', 'let cg = c.g - t;', 'let cg = c.g - c.b;', 't + (cg >> 1u)', 'c.b + (cg >> 1u)'],
  ['sign', 'let co = c.r - c.b;', 'let co = c.b - c.r;', 'c.b + (co >> 1u)', 'c.r + (co >> 1u)'],
]);
add('Undo the lossless colour step. c holds integers (y, co, cg). Let t = y - floor(cg / 2), g = cg + t, b = t - floor(co / 2), r = b + co. Return (r, g, b).', `fn from_ycocg(c: vec3<i32>) -> vec3<i32> {
  let t = c.x - (c.z >> 1u);
  let g = c.z + t;
  let b = t - (c.y >> 1u);
  return vec3<i32>(b + c.y, g, b);
}`, [i(-255, 255, 0, 1, -1, 127, -128)], ([y, co, cg]) => { const t = y - Math.floor(cg / 2), b = t - Math.floor(co / 2); return [b + co, cg + t, b]; }, [
  ['wrong variable', 'c.z >> 1u', 'c.y >> 1u', 'let g = c.z + t', 'let g = c.y + t', 't - (c.y >> 1u)', 't - (c.z >> 1u)', 'b + c.y', 'b + c.z'],
  ['rounding', 'c.z >> 1u', 'c.z / 2', 'c.y >> 1u', 'c.y / 2'],
  ['stale value', 'let b = t - (c.y >> 1u)', 'let b = c.x - (c.y >> 1u)'],
]);
add('Blend per channel: where the base a is below 0.5 return 2ab, otherwise return 1 - 2(1 - a)(1 - b).', `fn overlay_blend(a: vec3<f32>, b: vec3<f32>) -> vec3<f32> {
  let dark = 2.0 * a * b;
  let light = 1.0 - 2.0 * (1.0 - a) * (1.0 - b);
  return select(light, dark, a < vec3<f32>(0.5));
}`, [RGB, RGB], (a, b) => a.map((x, k) => x < .5 ? 2 * x * b[k] : 2 * x + 2 * b[k] - 2 * x * b[k] - 1), [
  ['wrong variable', 'a < vec3<f32>(0.5)', 'b < vec3<f32>(0.5)'],
  ['wrong formula', 'let dark = 2.0 * a * b', 'let dark = a * b', '1.0 - 2.0 * (1.0 - a) * (1.0 - b)', '1.0 - (1.0 - a) * (1.0 - b)'],
  ['wrong type', `fn overlay_blend(a: vec3<f32>, b: vec3<f32>) -> vec3<f32> {
  if (a < vec3<f32>(0.5)) {
    return 2.0 * a * b;
  }
  return 1.0 - 2.0 * (1.0 - a) * (1.0 - b);
}`],
]);
add('Brighten base b by source s: return 0 if b is 0, otherwise 1 if s is at least 1, otherwise b / (1 - s) limited to at most 1. b and s are from 0 to 1.', `fn colour_dodge(b: f32, s: f32) -> f32 {
  if (b == 0.0) { return 0.0; }
  if (s >= 1.0) { return 1.0; }
  return min(b / (1.0 - s), 1.0);
}`, [f(0, 1, .5, .25), f(0, 1, .5, .75)], (b, s) => b === 0 ? 0 : b >= 1 - s ? 1 : b / (1 - s), [
  ['check order', '  if (b == 0.0) { return 0.0; }\n  if (s >= 1.0) { return 1.0; }', '  if (s >= 1.0) { return 1.0; }\n  if (b == 0.0) { return 0.0; }'],
  ['wrong formula', 'min(b / (1.0 - s), 1.0)', '1.0 - min((1.0 - b) / s, 1.0)'],
  ['missing clamp', 'if (s >= 1.0)', 'if (s > 1.0)', 'min(b / (1.0 - s), 1.0)', 'b / max(1.0 - s, 0.001)'],
], { also: [[0, 1], [0, 1], [.5, 1], [1, 1]] });
add('c is a colour whose rgb was multiplied by its alpha. Divide rgb by alpha, limit it to 0 through 1 and keep alpha. Return all zeros if alpha is not above 0.', `fn unpremultiply(c: vec4<f32>) -> vec4<f32> {
  if (c.a <= 0.0) { return vec4<f32>(0.0); }
  let rgb = clamp(c.rgb / c.a, vec3<f32>(0.0), vec3<f32>(1.0));
  return vec4<f32>(rgb, c.a);
}`, [f(0, 1, .5, .25)], c => c[3] > 0 ? [...c.slice(0, 3).map(x => Math.min(1, x / c[3])), c[3]] : [0, 0, 0, 0], [
  ['wrong formula', 'c.rgb / c.a', 'c.rgb * c.a'],
  ['missing clamp', 'if (c.a <= 0.0) { return vec4<f32>(0.0); }', 'if (c.a <= 0.0) { return c; }', 'clamp(c.rgb / c.a, vec3<f32>(0.0), vec3<f32>(1.0))', 'c.rgb / c.a'],
  ['missing zero case', '  if (c.a <= 0.0) { return vec4<f32>(0.0); }\n', '', 'c.rgb / c.a', 'c.rgb / max(c.a, 0.0001)'],
], { also: [[[.3, .4, 0, 0]], [[.2, .1, .3, 0]]] });
add('Encode linear light as sRGB per channel: 12.92 c where c is at most 0.0031308, otherwise 1.055 c^(1/2.4) - 0.055. c is from 0 to 1.', `fn srgb_encode(c: vec3<f32>) -> vec3<f32> {
  let low = c * 12.92;
  let high = 1.055 * pow(c, vec3<f32>(1.0 / 2.4)) - 0.055;
  return select(high, low, c <= vec3<f32>(0.0031308));
}`, [f(0, 1, .001, .003, .0032, .01, .5)], c => c.map(x => x <= .0031308 ? 12.92 * x : 1.055 * Math.exp(Math.log(x) / 2.4) - .055), [
  ['wrong constant', 'c <= vec3<f32>(0.0031308)', 'c <= vec3<f32>(0.04045)', 'let low = c * 12.92', 'let low = c / 12.92'],
  ['swapped roles', 'select(high, low, c <= vec3<f32>(0.0031308))', 'select(low, high, c <= vec3<f32>(0.0031308))'],
  ['order of operations', '1.055 * pow(c, vec3<f32>(1.0 / 2.4)) - 0.055', '1.055 * (pow(c, vec3<f32>(1.0 / 2.4)) - 0.055)'],
  ['wrong type', 'pow(c, vec3<f32>(1.0 / 2.4))', 'pow(c, 1.0 / 2.4)', 'c <= vec3<f32>(0.0031308)', 'c <= 0.0031308'],
]);
add('Reduce x, from 0 to 1, to n evenly spaced levels from 0 to 1. Split the range into n equal parts, each including its lower end, and map part k to k / (n - 1). x = 1 belongs to the last part. n is at least 2.', `fn posterize(x: f32, n: u32) -> f32 {
  let k = min(u32(x * f32(n)), n - 1u);
  return f32(k) / f32(n - 1u);
}`, [f(0, 1, .5, .25, .75, .999), u(2, 16, 4, 8)], (x, n) => Math.min(Math.floor(x * n), n - 1) / (n - 1), [
  ['missing clamp', 'min(u32(x * f32(n)), n - 1u)', 'u32(x * f32(n))'],
  ['wrong formula', 'min(u32(x * f32(n)), n - 1u)', 'u32(round(x * f32(n - 1u)))'],
  ['off by one', 'min(u32(x * f32(n)), n - 1u)', 'min(u32(x * f32(n)), n)', 'f32(k) / f32(n - 1u)', 'f32(k) / f32(n)'],
]);
add('Draw colour s over colour d. Both are (rgb, alpha) with rgb not multiplied by alpha. Let w = d.a (1 - s.a) and a = s.a + w. Return rgb = (s.rgb s.a + d.rgb w) / a with alpha a, or all zeros if a is 0.', `fn draw_over(s: vec4<f32>, d: vec4<f32>) -> vec4<f32> {
  let w = d.a * (1.0 - s.a);
  let a = s.a + w;
  if (a <= 0.0) { return vec4<f32>(0.0); }
  return vec4<f32>((s.rgb * s.a + d.rgb * w) / a, a);
}`, [RGB, RGB], (s, d) => { const a = 1 - (1 - s[3]) * (1 - d[3]); return a > 0 ? [0, 1, 2].map(k => mix(d[k], s[k], s[3] / a)).concat(a) : [0, 0, 0, 0]; }, [
  ['wrong variable', 'let w = d.a * (1.0 - s.a)', 'let w = 1.0 - s.a', 'let a = s.a + w', 'let a = s.a + d.a * w'],
  ['missing clamp', 'let a = s.a + w', 'let a = s.a + d.a', 'd.rgb * w) / a', 'd.rgb * d.a) / a'],
  ['swapped roles', 'let w = d.a * (1.0 - s.a)', 'let w = s.a * (1.0 - d.a)', 'let a = s.a + w', 'let a = d.a + w'],
], { also: [[[.5, .5, .5, 0], [.2, .3, .4, 0]], [[.5, .5, .5, 0], [.2, .3, .4, 1]]] });
add('Return the contrast ratio of two luminances a and b: the larger plus 0.05, divided by the smaller plus 0.05. The order of a and b does not matter.', `fn contrast_ratio(a: f32, b: f32) -> f32 {
  let hi = max(a, b);
  let lo = min(a, b);
  return (hi + 0.05) / (lo + 0.05);
}`, [UNIT, f(0, 1, .5)], (a, b) => Math.exp(Math.abs(Math.log((a + .05) / (b + .05)))), [
  ['missing case', '  let hi = max(a, b);\n  let lo = min(a, b);\n  return (hi + 0.05) / (lo + 0.05);', '  return (a + 0.05) / (b + 0.05);'],
  ['order of operations', '(hi + 0.05) / (lo + 0.05)', '(hi + 0.05) / lo + 0.05', 'let lo = min(a, b)', 'let lo = max(min(a, b), 0.001)'],
  ['wrong formula', '(hi + 0.05) / (lo + 0.05)', '(hi - lo) / (hi + lo + 0.1)'],
]);
add('Map t to a heat colour. t is limited to 0 through 1. In three equal parts the colour goes from black to red, from red to yellow, and from yellow to white.', `fn heat_colour(t: f32) -> vec3<f32> {
  let x = clamp(t, 0.0, 1.0) * 3.0;
  return clamp(vec3<f32>(x, x - 1.0, x - 2.0), vec3<f32>(0.0), vec3<f32>(1.0));
}`, [f(-.5, 1.5, 0, 1, .5, .25)], t => { const x = clamp(t, 0, 1) * 3; return x < 1 ? [x, 0, 0] : x < 2 ? [1, x - 1, 0] : [1, 1, x - 2]; }, [
  ['state not reset', `fn heat_colour(t: f32) -> vec3<f32> {
  let x = clamp(t, 0.0, 1.0) * 3.0;
  if (x < 1.0) { return vec3<f32>(x, 0.0, 0.0); }
  if (x < 2.0) { return vec3<f32>(1.0, x, 0.0); }
  return vec3<f32>(1.0, 1.0, x);
}`],
  ['wrong direction', 'x, x - 1.0, x - 2.0', 'x - 2.0, x - 1.0, x'],
]);
add('Scale the colourfulness of c by k: move each channel from the grey 0.299 r + 0.587 g + 0.114 b by k times its distance from that grey. k = 0 gives grey and k = 1 gives c. Limit negative results to 0.', `fn scale_colourfulness(c: vec3<f32>, k: f32) -> vec3<f32> {
  let grey = dot(c, vec3<f32>(0.299, 0.587, 0.114));
  let r = vec3<f32>(grey) + (c - grey) * k;
  return max(r, vec3<f32>(0.0));
}`, [RGB, f(0, 3, 1, .5, 2)], (c, k) => { const g = dot(c, [.299, .587, .114]); return c.map(x => Math.max(0, (1 - k) * g + k * x)); }, [
  ['missing clamp', 'vec3<f32>(grey) + (c - grey) * k', 'mix(c, vec3<f32>(grey), k)', 'max(r, vec3<f32>(0.0))', 'r'],
  ['wrong type', 'vec3<f32>(grey) + (c - grey) * k', 'grey + (c - grey) * k', 'return max(r, vec3<f32>(0.0))', 'return max(r, 0.0)'],
]);

// Easing and interpolation
const T = f(0, 1, .5, .25, .75), P = f(-4, 4, 0, 1, -1, 2), casteljau = (p, t) => p.length === 1 ? p[0] : casteljau(p.slice(1).map((x, k) => mix(p[k], x, t)), t);
add('Ease t, from 0 to 1: the first half is 4t^3 and the second half mirrors it, so the result at 1 - t is 1 minus the result at t.', `fn ease_cubic_both(t: f32) -> f32 {
  if (t < 0.5) { return 4.0 * t * t * t; }
  let u = 1.0 - t;
  return 1.0 - 4.0 * u * u * u;
}`, [T], t => t < .5 ? 4 * t ** 3 : ((2 * t - 2) ** 3 + 2) / 2, [
  ['wrong formula', '  let u = 1.0 - t;\n  return 1.0 - 4.0 * u * u * u;', '  let u = t - 0.5;\n  return 0.5 + 4.0 * u * u * u;'],
  ['sign', 'let u = 1.0 - t;', 'let u = t - 1.0;'],
  ['missing case', '  if (t < 0.5) { return 4.0 * t * t * t; }\n', '', '1.0 - 4.0 * u * u * u', '1.0 - u * u * u'],
]);
add('Ease t, from 0 to 1, like a ball settling: the result is the smallest of 7.5625 (t - c)^2 + h over the pairs (c, h) = (0, 0), (6/11, 0.75), (9/11, 0.9375) and (21/22, 0.984375).', `fn ease_bounce(t: f32) -> f32 {
  let c = vec4<f32>(0.0, 6.0 / 11.0, 9.0 / 11.0, 21.0 / 22.0);
  let h = vec4<f32>(0.0, 0.75, 0.9375, 0.984375);
  let v = 7.5625 * (t - c) * (t - c) + h;
  return min(min(v.x, v.y), min(v.z, v.w));
}`, [f(0, 1, .3, .4, .6, .75, .95)], t => { const s = t * 2.75; return s < 1 ? s * s : s < 2 ? (s - 1.5) ** 2 + .75 : s < 2.5 ? (s - 2.25) ** 2 + .9375 : (s - 2.625) ** 2 + .984375; }, [
  ['wrong constant', `fn ease_bounce(t: f32) -> f32 {
  let s = t * 2.75;
  if (s < 1.0) { return s * s; }
  if (s < 2.0) { return (s - 1.5) * (s - 1.5) + 0.75; }
  return (s - 2.25) * (s - 2.25) + 0.9375;
}`],
  ['wrong operator', 'min(min(v.x, v.y), min(v.z, v.w))', 'max(min(v.x, v.y), min(v.z, v.w))'],
  ['last element', 'min(min(v.x, v.y), min(v.z, v.w))', 'min(v.x, min(v.y, v.z))', '9.0 / 11.0, 21.0 / 22.0', '8.0 / 11.0, 21.0 / 22.0'],
]);
add('Ease t, from 0 to 1, so it passes the goal and returns: with u = t - 1 and s = 1.70158, return 1 + (s + 1) u^3 + s u^2.', `fn ease_overshoot(t: f32) -> f32 {
  let s = 1.70158;
  let u = t - 1.0;
  return 1.0 + u * u * ((s + 1.0) * u + s);
}`, [T], t => 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2, [
  ['sign', 'let u = t - 1.0', 'let u = 1.0 - t', '(s + 1.0) * u + s', '(s + 1.0) * u - s'],
  ['wrong variable', '1.0 + u * u * ((s + 1.0) * u + s)', 't * t * ((s + 1.0) * t - s)', '  let u = t - 1.0;\n', ''],
  ['order of operations', '(s + 1.0) * u + s', 's + 1.0 * u + s'],
]);
add('p holds four curve points. Return the Catmull-Rom curve at t between p.y (t = 0) and p.z (t = 1). The slope at p.y is (p.z - p.x) / 2 and at p.z it is (p.w - p.y) / 2.', `fn catmull_rom(p: vec4<f32>, t: f32) -> f32 {
  let a = -p.x + 3.0 * p.y - 3.0 * p.z + p.w;
  let b = 2.0 * p.x - 5.0 * p.y + 4.0 * p.z - p.w;
  let c = p.z - p.x;
  return p.y + 0.5 * t * (c + t * (b + t * a));
}`, [f(-4, 4, 0, 1, -1), T], (p, t) => casteljau([p[1], p[1] + (p[2] - p[0]) / 6, p[2] - (p[3] - p[1]) / 6, p[2]], t), [
  ['sign', '- 5.0 * p.y + 4.0 * p.z - p.w', '- 5.0 * p.y + 4.0 * p.z + p.w', '- 3.0 * p.z + p.w', '- 3.0 * p.z - p.w'],
  ['order of operations', 'p.y + 0.5 * t * (c + t * (b + t * a))', '0.5 * (p.y + t * (c + t * (b + t * a)))'],
], { tol: 1e-3 });
add('Return the cubic at t that starts at a with slope m and ends at b with slope n: (2t^3 - 3t^2 + 1) a + (t^3 - 2t^2 + t) m + (3t^2 - 2t^3) b + (t^3 - t^2) n.', `fn hermite(a: f32, m: f32, b: f32, n: f32, t: f32) -> f32 {
  let s = 1.0 - t;
  let w = t * t * (3.0 - 2.0 * t);
  let start = t * s * s;
  let end = -t * t * s;
  return mix(a, b, w) + start * m + end * n;
}`, [f(-4, 4, 0, 1), f(-4, 4, 0, 1), f(-4, 4, 0, 2), f(-4, 4, 0, -1), T], (a, m, b, n, t) => casteljau([a, a + m / 3, b - n / 3, b], t), [
  ['sign', 'let end = -t * t * s', 'let end = t * t * s'],
  ['swapped roles', 'let start = t * s * s', 'let start = t * t * s', 'let end = -t * t * s', 'let end = -t * s * s'],
  ['wrong formula', 't * t * (3.0 - 2.0 * t)', 't', 'let start = t * s * s', 'let start = t * s'],
], { tol: 1e-3 });
add('Return the derivative at t of the cubic Bezier curve with points a, b, c, d.', `fn bezier3_slope(a: vec2<f32>, b: vec2<f32>, c: vec2<f32>, d: vec2<f32>, t: f32) -> vec2<f32> {
  let s = 1.0 - t;
  let p = (b - a) * s * s;
  let q = (c - b) * 2.0 * s * t;
  let r = (d - c) * t * t;
  return 3.0 * (p + q + r);
}`, [P, P, P, P, T], (a, b, c, d, t) => [0, 1].map(k => { const p = [a, b, c, d].map(v => v[k]), h = 1e-3; return (casteljau(p, t + h) - casteljau(p, t - h)) / (2 * h) + (-p[0] + 3 * p[1] - 3 * p[2] + p[3]) * -h * h; }), [
  ['wrong formula', '(b - a) * s * s', 'b * s * s', '(c - b) * 2.0 * s * t', 'c * 2.0 * s * t', '(d - c) * t * t', 'd * t * t'],
  ['wrong constant', '(c - b) * 2.0 * s * t', '(c - b) * s * t'],
  ['swapped roles', '(b - a) * s * s', '(b - a) * t * t', '(d - c) * t * t', '(d - c) * s * s'],
], { tol: 1e-3 });
add('c holds the values at the corners (0,0), (1,0), (0,1), (1,1) of a unit square, in that order as (x, y). Return the value at p, blended first along x and then along y.', `fn corner_blend(c: vec4<f32>, p: vec2<f32>) -> f32 {
  let low = mix(c.x, c.y, p.x);
  let high = mix(c.z, c.w, p.x);
  return mix(low, high, p.y);
}`, [f(-4, 4, 0, 1), T], (c, [x, y]) => (1 - x) * (1 - y) * c[0] + x * (1 - y) * c[1] + (1 - x) * y * c[2] + x * y * c[3], [
  ['wrong axis', 'mix(c.x, c.y, p.x)', 'mix(c.x, c.z, p.x)', 'mix(c.z, c.w, p.x)', 'mix(c.y, c.w, p.x)'],
  ['swapped roles', 'mix(c.z, c.w, p.x)', 'mix(c.w, c.z, p.x)'],
  ['wrong formula', `fn corner_blend(c: vec4<f32>, p: vec2<f32>) -> f32 {
  let dx = c.y - c.x;
  let dy = c.z - c.x;
  return c.x + dx * p.x + dy * p.y;
}`],
  ['wrong order', 'mix(c.x, c.y, p.x)', 'mix(p.x, c.x, c.y)', 'mix(c.z, c.w, p.x)', 'mix(p.x, c.z, c.w)', 'mix(low, high, p.y)', 'mix(p.y, low, high)'],
]);
add('Return the height at x of a plateau: 0 up to a, rising in a straight line to 1 at b, 1 up to c, falling in a straight line to 0 at d, and 0 after that. a < b <= c < d.', `fn plateau(x: f32, e: vec4<f32>) -> f32 {
  let rise = (x - e.x) / (e.y - e.x);
  let fall = (e.w - x) / (e.w - e.z);
  return clamp(min(rise, fall), 0.0, 1.0);
}`, [f(-1, 8, 0, 1, 2, 3, 4, 5), f(0, 4, 1)], (x, [a, b, c, d]) => x <= a || x >= d ? 0 : x < b ? (x - a) / (b - a) : x <= c ? 1 : (d - x) / (d - c), [
  ['sign', '(e.w - x) / (e.w - e.z)', '(x - e.z) / (e.w - e.z)', 'min(rise, fall)', 'rise - fall'],
  ['missing clamp', 'clamp(min(rise, fall), 0.0, 1.0)', 'min(rise, fall)'],
  ['wrong variable', '(e.y - e.x)', '(e.z - e.x)', '(e.w - e.z)', '(e.w - e.y)'],
], { fix: ([x, e]) => { const [a, b, c, d] = up(e); return [x, [a, b + .5, c + .5, d + 1.5]]; } });
add('Turn t into a staircase with n equal steps: limit t to 0 through 1, then return the largest multiple of 1/n that is not above it. t = 1 gives 1. n is at least 1.', `fn stair_steps(t: f32, n: u32) -> f32 {
  let m = f32(n);
  return floor(clamp(t, 0.0, 1.0) * m) / m;
}`, [f(-.5, 1.5, 0, 1, .5, .25, .75), u(1, 12, 2, 4, 8)], (t, n) => { let k = n; while (k / n > clamp(t, 0, 1)) k--; return k / n; }, [
  ['rounding', 'floor(clamp(t, 0.0, 1.0) * m)', 'round(clamp(t, 0.0, 1.0) * m)'],
  ['missing clamp', 'floor(clamp(t, 0.0, 1.0) * m)', 'floor(t * m)'],
]);
add('Let t run back and forth between 0 and n: the result rises from 0 to n, falls back to 0, and repeats every 2n. It also holds for negative t. n is positive.', `fn back_and_forth(t: f32, n: f32) -> f32 {
  let p = 2.0 * n;
  let m = t - p * floor(t / p);
  return n - abs(m - n);
}`, [f(-30, 30, 0, 1, -1, 2, 2.5, -2.5, 4), f(.5, 8, 1, 2, 3)], (t, n) => { let m = Math.abs(t) % (2 * n); return m > n ? 2 * n - m : m; }, [
  ['sign', 'let m = t - p * floor(t / p)', 'let m = t % p'],
  ['wrong constant', 'let p = 2.0 * n', 'let p = n', 'n - abs(m - n)', 'abs(m - n)'],
], { tol: 1e-3 });
add('a and b are unit vectors, neither equal nor opposite. Turn from a toward b by the fraction t of the angle between them and return the unit vector reached.', `fn turn_toward(a: vec3<f32>, b: vec3<f32>, t: f32) -> vec3<f32> {
  let w = acos(clamp(dot(a, b), -1.0, 1.0));
  let p = sin((1.0 - t) * w);
  let q = sin(t * w);
  return (a * p + b * q) / sin(w);
}`, [f(-1, 1, 0, .5), f(-1, 1, 0, -.5), T], (a, b, t) => { const w = Math.atan2(len(cross(a, b)), dot(a, b)), e = unit(plus(b, a, -dot(a, b))); return a.map((x, k) => x * Math.cos(t * w) + e[k] * Math.sin(t * w)); }, [
  ['wrong algorithm', '  let p = sin((1.0 - t) * w);\n  let q = sin(t * w);\n  return (a * p + b * q) / sin(w);', '  return normalize(mix(a, b, t * w / w));'],
  ['swapped roles', 'sin((1.0 - t) * w)', 'sin(t * w)', 'let q = sin(t * w)', 'let q = sin((1.0 - t) * w)'],
], { tol: 2e-3, fix: ([a, b, t]) => { a = len(a) < .2 ? [1, 0, 0] : unit(a); b = len(b) < .2 ? [0, 1, 0] : unit(b); if (Math.abs(dot(a, b)) > .95) b = unit(plus(b, unit([a[1], -a[0], .3]))); return [a, Math.abs(dot(a, b)) > .95 ? unit([a[1] + .01, a[2], -a[0]]) : b, t]; } });
add('x moves toward goal so that the remaining distance shrinks by the factor e^(-rate) each second. Return its position after dt seconds.', `fn settle(x: f32, goal: f32, rate: f32, dt: f32) -> f32 {
  return goal + (x - goal) * exp(-rate * dt);
}`, [f(-5, 5, 0, 1), f(-5, 5, 0, 2), f(0, 6, 1), f(0, 2, .5)], (x, g, r, d) => x + (g - x) * (1 - Math.E ** (-r * d)), [
  ['wrong formula', 'goal + (x - goal) * exp(-rate * dt)', 'x + (goal - x) * rate * dt'],
  ['swapped roles', 'goal + (x - goal) * exp(-rate * dt)', 'x + (goal - x) * exp(-rate * dt)'],
  ['sign', `fn settle(x: f32, goal: f32, rate: f32, dt: f32) -> f32 {
  let gap = goal - x;
  let left = gap * exp(-rate * dt);
  return goal + left;
}`],
]);
add('p holds four control values. Return the uniform cubic B-spline at t: ((1 - t)^3 p.x + (3t^3 - 6t^2 + 4) p.y + (-3t^3 + 3t^2 + 3t + 1) p.z + t^3 p.w) / 6.', `fn b_spline(p: vec4<f32>, t: f32) -> f32 {
  let s = 1.0 - t;
  let a = s * s * s;
  let d = t * t * t;
  let b = 3.0 * d - 6.0 * t * t + 4.0;
  let c = 6.0 - a - b - d;
  return dot(p, vec4<f32>(a, b, c, d)) / 6.0;
}`, [f(-4, 4, 0, 1), T], (p, t) => casteljau([(p[0] + 4 * p[1] + p[2]) / 6, (2 * p[1] + p[2]) / 3, (p[1] + 2 * p[2]) / 3, (p[1] + 4 * p[2] + p[3]) / 6], t), [
  ['wrong formula', 'let a = s * s * s', 'let a = 1.0 - d', '  let d = t * t * t;\n', '', 'let s = 1.0 - t;', 'let d = t * t * t;'],
  ['missing step', '- 6.0 * t * t + 4.0', '- 6.0 * t * t', 'vec4<f32>(a, b, c, d)) / 6.0', 'vec4<f32>(a, b, c, d))'],
]);
add('k holds four key times in rising order and v the values at those times. Return the straight-line blend at time t. Before the first key return v.x and after the last return v.w.', `fn key_value(t: f32, k: vec4<f32>, v: vec4<f32>) -> f32 {
  if (t <= k.x) { return v.x; }
  for (var n = 1; n < 4; n++) {
    if (t <= k[n]) {
      let w = (t - k[n - 1]) / (k[n] - k[n - 1]);
      return mix(v[n - 1], v[n], w);
    }
  }
  return v.w;
}`, [f(-1, 9, 0, 2, 4), f(0, 5, 1, 2), f(-4, 4, 0, 1)], (t, k, v) => v[0] + sum([1, 2, 3].map(n => (v[n] - v[n - 1]) * clamp((t - k[n - 1]) / (k[n] - k[n - 1]), 0, 1))), [
  ['loop bound', 'n < 4', 'n < 3'],
  ['missing case', '  if (t <= k.x) { return v.x; }\n', '', '  return v.w;', '  return v.x;'],
  ['off by one', '(t - k[n - 1]) / (k[n] - k[n - 1])', '(t - k[n]) / (k[n] - k[n - 1])', 'mix(v[n - 1], v[n], w)', 'mix(v[n], v[n - 1], w)'],
], { tol: 1e-3, fix: ([t, k, v]) => [t, up(k).map((x, n) => x + n), v] });

// Geometry
const DIR = f(-1, 1, 0, .5), aim = v => len(v) < .2 ? [0, .6, .8] : unit(v), away = v => v.map(x => Math.abs(x) < .05 ? .4 : x);
const area = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
add('A plane is the set of points x with dot(p.xyz, x) = p.w. Return the distance along the ray from o in direction d to the plane. Return -1 if the size of dot(p.xyz, d) is below 0.000001 or the plane lies behind o.', `fn ray_plane(o: vec3<f32>, d: vec3<f32>, p: vec4<f32>) -> f32 {
  let slope = dot(p.xyz, d);
  if (abs(slope) < 0.000001) { return -1.0; }
  let t = (p.w - dot(p.xyz, o)) / slope;
  return select(-1.0, t, t >= 0.0);
}`, [P, DIR, f(-3, 3, 0, 1)], (o, d, p) => { const n = p.slice(0, 3), s = dot(n, d), t = s && -(dot(n, o) - p[3]) / s; return s && t >= 0 ? t : -1; }, [
  ['missing case', 'if (abs(slope) < 0.000001)', 'if (slope >= -0.000001)', 'select(-1.0, t, t >= 0.0)', 't'],
  ['missing case', 'return select(-1.0, t, t >= 0.0)', 'return t'],
], { tol: 1e-3, fix: ([o, d, p]) => { d = aim(d); return Math.abs(dot(d, p)) < .1 ? [o, [1, 0, 0], [0, 1, 0, p[3]]] : [o, d, p]; } });
add('A box centred at the origin has half size b. Return the distance along the ray from o in direction d at which it enters the box. Return 0 if o is inside and -1 if the ray misses. No part of d is 0.', `fn ray_box(o: vec3<f32>, d: vec3<f32>, b: vec3<f32>) -> f32 {
  let p = (-b - o) / d;
  let q = (b - o) / d;
  let lo = min(p, q);
  let hi = max(p, q);
  let near = max(lo.x, max(lo.y, lo.z));
  let far = min(hi.x, min(hi.y, hi.z));
  if (near > far || far < 0.0) { return -1.0; }
  return max(near, 0.0);
}`, [P, DIR, f(.5, 3, 1, 2)], (o, d, b) => { let s = 0, e = Infinity; for (const k of range(3)) { const c = [(b[k] - o[k]) / d[k], (-b[k] - o[k]) / d[k]]; s = Math.max(s, Math.min(...c)); e = Math.min(e, Math.max(...c)); } return s <= e ? s : -1; }, [
  ['missing case', 'if (near > far || far < 0.0)', 'if (near > far)'],
  ['sign', '  let lo = min(p, q);\n  let hi = max(p, q);\n', '', 'max(lo.x, max(lo.y, lo.z))', 'max(p.x, max(p.y, p.z))', 'min(hi.x, min(hi.y, hi.z))', 'min(q.x, min(q.y, q.z))'],
  ['swapped roles', 'max(lo.x, max(lo.y, lo.z))', 'min(lo.x, min(lo.y, lo.z))', 'min(hi.x, min(hi.y, hi.z))', 'max(hi.x, max(hi.y, hi.z))'],
  ['missing clamp', 'return max(near, 0.0)', 'return near'],
], { tol: 1e-3, fix: ([o, d, b]) => [o, unit(away(d)), b], also: [[[-5, .1, .2], [1, .1, .1], [1, 1, 1]], [[5, .1, .2], [1, .1, .1], [1, 1, 1]], [[0, 0, 0], [1, .3, .2], [1, 2, 1]]] });
add('A flat disk of radius r lies in the plane z = 0 with its centre at the origin. Return the distance along the ray from o in direction d to the disk, or -1 if the ray misses it. d.z is not 0.', `fn ray_disk(o: vec3<f32>, d: vec3<f32>, r: f32) -> f32 {
  let t = -o.z / d.z;
  let p = o.xy + t * d.xy;
  if (t < 0.0 || dot(p, p) > r * r) { return -1.0; }
  return t;
}`, [f(-3, 3, 0, 1), DIR, f(.5, 4, 1, 3)], (o, d, r) => { const t = o[2] / -d[2]; return t >= 0 && len(plus(o, d, t)) <= r ? t : -1; }, [
  ['wrong formula', 'dot(p, p) > r * r', 'dot(p, p) > r'],
  ['sign', 'let t = -o.z / d.z', 'let t = o.z / d.z'],
  ['wrong variable', 'let p = o.xy + t * d.xy', 'let p = o.xy + d.xy', 'if (t < 0.0 || dot(p, p) > r * r)', 'if (t < 0.0 && dot(p, p) > r * r)'],
  ['wrong type', '  let p = o.xy + t * d.xy;', '  let p = o + t * d.xy;', 'dot(p, p) > r * r', 'dot(p, p) > vec2<f32>(r * r)'],
], { tol: 1e-3, fix: ([o, d, r]) => [o, unit(away(d)), r] });
add('Return 1 if segments ab and cd cross at a point strictly inside both, otherwise 0. Lying on one line does not count.', `fn wedge(a: vec2<f32>, b: vec2<f32>) -> f32 {
  return a.x * b.y - a.y * b.x;
}
fn segments_cross(a: vec2<f32>, b: vec2<f32>, c: vec2<f32>, d: vec2<f32>) -> u32 {
  let k = wedge(b - a, d - c);
  if (k == 0.0) { return 0u; }
  let s = wedge(c - a, d - c) / k;
  let t = wedge(c - a, b - a) / k;
  return select(0u, 1u, min(s, t) > 0.0 && max(s, t) < 1.0);
}`, [P, P, P, P], (a, b, c, d) => +(area(a, b, c) * area(a, b, d) < 0 && area(c, d, a) * area(c, d, b) < 0), [
  ['missing case', '  let t = wedge(c - a, b - a) / k;\n', '', 'min(s, t) > 0.0 && max(s, t) < 1.0', 's > 0.0 && s < 1.0'],
  ['comparison', 'min(s, t) > 0.0 && max(s, t) < 1.0', 'min(s, t) >= 0.0 && max(s, t) <= 1.0'],
  ['wrong variable', 'wedge(c - a, d - c) / k', 'wedge(c - b, d - c) / k', 'wedge(c - a, b - a) / k', 'wedge(d - a, b - a) / k'],
], { fix: a => a.map(v => v.map(x => Math.round(x * 4) / 4)), also: [[[0, 0], [2, 0], [1, 0], [3, 0]], [[0, 0], [2, 2], [1, 1], [3, 0]], [[0, 0], [2, 2], [0, 2], [2, 0]], [[0, 0], [1, 0], [2, 1], [2, -1]]] });
add('One line passes through a with direction d and another through b with direction e. Return the point where they meet. Return a if d and e are parallel.', `fn lines_meet(a: vec2<f32>, d: vec2<f32>, b: vec2<f32>, e: vec2<f32>) -> vec2<f32> {
  let k = d.x * e.y - d.y * e.x;
  if (k == 0.0) { return a; }
  let g = b - a;
  let t = (g.x * e.y - g.y * e.x) / k;
  return a + t * d;
}`, [P, P, P, P], (a, d, b, e) => { const k = d[1] * e[0] - d[0] * e[1]; if (!k) return a; const p = d[1] * a[0] - d[0] * a[1], q = e[1] * b[0] - e[0] * b[1]; return [0, 1].map(j => (p * e[j] - q * d[j]) / k); }, [
  ['sign', 'let g = b - a;', 'let g = a - b;'],
  ['wrong variable', '(g.x * e.y - g.y * e.x) / k', '(g.x * d.y - g.y * d.x) / k'],
  ['wrong variable', 'g.x * e.y - g.y * e.x', 'b.x * e.y - b.y * e.x', '  let g = b - a;\n', ''],
], { tol: 1e-3, fix: a => a.map(v => v.map(x => Math.round(x * 4) / 4)), also: [[[1, 2], [1, 1], [3, 0], [2, 2]], [[1, 2], [0, 0], [3, 0], [2, 2]]] });
add('A ball has centre c and radius r. A box centred at the origin has half size b. Return 1 if they overlap or touch, otherwise 0.', `fn ball_meets_box(c: vec3<f32>, r: f32, b: vec3<f32>) -> u32 {
  let q = clamp(c, -b, b);
  let d = c - q;
  return select(0u, 1u, dot(d, d) <= r * r);
}`, [P, f(.1, 3, 1, 2), f(.5, 2, 1)], (c, r, b) => +(sum(c.map((x, k) => Math.max(0, Math.abs(x) - b[k]) ** 2)) <= r * r), [
  ['wrong algorithm', `fn ball_meets_box(c: vec3<f32>, r: f32, b: vec3<f32>) -> u32 {
  let d = abs(c) - b;
  let far = max(d.x, max(d.y, d.z));
  return select(0u, 1u, far <= r);
}`],
  ['wrong algorithm', '  let q = clamp(c, -b, b);\n  let d = c - q;\n', '  let d = c;\n', 'dot(d, d) <= r * r', 'length(d) <= r + length(b)'],
  ['missing clamp', 'clamp(c, -b, b)', 'min(c, b)'],
], { also: [[[3, 0, 0], 1, [2, 2, 2]], [[3, 3, 3], 1.5, [2, 2, 2]], [[0, 0, 0], .5, [1, 1, 1]]] });
add('Compare circle a with circle b, each given as (centre x, centre y, radius). Return 0 if they share no point, 2 if one lies completely inside or on the inner edge of the other, and 1 otherwise.', `fn circle_relation(a: vec3<f32>, b: vec3<f32>) -> u32 {
  let d = distance(a.xy, b.xy);
  if (d > a.z + b.z) { return 0u; }
  if (d <= abs(a.z - b.z)) { return 2u; }
  return 1u;
}`, [f(-3, 3, 0, 1), f(-3, 3, 0, 1)], (a, b) => { const d = Math.hypot(a[0] - b[0], a[1] - b[1]); return d > a[2] + b[2] ? 0 : d + Math.min(a[2], b[2]) <= Math.max(a[2], b[2]) ? 2 : 1; }, [
  ['missing case', 'd <= abs(a.z - b.z)', 'd <= a.z - b.z'],
  ['check order', '  if (d > a.z + b.z) { return 0u; }\n  if (d <= abs(a.z - b.z)) { return 2u; }\n  return 1u;', '  if (d <= a.z + b.z) { return 1u; }\n  if (d <= abs(a.z - b.z)) { return 2u; }\n  return 0u;'],
  ['wrong formula', 'distance(a.xy, b.xy)', 'distance(a, b)', 'd > a.z + b.z', 'd > max(a.z, b.z)'],
], { fix: a => a.map(v => [v[0], v[1], Math.abs(v[2]) + .25]), also: [[[0, 0, 1], [3, 4, 4]], [[0, 0, 5], [3, 0, 2]], [[0, 0, 2], [0, 0, 2]], [[1, 1, 1], [1, 1, 2]]] });
add('Return the weights (u, v, w), adding up to 1, for which p = u a + v b + w c. The triangle a, b, c has an area above 0 and its corners may be listed in either direction.', `fn corner_weights(p: vec2<f32>, a: vec2<f32>, b: vec2<f32>, c: vec2<f32>) -> vec3<f32> {
  let e = b - a;
  let g = c - a;
  let q = p - a;
  let k = e.x * g.y - e.y * g.x;
  let v = (q.x * g.y - q.y * g.x) / k;
  let w = (e.x * q.y - e.y * q.x) / k;
  return vec3<f32>(1.0 - v - w, v, w);
}`, [P, P, P, P], (p, a, b, c) => { const k = area(a, b, c); return [area(p, b, c) / k, area(p, c, a) / k, area(p, a, b) / k]; }, [
  ['sign', 'e.x * q.y - e.y * q.x', 'e.y * q.x - e.x * q.y', 'q.x * g.y - q.y * g.x', 'q.y * g.x - q.x * g.y'],
  ['missing case', 'let k = e.x * g.y - e.y * g.x', 'let k = abs(e.x * g.y - e.y * g.x)'],
  ['wrong variable', 'let q = p - a', 'let q = p', 'let g = c - a', 'let g = c - b'],
], { tol: 1e-3, fix: ([p, a, b, c]) => Math.abs(area(a, b, c)) < 1 ? [p, [0, 0], [0, 3], [2, 1]] : [p, a, b, c] });
add('Return the volume of the tetrahedron with corners a, b, c and d. The result is never negative.', `fn tetra_volume(a: vec3<f32>, b: vec3<f32>, c: vec3<f32>, d: vec3<f32>) -> f32 {
  let n = cross(b - a, c - a);
  return abs(dot(n, d - a)) / 6.0;
}`, [P, P, P, P], (a, b, c, d) => Math.abs(dot(cross(sub(a, d), sub(b, d)), sub(c, d))) / 6, [
  ['wrong variable', 'cross(b - a, c - a)', 'cross(b, c)', 'dot(n, d - a)', 'dot(n, d)'],
  ['missing case', 'abs(dot(n, d - a)) / 6.0', 'dot(n, d - a) / 6.0'],
  ['wrong formula', 'let n = cross(b - a, c - a)', 'let n = normalize(cross(b - a, c - a) + vec3<f32>(0.0, 0.0, 0.000001))', 'abs(dot(n, d - a)) / 6.0', 'abs(dot(n, d - a)) / 3.0'],
], { tol: 1e-3 });
add('a, b, c and d are the corners of a four-sided shape in order around its edge, in either direction. Return its area.', `fn quad_area(a: vec2<f32>, b: vec2<f32>, c: vec2<f32>, d: vec2<f32>) -> f32 {
  let p = c - a;
  let q = d - b;
  return abs(p.x * q.y - p.y * q.x) / 2.0;
}`, [P, P, P, P], (...v) => Math.abs(sum(v.map((p, k) => { const q = v[(k + 1) % 4]; return p[0] * q[1] - q[0] * p[1]; }))) / 2, [
  ['wrong variable', 'let p = c - a;', 'let p = b - a;', 'let q = d - b;', 'let q = d - a;', 'abs(p.x * q.y - p.y * q.x) / 2.0', 'abs(p.x * q.y - p.y * q.x)'],
  ['missing case', 'abs(p.x * q.y - p.y * q.x) / 2.0', '(p.x * q.y - p.y * q.x) / 2.0'],
  ['last element', `fn quad_area(a: vec2<f32>, b: vec2<f32>, c: vec2<f32>, d: vec2<f32>) -> f32 {
  var s = a.x * b.y - b.x * a.y;
  s += b.x * c.y - c.x * b.y;
  s += c.x * d.y - d.x * c.y;
  return abs(s) / 2.0;
}`],
], { tol: 1e-3, fix: ([p]) => { const r = k => 1 + Math.abs(p[k % 2]) * (k % 3 + 1) / 4, s = p[0] < 0 ? -1 : 1; return range(4).map(k => [p[1] + r(k) * Math.cos(k * 1.5), p[0] + s * r(k) * Math.sin(k * 1.5)]); } });
add('Each rectangle is (low x, low y, high x, high y). Return the area shared by a and b, or 0 if they do not overlap.', `fn shared_area(a: vec4<f32>, b: vec4<f32>) -> f32 {
  let lo = max(a.xy, b.xy);
  let hi = min(a.zw, b.zw);
  let s = max(hi - lo, vec2<f32>(0.0));
  return s.x * s.y;
}`, [P, P], (a, b) => [0, 1].map(k => { const w = v => v[k + 2] - v[k], span = Math.max(a[k + 2], b[k + 2]) - Math.min(a[k], b[k]); return Math.max(0, w(a) + w(b) - span); }).reduce((x, y) => x * y), [
  ['missing clamp', 'max(hi - lo, vec2<f32>(0.0))', 'hi - lo'],
  ['order of operations', '  let s = max(hi - lo, vec2<f32>(0.0));\n  return s.x * s.y;', '  let s = hi - lo;\n  return max(s.x * s.y, 0.0);'],
  ['swapped roles', 'max(a.xy, b.xy)', 'min(a.xy, b.xy)', 'min(a.zw, b.zw)', 'max(a.zw, b.zw)'],
], { tol: 1e-3, fix: a => a.map(v => [Math.min(v[0], v[2]), Math.min(v[1], v[3]), Math.max(v[0], v[2]), Math.max(v[1], v[3])]), also: [[[0, 0, 1, 1], [2, 2, 3, 3]], [[0, 0, 4, 4], [1, 1, 2, 3]], [[0, 0, 2, 2], [1, 3, 3, 4]]] });
add('Return the unit normal of triangle a, b, c, pointing toward a viewer who sees the corners run counter-clockwise. Return a zero vector if the cross product of two edges is shorter than 0.000001.', `fn face_normal(a: vec3<f32>, b: vec3<f32>, c: vec3<f32>) -> vec3<f32> {
  let n = cross(b - a, c - a);
  let s = length(n);
  if (s < 0.000001) { return vec3<f32>(0.0); }
  return n / s;
}`, [P, P, P], (a, b, c) => { const n = cross(sub(c, b), sub(a, b)); return len(n) < 1e-6 ? [0, 0, 0] : unit(n); }, [
  ['missing step', '  let s = length(n);\n', '  let s = dot(n, n);\n'],
  ['missing zero case', '  let s = length(n);\n  if (s < 0.000001) { return vec3<f32>(0.0); }\n  return n / s;', '  let s = max(length(n), 1.0);\n  return n / s;'],
], { tol: 1e-3, fix: a => a.map(v => v.map(x => Math.round(x * 2) / 2)), also: [[[0, 0, 0], [1, 1, 1], [2, 2, 2]], [[1, 2, 3], [1, 2, 3], [0, 1, 0]], [[0, 0, 0], [.5, 0, 0], [0, .5, 0]], [[1, 1, 1], [1, 1.5, 1], [1, 1, 1.5]]] });
add('Bend unit direction d at a surface with unit normal n, where dot(n, d) is negative and e is the ratio of the two refractive indices. With c = -dot(n, d) and k = 1 - e^2 (1 - c^2), return e d + (e c - sqrt(k)) n, or a zero vector if k is negative.', `fn bend_ray(d: vec3<f32>, n: vec3<f32>, e: f32) -> vec3<f32> {
  let c = -dot(n, d);
  let k = 1.0 - e * e * (1.0 - c * c);
  if (k < 0.0) { return vec3<f32>(0.0); }
  return e * d + (e * c - sqrt(k)) * n;
}`, [DIR, DIR, f(.5, 2, 1, 1.5, .75)], (d, n, e) => { const side = plus(d, n, -dot(d, n)).map(x => x * e), s = len(side); return s > 1 ? [0, 0, 0] : plus(side, n, -Math.sqrt(1 - s * s)); }, [
  ['sign', 'let c = -dot(n, d)', 'let c = dot(n, d)'],
  ['wrong formula', '1.0 - e * e * (1.0 - c * c)', '1.0 - e * (1.0 - c * c)', '(e * c - sqrt(k)) * n', '(e * c - k) * n'],
  ['missing case', '  if (k < 0.0) { return vec3<f32>(0.0); }\n', '', 'sqrt(k)', 'sqrt(max(k, 0.0))'],
  ['sign', '(e * c - sqrt(k)) * n', '(e * c + sqrt(k)) * n', 'return vec3<f32>(0.0);', 'return d;'],
], { tol: 2e-3, fix: ([d, n, e]) => { d = aim(d); n = aim(n); if (Math.abs(dot(d, n)) < .05) n = d.map(x => -x); return [d, dot(d, n) > 0 ? n.map(x => -x) : n, e]; } });
add('A plane passes through q with normal n, whose length is not 0 but need not be 1. Return the distance from p to the plane, positive on the side n points to and negative on the other.', `fn plane_distance(p: vec3<f32>, q: vec3<f32>, n: vec3<f32>) -> f32 {
  return dot(p - q, n) / length(n);
}`, [P, P, P], (p, q, n) => dot(sub(p, q), unit(n)), [
  ['missing step', 'dot(p - q, n) / length(n)', 'dot(p - q, n)'],
  ['wrong formula', `fn plane_distance(p: vec3<f32>, q: vec3<f32>, n: vec3<f32>) -> f32 {
  let d = p - q;
  return dot(d, n) / dot(n, n);
}`],
  ['missing case', `fn plane_distance(p: vec3<f32>, q: vec3<f32>, n: vec3<f32>) -> f32 {
  let u = normalize(n);
  let d = dot(p, u) - dot(q, u);
  return abs(d);
}`],
], { tol: 1e-3, fix: ([p, q, n]) => [p, q, len(n) < .5 ? [0, 2, 0] : n] });
add('A cone has its tip at the origin, opens along unit vector a, and has a half angle whose cosine is c. Return 1 if p lies inside the cone, otherwise 0. The tip itself is inside.', `fn in_cone(p: vec3<f32>, a: vec3<f32>, c: f32) -> u32 {
  return select(0u, 1u, dot(p, a) >= c * length(p));
}`, [P, DIR, f(-.9, .9, .5, .7)], (p, a, c) => { const s = len(p); return +(s === 0 || dot(p, a) / s >= c); }, [
  ['missing step', 'dot(p, a) >= c * length(p)', 'dot(p, a) >= c'],
  ['equal inputs', `fn in_cone(p: vec3<f32>, a: vec3<f32>, c: f32) -> u32 {
  let s = length(p);
  if (s == 0.0) { return 0u; }
  return select(0u, 1u, dot(p, a) / s >= c);
}`],
  ['missing case', `fn in_cone(p: vec3<f32>, a: vec3<f32>, c: f32) -> u32 {
  let h = dot(p, a);
  return select(0u, 1u, h * h >= c * c * dot(p, p));
}`],
], { fix: ([p, a, c]) => [p, aim(a), c], also: [[[0, 0, 0], [0, 0, 1], .5], [[0, 0, -3], [0, 0, 1], .5], [[0, 0, 0], [1, 0, 0], .7]] });
add('A ring in the plane has middle radius r and total width w, centred at the origin. Return the distance from p to the ring, negative inside the band and positive outside it and in the hole.', `fn ring_distance(p: vec2<f32>, r: f32, w: f32) -> f32 {
  let d = abs(length(p) - r);
  return d - w * 0.5;
}`, [P, f(2, 4, 3), f(.25, 2, 1)], (p, r, w) => { const s = len(p); return Math.max(s - (r + w / 2), r - w / 2 - s); }, [
  ['units', 'd - w * 0.5', 'd - w'],
  ['missing case', 'abs(length(p) - r)', 'length(p) - r'],
  ['order of operations', '  let d = abs(length(p) - r);\n  return d - w * 0.5;', '  let d = length(p) - r - w * 0.5;\n  return abs(d);'],
  ['sign', 'd - w * 0.5', 'w * 0.5 - d', 'length(p) - r', 'length(p) + r'],
]);
add('A solid cylinder is centred at the origin with its axis along y, radius r and half height h. Return the distance from p to its surface, negative inside.', `fn cylinder_distance(p: vec3<f32>, r: f32, h: f32) -> f32 {
  let d = vec2<f32>(length(p.xz) - r, abs(p.y) - h);
  let outside = length(max(d, vec2<f32>(0.0)));
  let inside = min(max(d.x, d.y), 0.0);
  return outside + inside;
}`, [P, f(.5, 3, 1, 2), f(.5, 3, 1, 2)], (p, r, h) => { const a = Math.hypot(p[0], p[2]) - r, b = Math.abs(p[1]) - h; return a > 0 && b > 0 ? Math.hypot(a, b) : Math.max(a, b); }, [
  ['missing case', '  let inside = min(max(d.x, d.y), 0.0);\n', '', 'return outside + inside', 'return outside'],
  ['missing case', 'length(max(d, vec2<f32>(0.0)))', 'length(d)'],
], { tol: 1e-3 });
add('Return a smooth version of min(a, b). With h = max(k - |a - b|, 0) / k the result is min(a, b) - h^2 k / 4. k is positive.', `fn soft_min(a: f32, b: f32, k: f32) -> f32 {
  let h = max(k - abs(a - b), 0.0) / k;
  return min(a, b) - h * h * k * 0.25;
}`, [f(-4, 4, 0, 1), f(-4, 4, 0, 1), f(.25, 4, 1, 2)], (a, b, k) => { if (Math.abs(a - b) >= k) return Math.min(a, b); const t = .5 + (b - a) / (2 * k); return mix(b, a, t) - k * t * (1 - t); }, [
  ['missing step', 'max(k - abs(a - b), 0.0) / k', 'max(k - abs(a - b), 0.0)'],
  ['wrong formula', 'max(k - abs(a - b), 0.0) / k', 'clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)', 'min(a, b) - h * h * k * 0.25', 'mix(a, b, h) - k * h * (1.0 - h)'],
  ['sign', 'k - abs(a - b)', 'k - (a - b)', 'min(a, b) - h', 'min(a, b) + h'],
], { tol: 1e-3 });
add('Return the centre of the circle through the three points a, b and c. They do not lie on one line.', `fn circle_centre(a: vec2<f32>, b: vec2<f32>, c: vec2<f32>) -> vec2<f32> {
  let p = b - a;
  let q = c - a;
  let k = 2.0 * (p.x * q.y - p.y * q.x);
  let s = dot(p, p);
  let t = dot(q, q);
  return a + vec2<f32>(q.y * s - p.y * t, p.x * t - q.x * s) / k;
}`, [P, P, P], (a, b, c) => { const n = [a, b, c].map(v => dot(v, v)), k = 2 * area(a, b, c); return [(n[0] * (b[1] - c[1]) + n[1] * (c[1] - a[1]) + n[2] * (a[1] - b[1])) / k, (n[0] * (c[0] - b[0]) + n[1] * (a[0] - c[0]) + n[2] * (b[0] - a[0])) / k]; }, [
  ['missing offset', 'a + vec2<f32>(', 'vec2<f32>('],
  ['swapped roles', 'let s = dot(p, p)', 'let s = dot(q, q)', 'let t = dot(q, q)', 'let t = dot(p, p)'],
  ['wrong algorithm', '  let k = 2.0 * (p.x * q.y - p.y * q.x);\n  let s = dot(p, p);\n  let t = dot(q, q);\n  return a + vec2<f32>(q.y * s - p.y * t, p.x * t - q.x * s) / k;', '  return a + (p + q) / 3.0;'],
], { tol: 2e-3, fix: ([a, b, c]) => Math.abs(area(a, b, c)) < 2 ? [a, plus(a, [3, 0]), plus(a, [1, 2])] : [a, b, c] });

// Grids and indexing
const CELL = u(0, 12, 1, 2, 3), MAP = u(0, 200, 1, 2, 7, 8);
add('p holds the two skewed axes (q, r) of a hexagonal grid, with third axis s = -q - r. Round q, r and s to whole numbers, then replace the one that moved furthest by minus the sum of the other two. Return the new (q, r). Ties do not occur.', `fn hex_round(p: vec2<f32>) -> vec2<i32> {
  let c = vec3<f32>(p.x, p.y, -p.x - p.y);
  var n = round(c);
  let d = abs(n - c);
  if (d.x > d.y && d.x > d.z) { n.x = -n.y - n.z; }
  else if (d.y > d.z) { n.y = -n.x - n.z; }
  return vec2<i32>(n.xy);
}`, [f(-6.13, 6.17, 0, 1, -1)], ([q, r]) => { let best = [Infinity]; for (let a = Math.floor(q) - 1; a <= q + 2; a++) for (let b = Math.floor(r) - 1; b <= r + 2; b++) { const x = a - q, y = b - r, e = x * x + y * y + x * y; if (e < best[0]) best = [e, a, b]; } return best.slice(1); }, [
  ['wrong algorithm', `fn hex_round(p: vec2<f32>) -> vec2<i32> {
  return vec2<i32>(round(p));
}`],
  ['missing case', '  else if (d.y > d.z) { n.y = -n.x - n.z; }\n', ''],
  ['swapped roles', 'd.x > d.y && d.x > d.z', 'd.x < d.y && d.x < d.z', 'd.y > d.z', 'd.y < d.z'],
  ['sign', 'n.x = -n.y - n.z', 'n.x = n.y + n.z', 'n.y = -n.x - n.z', 'n.y = n.x + n.z'],
]);
add('Cells of a hexagonal grid have skewed axes (q, r). A step changes q by 1, or r by 1, or q by 1 and r by -1, in either direction. Return the fewest steps from a to b.', `fn hex_steps(a: vec2<i32>, b: vec2<i32>) -> i32 {
  let d = a - b;
  return max(max(abs(d.x), abs(d.y)), abs(d.x + d.y));
}`, [SMALL, SMALL], (a, b) => { const [x, y] = sub(a, b); return x * y < 0 ? Math.max(Math.abs(x), Math.abs(y)) : Math.abs(x) + Math.abs(y); }, [
  ['wrong formula', 'max(max(abs(d.x), abs(d.y)), abs(d.x + d.y))', 'max(abs(d.x), abs(d.y))'],
  ['wrong formula', '  return max(max(abs(d.x), abs(d.y)), abs(d.x + d.y));', '  let s = abs(d.x) + abs(d.y) + abs(d.x + d.y);\n  return s / 3;'],
  ['wrong type', '  let d = a - b;\n  return max(max(abs(d.x), abs(d.y)), abs(d.x + d.y));', '  let d = abs(a - b);\n  return max(d, d.x + d.y);'],
]);
add('Unordered pairs of different items are numbered (0,1), (0,2), (1,2), (0,3), (1,3), (2,3) and so on, from 0. Return the number of the pair a, b. The two may be given in either order and are at most 1000.', `fn pair_number(a: u32, b: u32) -> u32 {
  let lo = min(a, b);
  let hi = max(a, b);
  return hi * (hi - 1u) / 2u + lo;
}`, [u(0, 1000, 1, 2, 3), u(0, 1000, 1, 2, 5)], (a, b) => { let n = 0; for (let h = 1; h < Math.max(a, b); h++) n += h; return n + Math.min(a, b); }, [
  ['missing case', '  let lo = min(a, b);\n  let hi = max(a, b);\n', '  let lo = a;\n  let hi = b;\n'],
  ['integer division', 'hi * (hi - 1u) / 2u + lo', 'hi / 2u * (hi - 1u) + lo'],
  ['swapped roles', 'let lo = min(a, b)', 'let lo = max(a, b)', 'let hi = max(a, b)', 'let hi = min(a, b)'],
], { fix: ([a, b]) => [a, a === b ? (b + 1) % 1001 : b] });
add('A triangular table stores row 0 with 1 entry, row 1 with 2 entries, row 2 with 3 and so on, one after another. Return (row, column) of entry k, all counted from 0. k is at most 100000.', `fn triangle_cell(k: u32) -> vec2<u32> {
  var row = 0u;
  var rest = k;
  while (rest > row) {
    rest -= row + 1u;
    row += 1u;
  }
  return vec2<u32>(row, rest);
}`, [u(0, 100000, 1, 2, 3, 4, 5, 6, 9, 10, 99)], k => { const r = Math.floor((Math.sqrt(8 * k + 1) - 1) / 2); return [r, k - r * (r + 1) / 2]; }, [
  ['update order', '    rest -= row + 1u;\n    row += 1u;', '    row += 1u;\n    rest -= row + 1u;'],
  ['comparison', 'rest > row', 'rest >= row', 'rest -= row + 1u;', 'rest -= row;'],
  ['wrong order', 'vec2<u32>(row, rest)', 'vec2<u32>(rest, row)'],
  ['wrong initial value', 'var row = 0u', 'var row = 1u', 'rest -= row + 1u;', 'rest -= row;'],
]);
add('Return entry (x, y) of the repeating 4 by 4 ordered-dither table. Let B(0,0) = 0, B(1,1) = 1, B(1,0) = 2, B(0,1) = 3. The entry is 4 B(x mod 2, y mod 2) + B(x / 2 mod 2, y / 2 mod 2) with x / 2 and y / 2 rounded down.', `fn dither4(p: vec2<u32>) -> u32 {
  let a = p & vec2<u32>(1u);
  let b = (p >> vec2<u32>(1u)) & vec2<u32>(1u);
  let fine = 2u * (a.x ^ a.y) + a.y;
  let rough = 2u * (b.x ^ b.y) + b.y;
  return 4u * fine + rough;
}`, [u(0, 100, 1, 2, 3, 4, 5, 7)], ([x, y]) => [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5][y % 4 * 4 + x % 4], [
  ['swapped roles', '4u * fine + rough', '4u * rough + fine'],
  ['wrong axis', '(a.x ^ a.y) + a.y', '(a.x ^ a.y) + a.x', '(b.x ^ b.y) + b.y', '(b.x ^ b.y) + b.x'],
  ['wrong operator', '2u * (a.x ^ a.y) + a.y', '2u * (a.x | a.y) + a.y', '2u * (b.x ^ b.y) + b.y', '2u * (b.x | b.y) + b.y'],
]);
add('Bricks are 1 wide and 1 high. Rows with odd y are moved half a brick to the right, so brick (0, 1) covers x from 0.5 to 1.5. Return the (x, y) number of the brick that contains p. p may be negative.', `fn brick_at(p: vec2<f32>) -> vec2<i32> {
  let row = i32(floor(p.y));
  let shift = 0.5 * f32(row & 1);
  return vec2<i32>(i32(floor(p.x - shift)), row);
}`, [f(-5, 5, 0, 1, .5, -.25, 1.25, -1.75)], ([x, y]) => { const r = Math.floor(y); return [Math.floor(r % 2 ? x - .5 : x), r]; }, [
  ['rounding', 'i32(floor(p.y))', 'i32(p.y)', 'i32(floor(p.x - shift))', 'i32(p.x - shift)'],
  ['sign', 'f32(row & 1)', 'f32(row % 2)'],
]);
add('A square texture has size n, and each smaller level halves the side, rounding down but never below 1. Levels are stored one after another, largest first. Return how many texels come before the given level. n is 1 to 4096 and level is at most 16.', `fn level_start(n: u32, level: u32) -> u32 {
  var total = 0u;
  for (var k = 0u; k < level; k++) {
    let side = max(n >> k, 1u);
    total += side * side;
  }
  return total;
}`, [u(1, 4096, 2, 3, 5, 100, 1023), u(0, 16, 1, 2, 12, 13)], (n, l) => { let t = 0; while (l--) { t += n * n; n = Math.max(1, Math.floor(n / 2)); } return t; }, [
  ['missing clamp', 'max(n >> k, 1u)', 'n >> k'],
  ['wrong formula', '    let side = max(n >> k, 1u);\n    total += side * side;', '    total += max((n * n) >> (2u * k), 1u);'],
  ['stale value', '  var total = 0u;', '  var total = 0u;\n  var side = n;', '    let side = max(n >> k, 1u);\n    total += side * side;', '    side = max(side >> k, 1u);\n    total += side * side;'],
]);
add('Cells of a grid w wide are numbered along a snake: even rows run left to right, odd rows right to left, and each row continues from the one above. Return the number of cell p. p.x is below w.', `fn snake_number(p: vec2<u32>, w: u32) -> u32 {
  let x = select(p.x, w - 1u - p.x, (p.y & 1u) == 1u);
  return p.y * w + x;
}`, [CELL, u(1, 16, 2, 5, 13)], ([x, y], w) => { const row = range(w).map(k => y * w + k); return (y % 2 ? row.reverse() : row)[x]; }, [
  ['off by one', 'w - 1u - p.x', 'w - p.x'],
  ['wrong variable', '(p.y & 1u) == 1u', '(p.x & 1u) == 1u'],
  ['wrong type', 'select(p.x, w - 1u - p.x, (p.y & 1u) == 1u)', 'select(p.x, w - 1u - p.x, p.y & 1u)'],
], { fix: ([p, w]) => [[p[0] % w, p[1]], w] });
add('An image is stored as square tiles of t by t pixels, with n tiles in each row of tiles. Tiles are stored row by row, and pixels inside a tile are stored row by row. Return the index of pixel p.', `fn tiled_index(p: vec2<u32>, t: u32, n: u32) -> u32 {
  let tile = p / t;
  let local = p % t;
  let before = (tile.y * n + tile.x) * t * t;
  return before + local.y * t + local.x;
}`, [MAP, u(1, 16, 2, 4, 8), u(1, 20, 2, 3)], ([x, y], t, n) => { const a = x % t, b = y % t; return ((y - b) / t * n + (x - a) / t) * t ** 2 + b * t + a; }, [
  ['swapped roles', 'let tile = p / t', 'let tile = p % t', 'let local = p % t', 'let local = p / t'],
  ['wrong axis', 'tile.y * n + tile.x', 'tile.x * n + tile.y', 'local.y * t + local.x', 'local.x * t + local.y'],
]);
add('a and b are positions on a ring of n cells, both below n. Return the fewest steps between them, going either way round.', `fn ring_steps(a: u32, b: u32, n: u32) -> u32 {
  let d = max(a, b) - min(a, b);
  return min(d, n - d);
}`, [MAP, MAP, u(1, 200, 2, 3, 9, 10)], (a, b, n) => Math.min((a - b + n) % n, (b - a + n) % n), [
  ['signedness', 'max(a, b) - min(a, b)', 'a - b'],
  ['missing case', 'min(d, n - d)', 'd'],
], { fix: ([a, b, n]) => [a % n, b % n, n] });
add('Return how many of the 8 cells around p, diagonals included, lie inside a grid of size n. p itself lies inside the grid and is not counted.', `fn neighbour_count(p: vec2<u32>, n: vec2<u32>) -> u32 {
  let lo = max(p, vec2<u32>(1u)) - 1u;
  let hi = min(p + 1u, n - 1u);
  let s = hi - lo + 1u;
  return s.x * s.y - 1u;
}`, [CELL, u(1, 9, 2, 3)], (p, n) => [-1, 0, 1].flatMap(x => [-1, 0, 1].map(y => [p[0] + x, p[1] + y, x || y])).filter(([x, y, o]) => o && x >= 0 && y >= 0 && x < n[0] && y < n[1]).length, [
  ['signedness', 'max(p, vec2<u32>(1u)) - 1u', 'max(p - 1u, vec2<u32>(0u))'],
  ['off by one', 'min(p + 1u, n - 1u)', 'min(p + 1u, n)'],
  ['missing step', 's.x * s.y - 1u', 's.x * s.y', 'hi - lo + 1u', 'hi - lo'],
  ['wrong algorithm', `fn neighbour_count(p: vec2<u32>, n: vec2<u32>) -> u32 {
  var c = 8u;
  if (p.x == 0u || p.x == n.x - 1u) { c -= 3u; }
  if (p.y == 0u || p.y == n.y - 1u) { c -= 3u; }
  return c;
}`],
], { fix: ([p, n]) => [p.map((x, k) => x % n[k]), n] });
add('An array has size d and stores x fastest, then y, then z. An axis of size 1 is repeated, so its coordinate counts as 0. Return the index for position p. On the other axes p is below d.', `fn repeat_index(p: vec3<u32>, d: vec3<u32>) -> u32 {
  let q = select(p, vec3<u32>(0u), d == vec3<u32>(1u));
  return q.x + d.x * (q.y + d.y * q.z);
}`, [u(0, 5, 1, 2), u(1, 6, 2, 3)], (p, d) => sum(p.map((x, k) => x % d[k] * [1, d[0], d[0] * d[1]][k])), [
  ['missing case', '  let q = select(p, vec3<u32>(0u), d == vec3<u32>(1u));\n', '', 'q.x + d.x * (q.y + d.y * q.z)', 'p.x + d.x * (p.y + d.y * p.z)'],
  ['order of operations', 'q.x + d.x * (q.y + d.y * q.z)', 'q.x + d.x * q.y + d.y * q.z'],
  ['swapped roles', 'select(p, vec3<u32>(0u), d == vec3<u32>(1u))', 'select(vec3<u32>(0u), p, d == vec3<u32>(1u))'],
], { fix: ([p, d]) => [p.map((x, k) => d[k] === 1 ? x : x % d[k]), d] });
add('Split n items into k parts as evenly as possible. The first n % k parts get one item more than the others. Return (first item, item count) of part j, counted from 0. k is not 0 and j is below k.', `fn part_range(n: u32, k: u32, j: u32) -> vec2<u32> {
  let size = n / k;
  let extra = n % k;
  let start = j * size + min(j, extra);
  return vec2<u32>(start, size + select(0u, 1u, j < extra));
}`, [u(0, 1000, 1, 5, 7, 100), u(1, 40, 2, 3, 8), u(0, 39, 1, 2, 7)], (n, k, j) => { const c = range(k).map(q => Math.ceil((n - q) / k)); return [sum(c.slice(0, j)), c[j] + 0]; }, [
  ['missing offset', 'j * size + min(j, extra)', 'j * size'],
  ['comparison', 'j < extra', 'j <= extra', 'min(j, extra)', 'min(j, extra + 1u)'],
  ['wrong algorithm', '  let size = n / k;\n  let extra = n % k;\n  let start = j * size + min(j, extra);\n  return vec2<u32>(start, size + select(0u, 1u, j < extra));', '  let size = (n + k - 1u) / k;\n  let start = min(j * size, n);\n  return vec2<u32>(start, min(size, n - start));'],
  ['last element', 'min(j, extra)', 'extra', 'j < extra', 'j == k - 1u'],
], { fix: ([n, k, j]) => [n, k, j % k] });
add('A ring buffer has room for n items. New items are written at index head and old ones are read at index tail, both below n and stepping back to 0 after n - 1. Return how many items wait to be read. Equal indices mean it is empty.', `fn items_waiting(head: u32, tail: u32, n: u32) -> u32 {
  if (head >= tail) { return head - tail; }
  return head + n - tail;
}`, [MAP, MAP, u(1, 201, 2, 3, 9, 10)], (h, t, n) => { let c = 0; while (t !== h) { t = (t + 1) % n; c++; } return c; }, [
  ['signedness', '  if (head >= tail) { return head - tail; }\n  return head + n - tail;', '  return (head - tail) % n;'],
  ['missing case', '  if (head >= tail) { return head - tail; }\n  return head + n - tail;', '  return max(head, tail) - min(head, tail);'],
  ['equal inputs', 'head >= tail', 'head > tail'],
  ['swapped roles', 'if (head >= tail) { return head - tail; }', 'if (tail >= head) { return tail - head; }', 'head + n - tail', 'tail + n - head'],
], { fix: ([h, t, n]) => [h % n, t % n, n] });

// Loops over a few elements
const FEW = i(-4, 4, 0, 1), WIDE = i(-1000, 1000, 0, 1, -1, 7);
add('Return the index of the largest component of v. On a tie return the highest such index.', `fn last_peak(v: vec4<i32>) -> u32 {
  var best = 0u;
  for (var k = 1u; k < 4u; k++) {
    if (v[k] >= v[best]) { best = k; }
  }
  return best;
}`, [FEW], v => v.lastIndexOf(Math.max(...v)), [
  ['ties', 'v[k] >= v[best]', 'v[k] > v[best]'],
  ['wrong initial value', `fn last_peak(v: vec4<i32>) -> u32 {
  var best = 0u;
  var top = 0;
  for (var k = 0u; k < 4u; k++) {
    if (v[k] >= top) {
      top = v[k];
      best = k;
    }
  }
  return best;
}`],
  ['stale value', '  var best = 0u;', '  var best = 0u;\n  let top = v[0];', 'v[k] >= v[best]', 'v[k] >= top'],
]);
add('Return how many different values occur among the four components of v.', `fn distinct_count(v: vec4<i32>) -> u32 {
  var n = 0u;
  for (var i = 0; i < 4; i++) {
    var fresh = 1u;
    for (var j = 0; j < i; j++) {
      if (v[i] == v[j]) { fresh = 0u; }
    }
    n += fresh;
  }
  return n;
}`, [FEW], v => new Set(v).size, [
  ['wrong algorithm', `fn distinct_count(v: vec4<i32>) -> u32 {
  var n = 1u;
  for (var i = 1; i < 4; i++) {
    if (v[i] != v[i - 1]) { n += 1u; }
  }
  return n;
}`],
  ['loop bound', 'j < i', 'j < 4', 'if (v[i] == v[j])', 'if (i != j && v[i] == v[j])'],
  ['state not reset', '  var n = 0u;', '  var n = 0u;\n  var fresh = 1u;', '    var fresh = 1u;\n', ''],
  ['wrong formula', `fn distinct_count(v: vec4<i32>) -> u32 {
  var same = 0u;
  for (var i = 0; i < 4; i++) {
    for (var j = 0; j < i; j++) {
      if (v[i] == v[j]) { same += 1u; }
    }
  }
  return 4u - min(same, 3u);
}`],
]);
add('Return the largest sum of one or more neighbouring components of v. If every component is negative this is the largest component.', `fn best_stretch(v: vec4<i32>) -> i32 {
  var here = v[0];
  var best = v[0];
  for (var k = 1; k < 4; k++) {
    here = max(here + v[k], v[k]);
    best = max(best, here);
  }
  return best;
}`, [SMALL], v => Math.max(...range(4).flatMap(a => range(4 - a).map(n => sum(v.slice(a, a + n + 1))))), [
  ['missing case', 'var here = v[0]', 'var here = 0', 'var best = v[0]', 'var best = 0', 'var k = 1', 'var k = 0', 'max(here + v[k], v[k])', 'max(here + v[k], 0)'],
  ['state not reset', 'max(here + v[k], v[k])', 'here + v[k]'],
  ['update order', '    here = max(here + v[k], v[k]);\n    best = max(best, here);', '    best = max(best, here);\n    here = max(here + v[k], v[k]);'],
  ['wrong algorithm', `fn best_stretch(v: vec4<i32>) -> i32 {
  var best = v[0];
  for (var k = 1; k < 4; k++) {
    best = max(best, best + v[k]);
    best = max(best, v[k]);
  }
  return best;
}`],
]);
add('The components of v are in rising order and may repeat. Return the index of the first one that is at least x, or 4 if there is none.', `fn first_at_least(v: vec4<i32>, x: i32) -> u32 {
  var lo = 0u;
  var hi = 4u;
  while (lo < hi) {
    let mid = (lo + hi) / 2u;
    if (v[mid] < x) { lo = mid + 1u; } else { hi = mid; }
  }
  return lo;
}`, [FEW, i(-5, 5, 0, 1)], (v, x) => v.filter(y => y < x).length, [
  ['ties', 'v[mid] < x', 'v[mid] <= x'],
  ['last element', 'var hi = 4u', 'var hi = 3u'],
  ['off by one', 'lo < hi', 'lo + 1u < hi', 'lo = mid + 1u', 'lo = mid'],
  ['wrong result', `fn first_at_least(v: vec4<i32>, x: i32) -> u32 {
  for (var k = 0u; k < 4u; k++) {
    if (v[k] >= x) { return k; }
  }
  return 3u;
}`],
], { fix: ([v, x]) => [up(v), x] });
add('Return the component of v that would stand at index k if v were sorted in rising order. Repeated values count separately. k is 0 to 3.', `fn ranked(v: vec4<i32>, k: u32) -> i32 {
  for (var i = 0u; i < 4u; i++) {
    var below = 0u;
    for (var j = 0u; j < 4u; j++) {
      if (v[j] < v[i] || (v[j] == v[i] && j < i)) { below += 1u; }
    }
    if (below == k) { return v[i]; }
  }
  return v[0];
}`, [FEW, u(0, 3, 1, 2)], (v, k) => up(v)[k], [
  ['ties', 'v[j] < v[i] || (v[j] == v[i] && j < i)', 'v[j] < v[i]'],
  ['ties', 'v[j] < v[i] || (v[j] == v[i] && j < i)', 'v[j] <= v[i]', 'below == k', 'below == k + 1u'],
  ['wrong direction', 'v[j] < v[i] || (v[j] == v[i] && j < i)', 'v[j] > v[i] || (v[j] == v[i] && j > i)'],
  ['state not reset', '  for (var i = 0u; i < 4u; i++) {\n    var below = 0u;', '  var below = 0u;\n  for (var i = 0u; i < 4u; i++) {'],
]);
add('Return the three components of v from largest to smallest.', `fn sort3_down(v: vec3<i32>) -> vec3<i32> {
  var a = v;
  if (a.x < a.y) { a = a.yxz; }
  if (a.y < a.z) { a = a.xzy; }
  if (a.x < a.y) { a = a.yxz; }
  return a;
}`, [FEW], v => up(v).reverse(), [
  ['missing step', `fn sort3_down(v: vec3<i32>) -> vec3<i32> {
  var a = v;
  if (a.x < a.y) { a = a.yxz; }
  if (a.y < a.z) { a = a.xzy; }
  return a;
}`],
  ['wrong variable', '  if (a.y < a.z) { a = a.xzy; }\n', '  if (a.x < a.z) { a = a.zyx; }\n'],
  ['stale value', `fn sort3_down(v: vec3<i32>) -> vec3<i32> {
  var a = v;
  if (v.x < v.y) { a = a.yxz; }
  if (v.y < v.z) { a = a.xzy; }
  if (v.x < v.y) { a = a.yxz; }
  return a;
}`],
  ['wrong type', `fn sort3_down(v: vec3<i32>) -> vec3<i32> {
  if (v.x < v.y) { v = v.yxz; }
  if (v.y < v.z) { v = v.xzy; }
  if (v.x < v.y) { v = v.yxz; }
  return v;
}`],
]);
add('Return the median of the four components of v: the average of the two middle values when they are sorted.', `fn median4(v: vec4<f32>) -> f32 {
  let lo = min(min(v.x, v.y), min(v.z, v.w));
  let hi = max(max(v.x, v.y), max(v.z, v.w));
  return (v.x + v.y + v.z + v.w - lo - hi) / 2.0;
}`, [P], v => { const s = up(v); return (s[1] + s[2]) / 2; }, [
  ['wrong formula', '(v.x + v.y + v.z + v.w - lo - hi) / 2.0', '(lo + hi) / 2.0'],
  ['wrong algorithm', `fn median4(v: vec4<f32>) -> f32 {
  let a = max(min(v.x, v.y), min(v.z, v.w));
  let b = min(max(v.x, v.y), max(v.z, v.w));
  return max(a, b);
}`],
  ['wrong algorithm', `fn median4(v: vec4<f32>) -> f32 {
  return (v.y + v.z) / 2.0;
}`],
]);
add('Component k of the result is component k + s of v, counting round in a circle of four. s may be any i32, also negative.', `fn turn_list(v: vec4<i32>, s: i32) -> vec4<i32> {
  var r = v;
  for (var k = 0; k < 4; k++) {
    r[k] = v[(k + (s & 3)) & 3];
  }
  return r;
}`, [WIDE, INT], (v, s) => { const n = (s % 4 + 4) % 4; return [...v.slice(n), ...v.slice(0, n)]; }, [
  ['sign', '(k + (s & 3)) & 3', 'abs(k + s % 4) % 4'],
  ['wrong direction', 'r[k] = v[(k + (s & 3)) & 3];', 'r[(k + (s & 3)) & 3] = v[k];'],
  ['stale value', '  var r = v;', '  var r = v;\n  let n = s & 3;', 'v[(k + (s & 3)) & 3]', 'r[(k + n) & 3]'],
]);
add('Move the components of v that are not 0 to the front, keeping their order, and fill the rest with 0.', `fn close_gaps(v: vec4<i32>) -> vec4<i32> {
  var r = vec4<i32>(0);
  var n = 0;
  for (var k = 0; k < 4; k++) {
    if (v[k] != 0) {
      r[n] = v[k];
      n += 1;
    }
  }
  return r;
}`, [FEW], v => { const a = v.filter(x => x); return [...a, 0, 0, 0, 0].slice(0, 4); }, [
  ['wrong initial value', 'var r = vec4<i32>(0)', 'var r = v'],
  ['update order', '      r[n] = v[k];\n      n += 1;', '      n += 1;\n      r[n & 3] = v[k];'],
  ['missing step', `fn close_gaps(v: vec4<i32>) -> vec4<i32> {
  var r = v;
  for (var k = 0; k < 3; k++) {
    if (r[k] == 0) {
      r[k] = r[k + 1];
      r[k + 1] = 0;
    }
  }
  return r;
}`],
], { also: [[[0, 0, 5, 6]], [[0, 0, 0, 7]], [[0, 3, 0, 4]], [[-1, 0, 0, 2]], [[0, 0, 0, 0]]] });
add('Return the value that occurs most often among the components of v. If several are equally frequent return the smallest of them.', `fn most_common(v: vec4<i32>) -> i32 {
  var best = v[0];
  var top = 0;
  for (var i = 0; i < 4; i++) {
    var n = 0;
    for (var j = 0; j < 4; j++) { n += select(0, 1, v[j] == v[i]); }
    if (n > top || (n == top && v[i] < best)) {
      top = n;
      best = v[i];
    }
  }
  return best;
}`, [FEW], v => up(v).map(x => [x, v.filter(y => y === x).length]).reduce((a, b) => b[1] > a[1] ? b : a)[0], [
  ['ties', 'n > top || (n == top && v[i] < best)', 'n > top'],
  ['ties', 'n > top || (n == top && v[i] < best)', 'n >= top'],
  ['state not reset', '  var top = 0;', '  var top = 0;\n  var n = 0;', '    var n = 0;\n', ''],
  ['missing step', '      top = n;\n', '', 'n > top || (n == top && v[i] < best)', 'n > 1 || (n == 1 && v[i] < best)'],
], { also: [[[3, 3, 1, 1]], [[2, 2, 2, 1]], [[4, 3, 2, 1]], [[1, 2, 2, 3]]] });

// Sampling and small numeric methods
const TAU = 2 * Math.PI;
add('Turn two numbers from 0 to 1 into a unit vector above the xy plane: z = sqrt(1 - u.x), and x and y are sqrt(u.x) times the cosine and sine of 2 pi u.y.', `fn dome_direction(u: vec2<f32>) -> vec3<f32> {
  let r = sqrt(u.x);
  let a = 6.2831853 * u.y;
  return vec3<f32>(r * cos(a), r * sin(a), sqrt(1.0 - u.x));
}`, [T], ([x, y]) => [Math.sqrt(x) * Math.cos(TAU * y), Math.sqrt(x) * Math.sin(TAU * y), Math.sqrt(1 - x)], [
  ['missing step', 'let r = sqrt(u.x)', 'let r = u.x', 'sqrt(1.0 - u.x))', 'sqrt(1.0 - u.x * u.x))'],
  ['swapped roles', 'let r = sqrt(u.x)', 'let r = sqrt(1.0 - u.x)', 'sqrt(1.0 - u.x))', 'sqrt(u.x))'],
  ['wrong variable', 'let a = 6.2831853 * u.y', 'let a = 6.2831853 * u.x', 'let r = sqrt(u.x)', 'let r = sqrt(u.y)'],
], { tol: 1e-3 });
add('Pick a point in triangle a, b, c from two numbers u.x and u.y, each 0 to 1. If they add up to more than 1, first replace each by 1 minus itself. Return a + u.x (b - a) + u.y (c - a).', `fn triangle_point(a: vec2<f32>, b: vec2<f32>, c: vec2<f32>, u: vec2<f32>) -> vec2<f32> {
  var w = u;
  if (w.x + w.y > 1.0) { w = 1.0 - w; }
  return a + w.x * (b - a) + w.y * (c - a);
}`, [P, P, P, T], (a, b, c, [x, y]) => { if (x + y > 1) { x = 1 - x; y = 1 - y; } return a.map((p, k) => (1 - x - y) * p + x * b[k] + y * c[k]); }, [
  ['missing case', '  var w = u;\n  if (w.x + w.y > 1.0) { w = 1.0 - w; }\n', '  let w = u;\n'],
  ['wrong formula', 'w = 1.0 - w;', 'w = w / (w.x + w.y);'],
  ['stale value', '  var w = u;\n  if (w.x + w.y > 1.0) { w = 1.0 - w; }', '  var w = u;\n  if (w.x + w.y > 1.0) {\n    w.x = 1.0 - w.y;\n    w.y = 1.0 - w.x;\n  }'],
], { tol: 1e-3 });
add('w holds four weights that are not negative, with a sum above 0. Let g = u (w.x + w.y + w.z + w.w) with u from 0 up to 1. Return the first index whose running total of weights is larger than g, or 3 if rounding leaves none.', `fn pick_weighted(w: vec4<f32>, u: f32) -> u32 {
  var rest = u * (w.x + w.y + w.z + w.w);
  for (var k = 0u; k < 3u; k++) {
    if (rest < w[k]) { return k; }
    rest -= w[k];
  }
  return 3u;
}`, [f(0, 4, 1, 2), f(0, .99, .3, .6)], (w, u) => { const g = u * sum(w), k = range(4).findIndex(k => sum(w.slice(0, k + 1)) > g); return k < 0 ? 3 : k; }, [
  ['missing step', '    rest -= w[k];\n', ''],
  ['equal inputs', 'rest < w[k]', 'rest <= w[k]'],
  ['update order', '    if (rest < w[k]) { return k; }\n    rest -= w[k];', '    rest -= w[k];\n    if (rest < w[k]) { return k; }'],
], { fix: ([w, u]) => [sum(w) < .5 ? [0, 1, 0, 2] : w, u], also: [[[0, 1, 1, 1], 0], [[0, 0, 2, 1], 0], [[0, 0, 0, 3], 0], [[1, 1, 1, 1], .5], [[1, 1, 1, 1], .25]] });
add('Return f + (1 - f)(1 - c)^5, where c is first limited to 0 through 1.', `fn edge_glow(f: f32, c: f32) -> f32 {
  let m = 1.0 - clamp(c, 0.0, 1.0);
  let m2 = m * m;
  return f + (1.0 - f) * m2 * m2 * m;
}`, [UNIT, f(-.5, 1.5, 0, 1, .5)], (f, c) => mix(f, 1, (1 - clamp(c, 0, 1)) ** 5), [
  ['order of operations', 'f + (1.0 - f) * m2 * m2 * m', '(f + 1.0 - f) * m2 * m2 * m'],
  ['missing clamp', '1.0 - clamp(c, 0.0, 1.0)', '1.0 - c', 'f + (1.0 - f) * m2 * m2 * m', 'f + (1.0 - f) * m2 * m2 * m2'],
]);
add('With a = r^2 and d = c^2 (a^2 - 1) + 1, return a^2 / (pi d^2). c is from 0 to 1 and r from 0.3 to 1.', `fn highlight(c: f32, r: f32) -> f32 {
  let a = r * r;
  let a2 = a * a;
  let d = c * c * (a2 - 1.0) + 1.0;
  return a2 / (3.1415927 * d * d);
}`, [f(0, 1, .5, .9), f(.3, 1, .5)], (c, r) => { const s = r ** 4, k = s / (1 - c * c + c * c * s); return k * k / s / Math.PI; }, [
  ['wrong formula', '  let a = r * r;\n  let a2 = a * a;', '  let a2 = r * r;'],
  ['missing step', '3.1415927 * d * d', '3.1415927 * d'],
  ['order of operations', 'a2 / (3.1415927 * d * d)', 'a2 / 3.1415927 * d * d', 'c * c * (a2 - 1.0) + 1.0', 'c * c * a2 - 1.0 + 1.0'],
], { tol: 1e-3 });
add('Return the smaller of the two real solutions x of a x^2 + b x + c = 0. a is above 0 and a real solution exists.', `fn lower_root(a: f32, b: f32, c: f32) -> f32 {
  let s = sqrt(max(b * b - 4.0 * a * c, 0.0));
  return (-b - s) / (2.0 * a);
}`, [f(.5, 4, 1, 2), f(-5, 5, 0, 1, -2), f(-5, 5, 0, 1, -3)], (a, b, c) => { const m = -b / (2 * a); return m - Math.sqrt(Math.max(0, m * m - c / a)); }, [
  ['order of operations', '(-b - s) / (2.0 * a)', '(-b - s) / 2.0 * a'],
  ['sign', '  let s = sqrt(max(b * b - 4.0 * a * c, 0.0));\n  return (-b - s) / (2.0 * a);', '  let s = sqrt(max(b * b + 4.0 * a * c, 0.0));\n  return (b - s) / (2.0 * a);'],
], { tol: 1e-3, fix: ([a, b, c]) => [a, b, b * b - 4 * a * c < .1 ? -Math.abs(c) - .25 : c] });
add('Return log(e^a + e^b). It must stay correct when e^a or e^b is too large for an f32. a and b are from -200 to 200.', `fn log_add(a: f32, b: f32) -> f32 {
  let hi = max(a, b);
  let lo = min(a, b);
  return hi + log(1.0 + exp(lo - hi));
}`, [f(-200, 200, 0, 1, 100), f(-200, 200, 0, 1, 100, 100.5)], (a, b) => Math.max(a, b) + Math.log1p(Math.exp(-Math.abs(a - b))), [
  ['overflow', `fn log_add(a: f32, b: f32) -> f32 {
  let s = exp(a) + exp(b);
  return log(s);
}`],
  ['sign', 'exp(lo - hi)', 'exp(hi - lo)'],
], { also: [[100, 100], [0, 0], [-100, -100], [99, 100], [1, 2], [-1, -1.5], [150, 151]] });
add('Return e^v divided by the sum of its three components, so the results add up to 1. It must stay correct for components from -200 to 200.', `fn softmax3(v: vec3<f32>) -> vec3<f32> {
  let top = max(v.x, max(v.y, v.z));
  let e = exp(v - top);
  return e / (e.x + e.y + e.z);
}`, [f(-200, 200, 0, 1, 2, 100)], v => v.map(x => 1 / sum(v.map(y => Math.exp(y - x)))), [
  ['overflow', '  let top = max(v.x, max(v.y, v.z));\n  let e = exp(v - top);', '  let e = exp(v);'],
  ['wrong operator', 'max(v.x, max(v.y, v.z))', 'min(v.x, min(v.y, v.z))'],
  ['wrong formula', 'exp(v - top)', 'exp(v / top)', 'max(v.x, max(v.y, v.z))', 'max(1.0, max(v.x, max(v.y, v.z)))'],
], { also: [[[1, 2, 3]], [[0, 0, 0]], [[100, 101, 99]], [[-1, 0, 1]], [[150, 150, 149]]] });
add('Return sin(pi x) / (pi x), and 1 for x = 0.', `fn wave_ratio(x: f32) -> f32 {
  let a = 3.1415927 * x;
  if (abs(a) < 0.0001) { return 1.0; }
  return sin(a) / a;
}`, [f(-6, 6, 0, .5, 1, -1.5, .25)], x => x ? Math.sin(Math.PI * x) / (Math.PI * x) : 1, [
  ['missing zero case', 'if (abs(a) < 0.0001) { return 1.0; }', 'if (abs(a) < 0.0001) { return 0.0; }'],
  ['missing step', 'sin(a) / a', 'sin(a) / x'],
  ['missing zero case', '  if (abs(a) < 0.0001) { return 1.0; }\n  return sin(a) / a;', '  return sin(a) / max(a, 0.0001);'],
]);
add('Return the real cube root of x. It is negative for negative x and 0 for x = 0.', `fn signed_cube_root(x: f32) -> f32 {
  if (x == 0.0) { return 0.0; }
  return sign(x) * pow(abs(x), 1.0 / 3.0);
}`, [f(-100, 100, 0, 1, -1, 8, -8, 27)], x => Math.cbrt(x), [
  ['sign', 'sign(x) * pow(abs(x), 1.0 / 3.0)', 'pow(abs(x), 1.0 / 3.0)'],
  ['integer division', 'sign(x) * pow(abs(x), 1.0 / 3.0)', 'sign(x) * pow(abs(x), f32(1 / 3))'],
  ['loop bound', `fn signed_cube_root(x: f32) -> f32 {
  if (x == 0.0) { return 0.0; }
  var r = x;
  for (var k = 0; k < 4; k++) {
    r = (2.0 * r + x / (r * r)) / 3.0;
  }
  return r;
}`],
], { tol: 1e-3 });

// Angles
const TURN = f(-12, 12, 0, 3, -3, 1);
add('Return the turn in radians that leads from angle a to angle b the short way, from -pi to pi and positive for counter-clockwise. a and b may lie outside one full turn.', `fn short_turn(a: f32, b: f32) -> f32 {
  let d = b - a;
  return d - 6.2831853 * round(d / 6.2831853);
}`, [TURN, TURN], (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a)), [
  ['missing wrap', '  return d - 6.2831853 * round(d / 6.2831853);', '  return d;'],
  ['missing case', '  return d - 6.2831853 * round(d / 6.2831853);', '  if (d > 3.1415927) { return d - 6.2831853; }\n  return d;'],
], { tol: 1e-3 });
add('Return the whole number of degrees from -180 to 179 that points the same way as x degrees. x may be negative or larger than a full turn.', `fn half_turn_degrees(x: i32) -> i32 {
  let r = ((x % 360) + 360) % 360;
  return select(r, r - 360, r >= 180);
}`, [i(-100000, 100000, 0, 179, 180, 181, -179, -180, -181, 359, 360, -360, 540)], x => { while (x < -180) x += 360; while (x > 179) x -= 360; return x; }, [
  ['comparison', 'r >= 180', 'r > 180'],
  ['sign', `fn half_turn_degrees(x: i32) -> i32 {
  return (x + 180) % 360 - 180;
}`],
  ['missing case', '  let r = ((x % 360) + 360) % 360;\n  return select(r, r - 360, r >= 180);', '  let r = x - 360 * (x / 360);\n  return select(r, r - 360, r >= 180);'],
]);
add('Return which of eight equal sectors v points into: 0 around the direction (1, 0), then 1 to 7 going counter-clockwise. Each sector is centred on its direction. v is not zero.', `fn compass_sector(v: vec2<f32>) -> u32 {
  let a = atan2(v.y, v.x) / 0.78539816;
  return u32(i32(round(a)) + 8) % 8u;
}`, [f(-4, 4, 0, 1, -1, 3)], v => { const d = range(8).map(k => v[0] * Math.cos(k * Math.PI / 4) + v[1] * Math.sin(k * Math.PI / 4)); return d.indexOf(Math.max(...d)); }, [
  ['rounding', 'i32(round(a))', 'i32(floor(a))'],
  ['sign', 'u32(i32(round(a)) + 8) % 8u', 'u32(abs(i32(round(a)))) % 8u'],
  ['missing wrap', 'u32(i32(round(a)) + 8) % 8u', 'u32(max(i32(round(a)), 0))'],
], { fix: ([v]) => [len(v) < .1 ? [1, 2] : v], also: [[[-1, 0]], [[0, -1]], [[-2, .1]], [[-2, -.1]], [[1, -1]]] });
add('All angles are whole degrees from 0 to 359. Return 1 if x lies on the arc that runs counter-clockwise from a to b, both ends included, otherwise 0. The arc may pass 0. If a equals b the arc is that single angle.', `fn on_arc(x: i32, a: i32, b: i32) -> u32 {
  let p = (x - a + 360) % 360;
  let q = (b - a + 360) % 360;
  return select(0u, 1u, p <= q);
}`, [i(0, 359, 1, 90, 180), i(0, 359, 1, 90, 350), i(0, 359, 1, 10, 180)], (x, a, b) => +(a <= b ? x >= a && x <= b : x >= a || x <= b), [
  ['missing case', `fn on_arc(x: i32, a: i32, b: i32) -> u32 {
  return select(0u, 1u, x >= a && x <= b);
}`],
  ['swapped roles', 'x - a + 360', 'a - x + 360', 'b - a + 360', 'a - b + 360'],
  ['comparison', 'p <= q', 'p < q'],
  ['missing case', `fn on_arc(x: i32, a: i32, b: i32) -> u32 {
  let lo = min(a, b);
  let hi = max(a, b);
  return select(0u, 1u, x >= lo && x <= hi);
}`],
]);
add('Return the smaller angle between the hands of a clock at h hours and m minutes, in half degrees. The hour hand moves evenly, by one half degree each minute. h is 0 to 23 and m is 0 to 59.', `fn clock_angle(h: u32, m: u32) -> u32 {
  let hour = (h % 12u) * 60u + m;
  let minute = m * 12u;
  let d = max(hour, minute) - min(hour, minute);
  return min(d, 720u - d);
}`, [u(0, 23, 1, 6, 12, 13), u(0, 59, 1, 30, 33)], (h, m) => { const d = Math.abs(h % 12 * 30 + m / 2 - m * 6); return 2 * Math.min(d, 360 - d); }, [
  ['units', 'let minute = m * 12u', 'let minute = m * 6u', '720u - d', '360u - d'],
  ['missing case', 'return min(d, 720u - d)', 'return d', '(h % 12u) * 60u + m', 'h * 60u + m'],
  ['signedness', 'max(hour, minute) - min(hour, minute)', 'hour - minute'],
]);
