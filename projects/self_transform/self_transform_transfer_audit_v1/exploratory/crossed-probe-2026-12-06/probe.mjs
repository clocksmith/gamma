// Exploratory reconstruction of the 2026-12-06 same-parent crossed probe (10/12 vs 7/12 on gated MLP).
// The original script was not retained. This rebuilds the design described in the owner's message from
// the pinned secant_regen_v1 worker, at the budget the message reports: 48 proposal and 80 scoring
// oracle calls per cell, 16 evaluation tasks, 12 seeds per family. Not preregistered, not sealed, and
// not a replication: the original seeds and parent-generation count are unknown (see RECORD.md).
//
// Usage: node probe.mjs <new-receipt-path>

import fs from 'node:fs';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const secant = new URL('../../../self_transform_secant_regen_v1/', import.meta.url);
const { counter } = await import(new URL('observation.mjs', secant));
const { freezeState, reconstruct, restoreState, serialize, sha256 } = await import(new URL('operator.mjs', secant));
const { evaluateRule, initializeAndCalibrate, mean, proposeSuccessor, sampleTasks } = await import(new URL('tasks.mjs', secant));
const { signProbability } = await import(new URL('stats.mjs', secant));

const outputPath = process.argv[2];
if (!outputPath) throw new Error('Usage: node probe.mjs <new-receipt-path>');

const sealedProtocol = JSON.parse(fs.readFileSync(new URL('protocol.crossed-audit.json', secant), 'utf8'));
const design = {
  schema: 'gamma.self-transform-transfer-audit.exploratory-crossed-probe/v1',
  status: 'exploratory reconstruction; not preregistered; not sealed',
  rule: sealedProtocol.selectedRule,
  families: ['twisted_huber_valley', 'anisotropic_gated_mlp'],
  seeds: Array.from({ length: 12 }, (_, k) => 1311000 + k * 1000),
  // Solved from the reported costs: proposal = metaSteps * (1 + support * (innerSteps + 1)) = 48,
  // scoring = holdout * (innerSteps + 1) = 80 with 16 tasks. The only solution is 3, 3, 4.
  metaSteps: 3,
  supportTasks: 3,
  innerSteps: 4,
  holdoutTasks: 16,
  // Assumption: "the common parent-generation step" read as one evolving_ser_retain generation.
  parentGenerations: 1,
  preprocessing: sealedProtocol.preprocessing,
  tieTolerance: sealedProtocol.tieTolerance,
};

const workerPath = fileURLToPath(new URL('worker.mjs', secant));
const sourceHashes = Object.fromEntries(
  ['observation.mjs', 'autodiff.mjs', 'operator.mjs', 'tasks.mjs', 'worker.mjs', 'stats.mjs']
    .map(name => [`secant_regen_v1/${name}`, sha256(fs.readFileSync(new URL(name, secant), 'utf8'))])
    .concat([['probe.mjs', sha256(fs.readFileSync(new URL(import.meta.url), 'utf8'))]]),
);
const parity = { proposals: 0, scores: 0, exact: true };

function worker(mode, payload) {
  const proc = spawnSync(process.execPath, [workerPath, mode], { input: JSON.stringify(payload), encoding: 'utf8' });
  if (proc.status !== 0) throw new Error(`worker ${mode} failed: ${proc.stderr}`);
  return JSON.parse(proc.stdout);
}

