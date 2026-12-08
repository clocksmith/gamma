// Secant (52-parameter self-applicable optimizer) setting for the fork4 planted-control study.
// Reuses the pinned operator and tasks from ../self_transform_secant_regen_v1 without modifying them.
// The target is the rule phi; the fixed improver applies the generation-zero rule as proposer
// (as the v1 `fixed_ser_*` arms did). Each meta step draws 8 support tasks from the environment
// stream; the proposer's private stream picks the 6 it differentiates through.
// Usage: node secant_setting.mjs CONFIG.json OUT.jsonl
import fs from 'node:fs';
import crypto from 'node:crypto';
import { counter } from '../self_transform_secant_regen_v1/observation.mjs';
import { PARAM_COUNT, normal, rng, step } from '../self_transform_secant_regen_v1/operator.mjs';
import { evaluateRule, mean, metaLossAndGrad, sampleTasks } from '../self_transform_secant_regen_v1/tasks.mjs';

export const RULE = 'secant_qn_no_rollback';
const INNER = 7;
const POOL = 8;
const PICK = 6;
const HOLDOUT = 64;
const GEN = 6; // meta steps per generation; history resets at each generation boundary (v1 reset policy)
let ORACLE_STEPS = 18;

function seedOf(parts) {
  return crypto.createHash('sha256').update(JSON.stringify(parts)).digest().readUInt32LE(0);
}

export class Secant {
  constructor(family) {
    this.family = family;
    this.calls = 0;
  }

  init(unit) {
    const r = rng(seedOf([unit, 'init']));
    const phi = Array.from({ length: PARAM_COUNT }, (_, idx) => {
      if (idx === 45) return -1.8 + (r() - 0.5) * 0.4;
      if (idx === 46) return -2.2 + (r() - 0.5) * 0.4;
      if (idx === 47) return -1.8 + (r() - 0.5) * 0.4;
      return normal(r) * 0.12;
    });
    return { phi, proposer: phi };
  }

  run(state, steps, env, priv, pull = null, charge = true) {
    const budget = counter();
    const pr = rng(seedOf(priv));
    let theta = [...state.phi];
    let history = null;
    for (let t = 0; t < steps; t += 1) {
      if (t % GEN === 0) history = null;
      const pool = sampleTasks(this.family, seedOf([...env, t]), POOL);
      const order = pool.map((_, i) => [pr(), i]).sort((a, b) => a[0] - b[0]).slice(0, PICK).map(x => x[1]).sort((a, b) => a - b);
      const support = order.map(i => pool[i]);
      const inner = counter();
      const out = step({
        theta,
        phi: state.proposer,
        rule: RULE,
        method: 'learned',
        objectiveId: 'fork4-meta',
        lossAndGrad: cand => metaLossAndGrad(cand, RULE, support, INNER, inner),
        stepIndex: t,
        history,
      }, budget);
      budget.oracleCalls += inner.oracleCalls;
      theta = out.theta;
      history = out.history;
      if (pull) {
        const [lam, star] = pull;
        theta = theta.map((x, i) => x + lam * (star[i] - x));
      }
    }
    if (charge) this.calls += budget.oracleCalls;
    if (budget.failedAttempts) throw new Error('failed oracle attempt');
    return { phi: theta, proposer: state.proposer };
  }

  resetHistory(state) { return state; }

  oracle(parent, unit) {
    return this.run(parent, ORACLE_STEPS, [unit, 98], [unit, 99], null, false).phi;
  }

  score(state, unit) {
    const tasks = sampleTasks(this.family, seedOf([unit, 'holdout']), HOLDOUT);
    return mean(evaluateRule(state.phi, RULE, tasks, INNER, counter()));
  }
}

function budgetsFor(conditions, A) {
  return [...new Set([A, ...conditions.map(c => A + (c.extra ?? 0))])].sort((a, b) => a - b);
}

// Mirror of fork4.run_unit (Python); keep the two in step.
export function runUnit(S, s, P, A, conditions) {
  const init = S.init(s);
  const p = S.resetHistory(S.run(init, P, [s, 1], [s, 2]));
  const qInd = S.resetHistory(S.run(init, P, [s, 3], [s, 4]));
  const qCrn = S.resetHistory(S.run(init, P, [s, 1], [s, 4]));
  const star = S.oracle(p, s);
  const sc = st => S.score(st, s);
  const rec = { unit_seed: s, U: sc(p), F_sh: {}, Z_sh: {}, F_in: {}, Q_in: {}, Q_crn: {}, E_sh: {}, E_in: {} };
  for (const b of budgetsFor(conditions, A)) {
    const k = String(b);
    rec.F_sh[k] = sc(S.run(p, b, [s, 10], [s, 11, b]));
    rec.Z_sh[k] = sc(S.run(p, b, [s, 10], [s, 12, b]));
    rec.F_in[k] = sc(S.run(p, b, [s, 13, b], [s, 11, b]));
    rec.Q_in[k] = sc(S.run(qInd, b, [s, 14, b], [s, 15, b]));
    rec.Q_crn[k] = sc(S.run(qCrn, b, [s, 10], [s, 15, b]));
  }
  conditions.forEach((c, i) => {
    const steps = A + (c.extra ?? 0);
    const pull = c.lam ? [c.lam, star] : null;
    rec.E_sh[c.name] = sc(S.run(p, steps, [s, 10], [s, 16, i], pull));
    rec.E_in[c.name] = sc(S.run(p, steps, [s, 17, i], [s, 16, i], pull));
  });
  return rec;
}

if (process.argv[1] && process.argv[1].endsWith('secant_setting.mjs')) {
  const cfg = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  if (cfg.oracle_steps) ORACLE_STEPS = cfg.oracle_steps;
  const out = fs.openSync(process.argv[3], 'wx');
  const S = new Secant(cfg.family);
  const seeds = cfg.seeds ?? Array.from({ length: cfg.units }, (_, i) => cfg.seed_start + i);
  for (const s of seeds) {
    fs.writeSync(out, JSON.stringify(runUnit(S, s, cfg.P, cfg.A, cfg.conditions)) + '\n');
  }
  fs.closeSync(out);
}
