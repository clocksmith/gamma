import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { benchmark } from './run.mjs';
import { binding, comparePortfolios, livePortfolio } from './model/live.mjs';
import { extractFeaturesBatchFromSlices } from './model/features.mjs';
import {
  auditCount, candidateKey, evaluatePrunedVsExhaustive, fitCostModel, runPrunedBlockSearch,
} from './model/cost_model.mjs';

// Exercise real codec labels and native feature extraction without opening
// any corpus. These test rows confer no evidence of out-of-sample speedup.
test('MCS1 measurements feed the native features and a disjoint calibration', t => {
  const blockSize = 1024;
  const blocks = Array.from({ length: 128 }, (_, i) => {
    const text = '<id>' + i + '</id>\n[[link' + (i % 13) + ']] {{field|' + 'book '.repeat(i % 7) + '}}\n';
    return Buffer.from(text.repeat(60).slice(0, blockSize));
  });
  const data = Buffer.concat(blocks);
  const candidates = [['zlib', 6], ['zlib', 9], ['bz2', 9]].map(([kind, level]) =>
    ({ backend: { kind, level }, transform: 'raw', token_count: 0, word_count: 0, min_word: 5 }));
  const row = benchmark(data, { seed: 923, samples: 0 }, [{ block_size: blockSize, candidates }]);
  assert.equal(row.unique, blocks.length * candidates.length);
  assert.equal(row.exact_wire_and_decode, true);
  const dir = mkdtempSync(join(tmpdir(), 'e1-fixture-'));
  try {
    const path = join(dir, 'synthetic.bin');
    writeFileSync(path, data);
    assert.throws(() => candidateKey({ ...candidates[0], history: true }), /outside/);
    assert.throws(() => candidateKey({ ...candidates[0], transform: 'wordmap' }), /outside/);
    assert.throws(() => extractFeaturesBatchFromSlices([{
      path, offset: 0, length: blockSize, block_sha256: '0'.repeat(64),
    }]), /digest mismatch/);
    const features = extractFeaturesBatchFromSlices(blocks.map((_, i) =>
      ({ path, offset: i * blockSize, length: blockSize })));
    const featuresByBlock = new Map(features.map(f => [f.block_sha256, f]));
    assert.equal(featuresByBlock.size, 128);
    assert(features[0].batch_c11_cpu_ns > 0 && features[0].batch_c11_rss_bytes > 0);
    for (const cell of row.trace) {
      assert.equal(featuresByBlock.get(cell.block_sha256).offset, cell.offset);
      assert(cell.cpu_ns > 0 && cell.wall_ns > 0);
    }
    const rows = (start, end) => row.trace.filter(r =>
      r.offset >= start * blockSize && r.offset < end * blockSize);
    const recipe = { block_size: blockSize, candidates };
    const model = fitCostModel({
      portfolioBinding: binding(row.runtime, recipe),
      trainRows: rows(0, 60), calRows: rows(60, 112), featuresByBlock,
    });
    assert(Object.values(model.arms).every(a => a.calibrated));
    const evalRows = rows(112, 128);
    const report = evaluatePrunedVsExhaustive({ model, evalRows, featuresByBlock, candidates });
    assert.throws(() => evaluatePrunedVsExhaustive({
      model, evalRows: rows(0, 1), featuresByBlock, candidates, overrideConfig: { allowSeenBlocks: true },
    }), /leakage/);
    assert.equal(report.blocks, 16);
    assert.equal(report.exhaustive_evals, 48);
    assert.equal(report.audited_count, Math.ceil(report.pruned_skipped / 10));
    const held = data.subarray(112 * blockSize);
    const policy = JSON.stringify(model);
    const screened = livePortfolio(held, recipe, policy);
    const exhaustive = livePortfolio(held, recipe);
    assert.deepEqual(exhaustive.choices, row.best.choices.slice(112));
    const comparison = comparePortfolios(exhaustive, screened);
    assert(comparison.skipped > 0, 'exercise actual pruning');
    assert.equal(comparison.audited, Math.ceil(comparison.skipped / 10));
    assert.equal(comparison.blocks, 16);
    assert.equal(comparison.skipped, report.pruned_skipped);
    assert.equal(comparison.audited, report.audited_count);
    assert.equal(auditCount(290, 0.1), 29);
    assert.equal(auditCount(291, 0.1), 30);
    t.diagnostic('Generated fixture only ' + JSON.stringify(comparison));
    assert.equal(comparison.winner_recall, report.winner_recall);
    assert(comparison.wall_speedup > 0 && comparison.cpu_speedup > 0);
    assert.throws(() => comparePortfolios(exhaustive, { ...screened, audited: [] }));
    assert.throws(() => livePortfolio(data.subarray(0, blockSize), recipe, policy), /overlaps/);
    assert.throws(() => livePortfolio(held, { ...recipe, block_size: 2048 }, policy), /drift/);
    // Force an exhaustive pass through the model to check tie handling
    // independently against the indices already verified on the wire.
    for (let i = 112; i < 128; i++) {
      const arms = rows(i, i + 1);
      const chosen = runPrunedBlockSearch({
        model, candidates, featureRecord: features[i],
        overrideConfig: { minEvalArms: candidates.length },
        evaluateCandidate: (_, idx) => arms[idx],
      });
      assert.equal(chosen.winner_arm_idx, row.best.choices[i]);
    }
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
