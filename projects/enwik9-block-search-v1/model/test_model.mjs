import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';

import {
  ALL_FEATURE_NAMES,
  compileFeaturesBinary,
  extractFeaturesBatchFromSlices,
  extractFeaturesFromBuffer,
  featureSchemaIdentity,
  sha256Buffer,
} from './features.mjs';
import {
  assertIndependentBlockMode,
  auditCount,
  candidateKey,
  conformalQuantile,
  deserializeCostModel,
  deterministicAuditDraw,
  evaluatePrunedVsExhaustive,
  fitCostModel,
  minConformalCalSamples,
  predictArmForBlock,
  runPrunedBlockSearch,
  serializeCostModel,
  shouldPruneArm,
} from './cost_model.mjs';

// Deterministic PRNG (Mulberry32) for synthetic tests — ZERO corpus access.
function makeRng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makeSyntheticBlock(kind, length, seed) {
  const rng = makeRng(seed);
  const out = Buffer.allocUnsafe(length);
  if (kind === 'zeros') {
    out.fill(0);
    return out;
  }
  if (kind === 'random') {
    for (let i = 0; i < length; i++) out[i] = Math.floor(rng() * 256);
    return out;
  }
  if (kind === 'wiki_xml') {
    const snippets = [
      '<page><title>Article_Title</title><revision><text xml:space="preserve">',
      '{{cite web|url=http://example.org/wiki|title=Reference}} [[Category:Science]] ',
      'The &quot;system&quot; links [[Mathematics]] and [[Physics]] in 2026.\n',
      '</text></revision></page>\n',
    ];
    let pos = 0;
    while (pos < length) {
      const s = snippets[Math.floor(rng() * snippets.length)];
      const n = Math.min(s.length, length - pos);
      out.write(s.slice(0, n), pos, 'utf8');
      pos += n;
    }
    return out;
  }
  // Mixed prose with controlled repetition
  const vocab = ['compression ', 'entropy ', 'context ', 'block ', 'adaptive ', 'dictionary ', 'search ', 'model '];
  let pos = 0;
  while (pos < length) {
    const w = vocab[Math.floor(rng() * vocab.length)];
    const n = Math.min(w.length, length - pos);
    out.write(w.slice(0, n), pos, 'utf8');
    pos += n;
  }
  return out;
}

const compiled = compileFeaturesBinary();

