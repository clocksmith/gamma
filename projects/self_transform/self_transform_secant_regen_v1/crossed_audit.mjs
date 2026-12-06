import fs from 'node:fs';
import { spawnSync } from 'node:child_process';
import { performance } from 'node:perf_hooks';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { counter } from './observation.mjs';
import {
  freezeState,
  reconstruct,
  restoreState,
  serialize,
  sha256,
} from './operator.mjs';
import {
  evaluateRule,
  initializeAndCalibrate,
  mean,
  proposeSuccessor,
  sampleTasks,
} from './tasks.mjs';
import { signProbability } from './stats.mjs';

const here = new URL('.', import.meta.url);
const workerPath = fileURLToPath(new URL('./worker.mjs', here));
const protocol = JSON.parse(fs.readFileSync(new URL('./protocol.crossed-audit.json', here), 'utf8'));
const outputPath = process.argv[2];
if (!outputPath) {
  throw new Error('Usage: node projects/self_transform/self_transform_secant_regen_v1/crossed_audit.mjs <new-receipt-path>');
}

// Verify sealed cryptographic links to Stage 1 selection and Stage 2 confirmation receipts
const selectionRaw = fs.readFileSync(protocol.selectionReceiptPath, 'utf8');
assert.equal(sha256(selectionRaw), protocol.selectionReceiptSha256, 'Stage 1 selection receipt SHA-256 mismatch');
const selectionReceipt = JSON.parse(selectionRaw);
assert.equal(selectionReceipt.selectedRule, protocol.selectedRule, 'Selected rule mismatch vs Stage 1 winner');

const confirmationRaw = fs.readFileSync(protocol.confirmationReceiptPath, 'utf8');
assert.equal(sha256(confirmationRaw), protocol.confirmationReceiptSha256, 'Stage 2 confirmation receipt SHA-256 mismatch');
const confirmationReceipt = JSON.parse(confirmationRaw);
assert.equal(confirmationReceipt.protocol.selectedRule, protocol.selectedRule, 'Selected rule mismatch vs Stage 2 receipt');

const sourceFiles = [
  'observation.mjs',
  'autodiff.mjs',
  'operator.mjs',
  'tasks.mjs',
  'worker.mjs',
  'stats.mjs',
  'crossed_audit.mjs',
];
const sourceHashes = Object.fromEntries(
  sourceFiles.map(name => [name, sha256(fs.readFileSync(new URL(name, here), 'utf8'))]),
);
const protocolHash = sha256(JSON.stringify(protocol));

fs.writeFileSync(
  `${outputPath}.protocol.json`,
  JSON.stringify({ protocol, protocolHash, sourceHashes }, null, 2),
  { flag: 'wx' },
);

const started = performance.now();
const rule = protocol.selectedRule;
const reproductionSummary = {
  workerProposalCount: 0,
  workerScoreCount: 0,
  allWorkerRoundtripsExact: true,
  allDirectParityAuditsExact: true,
  auditOracleCalls: 0,
  failedAttempts: 0,
};

function invokeWorker(mode, payload) {
  const proc = spawnSync(process.execPath, [workerPath, mode], {
    input: JSON.stringify(payload),
    encoding: 'utf8',
  });
  if (proc.status !== 0) {
    throw new Error(`Worker ${mode} failed: ${proc.stderr}`);
  }
  return JSON.parse(proc.stdout);
}

function isolatedScore({ artifact, family, holdoutSeed, holdoutCount, innerSteps, scoreCache }) {
  const key = `${artifact}|${family}|${holdoutSeed}|${holdoutCount}|${innerSteps}`;
  if (scoreCache && scoreCache.has(key)) return scoreCache.get(key);

  const wRes = invokeWorker('--score', { artifact, family, holdoutSeed, holdoutCount, innerSteps });
  reproductionSummary.workerScoreCount += 1;
  if (wRes.reconstructedArtifact !== artifact) {
    reproductionSummary.allWorkerRoundtripsExact = false;
    throw new Error('Worker score artifact roundtrip mismatch');
  }

  const auditBudget = counter();
  const tasks = sampleTasks(family, holdoutSeed, holdoutCount);
  const directLosses = evaluateRule(reconstruct(artifact).phi, rule, tasks, innerSteps, auditBudget);
  reproductionSummary.auditOracleCalls += auditBudget.oracleCalls;
  reproductionSummary.failedAttempts += wRes.budget.failedAttempts;
  assert.deepEqual(wRes.losses, directLosses);

  const out = { losses: wRes.losses, meanLoss: mean(wRes.losses), budget: wRes.budget };
  if (scoreCache) scoreCache.set(key, out);
  return out;
}

