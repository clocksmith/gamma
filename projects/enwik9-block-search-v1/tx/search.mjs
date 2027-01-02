// Development preflight. Never execute a candidate on the strength of its manifest.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, realpathSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const MiB = 2 ** 20;
const empty = createHash('sha256').digest('hex');
function fields(obj, names) {
  assert(obj && Object.getPrototypeOf(obj) === Object.prototype);
  assert.deepEqual(Object.keys(obj).sort(), names.split(' ').sort());
}
function integer(n, lo = 0, hi = 0xffffffff) {
  assert(Number.isSafeInteger(n) && n >= lo && n <= hi, 'integer outside contract');
}
function source(root, path, symbol, decoder) {
  assert(typeof path === 'string' && /^candidates\/[a-zA-Z0-9_]+\.c$/.test(path));
  assert(typeof symbol === 'string' && /^[a-zA-Z][a-zA-Z0-9_]*$/.test(symbol));
  const file = resolve(realpathSync(root), path);
  assert.equal(realpathSync(file), file, 'source symlink');
  const code = readFileSync(file, 'utf8');
  assert(new RegExp('\\b' + symbol + '\\s*\\(').test(code), 'missing symbol');
  // Only direct, single-line includes. Compiler and linker gates still apply.
  const allowed = new Set(['<stdint.h>', '<stddef.h>', '"gamma_tx_abi.h"']);
  if (!decoder) allowed.add('"gamma_tx_enc.h"');
  assert(!/\\\r?\n|%:|\?\?/.test(code), 'nonliteral directives');
  for (const line of code.replace(/\/\*[\s\S]*?\*\//g, ' ').split('\n')) {
    if (!line.includes('#')) continue;
    const inc = /^\s*#\s*include\s+([^\s]+)\s*$/.exec(line);
    assert(inc && allowed.has(inc[1]), 'unexpected header or directive');
  }
  return createHash('sha256').update(code).digest('hex');
}

export function preflight(stack, { root = import.meta.dirname, rss, arena, slice }) {
  assert(Array.isArray(stack) && stack.length);
  integer(rss, 1, 9200 * MiB);
  integer(arena, 8 * MiB + stack.length);
  assert(typeof slice === 'string' && /^[a-f0-9]{64}$/.test(slice) && slice !== empty);
  let enc = 0, dec = 0;
  const ids = new Set();
  const sources = stack.map(m => {
    fields(m, 'schema_version tx_id domain_id name target_trace_motifs abi compile_gates');
    assert.equal(m.schema_version, 'gamma.tx_candidate.v1');
    integer(m.tx_id, 1, 65535);
    integer(m.domain_id, 1, 5);
    assert(!ids.has(m.tx_id), 'duplicate transform ID');
    ids.add(m.tx_id);
    assert(typeof m.name === 'string' && /^[a-z][a-z0-9_]*$/.test(m.name));
    const { target_trace_motifs: t, abi: a, compile_gates: g } = m;
    fields(t, 'slice_sha256 ctx_regimes min_targeted_excess_kb');
    assert.equal(t.slice_sha256, slice, 'wrong trace slice');
    assert(Array.isArray(t.ctx_regimes) && t.ctx_regimes.length);
    for (const r of t.ctx_regimes) integer(r, 0, 15);
    assert(Number.isFinite(t.min_targeted_excess_kb) && t.min_targeted_excess_kb >= 0);
    fields(a, 'dec_source enc_source dec_symbol enc_symbol max_side_streams dec_scratch_bytes enc_scratch_bytes external_binaries');
    assert.deepEqual(a.external_binaries, []);
    integer(a.max_side_streams, 0, 4);
    integer(a.dec_scratch_bytes);
    integer(a.enc_scratch_bytes);
    dec = Math.max(dec, a.dec_scratch_bytes);
    enc = Math.max(enc, a.enc_scratch_bytes);
    fields(g, 'ubsan_asan_s_dev_required freestanding_nostdlib_clean max_fallback_block_ratio');
    assert.equal(g.ubsan_asan_s_dev_required, true);
    assert.equal(g.freestanding_nostdlib_clean, true);
    assert(Number.isFinite(g.max_fallback_block_ratio) && g.max_fallback_block_ratio >= 0 &&
           g.max_fallback_block_ratio <= 0.15);
    return {
      id: m.tx_id,
      decoder: source(root, a.dec_source, a.dec_symbol, true),
      encoder: source(root, a.enc_source, a.enc_symbol, false),
    };
  });
  const decodeBytes = rss + 2 * arena + dec;
  const encodeBytes = rss + 3 * arena + Math.max(enc, dec);
  assert(Math.max(decodeBytes, encodeBytes) <= 9200 * MiB, 'memory budget exceeded');
  return { sources, decodeBytes, encodeBytes };
}

// Counters are per stage. Do not average away a bad stage in a long chain.
export function checkFallback(manifest, { blocks, fallback_blocks: raw }) {
  integer(blocks, 1);
  integer(raw, 0, blocks);
  const limit = manifest.compile_gates.max_fallback_block_ratio;
  assert(Number.isFinite(limit) && limit >= 0 && limit <= 0.15);
  assert(raw / blocks <= limit, 'fallback ratio exceeded');
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [rss, arena, slice, ...paths] = process.argv.slice(2);
  console.log(JSON.stringify(preflight(paths.map(p => JSON.parse(readFileSync(p, 'utf8'))),
    { rss: Number(rss), arena: Number(arena), slice })));
}