test('C11 features.c compiles cleanly and separates synthetic regimes deterministically', () => {
  const zeros = extractFeaturesFromBuffer(makeSyntheticBlock('zeros', 8192, 1), { binPath: compiled.binPath });
  const rand = extractFeaturesFromBuffer(makeSyntheticBlock('random', 8192, 2), { binPath: compiled.binPath });
  const xml = extractFeaturesFromBuffer(makeSyntheticBlock('wiki_xml', 16384, 3), { binPath: compiled.binPath });
  const xmlRepeat = extractFeaturesFromBuffer(makeSyntheticBlock('wiki_xml', 16384, 3), { binPath: compiled.binPath });

  assert.equal(zeros.h1_bpb, 0);
  assert.equal(zeros.h2_bpb, 0);
  assert.equal(zeros.zero_byte_ratio, 1);
  assert.equal(zeros.run_len_ratio, 1);

  assert.ok(rand.h1_bpb > 7.8, `expected near-8 entropy for random, got ${rand.h1_bpb}`);
  assert.ok(rand.repeat_4b_64k < 0.01, `random data should have negligible 4B repeats, got ${rand.repeat_4b_64k}`);

  assert.ok(xml.markup_delim_ratio > 0.1, `expected high markup ratio, got ${xml.markup_delim_ratio}`);
  assert.ok(xml.xml_wiki_token_per_kb > 10, `expected wiki tokens, got ${xml.xml_wiki_token_per_kb}`);
  assert.ok(xml.repeat_4b_4k > 0.5, `expected strong local repeats in xml, got ${xml.repeat_4b_4k}`);
  assert.ok(xml.probe_zlib1_bpb < rand.probe_zlib1_bpb * 0.25);

  for (const name of ALL_FEATURE_NAMES) {
    assert.equal(xml[name], xmlRepeat[name], `feature ${name} must be deterministic`);
  }

  // Batch slice extraction matches single-buffer extraction exactly
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'enwik9-feat-test-'));
  try {
    const bufA = makeSyntheticBlock('wiki_xml', 4096, 10);
    const bufB = makeSyntheticBlock('prose', 5123, 11); // partial/odd length tail
    const concatPath = path.join(tmpDir, 'synthetic.bin');
    fs.writeFileSync(concatPath, Buffer.concat([bufA, bufB]));

    const singleA = extractFeaturesFromBuffer(bufA, { binPath: compiled.binPath });
    const singleB = extractFeaturesFromBuffer(bufB, { binPath: compiled.binPath });
    const batch = extractFeaturesBatchFromSlices(
      [
        { path: concatPath, offset: 0, length: bufA.length },
        { path: concatPath, offset: bufA.length, length: bufB.length },
      ],
      { binPath: compiled.binPath },
    );
    assert.equal(batch.length, 2);
    assert.equal(batch[0].block_sha256, singleA.block_sha256);
    assert.equal(batch[1].block_sha256, singleB.block_sha256);
    // Batch overhead must charge amortized C11 wall + Node read/hash/probe wall (never drop IPC/spawn)
    assert.ok(batch[0].total_feature_wall_ns >= batch[0].batch_amortized_c11_wall_ns + batch[0].node_slice_wall_ns);
    assert.ok(batch[0].total_feature_cpu_ns >= batch[0].extract_cpu_ns + batch[0].node_slice_cpu_ns);
    for (const name of ALL_FEATURE_NAMES) {
      assert.equal(batch[0][name], singleA[name]);
      assert.equal(batch[1][name], singleB[name]);
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
});

test('fail-closed guards reject stateful_stream and non-conservative pruning sign bug', () => {
  assert.throws(
    () => assertIndependentBlockMode({ stream_mode: 'stateful_stream' }),
    /independent_block/,
  );
  assert.throws(
    () => assertIndependentBlockMode({ stream_mode: 'independent_block', independent_block_only: false }),
    /independent_block_only/,
  );

  // sign-bug regression test:
  // If best_exact = 100000 and lower_bytes = 99500, arm CAN STILL WIN -> MUST NOT prune!
  const predCanWin = { calibrated: true, lower_bytes: 99_500 };
  assert.equal(shouldPruneArm(predCanWin, 100_000, 0.0), false);
  assert.equal(shouldPruneArm(predCanWin, 100_000, 0.02), false);

  // If lower_bytes = 100500 > 100000: pruned at safetyMargin=0.0, NOT pruned at safetyMargin=0.01 (101000)
  const predMarginal = { calibrated: true, lower_bytes: 100_500 };
  assert.equal(shouldPruneArm(predMarginal, 100_000, 0.0), true);
  assert.equal(shouldPruneArm(predMarginal, 100_000, 0.01), false);

  // Negative safetyMargin is forbidden (prevents inverted sign bug)
  assert.throws(() => shouldPruneArm(predMarginal, 100_000, -0.01), /safetyMargin must be >= 0/);

  // Uncalibrated arm is NEVER pruned
  assert.equal(shouldPruneArm({ calibrated: false, lower_bytes: 999_999 }, 100_000, 0.0), false);

  // conformal rank > n boundary regression test:
  // At alpha = 0.02, rank = ceil((n + 1) * 0.98) > n whenever n < 49 -> MUST return null (uncalibrated)!
  assert.equal(minConformalCalSamples(0.02), 49);
  assert.equal(minConformalCalSamples(0.05), 19);
  assert.equal(conformalQuantile(Array.from({ length: 48 }, (_, i) => i), 0.02), null);
  assert.equal(conformalQuantile(Array.from({ length: 49 }, (_, i) => i), 0.02), 48);
  assert.equal(conformalQuantile(Array.from({ length: 18 }, (_, i) => i), 0.05), null);
  assert.equal(conformalQuantile(Array.from({ length: 19 }, (_, i) => i), 0.05), 18);
});

