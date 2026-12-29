// A single fixed portfolio. Evaluate only requested cells, in batches, so the
// decision to skip a candidate precedes access to its encoded size.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, unlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { canonical, digest, loadCells, plan, uvar } from '../search.mjs';
import {
  auditCount, candidateKey, compareText, deserializeCostModel, deterministicAuditDraw,
  predictArmForBlock, shouldPruneArm,
} from './cost_model.mjs';
import { extractFeaturesBatchFromSlices } from './features.mjs';

const bridge = fileURLToPath(new URL('../bridge.py', import.meta.url));

function wireForWinners(length, recipe, blocks, winners) {
  const body = Buffer.from(canonical(recipe));
  const parts = [Buffer.from('MCS1'), uvar(length), uvar(body.length), body];
  const choices = [];
  for (const block of blocks) {
    const { index, bytes } = winners.get(block[0]);
    parts.push(uvar(index), uvar(bytes.length), bytes);
    choices.push(index);
  }
  return { wire: Buffer.concat(parts), choices };
}

export const binding = (runtime, recipe) => digest(canonical({ runtime, recipe }));

function execute(dir, data, recipe, policy, binPath, budget) {
  const started = performance.now();
  const cpu = process.cpuUsage();
  const file = join(dir, 'slice.bin');
  writeFileSync(file, data);
  let runtime;
  let workerCpu = 0;
  let workerPeak = 0;
  function work(command, input) {
    const timeout = Math.ceil(budget - (performance.now() - started));
    assert(timeout > 0, 'portfolio budget exhausted');
    const result = spawnSync('python3', ['-I', '-B', bridge, command], {
      cwd: dir, encoding: 'utf8', input: JSON.stringify(input), timeout, maxBuffer: 8 << 20,
    });
    if (result.error) throw result.error;
    assert.equal(result.status, 0, result.stderr || result.signal);
    const response = JSON.parse(result.stdout);
    if (runtime) assert.deepEqual(response.runtime, runtime);
    runtime = response.runtime;
    workerCpu += response.cpu_ns;
    workerPeak = Math.max(workerPeak, response.rss_bytes);
    return response.result;
  }
  work('schedule', { seed: 923, samples: 0 });
  const { jobs, trials } = plan(data, { mode: 'independent_block', recipes: [recipe] }, runtime);
  const { blocks } = trials[0];
  const lookup = new Map(jobs.map(j => [j.key, j]));
  const unique = [...new Map(blocks.map(block => [block[0], block])).values()];
  const model = policy === null ? null : deserializeCostModel(policy);
  const candidates = recipe.candidates;
  assert.equal(new Set(candidates.map(candidateKey)).size, candidates.length);
  let features = [];
  if (model) {
    assert.equal(model.portfolio_binding, binding(runtime, recipe), 'codec or recipe drift');
    assert(Number.isSafeInteger(model.config.minEvalArms) && model.config.minEvalArms > 0);
    assert(model.config.auditRate >= 0.1 && model.config.auditRate <= 1);
    const seen = new Set([...model.train_block_sha256s, ...model.cal_block_sha256s]);
    const slices = unique.map(([key]) => {
      const { offset, block_bytes, block_sha256 } = lookup.get(key);
      assert(!seen.has(block_sha256), 'evaluation block overlaps training or calibration');
      return { offset, length: block_bytes, block_sha256, path: file };
    });
    features = extractFeaturesBatchFromSlices(slices, { binPath, includeProbe: model.config.includeProbe });
    workerCpu += features[0].batch_c11_cpu_ns;
    workerPeak = Math.max(workerPeak, features[0].batch_c11_rss_bytes);
  }

  const measured = new Map();
  const trace = [];
  function encode(keys) {
    if (!keys.length) return;
    const requests = keys.map(key => lookup.get(key));
    const results = work('cells', requests);
    const path = join(dir, 'cells.bin');
    const cells = loadCells(requests, results, readFileSync(path));
    unlinkSync(path);
    for (const [i, row] of results.entries()) {
      assert(!measured.has(row.key));
      measured.set(row.key, cells.get(row.key));
      trace.push({ ...requests[i], ...row });
    }
  }

  // Only the initial anchors have exact costs at pruning time. Keep all
  // arms with overlapping bounds, even when a later winner would prune more.
  const groups = unique.map((block, i) => block.map((key, index) => ({
    key, index, block: block[0],
    pred: model ? predictArmForBlock(model, features[i], candidates[index]) : null,
  })));
  const anchors = [];
  if (model) {
    for (const group of groups) {
      const order = [...group].sort((a, b) => a.pred.pred_bytes - b.pred.pred_bytes ||
        a.pred.pred_wall_ns - b.pred.pred_wall_ns || a.index - b.index);
      for (const arm of order.slice(0, Math.max(1, model.config.minEvalArms))) anchors.push(arm.key);
    }
    encode(anchors);
  }
  const remaining = [];
  const skipped = [];
  for (const group of groups) {
    const best = Math.min(...group.map(a => measured.get(a.key)?.length ?? Infinity));
    for (const arm of group) {
      if (measured.has(arm.key)) continue;
      if (model && shouldPruneArm(arm.pred, best, model.config.safetyMargin)) {
        const { block_sha256 } = lookup.get(arm.key);
        const draw = deterministicAuditDraw(model.config.auditSeed, block_sha256, arm.pred.candidate_key);
        skipped.push({ ...arm, draw });
      } else remaining.push(arm.key);
    }
  }
  encode(remaining);
  const winners = new Map();
  for (const group of groups) {
    for (const { block, index, key } of group) {
      const bytes = measured.get(key);
      if (bytes && (!winners.has(block) || bytes.length < winners.get(block).bytes.length))
        winners.set(block, { index, bytes });
    }
  }
  const { wire, choices } = wireForWinners(data.length, recipe, blocks, winners);
  // Freeze the output before the audit. Even a missed winner cannot change it.
  writeFileSync(join(dir, 'memo-0'), wire);
  const audit = skipped.sort((a, b) => a.draw - b.draw ||
    compareText(lookup.get(a.key).block_sha256, lookup.get(b.key).block_sha256) ||
    compareText(a.pred.candidate_key, b.pred.candidate_key))
    .slice(0, auditCount(skipped.length, model?.config.auditRate ?? 0));
  encode(audit.map(a => a.key));
  const misses = audit.filter(({ block, index, key }) => {
    const best = winners.get(block);
    const n = measured.get(key).length;
    return n < best.bytes.length || (n === best.bytes.length && index < best.index);
  });
  assert.equal(work('verify', 1), 1);
  assert.equal(trace.length, jobs.length - skipped.length + audit.length);
  assert(performance.now() - started <= budget, 'portfolio budget exhausted');
  const usage = process.cpuUsage(cpu);
  return {
    binding: binding(runtime, recipe), input_sha256: digest(data), choices, trace,
    model_sha256: model?.model_sha256 ?? null,
    archive_bytes: wire.length, archive_sha256: digest(wire), roundtrip_ok: true,
    skipped: skipped.map(a => a.key), audited: audit.map(a => a.key), audit_misses: misses.map(a => a.key),
    wall_s: (performance.now() - started) / 1000,
    cpu_s: (usage.user + usage.system) / 1e6 + workerCpu / 1e9,
    rss_upper_bytes: workerPeak + process.resourceUsage().maxRSS * 1024,
  };
}

