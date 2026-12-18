// Second implementation using only Node's standard library and recorded logits.
// No scoring labels from the evaluation jobs are needed to reconstruct the actions.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = process.argv[2] ?? fileURLToPath(new URL('./evidence', import.meta.url));
const data = p => readFileSync(join(root, p), 'utf8');
const json = p => JSON.parse(data(p));
const lines = p => data(p).trimEnd().split('\n').map(x => JSON.parse(x));
const sha = s => createHash('sha256').update(s).digest('hex');
const K = ['0', 'B', 'C', 'D', 'E'];
const methods = ['A', ...K.slice(1), ...K.map(k => 'F' + k)];
const label = m => m === 'A' ? '0' : m.at(-1);
const sum = xs => xs.reduce((a, b) => a + b, 0);
const mean = xs => sum(xs) / xs.length;
const dot = (a, b) => sum(a.map((v, i) => v * b[i]));
const close = (x, y) => assert.ok(Math.abs(x - y) <= 1e-9 * Math.max(1, Math.abs(y)), x + ' != ' + y);

function jobs() {
  const key = s => sha('readouts-1/' + s);
  const sorted = (xs, prefix = '') => [...xs].sort((a, b) =>
    key(prefix + a) < key(prefix + b) ? -1 : 1);
  const ids = (prefix, length) => Array.from({length}, (_, i) =>
    prefix + String(i + 1).padStart(2, '0'));
  const list = sorted(ids('j', 40));
  const round = group => Array.from({length: 12}, (_, i) => sorted(group, i + '/')
    .map(j => sorted(ids(j + '-', 12))[i])).flat();
  return {teach: [...round(list.slice(0, 8)), ...round(list.slice(8, 20))], test: round(list.slice(20))};
}

function load(split) {
  const prompts = lines(split + '.jsonl');
  const rows = lines(split + '/local/local.jsonl');
  const peer = lines(split + '/peer/calls.jsonl');
  const ids = jobs()[split];
  for (const panel of [prompts, rows, peer]) assert.deepEqual(panel.map(r => r.id), ids);
  for (const [i, {question, item}] of prompts.entries()) {
    const task = 'Answer Yes or No. Use only this rule and item.\n' + question + '\nItem: ' + item;
    const original = '<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>' +
      '<|message_user|><|content_text|>' + task + '<|end_message|><|message_model|><|content_text|>Answer:';
    const request = '<|im_start|>user\n' + task +
      '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\nAnswer:';
    assert.equal(sha(original), rows[i].prompt_sha);
    assert.equal(sha(request), peer[i].prompt_sha);
    assert.equal(Buffer.byteLength(request), peer[i].bytes);
    const [no, yes] = peer[i].pair;
    assert.ok(no >= 0 && yes >= 0 && Math.abs(no + yes - 1) < 1e-5);
    assert.equal(peer[i].vote, Number(yes > no));
    close(peer[i].yes, yes / (yes + no));
  }
  return {rows, peer};
}

function agreement(g) {
  return 2 / (1 + Math.exp(-g)) - 1;
}
function vector(r, k) {
  const u = agreement(r.gap), sign = r.gap > 0 ? 1 : -1;
  const x = [u, Math.abs(u), sign];
  if (k === '0') return x;
  const ps = r[k].map(g => 1 / (1 + Math.exp(-g)));
  const H = p => p === 0 || p === 1 ? 0 : -p * Math.log(p) - (1 - p) * Math.log1p(-p);
  const js = Math.max(0, H(mean(ps)) - mean(ps.map(H)));
  return [...x, ...ps.map(p => sign * (2 * p - 1)), js];
}
const confidence = r => Math.abs(r.pair[0] - r.pair[1]) / sum(r.pair);