test('end-to-end Ridge + one-sided split-conformal LCB pruning & exact ceil(10%) audit on E1b-aligned arms', () => {
  // E1b-aligned arm pool (wordmap excluded until lossless wordmap_v2 in E3)
  const candidates = [
    { transform: 'raw', backend: { kind: 'zlib', level: 9 }, token_count: 0, word_count: 0, min_word: 5 },
    { transform: 'raw', backend: { kind: 'lzma', level: 99 }, token_count: 0, word_count: 0, min_word: 5 },
    { transform: 'tokens', backend: { kind: 'lzma', level: 99 }, token_count: 64, word_count: 0, min_word: 5 },
    { transform: 'field_demux', backend: { kind: 'lzma', level: 99 }, token_count: 0, word_count: 0, min_word: 5 },
    { transform: 'tokens', backend: { kind: 'bz2', level: 9 }, token_count: 32, word_count: 0, min_word: 5 },
    { transform: 'raw', backend: { kind: 'bz2', level: 9 }, token_count: 0, word_count: 0, min_word: 5 },
  ];

  // Generate 70 disjoint synthetic blocks (30 train, 20 cal, 20 blind holdout)
  // At alpha = 0.05, n_cal = 20 >= 19 satisfies finite-sample rank <= n.
  const rng = makeRng(20261229);
  const featuresByBlock = new Map();

  function buildSplit(count, startSeed) {
    const rows = [];
    for (let i = 0; i < count; i++) {
      const r = rng();
      const kind = r < 0.45 ? 'wiki_xml' : r < 0.8 ? 'prose' : 'random';
      const len = i % 7 === 0 ? 6144 : 8192; // include partial-tail lengths
      const buf = makeSyntheticBlock(kind, len, startSeed + i * 17);
      const feat = extractFeaturesFromBuffer(buf, { binPath: compiled.binPath });
      featuresByBlock.set(feat.block_sha256, feat);

      for (const cand of candidates) {
        const key = candidateKey(cand);
        const noise = (rng() - 0.5) * 0.04; // +/- 0.02 bpb noise
        let bpb;
        let wallNs;
        if (key === 'raw:zlib9') {
          bpb = Math.max(0.05, feat.probe_zlib1_bpb * 0.96 + 0.35 + noise);
          wallNs = 2_000_000;
        } else if (key === 'raw:lzma99') {
          bpb = Math.max(0.05, feat.probe_zlib1_bpb * 0.72 + 0.12 - 0.20 * feat.repeat_4b_64k + noise);
          wallNs = 25_000_000;
        } else if (key === 'tok64:lzma99') {
          bpb = Math.max(0.05, feat.probe_zlib1_bpb * 0.70 - 0.45 * feat.markup_delim_ratio + 0.08 + noise);
          wallNs = 30_000_000;
        } else if (key === 'field_demux:lzma99') {
          bpb = Math.max(0.05, feat.probe_zlib1_bpb * 0.75 + 0.28 - 0.10 * feat.markup_delim_ratio + noise);
          wallNs = 28_000_000;
        } else if (key === 'tok32:bz29') {
          bpb = Math.max(0.05, feat.probe_zlib1_bpb * 0.78 + 0.22 - 0.12 * feat.markup_delim_ratio + noise);
          wallNs = 18_000_000;
        } else {
          bpb = Math.max(0.05, feat.probe_zlib1_bpb * 0.85 + 0.30 + noise);
          wallNs = 15_000_000;
        }
        rows.push({
          block_sha256: feat.block_sha256,
          offset: i * 8192,
          block_bytes: feat.block_bytes,
          candidate: cand,
          payload_bytes: Math.round((bpb * feat.block_bytes) / 8),
          wall_ns: wallNs,
          cpu_ns: wallNs,
        });
      }
    }
    return rows;
  }

  const trainRows = buildSplit(30, 1000);
  const calRows = buildSplit(20, 5000);
  const blindRows = buildSplit(20, 9000);

  // Leakage guards: overlapping train/cal and duplicate rows must fail closed
  assert.throws(
    () => fitCostModel({ trainRows, calRows: [trainRows[0]], featuresByBlock }),
    /leakage violation/,
  );
  assert.throws(
    () => fitCostModel({ trainRows: [trainRows[0], trainRows[0]], calRows, featuresByBlock }),
    /duplicate train row/,
  );

  // Boundary check: at alpha = 0.02 with only 20 cal blocks (< 49), EVERY arm MUST stay uncalibrated!
  const underSampledModel = fitCostModel({
    trainRows,
    calRows,
    featuresByBlock,
    config: { alpha: 0.02, safetyMargin: 0.0, auditRate: 0.10 },
  });
  for (const cand of candidates) {
    const key = candidateKey(cand);
    assert.equal(underSampledModel.arms[key].calibrated, false, `${key} must be uncalibrated when n_cal=20 < 49`);
  }

  // At alpha = 0.05, n_cal = 20 >= 19 satisfies finite-sample rank = ceil(21 * 0.95) = 20 <= 20
  const model = fitCostModel({
    trainRows,
    calRows,
    featuresByBlock,
    config: {
      alpha: 0.05,
      safetyMargin: 0.0,
      lambda: 1.0,
      auditRate: 0.10,
      auditSeed: 'synthetic-audit-seed-42',
    },
  });

  // Model JSON roundtrip + digest verification
  const serialized = serializeCostModel(model);
  const reloaded = deserializeCostModel(serialized);
  assert.equal(reloaded.model_sha256, model.model_sha256);
  assert.equal(reloaded.feature_schema.feature_schema_sha256, featureSchemaIdentity({ includeProbe: true }).feature_schema_sha256);

  // Tampering breaks digest verification
  const tampered = serialized.replace('"safetyMargin": 0', '"safetyMargin": 0.5');
  assert.throws(() => deserializeCostModel(tampered), /digest mismatch/);

  // Holdout leakage guard: passing train or cal rows into evaluatePrunedVsExhaustive must throw!
  assert.throws(
    () => evaluatePrunedVsExhaustive({ model: reloaded, evalRows: calRows, featuresByBlock, candidates }),
    /holdout leakage violation/,
  );

  // Unseen candidate fails closed (never pruned)
  const unseenCand = { transform: 'raw', backend: { kind: 'zlib', level: 6 }, token_count: 0, word_count: 0, min_word: 5 };
  const sampleFeat = featuresByBlock.get(blindRows[0].block_sha256);
  const unseenPred = predictArmForBlock(reloaded, sampleFeat, unseenCand);
  assert.equal(unseenPred.calibrated, false);
  assert.equal(unseenPred.lower_bytes, 0);

  // Deterministic audit draw stability
  const d1 = deterministicAuditDraw('seed', 'abc', 'raw:lzma99');
  const d2 = deterministicAuditDraw('seed', 'abc', 'raw:lzma99');
  assert.equal(d1, d2);
  assert.ok(d1 >= 0 && d1 < 1);

  // Blind evaluation against M1 exact-memoized exhaustive baseline
  const report = evaluatePrunedVsExhaustive({
    model: reloaded,
    evalRows: blindRows,
    featuresByBlock,
    candidates,
  });

  assert.equal(report.accounting_scope, 'payload_sum_only_excludes_mcs1_framing');
  assert.equal(report.timing_basis, 'offline_trace_sum_estimate');
  assert.equal(report.blocks, 20);
  assert.ok(report.pruned_skipped > 0, `expected pruning to skip dominated arms, got ${report.pruned_skipped}`);
  // Exact ceil(10%) audit count invariant!
  assert.equal(
    report.audited_count,
    auditCount(report.pruned_skipped, 0.10),
    `audited_count must equal ceil(10% of pruned_skipped): got ${report.audited_count} vs ceil(${report.pruned_skipped} * 0.10)`,
  );
  assert.ok(report.eval_reduction_ratio > 1.5, `expected meaningful eval reduction, got ${report.eval_reduction_ratio}`);
  assert.ok(report.winner_recall >= 0.95, `expected >=95% exact winner recall, got ${report.winner_recall}`);
  assert.ok(report.payload_optimal_recall >= report.winner_recall);
  assert.ok(report.payload_regret_pct <= 0.5, `expected tiny regret, got ${report.payload_regret_pct}%`);
  assert.ok(
    report.calibration_diagnostics.empirical_one_sided_lower_coverage >= 0.85,
    `expected calibrated lower coverage, got ${report.calibration_diagnostics.empirical_one_sided_lower_coverage}`,
  );
  assert.ok(report.estimated_net_wall_speedup > 1.5, `expected net wall speedup >1.5x, got ${report.estimated_net_wall_speedup}`);

  // Confirm deterministic replay of blind report
  const report2 = evaluatePrunedVsExhaustive({
    model: reloaded,
    evalRows: blindRows,
    featuresByBlock,
    candidates,
  });
  assert.equal(report2.pruned_payload_bytes, report.pruned_payload_bytes);
  assert.equal(report2.pruned_evals, report.pruned_evals);
  assert.equal(report2.audited_count, report.audited_count);

  // Verify runPrunedBlockSearch respects exact MCS1 tie-breaking (payload_bytes, arm_idx)
  const tieBlock = runPrunedBlockSearch({
    model: reloaded,
    featureRecord: sampleFeat,
    candidates: [candidates[0], candidates[1]],
    overrideConfig: { minEvalArms: 2 },
    evaluateCandidate: () => ({ payload_bytes: 1000, wall_ns: 100, cpu_ns: 100 }),
  });
  assert.equal(tieBlock.winner_arm_idx, 0, 'exact payload tie must pick smaller arm_idx');

  // regression test: audited arm compares against FINAL non-pruned winner, NOT interim best!
  // Construct 3 arms on one synthetic block:
  //   arm 0 (predicted best, calibrated): runs 1st -> interim best = 100,000
  //   arm 1 (predicted worst, calibrated, lower_bytes > 100,000): pruned against interim 100,000, audited at 99,500
  //   arm 2 (unseen/uncalibrated -> ALWAYS runs after arm 1): achieves FINAL best = 98,000!
  // Because final winner is 98,000 < 99,500, audited arm 1 MUST have audit_missed_win=false and audit_regret_bytes=0!
  const syntheticFinalModel = {
    schema: 'enwik9.cost-model.v1',
    stream_mode: 'independent_block',
    independent_block_only: true,
    feature_names: ['h1_bpb'],
    config: { alpha: 0.05, safetyMargin: 0.0, minEvalArms: 1, auditRate: 1.0, auditSeed: 'final-vs-interim' },
    standardizer: { mean: [0], std: [1] },
    arms: {
      'raw:zlib9': {
        calibrated: true,
        bpb_model: { intercept: 1.0, weights: [0] },
        wall_ns_per_byte_log_model: { intercept: 0, weights: [0] },
        scale_bpb: 0.01,
        q_lower: 0.0,
        q_two_sided: 0.0,
      },
      'raw:bz29': {
        calibrated: true,
        bpb_model: { intercept: 2.0, weights: [0] }, // pred = 200,000, lower = 200,000 > interim 100,000 -> pruned!
        wall_ns_per_byte_log_model: { intercept: 0, weights: [0] },
        scale_bpb: 0.01,
        q_lower: 0.0,
        q_two_sided: 0.0,
      },
      // 'raw:lzma99' omitted -> uncalibrated -> pred_bytes = block_bytes (800,000) so ranked LAST, lower_bytes = 0 so ALWAYS evaluated!
    },
  };
  const fakeFeat = { block_sha256: sha256Buffer(Buffer.from('final-vs-interim-block')), block_bytes: 800_000, h1_bpb: 4.0 };
  const threeCands = [
    { transform: 'raw', backend: { kind: 'zlib', level: 9 }, token_count: 0, word_count: 0, min_word: 5 },
    { transform: 'raw', backend: { kind: 'bz2', level: 9 }, token_count: 0, word_count: 0, min_word: 5 },
    { transform: 'raw', backend: { kind: 'lzma', level: 99 }, token_count: 0, word_count: 0, min_word: 5 },
  ];
  const fakePayloads = { 'raw:zlib9': 100_000, 'raw:bz29': 99_500, 'raw:lzma99': 98_000 };
  const interimCheck = runPrunedBlockSearch({
    model: syntheticFinalModel,
    featureRecord: fakeFeat,
    candidates: threeCands,
    evaluateCandidate: (c) => ({ payload_bytes: fakePayloads[candidateKey(c)], wall_ns: 10, cpu_ns: 10 }),
  });
  assert.equal(interimCheck.winner_payload_bytes, 98_000);
  assert.equal(interimCheck.winner_arm_idx, 2);
  assert.equal(interimCheck.audited.length, 1);
  assert.equal(interimCheck.audited[0].candidate_key, 'raw:bz29');
  assert.equal(interimCheck.audited[0].pruned_against_best_bytes, 100_000);
  assert.equal(interimCheck.audited[0].audit_missed_win, false, 'must compare against final 98,000, not interim 100,000');
  assert.equal(interimCheck.audited[0].audit_regret_bytes, 0);

  // tie-index recall regression test:
  // If arm 0 and arm 1 tie at 1000 bytes, and arm 0 was pruned so arm 1 wins, winner_matches MUST be 0 (wrong tie index)
  // while payload_optimal_matches is 1!
  const tieRecallModel = {
    schema: 'enwik9.cost-model.v1',
    stream_mode: 'independent_block',
    independent_block_only: true,
    feature_names: ['h1_bpb'],
    config: { alpha: 0.05, safetyMargin: 0.0, minEvalArms: 1, auditRate: 1.0, auditSeed: 'tie-recall' },
    standardizer: { mean: [0], std: [1] },
    train_block_sha256s: [],
    cal_block_sha256s: [],
    arms: {
      'raw:zlib9': {
        calibrated: true,
        bpb_model: { intercept: 4.0, weights: [0] }, // arm 0: lower=4000 > arm 1's 1000 -> pruned!
        wall_ns_per_byte_log_model: { intercept: 0, weights: [0] },
        scale_bpb: 0.01,
        q_lower: 0.0,
        q_two_sided: 0.0,
      },
      'raw:lzma99': {
        calibrated: true,
        bpb_model: { intercept: 1.0, weights: [0] }, // arm 1: runs first -> 1000 bytes
        wall_ns_per_byte_log_model: { intercept: 0, weights: [0] },
        scale_bpb: 0.01,
        q_lower: 0.0,
        q_two_sided: 0.0,
      },
    },
  };
  const tieFeat = { block_sha256: sha256Buffer(Buffer.from('tie-index-block')), block_bytes: 8_000, h1_bpb: 4.0 };
  const tieCands = [threeCands[0], threeCands[2]];
  const tieRows = [
    { block_sha256: tieFeat.block_sha256, offset: 0, block_bytes: 8_000, candidate: tieCands[0], payload_bytes: 1000, wall_ns: 10, cpu_ns: 10 },
    { block_sha256: tieFeat.block_sha256, offset: 0, block_bytes: 8_000, candidate: tieCands[1], payload_bytes: 1000, wall_ns: 10, cpu_ns: 10 },
  ];
  const tieReport = evaluatePrunedVsExhaustive({
    model: tieRecallModel,
    evalRows: tieRows,
    featuresByBlock: new Map([[tieFeat.block_sha256, tieFeat]]),
    candidates: tieCands,
  });
  assert.equal(tieReport.winner_matches, 0, 'wrong tie-break arm_idx must NOT count as exact winner match');
  assert.equal(tieReport.payload_optimal_matches, 1, 'same payload bytes still counts as payload_optimal_matches');
  assert.equal(tieReport.audit_diagnostics.missed_wins, 1, 'audited arm 0 beat arm 1 on MCS1 tie-break');
});
