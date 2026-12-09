#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { validateTimingSample } from './metrics.mjs';
import { assignments, commandOptions, matchingIdentity, receiptAt, SHA } from './receipts.mjs';

import { checkScoredGate } from './factory.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const hint = 'Expected an exact, passing score and the immutable submission hash';

export function seededOrder(items, seed) {
  const result = [...items];
  let state = seed >>> 0;
  for (let i = result.length - 1; i > 0; i -= 1) {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    const j = Math.floor(state * (i + 1) / 4294967296);
    [result[i], result[j]] = [result[j], result[i]];
  }
  return result;
}

export function timingPlan(config, root) {
  const rows = [], rejected = [];
  const contract = config.timingContract ?? {};
  const reruns = contract.rerunsPerBuild;
  if (!Number.isInteger(reruns) || reruns < 5 || contract.requiredKeystrokes !== 60) {
    throw new Error('The scored timing contract must require at least five runs and 60 keystrokes');
  }
  for (const run of assignments(config)) for (const link of config.links) {
    if (link === 'diagnose') continue; // Diagnosis does not submit a deployable build.
    const score = receiptAt(root, run, 'score.' + link);
    if (score.error) { rejected.push({ ...run, link, failure: 'invalid score receipt' }); continue; }
    if (score.value?.pass !== true) continue;
    const record = receiptAt(root, run, link).value;
    if (!record || !matchingIdentity(run, record, link) || !matchingIdentity(run, score.value, link) ||
        !SHA.test(record.submitted ?? '') || score.value.scoredCommit !== record.submitted) {
      rejected.push({ ...run, link, failure: hint });
      continue;
    }
    rows.push({ ...run, link, submitted: record.submitted });
  }
  return { rows, rejected, reruns };
}

export function sampleStatus(root, row, contract) {
  const result = receiptAt(root, row, 'measure.' + row.link + '.' + row.sample);
  if (result.missing) return { ...row, status: 'missing', failure: 'no measurement receipt' };
  const receipt = result.value;
  if (!receipt || receipt.valid !== true) return { ...row, status: 'rejected', failure: receipt?.failure ?? result.error ?? 'invalid receipt' };
  const failures = validateTimingSample(receipt.metrics, contract).reasons;
  if (!matchingIdentity(row, receipt, row.link) || receipt.sample !== row.sample ||
      receipt.submitted !== row.submitted || receipt.measuredCommit !== row.submitted) failures.unshift('mismatched-snapshot');
  if (typeof receipt.environment !== 'string' || !receipt.environment) failures.push('missing-environment');
  if (typeof receipt.session !== 'string' || !receipt.session) failures.push('missing-session');
  return { ...row, status: failures.length ? 'rejected' : 'valid',
    failure: failures.length ? failures.join(', ') : null,
    environment: receipt.environment, session: receipt.session, metrics: receipt.metrics };
}

export function summarizeMeasurements(rows, rejectedBuilds, contract) {
  const environments = new Set(rows.filter((x) => x.status === 'valid').map((x) => x.environment));
  const sessions = new Set();
  const checked = rows.map((row) => {
    if (row.status !== 'valid') return row;
    if (environments.size !== 1) return { ...row, status: 'rejected', failure: 'mixed-environments' };
    if (sessions.has(row.session)) return { ...row, status: 'rejected', failure: 'reused-browser-session' };
    sessions.add(row.session);
    return row;
  });
  const count = (status) => checked.filter((x) => x.status === status).length;
  return { eligibleBuilds: new Set(rows.map((x) => JSON.stringify([x.runId, x.link]))).size,
    requiredRerunsPerBuild: contract.rerunsPerBuild, requiredKeystrokes: contract.requiredKeystrokes,
    eligible: checked.length, valid: count('valid'), rejected: count('rejected'), missing: count('missing'),
    rejectedBuilds, rows: checked };
}

function main() {
  const opts = commandOptions(process.argv.slice(2), ['config', 'state', 'seed', 'tries', 'wait-seconds']);
  const root = path.resolve(opts.state);
  const configPath = path.resolve(opts.config);
  checkScoredGate('run', configPath, root);
  const config = JSON.parse(fs.readFileSync(configPath, "utf8"));
  if (config.mode !== 'scored') throw new Error('Measurements require the scored config, never the pilot');
  const seed = Number(opts.seed ?? config.timingContract?.seed ?? 20261206);
  const tries = Number(opts.tries ?? 10);
  const wait = Number(opts['wait-seconds'] ?? 60);
  if (!Number.isInteger(seed) || seed < 0 || seed > 0xffffffff ||
      !Number.isInteger(tries) || tries < 1 || !Number.isFinite(wait) || wait < 0) throw new Error('Invalid measurement options');
  const plan = timingPlan(config, root);
  const missingReasons = new Map();
  const pairs = new Map();
  for (const row of plan.rows) {
    const key = [row.agentId, row.rep, row.link].join('/');
    if (!pairs.has(key)) pairs.set(key, []);
    pairs.get(key).push(row);
  }
  const rows = [];
  for (let sample = 1; sample <= plan.reruns; sample += 1) {
    const roundSeed = (seed + sample - 1) >>> 0;
    let index = 0;
    for (const pair of seededOrder(pairs.values(), roundSeed)) {
      for (const row of seededOrder(pair, (roundSeed + index++) >>> 0)) rows.push({ ...row, sample });
    }
  }
  const key = (row) => [row.runId, row.link, row.sample].join('/');
  fs.mkdirSync(path.join(root, 'logs'), { recursive: true });
  const lock = path.join(root, 'measure.lock');
  fs.mkdirSync(lock); // exclusive; do not silently run two timing coordinators
  try {
    for (const row of rows) {
      if (sampleStatus(root, row, config.timingContract).status !== 'missing') continue;
      for (let attempt = 1; attempt <= tries; attempt += 1) {
        const result = spawnSync(process.execPath, [
          path.join(HERE, 'run.mjs'), 'measure', '--config', configPath, '--agent', row.agentId, '--arm', row.armId,
          '--rep', String(row.rep), '--link', row.link, '--sample', String(row.sample),
        ], { env: { ...process.env, STAGE3_CONFIG: configPath, STAGE3_STATE: root }, stdio: 'inherit' });
        if (result.status !== 3) {
          missingReasons.set(key(row), 'measurement process ended without a receipt (status ' + result.status + ')');
          break;
        }
        missingReasons.set(key(row), 'load gate remained closed');
        if (attempt < tries) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, wait * 1000);
      }
    }
    const statuses = rows.map((row) => {
      const status = sampleStatus(root, row, config.timingContract);
      return status.status === 'missing' && missingReasons.has(key(row)) ?
        { ...status, failure: missingReasons.get(key(row)) } : status;
    });
    const result = { seed, ...summarizeMeasurements(statuses, plan.rejected, config.timingContract) };
    const file = path.join(root, 'logs', 'measure-summary.json');
    fs.writeFileSync(file + '.tmp', JSON.stringify(result, null, 2) + '\n');
    fs.renameSync(file + '.tmp', file);
    console.log(JSON.stringify({ eligible: result.eligible, valid: result.valid, rejected: result.rejected, missing: result.missing, rejectedBuilds: result.rejectedBuilds.length }));
    if (result.rejected || result.missing || result.rejectedBuilds.length) process.exitCode = 2;
  } finally { fs.rmdirSync(lock); }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { main(); } catch (error) { console.error(error.message); process.exitCode = 2; }
}