function isolatedPropose({
  targetArtifact,
  proposerArtifact,
  historyArtifact,
  family,
  supportSeed,
  supportCount,
  arm,
  innerSteps,
  metaSteps,
  metaObjectiveId,
}) {
  const wProp = invokeWorker('--propose', {
    targetArtifact,
    proposerArtifact,
    historyArtifact,
    family,
    supportSeed,
    supportCount,
    arm,
    innerSteps,
    metaSteps,
    metaObjectiveId,
    settings: {},
    transmission: 'serialization',
    transcriptProbes: 0,
    transcriptSeed: 0,
  });
  reproductionSummary.workerProposalCount += 1;
  reproductionSummary.failedAttempts += wProp.budget.failedAttempts;

  const auditBudget = counter();
  const directOut = proposeSuccessor({
    targetPhi: reconstruct(targetArtifact).phi,
    proposerPhi: reconstruct(proposerArtifact).phi,
    rule,
    arm,
    supportTasks: sampleTasks(family, supportSeed, supportCount),
    innerSteps,
    metaSteps,
    metaObjectiveId,
    initialHistory: historyArtifact ? restoreState(historyArtifact) : null,
    settings: {},
    emitTranscript: false,
    transcriptProbes: 0,
    transcriptSeed: 0,
  }, auditBudget);
  reproductionSummary.auditOracleCalls += auditBudget.oracleCalls;

  const expectedHist = directOut.history ? freezeState(directOut.history) : null;
  if (wProp.historyArtifact !== expectedHist) {
    reproductionSummary.allDirectParityAuditsExact = false;
    throw new Error(`History parity mismatch in ${arm}`);
  }
  const expectedArt = serialize(directOut.theta, rule);
  if (wProp.childArtifact !== expectedArt) {
    reproductionSummary.allDirectParityAuditsExact = false;
    throw new Error(`Child serialization parity mismatch in ${arm}`);
  }
  const recChild = reconstruct(wProp.childArtifact);
  if (serialize(recChild.phi, recChild.rule) !== wProp.childArtifact) {
    reproductionSummary.allWorkerRoundtripsExact = false;
    throw new Error('Child reserialization mismatch');
  }

  return {
    childArtifact: wProp.childArtifact,
    historyArtifact: wProp.historyArtifact,
    proposalBudget: wProp.budget,
  };
}

function summarizeContrast(values, tol, alpha, minMedian) {
  const sorted = [...values].sort((a, b) => a - b);
  const n = sorted.length;
  const wins = values.filter(x => x > tol).length;
  const losses = values.filter(x => x < -tol).length;
  const ties = n - wins - losses;
  const median = (sorted[Math.floor((n - 1) / 2)] + sorted[Math.floor(n / 2)]) / 2;
  const meanVal = values.reduce((a, b) => a + b, 0) / n;
  const oneSidedSignP = signProbability(wins, losses);
  const twoSidedSignP = Math.min(1, 2 * Math.min(oneSidedSignP, signProbability(losses, wins)));
  const orderStatInterval = n === 24 ? {
    low: sorted[6],
    high: sorted[17],
    coverage: 1 - 2 * signProbability(18, 6),
    note: 'Exact 97.73% order-statistic interval [x_(7), x_(18)] for population median.',
  } : null;
  return {
    n,
    wins,
    losses,
    ties,
    median,
    mean: meanVal,
    min: sorted[0],
    max: sorted[n - 1],
    oneSidedSignP,
    twoSidedSignP,
    passesOneSidedGate: minMedian !== null ? (median >= minMedian && oneSidedSignP < alpha) : null,
    orderStatInterval,
  };
}

