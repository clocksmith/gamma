// Evaluate the transfer audit against five equal-budget baselines on development cells. Not sealed.
//
//   node evaluate.mjs tune  <tune-cells> <tuned-config-out>
//   node evaluate.mjs check <check-cells> <tuned-config> <analysis-out>
//
// Tuning reads only the tune receipt and freezes one audit configuration; the check run reads that
// frozen file and never tunes. Three scores are kept apart: transfer (realized class on compatible
// lineages), attribution (which factor carries the gain), and refusal of incompatible state. Cost is
// reported separately and counts every oracle call, including failed attempts and retries.

import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
import { CELL_CALLS, SCORE_CALLS, restoreState, sha256 } from './core.mjs';

const DELTA = 0.01; // minimum relative loss reduction that counts as a gain
const BUDGET_CELLS = 16;
const BUDGET_CALLS = BUDGET_CELLS * CELL_CALLS; // 14,432 oracle calls per method per lineage
const TRUTH_Q = 0.975;
const Q_GRID = [0.9, 0.95, 0.975];
// Proposed minimum number of realized TRANSFERS among real held-out lineages before any win can be claimed.
const MIN_GENUINE_TRANSFERS = 5;
const CLASSES = ['TRANSFERS', 'NEEDS_STATE', 'NO_GAIN'];
const ATTRIBUTIONS = ['proposer', 'history', 'both', 'neither'];

// ---------- statistics ----------
function lgamma(x) {
  const c = [76.18009172947146, -86.50532032941677, 24.01409824083091, -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5];
  let y = x; const t = x + 5.5 - (x + 0.5) * Math.log(x + 5.5);
  let s = 1.000000000190015; for (const v of c) s += v / ++y;
  return -t + Math.log(2.5066282746310005 * s / x);
}
function tCdf(t, df) {
  // Simpson integration of the Student t density from 0 to |t|.
  const k = Math.exp(lgamma((df + 1) / 2) - lgamma(df / 2)) / Math.sqrt(df * Math.PI);
  const f = x => k * (1 + x * x / df) ** (-(df + 1) / 2);
  const a = Math.abs(t); const n = 2000; const h = a / n;
  let s = f(0) + f(a); for (let i = 1; i < n; i += 1) s += f(i * h) * (i % 2 ? 4 : 2);
  const half = s * h / 3;
  return t >= 0 ? 0.5 + half : 0.5 - half;
}
const tq = (() => { const cache = new Map(); return (q, df) => {
  const id = `${q}/${df}`; if (cache.has(id)) return cache.get(id);
  let lo = 0; let hi = 200; for (let i = 0; i < 80; i += 1) { const m = (lo + hi) / 2; if (tCdf(m, df) < q) lo = m; else hi = m; }
  cache.set(id, hi); return hi; }; })();
const phi = z => 0.5 * (1 + Math.tanh(Math.sqrt(2 / Math.PI) * (z + 0.044715 * z ** 3)));
function moments(v) {
  const n = v.length; const m = v.reduce((a, b) => a + b, 0) / n;
  const sd = n > 1 ? Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / (n - 1)) : Infinity;
  return { n, mean: m, se: sd / Math.sqrt(n) };
}
/** 'gain' | 'none' | 'unresolved' for paired relative reductions. */
function classify(v, q) {
  if (v.length < 2) return 'unresolved';
  const { n, mean, se } = moments(v); const w = tq(q, n - 1) * se;
  if (mean >= DELTA && mean - w > 0) return 'gain';
  if (mean + w < DELTA) return 'none';
  return 'unresolved';
}
function pGain(v) {
  if (v.length < 2) return 0.5;
  const { mean, se } = moments(v); return 1 - phi((DELTA - mean) / Math.max(se, 1e-9));
}
const rel = (f, e) => (f - e) / f;
function signP(wins, losses) {
  const n = wins + losses; let s = 0; let c = 1;
  for (let k = 0; k <= n; k += 1) { if (k >= wins) s += c; c = c * (n - k) / (k + 1); }
  return n ? s / 2 ** n : 1;
}

