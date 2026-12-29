import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { closeSync, mkdtempSync, openSync, readFileSync, readSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { canonical, compose, digest, loadCells, plan } from './search.mjs';

const root = fileURLToPath(new URL('.', import.meta.url));
const slices = new Map([
  ['C0', { file: 10000000, start: 0, bytes: 3000000, seed: 923, calls: 288, unique: 123 }],
  ['H1', { file: 100000000, start: 16777216, bytes: 5000000, seed: 20261229, calls: 406, unique: 178 }],
]);

function readSlice({ file, bytes, start }) {
  const data = Buffer.alloc(bytes);
  const fd = openSync(join(root, '../enwiki9/data/enwik9_' + file + '.bin'), 'r');
  try {
    assert.equal(readSync(fd, data, 0, bytes, start), bytes);
    return data;
  } finally {
    closeSync(fd);
  }
}

function measure(cwd, name, work) {
  const t0 = performance.now();
  const c0 = process.cpuUsage();
  let cpu = 0;
  let peak = 0;
  let runtime;
  let decoder;
  function worker(action, request) {
    const timeout = Math.ceil(1200000 - (performance.now() - t0));
    assert(timeout > 0, 'leg exhausted budget');
    const child = spawnSync('python3', ['-I', '-B', join(root, 'bridge.py'), action], {
      cwd, input: JSON.stringify(request), encoding: 'utf8', timeout, maxBuffer: 8 << 20,
    });
    if (child.error) throw child.error;
    assert.equal(child.status, 0, child.stderr || child.signal);
    const result = JSON.parse(child.stdout);
    if (runtime) assert.deepEqual(runtime, result.runtime);
    runtime = result.runtime;
    decoder = result.decoder_source_bytes;
    cpu += result.cpu_ns;
    peak = Math.max(peak, result.rss_bytes);
    return result.result;
  }
  const details = work(worker, () => runtime);
  const usage = process.cpuUsage(c0);
  const metrics = {
    cpu_s: cpu / 1e9 + (usage.user + usage.system) / 1e6,
    wall_s: (performance.now() - t0) / 1000,
    rss_upper_bytes: peak + process.resourceUsage().maxRSS * 1024,
  };
  assert(metrics.wall_s <= 1200, 'leg exhausted budget');
  console.error(name, JSON.stringify(metrics));
  return { ...details, runtime, decoder_source_bytes: decoder, metrics };
}

function compare(cwd, data, schedule, fixture) {
  writeFileSync(join(cwd, 'slice.bin'), data);
  const reference = measure(cwd, 'reference', worker => {
    const recipes = fixture ?? worker('schedule', schedule);
    const stats = worker('reference', recipes);
    return { recipes, stats };
  });
  const memo = measure(cwd, 'memo', (worker, runtime) => {
    const generated = worker('schedule', schedule);
    const recipes = fixture ?? generated;
    const { jobs, trials, calls } = plan(data, { mode: 'independent_block', recipes }, runtime());
    const rows = worker('cells', jobs);
    const cells = loadCells(jobs, rows, readFileSync(join(cwd, 'cells.bin')));
    const archives = trials.map((trial, i) => {
      const { wire, ...result } = compose(data.length, trial, cells);
      writeFileSync(join(cwd, 'memo-' + i), wire);
      return result;
    });
    assert.equal(worker('verify', trials.length), trials.length);
    return { recipes, calls, archives, trace: rows.map((r, i) => ({ ...jobs[i], ...r })) };
  });
  assert.deepEqual(reference.runtime, memo.runtime);
  assert.deepEqual(reference.recipes, memo.recipes);
  assert.equal(reference.decoder_source_bytes, memo.decoder_source_bytes);
  const archives = memo.archives.map((trial, i) => {
    const bytes = readFileSync(join(cwd, 'memo-' + i));
    const oracle = readFileSync(join(cwd, 'ref-' + i));
    assert(bytes.equals(oracle), 'wire mismatch in recipe ' + i);
    assert.deepEqual(trial.stats, reference.stats[i]);
    return { trial: i, ...trial, archive_sha256: digest(bytes) };
  });
  const best = archives.reduce((a, b) => b.archive_bytes < a.archive_bytes ? b : a);
  const hits = memo.calls - memo.trace.length;
  return {
    raw_bytes: data.length, raw_sha256: digest(data), runtime: memo.runtime,
    schedule_sha256: digest(canonical(memo.recipes)), decoder_source_bytes: memo.decoder_source_bytes,
    complete_score_bytes: null, exact_wire_and_decode: true, trials: archives.length,
    calls: memo.calls, unique: memo.trace.length, hits, reuse: memo.calls ? hits / memo.calls : 0,
    reference: reference.metrics, memo: memo.metrics,
    wall_speedup: reference.metrics.wall_s / memo.metrics.wall_s,
    cpu_speedup: reference.metrics.cpu_s / memo.metrics.cpu_s,
    best, best_recipe: memo.recipes[best.trial], archives, trace: memo.trace,
  };
}

export function benchmark(data, schedule, fixture) {
  const dir = mkdtempSync(join(tmpdir(), 'enwik9-e1-'));
  try {
    return compare(dir, data, schedule, fixture);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

export function gates(row, slice) {
  return {
    exact: row.exact_wire_and_decode && row.trials === 35,
    all_reuse: row.calls === slice.calls && row.unique === slice.unique,
    less_wall: row.wall_speedup > 1, less_cpu: row.cpu_speedup > 1,
    memory: Math.max(row.reference.rss_upper_bytes, row.memo.rss_upper_bytes) <= 2 ** 31,
  };
}

function main(name) {
  const slice = slices.get(name);
  assert(slice, 'expected C0 or H1');
  const sources = Object.fromEntries(['PLAN.md', 'E1b.md', 'search.test.mjs', 'bridge.py', 'search.mjs', 'run.mjs'].map(
    file => [file, digest(readFileSync(join(root, file)))]));
  if (name === 'H1') {
    const passed = JSON.parse(readFileSync(join(root, 'C0.json'), 'utf8'));
    assert.equal(passed.name, 'C0');
    assert.deepEqual(passed.sources, sources);
    assert(Object.values(gates(passed, slices.get('C0'))).every(Boolean));
    assert.equal(process.env.ENWIK9_H1_FREEZE, digest(canonical(sources)),
      'independent review requires the frozen source digest');
  }
  const input = readSlice(slice);
  if (name === 'C0') assert.equal(digest(input),
    '72953fccfeb78e55251024bd6ffbe269d1d8d730ce2e4fb028117a3613c45aac');
  const row = benchmark(input, { seed: slice.seed, samples: 32 });
  const encodes = {};
  for (const { key } of row.trace) encodes[key] = (encodes[key] ?? 0) + 1;
  assert.equal(Object.keys(encodes).length, row.unique);
  const checks = gates(row, slice);
  const result = {
    protocol: "E1b", name, slice, sources, freeze: digest(canonical(sources)), node: process.version,
    checks, pass: Object.values(checks).every(Boolean),
    stretch: { wall_3x: row.wall_speedup >= 3, reuse_70pct: row.reuse >= 0.70 },
    transforms: ['raw', 'tokens', 'field_demux'], encodes_by_key: encodes,
    ...row, trace_sha256: digest(canonical(row.trace)),
  };
  // Keep held-out per-arm timing and payload labels out of future training.
  delete result.trace;
  console.log(JSON.stringify(result, null, 2));
  if (!result.pass) process.exitCode = 1;
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) main(process.argv[2]);