const preprocessingReceipts = [];
const records = [];

for (const family of protocol.families) {
  for (const seed of protocol.seeds) {
    const prepStart = performance.now();
    const prep = initializeAndCalibrate({
      seed,
      family,
      rule,
      config: protocol.preprocessing,
    });
    const initialArtifact = serialize(prep.initialPhi, rule);
    const retainObjectiveId = `crossed/${family}/${seed}`;
    let parentArtifact = initialArtifact;
    let historyArtifact = null;

    // Generate one frozen parent P and one real retained history H via evolving_ser_retain trajectory
    for (let gen = 0; gen < protocol.parentGenerations; gen += 1) {
      const propRes = isolatedPropose({
        targetArtifact: parentArtifact,
        proposerArtifact: parentArtifact,
        historyArtifact,
        family,
        supportSeed: seed + 51000 + gen * 200,
        supportCount: protocol.metaSupportTasks,
        arm: 'evolving_ser_retain',
        innerSteps: protocol.innerSteps,
        metaSteps: protocol.metaStepsPerGeneration,
        metaObjectiveId: retainObjectiveId,
      });
      parentArtifact = propRes.childArtifact;
      historyArtifact = propRes.historyArtifact;
    }

    const pairedSupportSeed = seed + 59000;
    const pairedHoldoutSeed = seed + 69000;
    const scoreCache = new Map();
    const parentScore = isolatedScore({
      artifact: parentArtifact,
      family,
      holdoutSeed: pairedHoldoutSeed,
      holdoutCount: protocol.holdoutTasksPerGeneration,
      innerSteps: protocol.innerSteps,
      scoreCache,
    });

    const resetObjectiveId = `crossed-reset/${family}/${seed}`;
    const cellSpecs = [
      { cell: 'fixed_reset', proposer: 'fixed', history: 'reset', proposerArtifact: initialArtifact, historyIn: null, metaObjectiveId: resetObjectiveId },
      { cell: 'evolving_reset', proposer: 'evolving', history: 'reset', proposerArtifact: parentArtifact, historyIn: null, metaObjectiveId: resetObjectiveId },
      { cell: 'fixed_retain', proposer: 'fixed', history: 'retain', proposerArtifact: initialArtifact, historyIn: historyArtifact, metaObjectiveId: retainObjectiveId },
      { cell: 'evolving_retain', proposer: 'evolving', history: 'retain', proposerArtifact: parentArtifact, historyIn: historyArtifact, metaObjectiveId: retainObjectiveId },
    ];

    const cells = {};
    for (const sp of cellSpecs) {
      const propRes = isolatedPropose({
        targetArtifact: parentArtifact,
        proposerArtifact: sp.proposerArtifact,
        historyArtifact: sp.historyIn,
        family,
        supportSeed: pairedSupportSeed,
        supportCount: protocol.metaSupportTasks,
        arm: `crossed_${sp.cell}`,
        innerSteps: protocol.innerSteps,
        metaSteps: protocol.metaStepsPerGeneration,
        metaObjectiveId: sp.metaObjectiveId,
      });
      assert.equal(propRes.proposalBudget.oracleCalls, 390, `Expected 390 proposal calls for ${sp.cell}`);
      const sc = isolatedScore({
        artifact: propRes.childArtifact,
        family,
        holdoutSeed: pairedHoldoutSeed,
        holdoutCount: protocol.holdoutTasksPerGeneration,
        innerSteps: protocol.innerSteps,
        scoreCache,
      });
      assert.equal(sc.budget.oracleCalls, 512, `Expected 512 holdout calls for ${sp.cell}`);
      cells[sp.cell] = {
        holdoutMean: sc.meanLoss,
        proposalOracleCalls: propRes.proposalBudget.oracleCalls,
        holdoutOracleCalls: sc.budget.oracleCalls,
      };
    }

    preprocessingReceipts.push({
      family,
      seed,
      selectedInitCandidate: prep.selectedCandidate,
      initialFitness: prep.initialFitness,
      sharedChargedOracleCalls: prep.sharedChargedOracleCalls,
      prepMs: performance.now() - prepStart,
    });

    records.push({
      family,
      seed,
      parentMean: parentScore.meanLoss,
      cells,
    });
  }
}