// Synthetic integration and development only. Authorization to read corpus
// ranges belongs to the run protocol, so this module takes an in-memory buffer.
export function livePortfolio(data, recipe, policy = null, { binPath = null, budget = 1200000 } = {}) {
  assert(Buffer.isBuffer(data) && data.length > 0);
  const dir = mkdtempSync(join(tmpdir(), 'e2-portfolio-'));
  try {
    return execute(dir, data, recipe, policy, binPath, budget);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

// Score a sealed output only after both independent searches finish. The
// exhaustive result is never passed to the pruner.
export function comparePortfolios(exact, screened) {
  assert.equal(exact.model_sha256, null);
  assert(screened.model_sha256);
  assert.equal(exact.binding, screened.binding);
  assert.equal(exact.input_sha256, screened.input_sha256);
  assert(exact.roundtrip_ok && screened.roundtrip_ok);
  assert.equal(exact.choices.length, screened.choices.length);
  // E1b has fewer than 128 distinct candidates. Every index costs one byte.
  assert(screened.archive_bytes >= exact.archive_bytes);
  const truth = new Map(exact.trace.map(cell => [cell.key, cell.payload_sha256]));
  const skipped = new Set(screened.skipped);
  const audited = new Set(screened.audited);
  assert(audited.size >= Math.ceil(skipped.size / 10));
  for (const key of skipped) assert(truth.has(key));
  for (const key of audited) assert(skipped.has(key));
  const measured = new Set(screened.trace.map(cell => cell.key));
  assert.equal(measured.size, screened.trace.length);
  for (const cell of screened.trace) assert.equal(cell.payload_sha256, truth.get(cell.key));
  for (const key of truth.keys()) assert.equal(measured.has(key), !skipped.has(key) || audited.has(key));
  const missed = [];
  exact.choices.forEach((index, i) => {
    if (index !== screened.choices[i]) missed.push(i);
  });
  if (!missed.length) assert.equal(exact.archive_sha256, screened.archive_sha256);
  return {
    blocks: exact.choices.length, missed_blocks: missed,
    winner_recall: 1 - missed.length / exact.choices.length,
    skipped: skipped.size, audited: audited.size, audit_misses: screened.audit_misses.length,
    exhaustive_archive_bytes: exact.archive_bytes, screened_archive_bytes: screened.archive_bytes,
    archive_regret_pct: 100 * (screened.archive_bytes - exact.archive_bytes) / exact.archive_bytes,
    wall_speedup: exact.wall_s / screened.wall_s, cpu_speedup: exact.cpu_s / screened.cpu_s,
  };
}