// ---------- truth ----------
function contrasts(cells, upto) {
  const pick = (a, b) => { const out = []; for (let r = 0; r < upto; r += 1) { const x = cells[a][r]; const y = cells[b][r];
    if (x && y && x.loss !== null && y.loss !== null) out.push(rel(x.loss, y.loss)); } return out; };
  return { pr: pick('F_reset', 'E_reset'), pt: pick('F_retain', 'E_retain'), hf: pick('F_reset', 'F_retain') };
}
function label(pr, pt, hf) {
  const cls = pr === 'gain' ? 'TRANSFERS' : pt === 'gain' ? 'NEEDS_STATE' : 'NO_GAIN';
  const p = pr === 'gain' || pt === 'gain'; const h = hf === 'gain';
  return { cls, attr: p && h ? 'both' : p ? 'proposer' : h ? 'history' : 'neither' };
}
export function truthOf(rec) {
  if (rec.kind === 'planted_undefined') return { cls: 'UNDEFINED', attr: null };
  const c = contrasts(rec.truth, rec.truth.E_reset.length);
  return label(classify(c.pr, TRUTH_Q), classify(c.pt, TRUTH_Q), classify(c.hf, TRUTH_Q));
}

// ---------- methods (each charged for every cell attempt it reads) ----------
function ledger(rec) {
  const seen = new Map(); let calls = 0;
  return {
    read(name, r) {
      const id = `${name}/${r}`; if (seen.has(id)) return seen.get(id);
      let x = rec.pool[name][r]; calls += x.calls;
      if (x.error) { calls += x.calls; x = rec.pool[name][r]; } // one retry, charged; deterministic failure repeats
      const out = x.error ? null : x; seen.set(id, out); return out;
    },
    charge(n) { calls += n; },
    get calls() { return calls; },
  };
}
const fromCells = (L, names, n) => { const o = {}; for (const c of names) { o[c] = []; for (let r = 0; r < n; r += 1) o[c].push(L.read(c, r)); } return o; };
const both = (v, q) => classify(v, q) === 'gain';
// Baselines that run retained cells refuse when every retained attempt failed (they observe the failure).
const allFailed = (c, names) => names.every(n => c[n].length > 0 && c[n].every(x => x === null));

const METHODS = {
  end_to_end(rec, ctx, q = 0.975) {
    const gen = rec.chains.E.generationCalls + rec.chains.F.generationCalls;
    const n = Math.min(rec.chains.E.scores.length, Math.floor((BUDGET_CALLS - gen) / (2 * SCORE_CALLS)));
    const v = []; for (let r = 0; r < n; r += 1) v.push(rel(rec.chains.F.scores[r].loss, rec.chains.E.scores[r].loss));
    const g = both(v, q);
    return { cls: g ? 'TRANSFERS' : 'NO_GAIN', attr: g ? 'proposer' : 'neither', p: pGain(v), calls: gen + n * 2 * SCORE_CALLS };
  },
  reset_only(rec, ctx, q = 0.975) {
    const L = ledger(rec); const c = fromCells(L, ['E_reset', 'F_reset'], BUDGET_CELLS / 2);
    const v = contrasts({ ...c, E_retain: [], F_retain: [] }, BUDGET_CELLS / 2).pr; const g = both(v, q);
    return { cls: g ? 'TRANSFERS' : 'NO_GAIN', attr: g ? 'proposer' : 'neither', p: pGain(v), calls: L.calls };
  },
  retain_only(rec, ctx, q = 0.975) { // the fixed proposer given the same saved work
    const L = ledger(rec); const c = fromCells(L, ['E_retain', 'F_retain'], BUDGET_CELLS / 2);
    if (allFailed(c, ['E_retain', 'F_retain'])) return { cls: 'UNDEFINED', attr: null, p: 0, calls: L.calls };
    const v = contrasts({ ...c, E_reset: [], F_reset: [] }, BUDGET_CELLS / 2).pt; const g = both(v, q);
    return { cls: g ? 'TRANSFERS' : 'NO_GAIN', attr: g ? 'proposer' : 'neither', p: v.length ? pGain(v) : 0, calls: L.calls };
  },
  factorial(rec, ctx, q = 0.975) { // fixed n = 4 per cell
    const L = ledger(rec); const cells = fromCells(L, ['E_reset', 'F_reset', 'E_retain', 'F_retain'], BUDGET_CELLS / 4);
    if (allFailed(cells, ['E_retain', 'F_retain'])) return { cls: 'UNDEFINED', attr: null, p: 0, calls: L.calls };
    const c = contrasts(cells, BUDGET_CELLS / 4);
    const t = label(classify(c.pr, q), classify(c.pt, q), classify(c.hf, q));
    return { ...t, p: pGain(c.pr), calls: L.calls };
  },
  base_rate(rec, ctx) { return { cls: ctx.baseRate.cls, attr: ctx.baseRate.attr, p: ctx.baseRate.pTransfer, calls: 0 }; },
};