const tol = protocol.tieTolerance;
const alpha = protocol.signTestAlpha;
const minMed = protocol.minMedianRelative;
const byFamily = {};

for (const family of protocol.families) {
  const rows = records.filter(r => r.family === family);
  const perSeed = rows.map(r => {
    const fr = r.cells.fixed_reset.holdoutMean;
    const er = r.cells.evolving_reset.holdoutMean;
    const ft = r.cells.fixed_retain.holdoutMean;
    const et = r.cells.evolving_retain.holdoutMean;
    const pReset = (fr - er) / fr;
    const pRetain = (ft - et) / ft;
    const hFixed = (fr - ft) / fr;
    const hEvolving = (er - et) / er;
    return {
      seed: r.seed,
      parentMean: r.parentMean,
      fixed_reset: fr,
      evolving_reset: er,
      fixed_retain: ft,
      evolving_retain: et,
      proposerUnderReset: pReset,
      proposerUnderRetain: pRetain,
      historyUnderFixed: hFixed,
      historyUnderEvolving: hEvolving,
      relativeInteraction: pRetain - pReset,
      absoluteInteraction: (ft - et) - (fr - er),
    };
  });

  byFamily[family] = {
    meanParentLoss: mean(perSeed.map(s => s.parentMean)),
    cellMeanLosses: {
      fixed_reset: mean(perSeed.map(s => s.fixed_reset)),
      evolving_reset: mean(perSeed.map(s => s.evolving_reset)),
      fixed_retain: mean(perSeed.map(s => s.fixed_retain)),
      evolving_retain: mean(perSeed.map(s => s.evolving_retain)),
    },
    contrasts: {
      proposerUnderReset: summarizeContrast(perSeed.map(s => s.proposerUnderReset), tol, alpha, minMed),
      proposerUnderRetain: summarizeContrast(perSeed.map(s => s.proposerUnderRetain), tol, alpha, minMed),
      historyUnderFixed: summarizeContrast(perSeed.map(s => s.historyUnderFixed), tol, alpha, null),
      historyUnderEvolving: summarizeContrast(perSeed.map(s => s.historyUnderEvolving), tol, alpha, null),
      relativeInteraction: summarizeContrast(perSeed.map(s => s.relativeInteraction), tol, alpha, null),
      absoluteInteraction: summarizeContrast(perSeed.map(s => s.absoluteInteraction), tol, alpha, null),
    },
    perSeed,
  };
}

const analysis = {
  schema: protocol.schema,
  selectedRule: protocol.selectedRule,
  reproductionGate: {
    passes: reproductionSummary.allWorkerRoundtripsExact
      && reproductionSummary.allDirectParityAuditsExact
      && reproductionSummary.failedAttempts === 0,
    ...reproductionSummary,
  },
  families: byFamily,
};

const receipt = {
  protocol,
  protocolHash,
  sourceHashes,
  reproductionSummary,
  preprocessingReceipts,
  records,
  analysis,
  elapsedMs: performance.now() - started,
  node: process.version,
};

const analysisPath = outputPath.endsWith('.json')
  ? outputPath.replace(/\.json$/, '.analysis.json')
  : `${outputPath}.analysis.json`;

fs.writeFileSync(outputPath, JSON.stringify(receipt, null, 2), { flag: 'wx' });
fs.writeFileSync(analysisPath, JSON.stringify(analysis, null, 2), { flag: 'wx' });

console.log(JSON.stringify({
  elapsedMs: receipt.elapsedMs,
  selectedRule: protocol.selectedRule,
  reproductionGate: analysis.reproductionGate,
  families: Object.fromEntries(
    Object.entries(byFamily).map(([fam, f]) => [fam, {
      meanParentLoss: f.meanParentLoss,
      cellMeanLosses: f.cellMeanLosses,
      contrasts: f.contrasts,
    }]),
  ),
}, null, 2));
