// Bounded E2 feasibility test on M2_TRAIN only. No H2 path or user offsets.
import assert from 'node:assert/strict';
import { closeSync, mkdtempSync, openSync, readFileSync, readSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { canonical, digest } from './search.mjs';
import { comparePortfolios, livePortfolio } from './model/live.mjs';
import { candidateKey, evaluatePrunedVsExhaustive, fitCostModel } from './model/cost_model.mjs';
import { compileFeaturesBinary, extractFeaturesBatchFromSlices } from './model/features.mjs';

const blockSize = 65536;
const splits = [
  { name: 'fit', start: 10485760, blocks: 96 },
  { name: 'calibrate', start: 22020096, blocks: 64 },
  { name: 'evaluate', start: 26214400, blocks: 32 },
];
const candidates = [
  ['raw', 'zlib', 6], ['raw', 'zlib', 9], ['raw', 'bz2', 9],
  ['raw', 'lzma', 6], ['raw', 'lzma', 99], ['tokens', 'lzma', 6],
  ['tokens', 'lzma', 99], ['field_demux', 'lzma', 99],
].map(([transform, kind, level]) => ({
  transform, backend: { kind, level }, token_count: transform === 'tokens' ? 64 : 0,
  word_count: 0, min_word: 5,
}));

function readDevelopment() {
  const fd = openSync(new URL('../enwiki9/data/enwik9_100000000.bin', import.meta.url), 'r');
  try {
    return splits.map(({ start, blocks }) => {
      const data = Buffer.alloc(blocks * blockSize);
      assert.equal(readSync(fd, data, 0, data.length, start), data.length);
      return data;
    });
  } finally {
    closeSync(fd);
  }
}

function summary(run) {
  const { trace, skipped, ...details } = run;
  const byArm = {};
  for (const cell of trace) {
    const key = candidateKey(cell.candidate);
    const counts = byArm[key] ??= { calls: 0, wall_ns: 0, cpu_ns: 0 };
    counts.calls++;
    counts.wall_ns += cell.wall_ns;
    counts.cpu_ns += cell.cpu_ns;
  }
  return { ...details, byArm, calls: trace.length, skipped: skipped.length,
    trace_sha256: digest(canonical(trace)), skipped_sha256: digest(canonical(skipped)) };
}

export function pilot(inputs, recipe) {
  const t0 = performance.now();
  assert.equal(inputs.length, 3);
  const featuresByBlock = new Map();
  const featureWorkers = [];
  const blockHashes = new Set();
  const segments = inputs.map(input => {
    const rows = [];
    assert.equal(input.length % recipe.block_size, 0);
    for (let offset = 0; offset < input.length; offset += recipe.block_size) {
      const hash = digest(input.subarray(offset, offset + recipe.block_size));
      assert(!blockHashes.has(hash), 'duplicate development block');
      blockHashes.add(hash);
      rows.push({ offset, length: recipe.block_size, block_sha256: hash });
    }
    return rows;
  });
  const directory = mkdtempSync(join(tmpdir(), 'e2-development-'));
  let build;
  function search(index, policy = null) {
    const budget = 1200000 - (performance.now() - t0);
    return livePortfolio(inputs[index], recipe, policy, { binPath: build.binPath, budget });
  }
  function features(index) {
    const path = join(directory, 'segment-' + index);
    writeFileSync(path, inputs[index]);
    const records = extractFeaturesBatchFromSlices(segments[index].map(s => ({ ...s, path })), { binPath: build.binPath });
    for (const f of records) featuresByBlock.set(f.block_sha256, f);
    featureWorkers.push({ cpu_ns: records[0].batch_c11_cpu_ns, rss_bytes: records[0].batch_c11_rss_bytes });
  }
  try {
    const buildStart = performance.now();
    build = compileFeaturesBinary({ outDir: directory });
    const buildWall = (performance.now() - buildStart) / 1000;
    const fit = search(0);
    console.error('fit labels', fit.trace.length, fit.wall_s);
    const cal = search(1);
    console.error('calibration labels', cal.trace.length, cal.wall_s);
    assert.equal(fit.binding, cal.binding);
    features(0);
    features(1);
    const model = fitCostModel({
      trainRows: fit.trace, calRows: cal.trace, featuresByBlock, portfolioBinding: fit.binding,
      config: { lambda: 1, alpha: 0.02, minEvalArms: 1, auditRate: 0.1, auditSeed: 'enwik9-m2-audit-v1' },
    });
    assert(Object.values(model.arms).every(a => a.calibrated));
    const policy = JSON.stringify(model);
    const trainingWall = (performance.now() - t0) / 1000;
    const screened = search(2, policy);
    const exact = search(2);
    const measured = comparePortfolios(exact, screened);
    features(2);
    const replay = evaluatePrunedVsExhaustive({
      model, featuresByBlock, candidates: recipe.candidates, evalRows: exact.trace,
    });
    assert.equal(replay.pruned_skipped, measured.skipped);
    assert.equal(replay.audited_count, measured.audited);
    assert.equal(replay.winner_matches, measured.blocks - measured.missed_blocks.length);
    assert.equal(replay.audit_diagnostics.missed_wins, measured.audit_misses);
    const wall = (performance.now() - t0) / 1000;
    const rss = Math.max(...[fit, cal, screened, exact].map(r => r.rss_upper_bytes),
      ...featureWorkers.map(w => w.rss_bytes + process.resourceUsage().maxRSS * 1024));
    const checks = {
      exact_indices: measured.missed_blocks.length === 0,
      archive: measured.archive_regret_pct <= 0.05,
      audit: measured.audited >= Math.ceil(measured.skipped / 10),
      wall: measured.wall_speedup >= 3, cpu: measured.cpu_speedup >= 3,
      budget: wall <= 1200 && rss <= 2 ** 31,
    };
    return {
      build_wall_s: buildWall, binary_sha256: build.binary_sha256,
      recipe, model_sha256: model.model_sha256, feature_schema: model.feature_schema,
      config: model.config, training_wall_s: trainingWall, total_wall_s: wall, rss_upper_bytes: rss,
      measured, checks, feasible: Object.values(checks).every(Boolean),
      fit: summary(fit), calibration: summary(cal), screened: summary(screened), exact: summary(exact),
      coverage: replay.calibration_diagnostics, shift: replay.feature_shift_vs_cal,
    };
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  assert.equal(process.argv.length, 3);
  assert.equal(process.argv[2], 'M2_TRAIN');
  const files = ['PLAN-E2.md', 'pilot.mjs', 'bridge.py', 'search.mjs', 'model/live.mjs',
    'model/features.c', 'model/features.mjs', 'model/cost_model.mjs'];
  const sources = Object.fromEntries(files.map(f => [f, digest(readFileSync(new URL(f, import.meta.url)))]));
  const result = pilot(readDevelopment(), { block_size: blockSize, candidates });
  console.log(JSON.stringify({
    phase: 'development-only', splits, sources, node: process.version,
    formal_calibration_opened: false, H2_opened: false, complete_score_bytes: null, ...result,
  }, null, 2));
  if (!result.feasible) process.exitCode = 2;
}
