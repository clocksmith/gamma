#!/usr/bin/env node
// Runs the Stage 0 screen in pairs: for each app and repetition, one build per
// starter at the same time, with the arm that starts first alternating. Scoring
// is serial. Browser timings are taken separately with `measure-all`.
//
//   node screen.mjs plan              print the six pairs and their start order; launches nothing
//   node screen.mjs builds            launch and score every first release
//   node screen.mjs changes           assign and score the change for passing builds
//   node screen.mjs measure-all       time every built app, one at a time, in random order

import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const config = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'stage0.json'), 'utf8'));
const STATE = process.env.STAGE0_STATE || path.join(os.homedir(), '.local/state/deco/ui-bench-stage0');
const STARTERS = Object.keys(config.starters);
const STAGGER_MS = 5000;

function run(args) {
  return new Promise((resolve) => {
    const child = spawn('node', [path.join(HERE, 'run.mjs'), ...args], { stdio: ['ignore', 'pipe', 'pipe'] });
    let out = '';
    child.stdout.on('data', (chunk) => (out += chunk));
    child.stderr.on('data', (chunk) => (out += chunk));
    child.on('close', (code) => {
      const line = `[${new Date().toISOString()}] ${args.join(' ')} -> exit ${code} ${out.trim().split('\n').pop().slice(0, 600)}`;
      console.log(line);
      fs.appendFileSync(path.join(STATE, 'screen.log'), `${line}\n`);
      resolve(code);
    });
  });
}

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const runDir = (app, starter, rep) => path.join(STATE, 'runs', `${app}-${starter}-${rep}`);
const exists = (app, starter, rep, file) => fs.existsSync(path.join(runDir(app, starter, rep), file));
const readJson = (app, starter, rep, file) => JSON.parse(fs.readFileSync(path.join(runDir(app, starter, rep), file), 'utf8'));

// A pair starts only on a quiet machine: hard time limits make a loaded host
// part of the result otherwise. The wait is logged, never skipped.
async function quiet(label) {
  const limit = (config.limits.maxLoadPerCoreAtLaunch ?? 1) * os.cpus().length;
  let waitedMinutes = 0;
  while (os.loadavg()[0] > limit) {
    if (waitedMinutes % 10 === 0) {
      const line = `[${new Date().toISOString()}] waiting to start ${label}: load ${os.loadavg()[0].toFixed(1)} > ${limit}`;
      console.log(line);
      fs.appendFileSync(path.join(STATE, 'screen.log'), `${line}\n`);
    }
    await wait(60000);
    waitedMinutes += 1;
  }
}

function pairs() {
  const out = [];
  for (let rep = 1; rep <= config.repsPerCell; rep += 1) {
    config.apps.forEach((app, appIndex) => {
      // The arm that starts first alternates within each app, and the two apps
      // begin with opposite arms, so neither arm always leads on one app.
      out.push({ app, rep, order: (rep + appIndex) % 2 === 1 ? STARTERS : [...STARTERS].reverse() });
    });
  }
  return out;
}

async function pairPhase(command, eligible, doneFile, stage) {
  for (const { app, rep, order } of pairs()) {
    const jobs = [];
    const starting = order.filter((starter) => !exists(app, starter, rep, doneFile) && eligible(app, starter, rep));
    if (starting.length > 0) await quiet(`${command} ${app} rep ${rep}`);
    for (const starter of order) {
      if (exists(app, starter, rep, doneFile) || !eligible(app, starter, rep)) continue;
      jobs.push(run([command, '--app', app, '--starter', starter, '--rep', String(rep)]));
      await wait(STAGGER_MS);
    }
    await Promise.all(jobs);
    for (const starter of order) {
      if (!exists(app, starter, rep, doneFile) || exists(app, starter, rep, `score.${stage}.json`)) continue;
      await run(['score', '--app', app, '--starter', starter, '--rep', String(rep), '--stage', stage]);
    }
  }
}

function shuffle(list, seed) {
  let state = seed >>> 0;
  const next = () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const out = list.slice();
  for (let i = out.length - 1; i > 0; i -= 1) {
    const j = Math.floor(next() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

const command = process.argv[2];
fs.mkdirSync(STATE, { recursive: true });
if (command === 'plan') {
  // Dry run: print every pair and which arm starts first. Launches nothing.
  for (const { app, rep, order } of pairs()) console.log(`${app} rep ${rep}: ${order[0]} starts first, then ${order[1]}`);
} else if (command === 'builds') {
  await pairPhase('build', () => true, 'build.json', 'release');
} else if (command === 'changes') {
  await pairPhase('change', (app, starter, rep) => exists(app, starter, rep, 'score.release.json') && readJson(app, starter, rep, 'score.release.json').pass, 'change.json', 'change');
} else if (command === 'measure-all') {
  const seed = Number(process.argv[3] || 20261204);
  const maxLoad = Number(process.env.MAX_LOAD || os.cpus().length / 2);
  const items = [];
  for (const { app, rep } of pairs()) {
    for (const starter of STARTERS) {
      for (const stage of ['release', 'change']) {
        if (exists(app, starter, rep, `score.${stage}.json`) && readJson(app, starter, rep, `score.${stage}.json`).built) items.push({ app, starter, rep, stage });
      }
    }
  }
  const maxWaitMinutes = Number(process.env.MEASURE_MAX_WAIT_MIN || 120);
  for (const item of shuffle(items, seed)) {
    if (exists(item.app, item.starter, item.rep, `measure.${item.stage}.json`)) continue;
    // A contended timing is never recorded. Wait for a quiet machine; if it does
    // not come, record the skip and leave the item for a later pass.
    let waitedMinutes = 0;
    while (os.loadavg()[0] > maxLoad && waitedMinutes < maxWaitMinutes) {
      await wait(60000);
      waitedMinutes += 1;
    }
    if (os.loadavg()[0] > maxLoad) {
      const line = `[${new Date().toISOString()}] measure skipped ${item.app}-${item.starter}-${item.rep} ${item.stage}: load ${os.loadavg()[0].toFixed(1)} > ${maxLoad} after ${waitedMinutes} min`;
      console.log(line);
      fs.appendFileSync(path.join(STATE, 'screen.log'), `${line}\n`);
      continue;
    }
    await run(['measure', '--app', item.app, '--starter', item.starter, '--rep', String(item.rep), '--stage', item.stage]);
  }
} else {
  throw new Error('Usage: screen.mjs plan|builds|changes|measure-all [seed]');
}
