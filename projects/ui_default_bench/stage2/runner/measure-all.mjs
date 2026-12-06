#!/usr/bin/env node
// Browser timings for every eligible link: every link whose score passed.
// One app at a time, in a seeded random order, never beside a builder or
// another measurement. run.mjs refuses to measure on a busy machine; that link
// is tried again later.
//
//   node stage2/runner/measure-all.mjs [--seed N] [--wait-seconds 60] [--tries 240]
//
// It ends by accounting for every eligible link: a valid receipt, an explicit
// failure, or nothing. Exit status 0 only when every eligible link has a valid
// receipt for the commit that was submitted; 2 when any has an explicit
// failure or none at all.

import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const STATE = process.env.STAGE2_STATE || path.join(os.homedir(), '.local/state/deco/ui-bench-stage2');
const RUNS = path.join(STATE, 'runs');
const option = (name, fallback) => {
  const at = process.argv.indexOf(`--${name}`);
  return at > 0 ? Number(process.argv[at + 1]) : fallback;
};
const read = (file) => {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch {
    return null;
  }
};

const eligible = [];
for (const run of fs.existsSync(RUNS) ? fs.readdirSync(RUNS).sort() : []) {
  for (const file of fs.readdirSync(path.join(RUNS, run)).sort()) {
    const match = /^score\.(.+)\.json$/.exec(file);
    const score = match && read(path.join(RUNS, run, file));
    if (score?.pass === true) eligible.push({ run, arm: score.arm, rep: score.rep, link: match[1], submitted: read(path.join(RUNS, run, `${match[1]}.json`))?.submitted });
  }
}
let state = option('seed', 20261206) >>> 0;
const random = () => (state = (Math.imul(state, 1664525) + 1013904223) >>> 0) / 4294967296;
for (let i = eligible.length - 1; i > 0; i -= 1) {
  const j = Math.floor(random() * (i + 1));
  [eligible[i], eligible[j]] = [eligible[j], eligible[i]];
}

const receiptOf = (item) => read(path.join(RUNS, item.run, `measure.${item.link}.json`));
const validFor = (item, receipt) => receipt?.valid === true && receipt.metrics && receipt.submitted === item.submitted && receipt.measuredCommit === item.submitted;

for (const item of eligible) {
  if (validFor(item, receiptOf(item))) continue;
  fs.rmSync(path.join(RUNS, item.run, `measure.${item.link}.json`), { force: true });
  for (let attempt = 1; attempt <= option('tries', 240); attempt += 1) {
    const result = spawnSync('node', [path.join(HERE, 'run.mjs'), 'measure', '--arm', item.arm, '--rep', String(item.rep), '--link', item.link], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
    if (result.status !== 3) {
      item.exit = result.status;
      item.tail = `${result.stdout || ''}${result.stderr || ''}`.trim().split('\n').slice(-1)[0]?.slice(0, 400);
      break;
    }
    spawnSync('sleep', [String(option('wait-seconds', 60))]);
  }
}

const rows = eligible.map((item) => {
  const receipt = receiptOf(item);
  const status = validFor(item, receipt) ? 'valid' : receipt?.valid === false && receipt.failure ? 'failed' : 'missing';
  return { run: item.run, link: item.link, submitted: item.submitted, status, failure: status === 'failed' ? receipt.failure : status === 'missing' ? (item.exit === undefined ? 'never measured: the machine stayed busy' : `no receipt; measure exited ${item.exit}: ${item.tail || ''}`) : null };
});
const count = (status) => rows.filter((row) => row.status === status).length;
const summary = { eligible: rows.length, valid: count('valid'), failed: count('failed'), missing: count('missing'), rows };
fs.mkdirSync(path.join(STATE, 'logs'), { recursive: true });
fs.writeFileSync(path.join(STATE, 'logs', 'measure-summary.json'), `${JSON.stringify(summary, null, 2)}\n`);
console.log(JSON.stringify({ eligible: summary.eligible, valid: summary.valid, failed: summary.failed, missing: summary.missing }));
for (const row of rows.filter((item) => item.status !== 'valid')) console.error(`${row.status}: ${row.run} ${row.link}: ${row.failure}`);
process.exit(summary.failed || summary.missing ? 2 : 0);
