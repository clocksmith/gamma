// Receipt consistency checks only. No access to a corpus, archives or cached payloads.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { canonical, digest, uvar } from './search.mjs';

const locked = {
  C0: [10000000, 0, 3000000, 923, 288, 123,
    '329873549b7dc3af151d93c6524e62b55db3c3cf10fddce96ed12c4f9823e32d'],
  H1: [100000000, 16777216, 5000000, 20261229, 406, 178,
    '9e09f46856ffe1bcf524ca28972232baded23d15331270a044ae8b2a04f867da'],
};

const hash = /^[a-f0-9]{64}$/;
const read = path => readFileSync(new URL(path, import.meta.url));

function verify(name) {
  assert(Object.hasOwn(locked, name));
  const [file, start, bytes, seed, calls, unique, scheduleDigest] = locked[name];
  const row = JSON.parse(read(name + '.json'));
  assert.equal(row.protocol, 'E1b');
  assert.equal(row.name, name);
  assert.equal(row.raw_bytes, bytes);
  assert.match(row.raw_sha256, hash);
  if (name === 'C0') assert.equal(row.raw_sha256, JSON.parse(read('C0-legacy-failure.json')).raw_sha256);
  assert.deepEqual(row.slice, { file, start, bytes, seed, calls, unique });
  assert.deepEqual(row.transforms, ['raw', 'tokens', 'field_demux']);
  const sources = ['PLAN.md', 'E1b.md', 'search.test.mjs', 'bridge.py', 'search.mjs', 'run.mjs'];
  assert.deepEqual(row.sources, Object.fromEntries(sources.map(f => [f, digest(read(f))])));
  assert.equal(row.freeze, digest(canonical(row.sources)));
  const codec = read('../enwiki9/tools/monte_carlo_strategy_search.py');
  assert.equal(row.runtime.codec_source_sha256, digest(codec));
  assert.equal(row.decoder_source_bytes, codec.length);
  assert.equal(row.complete_score_bytes, null);
  const result = spawnSync('python3', ['-I', '-B', fileURLToPath(new URL('bridge.py', import.meta.url)),
    'schedule'], { input: JSON.stringify({ seed, samples: 32 }), encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  const recipes = JSON.parse(result.stdout).result;
  assert.equal(digest(canonical(recipes)), scheduleDigest);
  assert.equal(row.schedule_sha256, scheduleDigest);
  assert.equal(new Set(recipes.map(canonical)).size, 35);
  assert.equal(row.trials, 35);
  assert.equal(row.archives.length, 35);
  assert.equal(row.calls, calls);
  assert.equal(row.unique, unique);
  assert.equal(row.hits, calls - unique);
  assert.equal(row.reuse, row.hits / calls);
  assert.equal(Object.keys(row.encodes_by_key).length, unique);
  for (const [key, count] of Object.entries(row.encodes_by_key)) {
    assert.match(key, hash);
    assert.equal(count, 1);
  }
  let requests = 0;
  for (const [i, recipe] of recipes.entries()) {
    const trial = row.archives[i];
    assert.equal(trial.trial, i);
    assert.match(trial.archive_sha256, hash);
    const blocks = Math.ceil(bytes / recipe.block_size);
    requests += blocks * recipe.candidates.length;
    assert.equal(trial.stats.blocks, blocks);
    assert.equal(trial.choices.length, blocks);
    const counts = {};
    let indexBytes = 0;
    for (const idx of trial.choices) {
      assert(Number.isInteger(idx) && idx >= 0 && idx < recipe.candidates.length);
      const arm = recipe.candidates[idx];
      assert(row.transforms.includes(arm.transform));
      const transform = arm.transform === 'tokens' ? 'tok' + arm.token_count : arm.transform;
      const label = transform + ':' + arm.backend.kind + arm.backend.level;
      counts[label] = (counts[label] || 0) + 1;
      indexBytes += uvar(idx).length;
    }
    assert.deepEqual(counts, trial.stats.choice_counts);
    const specSize = Buffer.byteLength(canonical(recipe));
    const header = 4 + uvar(bytes).length + uvar(specSize).length + specSize;
    assert.equal(trial.stats.recipe_header_bytes, header);
    const parts = trial.stats.choice_payload_bytes;
    assert.deepEqual(Object.keys(parts).sort(), Object.keys(counts).sort());
    const payload = Object.values(parts).reduce((sum, n) => sum + n, 0);
    // The receipt records payload totals by arm. Individual length varints
    // are checked byte-for-byte during the run and can only be bounded here.
    const varints = trial.archive_bytes - header - payload - indexBytes;
    assert(varints >= blocks && varints <= blocks * uvar(payload).length);
  }
  assert.equal(requests, calls);
  const best = row.archives.reduce((a, b) => a.archive_bytes <= b.archive_bytes ? a : b);
  assert.deepEqual(row.best, best);
  assert.deepEqual(row.best_recipe, recipes[best.trial]);
  for (const leg of [row.reference, row.memo]) {
    assert(leg.wall_s > 0 && leg.wall_s <= 1200 && leg.cpu_s > 0);
    assert(leg.rss_upper_bytes > 0 && leg.rss_upper_bytes <= 2 ** 31);
  }
  assert.equal(row.wall_speedup, row.reference.wall_s / row.memo.wall_s);
  assert.equal(row.cpu_speedup, row.reference.cpu_s / row.memo.cpu_s);
  assert(row.wall_speedup > 1 && row.cpu_speedup > 1);
  assert.deepEqual(row.stretch, { wall_3x: row.wall_speedup >= 3, reuse_70pct: row.reuse >= 0.7 });
  assert(row.pass && row.exact_wire_and_decode && Object.values(row.checks).every(Boolean));
  console.log(name, 'receipt consistent', row.trials, 'recipes', unique, 'distinct encodes');
  return row.freeze;
}

const names = process.argv.slice(2);
assert(names.length > 0, 'pass C0 and/or H1');
assert.equal(new Set(names.map(verify)).size, 1);
