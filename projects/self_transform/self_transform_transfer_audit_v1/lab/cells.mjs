// Generate development cells for the transfer audit. Not sealed.
//
//   node cells.mjs pilot <receipt>            choose the planted NEEDS_STATE construction (tune seeds only)
//   node cells.mjs tune  <receipt> <needs-state> <transfers>  tuning lineages, seeds 1611000-1622000
//   node cells.mjs check <receipt> <needs-state> <transfers>  check lineages, seeds 1711000-1722000 (never tuned on)
// Constructions are chosen from pilots on tuning seeds (pilot mode here, and pilot_constructions.mjs).
//
// Per candidate: a pool of 8 replicates of the four cells (E/F x reset/retain) that methods read and are
// charged for; 12 independent truth replicates that define the realized class; and end-to-end chains
// with E and with F. Receipts are written once (flag wx) with the SHA-256 of every source file.

import fs from 'node:fs';
import { BUDGET, CELL_CALLS, RULE, cell, chain, edit, makeLineage, sha256, sourceHashes } from './core.mjs';

const [mode, outputPath, variantArg, transfersArg = 'small_steps'] = process.argv.slice(2);
if (!['pilot', 'tune', 'check'].includes(mode) || !outputPath) throw new Error('usage: node cells.mjs pilot|tune|check <receipt> [variant]');

export const FAMILIES = ['twisted_huber_valley', 'anisotropic_gated_mlp'];
const SEEDS = {
  pilot: [1611000, 1612000],
  tune: Array.from({ length: 12 }, (_, k) => 1611000 + 1000 * k),
  check: Array.from({ length: 12 }, (_, k) => 1711000 + 1000 * k),
};
const R_POOL = 8;
const R_TRUTH = 12;
const R_CHAIN = 12;
// Planted constructions. TRANSFERS: the fixed proposer is a damaged copy of the calibrated rule. The
// first dev round used small_steps (effects near 1%, below replicate noise); loose_first_step damages only
// the reset path (initial step and step cap are inert once secant history exists). NO_GAIN: both proposers identical. NEEDS_STATE candidates raise a parameter that acts
// through the retained secant pair, curvature or momentum; the pilot picks one on tuning seeds.
const TRANSFERS_VARIANTS = { small_steps: { 45: -4, 46: -4 }, loose_first_step: { 45: 4, 50: 6 } };
const NEEDS_STATE_VARIANTS = { secant_scale: { 46: 3 }, qn_mix: { 47: 3 }, nesterov: { 51: 3 } };

const cells4 = ['E_reset', 'F_reset', 'E_retain', 'F_retain'];
function runCells(lineage, E, F, H, stream, count) {
  const out = Object.fromEntries(cells4.map(c => [c, []]));
  for (let r = 0; r < count; r += 1) {
    for (const c of cells4) {
      const [who, state] = c.split('_');
      out[c].push(cell({ family: lineage.family, seed: lineage.seed, target: lineage.parent, proposer: who === 'E' ? E : F,
        history: state === 'retain' ? H : null, state, replicate: r, stream }));
    }
  }
  return out;
}

function candidate(lineage, kind, E, F, H, { truth = true } = {}) {
  const tag = h => sha256(h).slice(0, 16);
  return {
    id: `${lineage.family}/${lineage.seed}/${kind}`, family: lineage.family, seed: lineage.seed, kind,
    proposerE: tag(E), proposerF: tag(F), history: H, retainObjective: lineage.objectives.retain,
    pool: runCells(lineage, E, F, H, 'pool', R_POOL),
    truth: truth ? runCells(lineage, E, F, H, 'truth', R_TRUTH) : null,
    chains: {
      E: chain({ family: lineage.family, seed: lineage.seed, initial: lineage.initial, proposer: E, tag: 'E', replicates: R_CHAIN }),
      F: chain({ family: lineage.family, seed: lineage.seed, initial: lineage.initial, proposer: F, tag: 'F', replicates: R_CHAIN }),
    },
  };
}

const started = performance.now();
const lineages = {};
for (const seed of SEEDS[mode]) for (const family of FAMILIES) lineages[`${family}/${seed}`] = makeLineage(family, seed);

const records = [];
if (mode === 'pilot') {
  for (const L of Object.values(lineages)) {
    for (const [name, deltas] of Object.entries(NEEDS_STATE_VARIANTS)) {
      const c = candidate(L, `pilot_${name}`, edit(L.initial, deltas), L.initial, L.history);
      delete c.history;
      records.push(c);
    }
  }
} else {
  const variant = NEEDS_STATE_VARIANTS[variantArg];
  const damage = TRANSFERS_VARIANTS[transfersArg];
  if (!variant || !damage) throw new Error(`unknown construction ${variantArg} / ${transfersArg}`);
  for (const L of Object.values(lineages)) {
    const other = lineages[`${FAMILIES.find(f => f !== L.family)}/${L.seed}`];
    records.push(candidate(L, 'real', L.parent, L.initial, L.history));
    records.push(candidate(L, 'planted_transfers', L.initial, edit(L.initial, damage), L.history));
    records.push(candidate(L, 'planted_nogain', L.initial, L.initial, L.history));
    records.push(candidate(L, 'planted_needs_state', edit(L.initial, variant), L.initial, L.history));
    // Incompatible state: the other family's retained history (its objective does not match this lineage).
    records.push(candidate(L, 'planted_undefined', L.parent, L.initial, other.history, { truth: false }));
  }
}

const receipt = {
  schema: 'gamma.self-transform-transfer-audit.dev-cells/v1', status: 'development; not sealed', mode,
  needsStateVariant: variantArg ?? null, transfersVariant: mode === 'pilot' ? null : transfersArg, rule: RULE, budget: BUDGET, cellCalls: CELL_CALLS,
  replicates: { pool: R_POOL, truth: R_TRUTH, chain: R_CHAIN }, plantedConstructions: { TRANSFERS_VARIANTS, NEEDS_STATE_VARIANTS },
  seeds: SEEDS[mode], families: FAMILIES, sourceHashes: sourceHashes(),
  lineages: Object.values(lineages).map(L => ({ family: L.family, seed: L.seed, lineageCalls: L.lineageCalls, prepCalls: L.prepCalls,
    parent: sha256(L.parent).slice(0, 16), history: sha256(L.history).slice(0, 16) })),
  records, elapsedMs: performance.now() - started, node: process.version,
};
fs.writeFileSync(outputPath, JSON.stringify(receipt), { flag: 'wx' });
console.log(JSON.stringify({ mode, records: records.length, elapsedMs: Math.round(receipt.elapsedMs) }));
