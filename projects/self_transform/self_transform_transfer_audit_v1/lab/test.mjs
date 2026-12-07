// CPU contract checks for the transfer-audit lab: no study cells are generated here.
import assert from 'node:assert/strict';
import { CELL_CALLS, freezeState } from './core.mjs';
import { audit, classify, compatible, ledger, METHODS, truthOf } from './evaluate.mjs';

const ok = loss => ({ loss, calls: CELL_CALLS, failedAttempts: 0, error: null });
const bad = calls => ({ loss: null, calls, failedAttempts: 1, error: 'Episode state objective or dimension mismatch' });
const reps = (n, f) => Array.from({ length: n }, (_, r) => f(r));
const jitter = r => 1 + 0.002 * Math.sin(r + 1);
function record({ kind = 'real', objective = 'ta/f/1', pool }) {
  const history = freezeState({ objectiveId: objective, dimension: 52, t: 24, inner: { prevLoss: 1 } });
  return { id: `f/1/${kind}`, family: 'f', seed: 1, kind, history, retainObjective: 'ta/f/1', pool, truth: pool,
    chains: { E: { generationCalls: 780, scores: reps(12, () => ({ loss: 1, calls: 512 })) },
      F: { generationCalls: 780, scores: reps(12, () => ({ loss: 1, calls: 512 })) } } };
}
const cfg = { n0: 2, q: 0.95, capCells: 16 };

// Statistics: a clear 5% paired reduction is a gain; a clear zero difference is not.
assert.equal(classify(reps(6, r => 0.05 + 0.001 * Math.sin(r)), 0.975), 'gain');
assert.equal(classify(reps(6, r => 0.0005 * Math.sin(r)), 0.975), 'none');
assert.equal(classify([0.2], 0.975), 'unresolved');

// Planted transfer: E beats F by 5% with or without history.
const transfers = record({ pool: { E_reset: reps(12, r => ok(0.95 * jitter(r))), F_reset: reps(12, r => ok(jitter(r))),
  E_retain: reps(12, r => ok(0.95 * jitter(r))), F_retain: reps(12, r => ok(jitter(r))) } });
assert.deepEqual(truthOf(transfers), { cls: 'TRANSFERS', attr: 'proposer' });
const a = audit(transfers, cfg);
assert.equal(a.cls, 'TRANSFERS');
assert.ok(a.calls <= cfg.capCells * CELL_CALLS && a.calls % CELL_CALLS === 0);
assert.equal(METHODS.factorial(transfers).calls, 16 * CELL_CALLS);

// Incompatible state: the audit refuses at zero oracle cost; a baseline that runs retained cells is charged
// for each failed attempt and its retry before it can refuse.
const undef = record({ kind: 'planted_undefined', objective: 'ta/other/1', pool: { ...transfers.pool,
  E_retain: reps(12, () => bad(7)), F_retain: reps(12, () => bad(7)) } });
assert.equal(compatible(undef), false);
assert.equal(compatible(transfers), true);
assert.deepEqual(audit(undef, cfg), { cls: 'UNDEFINED', attr: null, p: 0, calls: 0, refused: true });
const f = METHODS.factorial(undef);
assert.equal(f.cls, 'UNDEFINED');
assert.equal(f.calls, 8 * CELL_CALLS + 8 * 2 * 7);
assert.equal(compatible({ ...transfers, history: '{"schema":"x"}' }), false);

// Ledger: a replicate read twice is charged once; a failed read is charged twice (attempt and retry).
const L = ledger(undef);
L.read('E_reset', 0); L.read('E_reset', 0); L.read('E_retain', 0);
assert.equal(L.calls, CELL_CALLS + 14);
console.log('transfer audit lab: contract checks passed');
