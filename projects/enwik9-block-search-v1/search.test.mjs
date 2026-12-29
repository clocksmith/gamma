import assert from 'node:assert/strict';
import test from 'node:test';
import { canonical, compose, digest, loadCells, plan, uvar } from './search.mjs';
import { benchmark, gates } from './run.mjs';

const raw = {
  transform: 'raw', backend: { kind: 'zlib', level: 6 },
  token_count: 0, word_count: 0, min_word: 5,
};
const runtime = { zlib_runtime: '1.2.12', codec_source_sha256: 'test-pinned-source' };
const spec = (candidates = [raw], block_size = 2) => ({ block_size, candidates });
const schedule = (...recipes) => ({ mode: 'independent_block', recipes });
const data = Buffer.from('ababz');

test('canonical ordering and unsigned base-128 length boundaries', () => {
  assert.equal(canonical({ b: [{ z: 3, a: 9 }], a: 2 }), '{"a":2,"b":[{"a":9,"z":3}]}');
  for (const [n, hex] of [[0, '00'], [127, '7f'], [128, '8001'], [16384, '808001'],
    [4294967296, '8080808010']]) assert.equal(uvar(n).toString('hex'), hex);
  for (const bad of [-1, 1.5, 2 ** 53]) assert.throws(() => uvar(bad));
});

test('deduplicate repeated content across offsets and recipes, preserve partial tails', () => {
  const { jobs, calls, trials } = plan(data, schedule(spec([raw, raw]), spec()), runtime);
  assert.equal(calls, 9);
  assert.equal(jobs.length, 2);
  assert.deepEqual(jobs.map(j => [j.offset, j.block_bytes]), [[0, 2], [4, 1]]);
  assert.equal(trials[0].blocks[0][1], trials[1].blocks[1][0]);
});

test('a new backend, source, block, configuration or architecture cannot hit the old key', () => {
  const key = (candidate = raw, changes = {}, bytes = data) =>
    plan(bytes, schedule(spec([candidate])), { ...runtime, ...changes }).jobs[0].key;
  assert.equal(new Set([
    key(), key(raw, { zlib_runtime: '1.3.0' }), key(raw, { arch: 'another' }),
    key(raw, { codec_source_sha256: 'source-update' }), key(raw, {}, Buffer.from('ac')),
    key({ ...raw, min_word: 7 }), key({ ...raw, backend: { kind: 'zlib', level: 9 } }),
  ]).size, 7);
});

test('reject state, unsupported configurations and incomplete cache records', () => {
  for (const input of [
    { ...schedule(spec()), mode: 'stateful_stream' },
    schedule(spec([{ ...raw, transform: 'fx2' }])),
    schedule(spec([{ ...raw, history: true }])),
    schedule(spec([], 1)), schedule(spec([raw], 0)),
  ]) assert.throws(() => plan(data, input, runtime));
  const { jobs, trials } = plan(data, schedule(spec()), runtime);
  const rows = jobs.map(j => ({ key: j.key, payload_bytes: 1, payload_sha256: digest('a') }));
  assert.equal(loadCells(jobs, rows, Buffer.from('aa')).size, 2);
  for (const text of ['ab', 'a', 'aaa']) {
    assert.throws(() => loadCells(jobs, rows, Buffer.from(text)));
  }
  assert.throws(() => loadCells(jobs, rows.toReversed(), Buffer.from('aa')));
  assert.throws(() => compose(data.length, trials[0], new Map()));
});

test('a tie uses the first index even at 127/128, then charges the actual index width', () => {
  const recipe = spec(Array(129).fill(raw), 1);
  const cells = new Map([['long', Buffer.alloc(130)], ['tie', Buffer.alloc(128)],
    ['short', Buffer.alloc(127)]]);
  for (const [start, last, index, prefix] of [
    [0, 'tie', 0, '008001'], [127, 'tie', 127, '7f8001'], [127, 'short', 128, '80017f'],
  ]) {
    const block = Array(129).fill('long');
    block[start] = 'tie';
    block[128] = last;
    const result = compose(1, { recipe, blocks: [block] }, cells);
    assert.deepEqual(result.choices, [index]);
    assert.equal(result.wire.subarray(result.stats.recipe_header_bytes,
      result.stats.recipe_header_bytes + 3).toString('hex'), prefix);
  }
});

test('empty, single-byte and partial inputs match the original wire and decoder', () => {
  const recipes = [
    spec([raw, raw]), spec([{ ...raw, transform: 'field_demux' }], 17),
    spec([{ ...raw, transform: 'tokens', token_count: 32 }], 24),
  ];
  for (const bytes of [Buffer.alloc(0), Buffer.from([0]), Buffer.from(Array.from({length: 256}, (_, i) => i)),
    Buffer.from('<id>11</id> {{words|words}} [[link]]\n\0ending')]) {
    const row = benchmark(bytes, { seed: 923, samples: 0 }, recipes);
    assert(row.exact_wire_and_decode);
    assert(row.archives[0].choices.every(i => i === 0));
    assert.equal(row.complete_score_bytes, null);
    assert.equal(row.unique, row.trace.length);
  }
});

test('gates stop on missing parity, missed reuse, no speedup or memory overflow', () => {
  const slice = { calls: 447, unique: 253 };
  const row = { ...slice, exact_wire_and_decode: true, trials: 35, cpu_speedup: 2,
    wall_speedup: 2, reference: { rss_upper_bytes: 10 }, memo: { rss_upper_bytes: 2 ** 31 } };
  const ok = changes => Object.values(gates({ ...row, ...changes }, slice)).every(Boolean);
  assert(ok({}));
  for (const bad of [{ trials: 34 }, { exact_wire_and_decode: false }, { unique: 254 },
    { cpu_speedup: 1 }, { wall_speedup: 0.9 }, { memo: { rss_upper_bytes: 2 ** 31 + 1 } }])
    assert(!ok(bad));
});

test('legacy wordmap cannot roundtrip a high literal and must stop the run', () => {
  const recipe = spec([{ ...raw, transform: 'wordmap', word_count: 24 }]);
  assert.throws(() => plan(data, schedule(recipe), runtime));
  assert.throws(() => benchmark(Buffer.from([255]), { seed: 923, samples: 0 }, [recipe]),
    /bad word code/);
});