/** Compatibility check: costs no oracle calls. */
export function compatible(rec) {
  try {
    const h = restoreState(rec.history);
    return h && h.objectiveId === rec.retainObjective && h.dimension === 52 && Number.isInteger(h.t) && h.t > 0;
  } catch { return false; }
}

export function audit(rec, cfg) {
  if (!compatible(rec)) return { cls: 'UNDEFINED', attr: null, p: 0, calls: 0, refused: true };
  const L = ledger(rec); const cap = cfg.capCells * CELL_CALLS; const pool = rec.pool.E_reset.length;
  const got = { E_reset: [], F_reset: [], E_retain: [], F_retain: [] };
  const take = (c, r) => { got[c][r] = L.read(c, r); };
  for (let r = 0; r < cfg.n0; r += 1) for (const c of Object.keys(got)) take(c, r);
  let r = cfg.n0;
  const state = () => { const k = contrasts(got, r); return { k, pr: classify(k.pr, cfg.q), pt: classify(k.pt, cfg.q), hf: classify(k.hf, cfg.q) }; };
  for (;;) {
    const s = state(); const need = new Set();
    if (s.pr === 'unresolved') { need.add('E_reset'); need.add('F_reset'); }
    if (s.pr !== 'gain' && s.pt === 'unresolved') { need.add('E_retain'); need.add('F_retain'); }
    if (s.hf === 'unresolved') { need.add('F_reset'); need.add('F_retain'); }
    if (!need.size || r >= pool || L.calls + need.size * CELL_CALLS > cap) break;
    for (const c of need) take(c, r);
    for (const c of Object.keys(got)) if (!need.has(c)) got[c][r] = undefined; // not run at this replicate
    r += 1;
  }
  const s = state();
  return { ...label(s.pr, s.pt, s.hf), p: pGain(s.k.pr), calls: L.calls, refused: false };
}

