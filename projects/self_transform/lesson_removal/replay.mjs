// Predict first. The grade file is read only by the separate scorers.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {readFileSync, mkdirSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {archive, hex, observe, start} from '../inkling_warp_v16/memory.mjs';
import {remove, restore} from './lesson.mjs';

const [folder, output] = process.argv.slice(2);
const path = name => fileURLToPath(new URL(name, import.meta.url));
const times = {};
const begin = process.hrtime.bigint();
function timed(key, f) {
  const t = process.hrtime.bigint();
  const value = f();
  times[key] = (times[key] ?? 0) + Number(process.hrtime.bigint() - t);
  return value;
}
const lines = data => data.toString().trimEnd().split('\n');
const pins = data => Object.fromEntries(lines(data).map(line => line.split(/\s+/).reverse()));
const checks = pins(readFileSync(path('INPUTS.sha256')));
const source = '../inkling_warp_v16/receipts/queues/plain';
const read = name => execFileSync('unzip', ['-p', path(source+'.zip'), 'stream/'+name],
  {maxBuffer: 64*1024*1024});
const stride = 6 * 2304 * 4;
const {rows, jobs, catalog, rounds} = timed('verify', () => {
  for (const [name, digest] of Object.entries(checks)) {
    if (!name.endsWith('grades.jsonl')) assert.equal(hex(readFileSync(path(name))), digest);
  }
  const manifest = pins(read('checks.sha256'));
  function check(data, name) {
    assert.equal(hex(data), manifest[name], name);
    return data;
  }
  const samples = check(readFileSync(join(folder, 'samples.f32')), 'samples.f32');
  const config = JSON.parse(readFileSync(path(source+'.json')));
  const events = lines(check(read('events.jsonl'), 'events.jsonl')).map(s => JSON.parse(s));
  assert.equal(events[0].input, checks[source+'.json']);
  const rows = events.filter(e => e.event === 'predicted');
  const feedback = events.filter(e => e.event === 'feedback');
  assert.equal(rows.length, 500);
  assert.equal(feedback.length, 500);
  assert.equal(samples.length, 500 * 2 * stride);
  const jobs = Object.keys(config.jobs).sort(), catalog = {}, rounds = {};
  assert.equal(jobs.length, 20);
  for (const job of jobs) {
    const identity = {job: config.jobs[job], model: events[0].model,
      role: config.profile, kind: 'medium'};
    const pair = [0, 1].map(field => {
      const name = 'catalog/'+job+'-'+field+'-medium.bin';
      return archive(check(readFileSync(join(folder, name)), name));
    });
    catalog[job] = {identity, pair};
    rounds[job] = [];
  }
  rows.forEach((r, step) => {
    const i = step < 480 ? step : step - 160;
    assert.equal(r.i, i);
    assert.equal(r.repeat, step >= 480);
    assert.equal(r.job, config.cases[i].job);
    assert.equal(feedback[step].i, i);
    r.label = config.feedback[i] ?? null;
    assert.equal(feedback[step].label, r.label);
    assert.equal(r.offset, step * 2 * stride);
    const raw = samples.subarray(r.offset, r.offset + 2 * stride);
    assert.equal(hex(raw), r.tag);
    r.input = r.fields.map(({scores}, j) => ({
      gap: scores[1]-scores[0], raw: raw.subarray(j*stride, (j+1)*stride)
    }));
    r.base = r.fields.map(f => f.chosen).join('');
    assert.equal(r.base, r.proposed.medium.base);
    if (!r.repeat) rounds[r.job].push(r);
  });
  return {rows, jobs, catalog, rounds};
});

function answer(identity, pair, r) {
  return pair.map((file, field) => {
    const {gap, raw} = r.input[field];
    return observe({...identity, field}, file, gap, raw);
  });
}

function teach(identity, lessons, verify = false) {
  let pair = [0, 1].map(field => archive(start({...identity, field})));
  for (const r of lessons) {
    const reply = answer(identity, pair, r);
    if (verify) {
      assert.deepEqual(pair.map(x => x.approved), r.proposed.medium.checksums);
      assert.equal(reply.map(x => x.vote).join(''), r.proposed.medium.prediction);
    }
    pair = reply.map((item, k) => archive(item.correct(r.label[k])));
  }
  return pair;
}

const catalogHash = () => hex(Buffer.concat(jobs.flatMap(j => catalog[j].pair.map(v => v.data))));
const original = catalogHash();
const records = {};
for (const job of jobs) {
  const {identity, pair} = catalog[job];
  const teaching = rounds[job].slice(0, 16), later = rounds[job].slice(16);
  assert.equal(later.length, 8);
  assert(teaching.every(r => r.label !== null) && later.every(r => r.label === null));
  const wrong = r => r.label !== r.base;
  const full = timed('teachAll', () => teach(identity, teaching, true));
  assert.deepEqual(pair, full);
  const arms = [
    teach(identity, []), full,
    timed('teachCorrections', () => teach(identity, teaching.filter(wrong))),
    timed('teachConfirmations', () => teach(identity, teaching.filter(r => !wrong(r))))
  ];
  for (let i = 0; i < teaching.length; i++) {
    const {next, ticket} = timed('remove', () => remove(pair, identity, i));
    const rebuilt = timed('rebuild', () => teach(identity, teaching.filter((_, k) => k !== i)));
    assert.deepEqual(next, rebuilt);
    assert.deepEqual(timed('restore', () => restore(next, identity, ticket)), full);
    assert.equal(catalogHash(), original);
    arms.push(next);
  }
  const outputs = arms.map((arm, k) => timed(['none','all','corrections','confirmations'][k] ?? 'omissions',
    () => later.map(r => answer(identity, arm, r).map(x => x.vote).join(''))));
  assert.deepEqual(outputs[0], later.map(r => r.base));
  assert.deepEqual(outputs[1], later.map(r => r.proposed.medium.prediction));
  records[job] = {teaching: teaching.map(r => r.i), corrections: teaching.map(wrong),
    later: later.map(r => r.i), bytes: arms.map(a => a[0].data.length + a[1].data.length), outputs};
}
for (const r of rows.slice(480)) {
  const {identity, pair} = catalog[r.job];
  assert.equal(answer(identity, pair, r).map(x => x.vote).join(''), r.proposed.medium.prediction);
}
const digest = hex(Buffer.from(jobs.flatMap(j => records[j].outputs.flat()).join('')));
const timing = {node: process.version, total_ns: Number(process.hrtime.bigint()-begin),
  parts_ns: times, maxRSS_KiB: process.resourceUsage().maxRSS};
mkdirSync(output);
for (const [name, payload] of Object.entries({predictions: {digest, records}, timing})) {
  writeFileSync(join(output, name+'.json'), JSON.stringify(payload)+'\n', {flag: 'wx'});
}
console.log(digest, timing);
