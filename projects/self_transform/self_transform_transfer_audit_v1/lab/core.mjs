// Development lab for the transfer audit (Route A step 3). Not sealed.
//
// A lineage is one (family, seed): a 4-generation self-applied secant chain gives a parent P, its
// retained history H and the evolved proposer. A candidate compares an evolving proposer E with a fixed
// proposer F on P, with history reset or retained. Every cell is a full-budget proposal (390 oracle
// calls) plus a held-out score (512 calls), run in-process with an oracle counter. Failed attempts and
// retries are charged. Cells are memoized so methods that read the same replicate share compute, while
// each method is charged for every cell it reads.

import fs from 'node:fs';

const secant = new URL('../../self_transform_secant_regen_v1/', import.meta.url);
const { counter } = await import(new URL('observation.mjs', secant));
const operator = await import(new URL('operator.mjs', secant));
const tasks = await import(new URL('tasks.mjs', secant));
export const { serialize, reconstruct, freezeState, restoreState, sha256 } = operator;

export const sealed = JSON.parse(fs.readFileSync(new URL('protocol.crossed-audit.json', secant), 'utf8'));
export const RULE = sealed.selectedRule;
export const BUDGET = { metaSteps: 6, support: 8, innerSteps: 7, holdout: 64, parentGenerations: 4, chainGenerations: 2 };
export const PROPOSAL_CALLS = BUDGET.metaSteps * (1 + BUDGET.support * (BUDGET.innerSteps + 1)); // 390
export const SCORE_CALLS = BUDGET.holdout * (BUDGET.innerSteps + 1); // 512
export const CELL_CALLS = PROPOSAL_CALLS + SCORE_CALLS; // 902

// Seed offsets. Lineage seeds are spaced by 1000 and replicates by 37, so no two streams collide.
const OFFSETS = { poolSupport: 2000000, poolHoldout: 3000000, truthSupport: 4000000, truthHoldout: 5000000, chainHoldout: 6000000 };

export function sourceHashes() {
  const names = ['observation.mjs', 'autodiff.mjs', 'operator.mjs', 'tasks.mjs'];
  const out = Object.fromEntries(names.map(n => [`secant_regen_v1/${n}`, sha256(fs.readFileSync(new URL(n, secant), 'utf8'))]));
  for (const n of ['core.mjs', 'cells.mjs']) out[`lab/${n}`] = sha256(fs.readFileSync(new URL(n, import.meta.url), 'utf8'));
  return out;
}

export const objectives = (family, seed) => ({ retain: `ta/${family}/${seed}`, reset: `ta-reset/${family}/${seed}` });

/** Prepare a real lineage: calibrated initial rule, then a 4-generation self-applied retained chain. */
export function makeLineage(family, seed) {
  const prep = tasks.initializeAndCalibrate({ seed, family, rule: RULE, config: sealed.preprocessing });
  const initial = serialize(prep.initialPhi, RULE);
  const obj = objectives(family, seed);
  const cost = counter();
  let parent = initial;
  let history = null;
  for (let g = 0; g < BUDGET.parentGenerations; g += 1) {
    const out = tasks.proposeSuccessor({
      targetPhi: reconstruct(parent).phi, proposerPhi: reconstruct(parent).phi, rule: RULE, arm: 'evolving_ser_retain',
      supportTasks: tasks.sampleTasks(family, seed + 51000 + g * 200, BUDGET.support), innerSteps: BUDGET.innerSteps,
      metaSteps: BUDGET.metaSteps, metaObjectiveId: obj.retain, initialHistory: history ? restoreState(history) : null, settings: {},
    }, cost);
    parent = serialize(out.theta, RULE);
    history = freezeState(out.history);
  }
  return { family, seed, initial, parent, history, objectives: obj, lineageCalls: cost.oracleCalls, prepCalls: prep.sharedChargedOracleCalls };
}

/** Change selected scalar parameters of a proposer artifact (used only to build planted controls). */
export function edit(artifact, deltas) {
  const phi = [...reconstruct(artifact).phi];
  for (const [i, d] of Object.entries(deltas)) phi[Number(i)] += d;
  return serialize(phi, RULE);
}

const memo = new Map();
const key = parts => sha256(JSON.stringify(parts));

/**
 * One cell: propose from target P with `proposer` and `history` (null = reset), then score the child on
 * held-out tasks. Returns { loss, calls, failedAttempts, error }. An incompatible history throws inside
 * the oracle window; the attempt is recorded with whatever calls it spent.
 */
export function cell({ family, seed, target, proposer, history, state, replicate, stream }) {
  const obj = objectives(family, seed);
  const supportSeed = seed + OFFSETS[`${stream}Support`] + replicate * 37;
  const holdoutSeed = seed + OFFSETS[`${stream}Holdout`] + replicate * 37;
  const id = key([family, target, proposer, history, state, supportSeed, holdoutSeed]);
  if (memo.has(id)) return memo.get(id);
  const budget = counter();
  let result;
  try {
    const out = tasks.proposeSuccessor({
      targetPhi: reconstruct(target).phi, proposerPhi: reconstruct(proposer).phi, rule: RULE, arm: `ta_${state}`,
      supportTasks: tasks.sampleTasks(family, supportSeed, BUDGET.support), innerSteps: BUDGET.innerSteps, metaSteps: BUDGET.metaSteps,
      metaObjectiveId: state === 'retain' ? obj.retain : obj.reset, initialHistory: history ? restoreState(history) : null, settings: {},
    }, budget);
    const losses = tasks.evaluateRule(out.theta, RULE, tasks.sampleTasks(family, holdoutSeed, BUDGET.holdout), BUDGET.innerSteps, budget);
    result = { loss: tasks.mean(losses), calls: budget.oracleCalls, failedAttempts: budget.failedAttempts, error: null };
  } catch (err) {
    result = { loss: null, calls: budget.oracleCalls, failedAttempts: budget.failedAttempts, error: String(err.message) };
  }
  memo.set(id, result);
  return result;
}

/**
 * End-to-end chain: start from the initial target, run `generations` generations with `proposer` fixed and
 * the chain's own retained history, then score the end on `replicates` held-out draws.
 */
export function chain({ family, seed, initial, proposer, tag, replicates }) {
  const id = key(['chain', family, seed, initial, proposer]);
  if (memo.has(id)) return memo.get(id);
  const budget = counter();
  let target = initial;
  let history = null;
  const objective = `ta-chain-${tag}/${family}/${seed}`;
  for (let g = 0; g < BUDGET.chainGenerations; g += 1) {
    const out = tasks.proposeSuccessor({
      targetPhi: reconstruct(target).phi, proposerPhi: reconstruct(proposer).phi, rule: RULE, arm: 'ta_chain',
      supportTasks: tasks.sampleTasks(family, seed + 52000 + g * 200, BUDGET.support), innerSteps: BUDGET.innerSteps,
      metaSteps: BUDGET.metaSteps, metaObjectiveId: objective, initialHistory: history, settings: {},
    }, budget);
    target = serialize(out.theta, RULE);
    history = out.history;
  }
  const generationCalls = budget.oracleCalls;
  const scores = [];
  for (let r = 0; r < replicates; r += 1) {
    const b = counter();
    const losses = tasks.evaluateRule(reconstruct(target).phi, RULE,
      tasks.sampleTasks(family, seed + OFFSETS.chainHoldout + r * 37, BUDGET.holdout), BUDGET.innerSteps, b);
    scores.push({ loss: tasks.mean(losses), calls: b.oracleCalls });
  }
  const result = { generationCalls, scores };
  memo.set(id, result);
  return result;
}