function propose({ target, proposer, history, family, supportSeed, arm, objective }) {
  const out = worker('--propose', {
    targetArtifact: target, proposerArtifact: proposer, historyArtifact: history, family, supportSeed,
    supportCount: design.supportTasks, arm, innerSteps: design.innerSteps, metaSteps: design.metaSteps,
    metaObjectiveId: objective, settings: {}, transmission: 'serialization', transcriptProbes: 0, transcriptSeed: 0,
  });
  const direct = proposeSuccessor({
    targetPhi: reconstruct(target).phi, proposerPhi: reconstruct(proposer).phi, rule: design.rule, arm,
    supportTasks: sampleTasks(family, supportSeed, design.supportTasks), innerSteps: design.innerSteps,
    metaSteps: design.metaSteps, metaObjectiveId: objective, initialHistory: history ? restoreState(history) : null,
    settings: {}, emitTranscript: false, transcriptProbes: 0, transcriptSeed: 0,
  }, counter());
  parity.proposals += 1;
  if (out.childArtifact !== serialize(direct.theta, design.rule)
    || out.historyArtifact !== (direct.history ? freezeState(direct.history) : null)) {
    parity.exact = false;
    throw new Error(`worker/direct parity mismatch in ${arm}`);
  }
  return out;
}

function score(artifact, family, holdoutSeed) {
  const out = worker('--score', { artifact, family, holdoutSeed, holdoutCount: design.holdoutTasks, innerSteps: design.innerSteps });
  const direct = evaluateRule(reconstruct(artifact).phi, design.rule, sampleTasks(family, holdoutSeed, design.holdoutTasks), design.innerSteps, counter());
  parity.scores += 1;
  assert.deepEqual(out.losses, direct);
  return out;
}

const rows = [];
for (const family of design.families) {
  for (const seed of design.seeds) {
    const prep = initializeAndCalibrate({ seed, family, rule: design.rule, config: design.preprocessing });
    const initial = serialize(prep.initialPhi, design.rule);
    const retainObjective = `probe/${family}/${seed}`;
    let parent = initial;
    let history = null;
    for (let g = 0; g < design.parentGenerations; g += 1) {
      const step = propose({ target: parent, proposer: parent, history, family, supportSeed: seed + 51000 + g * 200, arm: 'evolving_ser_retain', objective: retainObjective });
      parent = step.childArtifact;
      history = step.historyArtifact;
    }
    const cells = {};
    const specs = [
      ['fixed_reset', initial, null, `probe-reset/${family}/${seed}`],
      ['evolving_reset', parent, null, `probe-reset/${family}/${seed}`],
      ['fixed_retain', initial, history, retainObjective],
      ['evolving_retain', parent, history, retainObjective],
    ];
    for (const [cell, proposer, historyIn, objective] of specs) {
      const child = propose({ target: parent, proposer, history: historyIn, family, supportSeed: seed + 59000, arm: `crossed_${cell}`, objective });
      const sc = score(child.childArtifact, family, seed + 69000);
      assert.equal(child.budget.oracleCalls, 48, `proposal calls for ${cell}`);
      assert.equal(sc.budget.oracleCalls, 80, `scoring calls for ${cell}`);
      cells[cell] = mean(sc.losses);
    }
    rows.push({ family, seed, cells });
  }
}

const tol = design.tieTolerance;
function tally(values) {
  const wins = values.filter(x => x > tol).length;
  const losses = values.filter(x => x < -tol).length;
  return { wins, losses, ties: values.length - wins - losses, n: values.length, oneSidedSignP: signProbability(wins, losses) };
}
const summary = {};
for (const family of design.families) {
  const r = rows.filter(x => x.family === family).map(x => x.cells);
  summary[family] = {
    newerProposerWinsReset: tally(r.map(c => (c.fixed_reset - c.evolving_reset) / c.fixed_reset)),
    newerProposerWinsRetained: tally(r.map(c => (c.fixed_retain - c.evolving_retain) / c.fixed_retain)),
    retainingHistoryHelpsFixed: tally(r.map(c => (c.fixed_reset - c.fixed_retain) / c.fixed_reset)),
  };
}
const receipt = { design, sourceHashes, parity, rows, summary, node: process.version };
fs.writeFileSync(outputPath, JSON.stringify(receipt, null, 2), { flag: 'wx' });
console.log(JSON.stringify({ parity, summary }, null, 2));