// Use raw columns with a free intercept. Penalizing a standardized slope by 2
// is equivalent to adding a row of sqrt(2) times the raw column's scale.
// Householder QR avoids forming the Gram matrix used in the training code.
function fit(x, y) {
  assert.equal(x.length, y.length);
  const d = x[0].length + 1;
  const a = x.map((r, i) => [1, ...r, y[i]]);
  for (let i = 1; i < d; i++) {
    const col = x.map(r => r[i - 1]);
    const mu = mean(col), row = Array(d + 1).fill(0);
    row[i] = Math.SQRT2 * Math.max(.001, Math.sqrt(mean(col.map(v => (v - mu) ** 2))));
    a.push(row);
  }
  for (let k = 0; k < d; k++) {
    const tail = a.slice(k);
    const u = tail.map(r => r[k]);
    u[0] += Math.hypot(...u) * (u[0] < 0 ? -1 : 1);
    for (let j = k; j <= d; j++) {
      const f = 2 * dot(u, tail.map(r => r[j])) / dot(u, u);
      tail.forEach((r, i) => { r[j] -= f * u[i]; });
    }
  }
  const w = Array(d).fill(0);
  for (let i = d - 1; i >= 0; i--) w[i] = (a[i][d] - dot(w, a[i])) / a[i][i];
  return w;
}

function teach({rows, peer}, key, model) {
  const label = r => Number(key[r.id] === 'Yes');
  const y = rows.map((r, i) => Number(peer[i].vote === label(r)) - Number(Number(r.gap > 0) === label(r)));
  const disagreement = rows.map((_, i) => i).filter(i => i >= 96 && y[i]);
  let checks = 0, largest = 0;
  function match(coefficients, x, y) {
    if (!x.length) return assert.equal(coefficients, null);
    const ref = fit(x, y);
    assert.equal(ref.length, coefficients.length);
    ref.forEach((v, i) => {
      close(v, coefficients[i]);
      largest = Math.max(largest, Math.abs(v - coefficients[i]));
      checks++;
    });
  }
  const early = rows.slice(0, 96);
  match(model.cal, early.map(r => [agreement(r.gap)]), early.map(r => label(r) * 2 - 1));
  for (const k of K) {
    match(model.ask[k], rows.slice(96).map(r => vector(r, k)), y.slice(96));
    match(model.take[k], disagreement.map(i => [...vector(rows[i], k), confidence(peer[i])]),
      disagreement.map(i => y[i]));
  }
  console.log('QR coefficients checked', checks, 'max abs difference', largest,
    'adoption training disagreements', disagreement.length);
}

function evaluate({rows, peer}, model, plans, actions) {
  const use = (w, x) => dot(w, [1, ...x]);
  const scores = rows.map(r => Object.fromEntries(methods.map(m => {
    const k = label(m), x = vector(r, k);
    return [m, m === 'A' ? -Math.abs(r.gap) : m.startsWith('F') ? use(model.ask[k], x) : x.at(-1)];
  })));
  assert.equal(plans.length, rows.length);
  assert.equal(actions.length, rows.length);
  let gates = 0, common = 0;
  for (let i = 0; i < rows.length; i++) {
    const a = rows[i], p = peer[i], r = plans[i], d = actions[i];
    const local = Number(a.gap > 0);
    const adopt = k => Number(local === p.vote || (model.take[k] &&
      use(model.take[k], [...vector(a, k), confidence(p)]) > 0) || false);
    const lo = i - (i % 20);
    for (const q of [d, r]) {
      assert.equal(a.id, q.id);
      assert.equal(q.local, local);
      assert.equal(q.calibrated, Number(use(model.cal, [agreement(a.gap)]) > 0));
    }
    assert.equal(p.vote, d.peer);
    for (const k of K) vector(a, k).forEach((v, j) => close(v, r.x[k][j]));
    for (const m of methods) {
      const v = scores[i][m];
      close(v, r.scores[m]);
      close(v, d.scores[m]);
      let better = 0;
      for (let t = lo; t < lo + 20; t++) {
        if (scores[t][m] > v || (scores[t][m] === v && rows[t].id < a.id)) better++;
      }
      const called = Number(better < 5);
      assert.equal(called, d.selected[m], a.id + ' ' + m);
      assert.equal(called, r.selected[m]);
      assert.equal(called ? adopt(label(m)) : 0, d.adopt[m]);
      if (called && m.startsWith('F')) assert.equal(v > 0, d.scores[m] > 0);
      gates += called;
    }
    if (d.selected.A) {
      for (const k of K) {
        assert.equal(adopt(k), d.common[k]);
        common++;
      }
    } else assert.deepEqual(d.common, {});
  }
  console.log('checked', rows.length * methods.length, 'priorities and selections,',
    gates, 'gates and', common, 'common-list decisions');
}

const frozen = json('model.json');
teach(load('teach'), json('teach.json'), frozen);
if (process.argv[3] !== 'teach') evaluate(load('test'), frozen, json('choices.json'), json('decisions.json'));