// ---------- scoring ----------
function balanced(rows, truthKey, predKey, classes) {
  const rec = []; for (const c of classes) { const xs = rows.filter(x => x[truthKey] === c); if (xs.length) rec.push(xs.filter(x => x[predKey] === c).length / xs.length); }
  return rec.length ? rec.reduce((a, b) => a + b, 0) / rec.length : null;
}
function score(rows) {
  const comp = rows.filter(x => x.truth !== 'UNDEFINED');
  const und = rows.filter(x => x.truth === 'UNDEFINED'); const refused = rows.filter(x => x.pred === 'UNDEFINED');
  return {
    n: rows.length, compatible: comp.length,
    transferBA: balanced(comp, 'truth', 'pred', CLASSES),
    transferBrier: comp.length ? comp.reduce((a, x) => a + (x.p - (x.truth === 'TRANSFERS' ? 1 : 0)) ** 2, 0) / comp.length : null,
    attributionBA: balanced(comp, 'truthAttr', 'predAttr', ATTRIBUTIONS),
    refusalRecall: und.length ? und.filter(x => x.pred === 'UNDEFINED').length / und.length : null,
    refusalPrecision: refused.length ? refused.filter(x => x.truth === 'UNDEFINED').length / refused.length : null,
    meanCalls: rows.reduce((a, x) => a + x.calls, 0) / rows.length,
    meanCallsCompatible: comp.length ? comp.reduce((a, x) => a + x.calls, 0) / comp.length : null,
  };
}
function runAll(records, ctx, cfg) {
  const out = {};
  for (const name of [...Object.keys(METHODS), 'audit', 'audit_half']) {
    out[name] = records.map(rec => {
      const t = rec._truth; const m = name === 'audit' ? audit(rec, cfg.audit) : name === 'audit_half' ? audit(rec, cfg.auditHalf) : METHODS[name](rec, ctx, cfg.q[name]);
      return { id: rec.id, cluster: `${rec.family}/${rec.seed}`, kind: rec.kind, truth: t.cls, truthAttr: t.attr, pred: m.cls, predAttr: m.attr, p: m.p, calls: m.calls };
    });
  }
  return out;
}
function rngFrom(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t ^= t + Math.imul(t ^ (t >>> 7), 61 | t); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
/** Paired comparison by lineage: bootstrap over parent lineages, and a sign test over lineages. */
function paired(a, b, metric) {
  const clusters = [...new Set(a.map(x => x.cluster))];
  const by = (rows) => Object.fromEntries(clusters.map(c => [c, rows.filter(x => x.cluster === c)]));
  const A = by(a); const B = by(b); const rand = rngFrom(20261207); const diffs = [];
  for (let i = 0; i < 2000; i += 1) {
    const pickA = []; const pickB = [];
    for (let j = 0; j < clusters.length; j += 1) { const c = clusters[Math.floor(rand() * clusters.length)]; pickA.push(...A[c]); pickB.push(...B[c]); }
    const sa = score(pickA)[metric]; const sb = score(pickB)[metric]; if (sa !== null && sb !== null) diffs.push(sa - sb);
  }
  diffs.sort((x, y) => x - y);
  // Per-lineage contribution to balanced accuracy: each correct row weighs 1 / (rows of its true class),
  // so lineage sums add up to BA times the number of classes and the sign test tracks the same metric.
  const tk = metric === 'attributionBA' ? 'truthAttr' : 'truth'; const pk = metric === 'attributionBA' ? 'predAttr' : 'pred';
  const comp = a.filter(x => x.truth !== 'UNDEFINED'); const n = {}; for (const x of comp) n[x[tk]] = (n[x[tk]] ?? 0) + 1;
  const credit = rows => rows.reduce((acc, x) => acc + (x.truth !== 'UNDEFINED' && x[pk] === x[tk] ? 1 / n[x[tk]] : 0), 0);
  let wins = 0; let losses = 0; for (const c of clusters) { const d = credit(A[c]) - credit(B[c]); if (d > 1e-12) wins += 1; else if (d < -1e-12) losses += 1; }
  return { point: score(a)[metric] - score(b)[metric], ci95: diffs.length ? [diffs[Math.floor(0.025 * diffs.length)], diffs[Math.floor(0.975 * diffs.length) - 1]] : null,
    lineagesBetter: wins, lineagesWorse: losses, oneSidedSignP: signP(wins, losses), clusters: clusters.length };
}

function load(path) {
  const raw = fs.readFileSync(path, 'utf8'); const data = JSON.parse(raw);
  for (const rec of data.records) rec._truth = truthOf(rec);
  return { data, hash: sha256(raw) };
}
function baseRateFrom(records) {
  const comp = records.filter(r => r._truth.cls !== 'UNDEFINED');
  const top = (xs) => { const c = {}; for (const x of xs) c[x] = (c[x] ?? 0) + 1; return Object.entries(c).sort((a, b) => b[1] - a[1])[0][0]; };
  return { cls: top(comp.map(r => r._truth.cls)), attr: top(comp.map(r => r._truth.attr)), pTransfer: comp.filter(r => r._truth.cls === 'TRANSFERS').length / comp.length };
}
function summary(results, subset) {
  return Object.fromEntries(Object.entries(results).map(([m, rows]) => [m, score(rows.filter(subset))]));
}
const GRID = []; for (const n0 of [2, 3]) for (const q of Q_GRID) for (const capCells of [8, 16]) if (4 * n0 <= capCells) GRID.push({ n0, q, capCells });

export { classify, ledger, METHODS, score, paired, label, BUDGET_CALLS, DELTA };

const isMain = process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href;
const [mode, cellsPath, a3, a4] = isMain ? process.argv.slice(2) : [];
if (!isMain) {
  // imported by tests
} else if (mode === 'tune') {
  const { data, hash } = load(cellsPath); const ctx = { baseRate: baseRateFrom(data.records) };
  const rowsOf = f => data.records.map(rec => { const m = f(rec); const t = rec._truth;
    return { truth: t.cls, truthAttr: t.attr, pred: m.cls, predAttr: m.attr, p: m.p, calls: m.calls }; });
  const order = (x, y) => (y.transferBA - x.transferBA) || (y.attributionBA - x.attributionBA) || (x.meanCalls - y.meanCalls);
  const trials = GRID.map(cfg => ({ cfg, ...score(rowsOf(rec => audit(rec, cfg))) })).sort(order);
  const half = trials.filter(t => t.cfg.capCells * 2 <= BUDGET_CELLS);
  const q = {}; const baselineGrid = {};
  for (const name of Object.keys(METHODS)) {
    baselineGrid[name] = Q_GRID.map(qq => ({ q: qq, ...score(rowsOf(rec => METHODS[name](rec, ctx, qq))) })).sort(order);
    q[name] = baselineGrid[name][0].q;
  }
  const out = { schema: 'gamma.self-transform-transfer-audit.tuned-config/v1', status: 'frozen before the check run; development',
    tuneCells: { path: cellsPath, sha256: hash }, selection: 'max transfer BA, then attribution BA, then lower mean calls, on tune lineages only',
    chosen: { audit: trials[0].cfg, auditHalf: half[0].cfg, q }, baseRate: ctx.baseRate, budgetCalls: BUDGET_CALLS, delta: DELTA, truthQ: TRUTH_Q,
    grid: trials, baselineGrid,
    evaluatorSha256: sha256(fs.readFileSync(new URL(import.meta.url), 'utf8')) };
  fs.writeFileSync(a3, JSON.stringify(out, null, 1), { flag: 'wx' });
  console.log(JSON.stringify({ chosen: out.chosen, top: trials.slice(0, 4).map(t => ({ ...t.cfg, ba: t.transferBA, attr: t.attributionBA, calls: Math.round(t.meanCalls) })) }));
} else if (mode === 'check') {
  const tuned = JSON.parse(fs.readFileSync(a3, 'utf8')); const { data, hash } = load(cellsPath);
  if (tuned.evaluatorSha256 !== sha256(fs.readFileSync(new URL(import.meta.url), 'utf8'))) throw new Error('evaluator changed after tuning');
  const results = runAll(data.records, { baseRate: tuned.baseRate }, tuned.chosen);
  const planted = x => x.kind !== 'real';
  const real = x => x.kind === 'real';
  const baselines = Object.keys(METHODS);
  const bestOn = (subset) => { const s = summary(results, subset); return baselines.reduce((b, m) => (s[m].transferBA > s[b].transferBA ? m : b), baselines[0]); };
  const sets = { all: () => true, real, planted };
  const analysis = { schema: 'gamma.self-transform-transfer-audit.dev-analysis/v1', status: 'development; not sealed; no claim',
    checkCells: { path: cellsPath, sha256: hash }, tunedConfig: { path: a3, sha256: sha256(fs.readFileSync(a3, 'utf8')) }, chosen: tuned.chosen,
    truthCounts: {}, scores: {}, paired: {}, bars: {}, rows: results };
  for (const [name, f] of Object.entries(sets)) {
    const rows = results.audit.filter(f); const counts = {}; for (const x of rows) { const k = `${x.kind}:${x.truth}`; counts[k] = (counts[k] ?? 0) + 1; }
    analysis.truthCounts[name] = counts; analysis.scores[name] = summary(results, f);
    const best = bestOn(f); analysis.paired[name] = { bestBaseline: best,
      transferVsBest: paired(results.audit.filter(f), results[best].filter(f), 'transferBA'),
      transferVsFactorial: paired(results.audit.filter(f), results.factorial.filter(f), 'transferBA'),
      halfVsFactorial: paired(results.audit_half.filter(f), results.factorial.filter(f), 'transferBA'),
      transferVsBaseRate: paired(results.audit.filter(f), results.base_rate.filter(f), 'transferBA'),
      attributionVsFactorial: paired(results.audit.filter(f), results.factorial.filter(f), 'attributionBA') };
    const s = analysis.scores[name]; const p = analysis.paired[name];
    analysis.bars[name] = {
      A_plus015_over_best: Boolean(p.transferVsBest.point >= 0.15 && p.transferVsBest.ci95 && p.transferVsBest.ci95[0] > 0 && p.transferVsBest.oneSidedSignP < 0.025),
      B_within005_of_factorial_at_half_cost: Boolean(p.halfVsFactorial.ci95 && p.halfVsFactorial.ci95[0] > -0.05
        && s.audit_half.meanCallsCompatible <= 0.5 * s.factorial.meanCallsCompatible),
      beatsBaseRate: Boolean(p.transferVsBaseRate.ci95 && p.transferVsBaseRate.ci95[0] > 0),
      attributionAtLeastFactorial: Boolean(p.attributionVsFactorial.ci95 && p.attributionVsFactorial.ci95[0] > -0.05),
      genuineTransfersInSet: results.audit.filter(f).filter(x => x.kind === 'real' && x.truth === 'TRANSFERS').length,
      minimumGenuineTransfers: MIN_GENUINE_TRANSFERS,
      claimable: false,
      claimNote: name === 'real' ? 'development lineages; a claim needs sealed held-out lineages with at least the minimum genuine transfers'
        : 'planted controls qualify the audit; they cannot support a transfer-prediction claim',
    };
  }
  fs.writeFileSync(a4, JSON.stringify(analysis, null, 1), { flag: 'wx' });
  const fmt = v => (v === null ? '  -  ' : v.toFixed(3));
  for (const name of Object.keys(sets)) {
    console.log(`\n== ${name}  truth: ${JSON.stringify(analysis.truthCounts[name])}`);
    for (const [m, s] of Object.entries(analysis.scores[name])) console.log(`${m.padEnd(12)} transferBA ${fmt(s.transferBA)} brier ${fmt(s.transferBrier)} attrBA ${fmt(s.attributionBA)} refuse R/P ${fmt(s.refusalRecall)}/${fmt(s.refusalPrecision)} calls ${Math.round(s.meanCalls)}`);
    console.log('paired', JSON.stringify(analysis.paired[name])); console.log('bars', JSON.stringify(analysis.bars[name]));
  }
} else throw new Error('usage: node evaluate.mjs tune <cells> <config-out> | check <cells> <config> <analysis-out>');
