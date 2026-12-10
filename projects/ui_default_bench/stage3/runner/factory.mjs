import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { publicSummary, renderTables } from './public-summary.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const sha = (bytes) => crypto.createHash('sha256').update(bytes).digest('hex');
const json = (file) => JSON.parse(fs.readFileSync(file, 'utf8'));
const fail = (msg) => { throw new Error(msg); };
const expect = (condition, msg) => { if (!condition) fail(msg); };
const join = path.join;
const phases = ['inspect', 'freeze', 'run', 'measure', 'audit', 'report', 'publication'];
const token = /^[a-zA-Z0-9_-]+$/;
const hash = /^[a-f0-9]{64}$/;
const identity = ['opus', 'neon', 'sol-api'];
// A scored plan is one of two benchmarks: building and changing an app, or diagnosing and
// repairing a fixed app the agent did not write. They are never chained in one plan, because a
// planted fault cannot be matched across apps each agent wrote differently.
const linkPlans = [['release', 'change1', 'change2'], ['diagnose', 'repair']];
const arms = ['v2', 'r2'];

function safeStat(target, type) {
  const stat = fs.lstatSync(target);
  expect(type === 'dir' ? stat.isDirectory() : stat.isFile(), 'Expected a regular ' + type + ': ' + path.basename(target));
  return stat;
}

function privateRoot(value) {
  expect(typeof value === 'string' && path.isAbsolute(value), 'Provide an absolute private root with --root.');
  const root = path.resolve(value);
  const info = safeStat(root, 'dir');
  expect(fs.realpathSync(root) === root, 'Private root may not be a symlink or use a symlinked ancestor.');
  expect((info.mode & 0o077) === 0 && info.uid === process.getuid(), 'Private root must be owned by the caller and inaccessible to group and others (chmod 700).');
  for (let p = root; ; p = path.dirname(p)) {
    expect(!fs.existsSync(join(p, '.git')), 'Keep scored inputs and approvals outside Git worktrees.');
    if (path.dirname(p) === p) break;
  }
  return root;
}

function entries(root, filter = () => true) {
  safeStat(root, 'dir');
  const rows = [];
  function walk(relative) {
    const dir = join(root, relative);
    for (const name of fs.readdirSync(dir).sort()) {
      const next = join(relative, name);
      if (!filter(next, name)) continue;
      const full = join(root, next);
      const st = fs.lstatSync(full);
      if (st.isDirectory()) walk(next);
      else {
        expect(st.isFile(), 'Only regular files are allowed in scored artifact directories: ' + next);
        rows.push([next, sha(fs.readFileSync(full))]);
      }
    }
  }
  walk('');
  expect(rows.length > 0, 'No artifact files in ' + path.basename(root));
  return rows;
}

function stateRead(root, name) {
  const target = join(root, 'state', name);
  if (!fs.existsSync(target)) return null;
  safeStat(join(root, 'state'), 'dir');
  safeStat(target, 'file');
  return json(target);
}

function put(root, name, data) {
  const dir = join(root, 'state');
  fs.mkdirSync(dir, { mode: 0o700, recursive: true });
  safeStat(dir, 'dir');
  const target = join(dir, name);
  const tmp = target + '.' + process.pid + '.' + crypto.randomBytes(6).toString('hex');
  fs.writeFileSync(tmp, JSON.stringify(data, null, 2) + '\n', { mode: 0o600, flag: 'wx' });
  try { fs.renameSync(tmp, target); } finally { fs.rmSync(tmp, { force: true }); }
}

function claim(root, name, digest) {
  const dir = join(root, 'state');
  fs.mkdirSync(dir, { mode: 0o700, recursive: true });
  safeStat(dir, 'dir');
  fs.writeFileSync(join(dir, name), JSON.stringify({ spendDigest: digest }) + '\n',
    { mode: 0o600, flag: 'wx' });
}

function approval(root, name, digest) {
  const target = join(root, 'approve-' + name + '.json');
  if (!fs.existsSync(target)) return false;
  const value = json((safeStat(target, 'file'), target));
  return value?.digest === digest;
}

function eqArray(a, b) { return Array.isArray(a) && JSON.stringify(a) === JSON.stringify(b); }

function plan(root) {
  const file = join(root, 'stage3.json');
  safeStat(file, 'file');
  const config = json(file);
  expect(config.mode === 'scored' && config.task?.inputRoot === root && config.sealFile === 'SEALED.json',
    'Expected a scored stage3.json with private task.inputRoot and sealFile set to SEALED.json.');
  // Nothing reads such a flag, so it must not sit in a config looking like a switch.
  expect(!Object.hasOwn(config, 'launchApproved'),
    'Remove launchApproved: it approves nothing. The approvals are the digest files approve-task.json and approve-spend.json.');
  expect(Object.keys(config.agents ?? {}).sort().join(',') === identity.slice().sort().join(',') &&
    Object.keys(config.arms ?? {}).sort().join(',') === arms.slice().sort().join(',') &&
    linkPlans.some((plan) => eqArray(config.links, plan)),
    'Scored plan must pin Opus, Neon, Sol API and both starters, and its steps must be release, change1, change2 or diagnose, repair.');
  expect(config.agents?.['sol-api']?.cli === 'openai-api', 'Scored Sol must use the OpenAI API adapter.');
  expect(Number.isFinite(config.limits?.maxLoadPerCoreAtLaunch) && config.limits.maxLoadPerCoreAtLaunch > 0,
    'The scored plan needs a positive launch load limit.');
  expect(Number.isInteger(config.chainsPerArmPerAgent) && config.chainsPerArmPerAgent > 0 && config.chainsPerArmPerAgent <= 100,
    'Invalid number of repetitions.');
  const providers = new Set();
  for (const agent of Object.values(config.agents)) {
    expect(typeof agent.provider === 'string' && token.test(agent.provider) && typeof agent.cli === 'string' && agent.model && agent.effort,
      'Pin provider, CLI or API adapter, model, and effort for each agent.');
    // Without prices the runner can neither meter these routes nor stop them at their cap.
    expect(agent.cli === 'claude' || ['inputPerM', 'outputPerM'].every((key) => Number.isFinite(agent.pricing?.[key]) && agent.pricing[key] > 0),
      'Pin a price table for each agent whose CLI does not report its own cost.');
    providers.add(agent.provider);
  }
  expect(providers.size === 3 && Object.keys(config.providerCapsUsd ?? {}).length === 3, 'Pin separate caps for all three providers.');
  const caps = config.links.map((step) => config.assignmentCapsUsd?.[step]);
  const budgetsReady = caps.every((n) => Number.isFinite(n) && n > 0) &&
    [...providers].every((id) => Number.isFinite(config.providerCapsUsd[id]) && config.providerCapsUsd[id] > 0);
  const taskRows = entries(join(root, 'task'));
  const reviewRows = entries(join(root, 'review'));
  expect(reviewRows.some(([name]) => name === 'vanilla.md') && reviewRows.some(([name]) => name === 'react.md'),
    'Both named reviewer reports are required: review/vanilla.md and review/react.md.');
  for (const key of ['briefPath', 'simPath', 'sealedSubdir']) {
    const value = config.task[key];
    expect(typeof value === 'string' && !path.isAbsolute(value) && path.normalize(value) === value && (value.startsWith('task/') || (key === 'sealedSubdir' && value === 'task')),
      key + ' must be a path inside the private task directory.');
    const abs = join(root, value);
    safeStat(abs, key === 'sealedSubdir' ? 'dir' : 'file');
    expect(fs.realpathSync(abs) === abs, key + ' may not traverse symlinks.');
  }
  const runnerRows = entries(here, (name, base) => !['node_modules', '.git'].includes(base));
  const taskDigest = sha(JSON.stringify({ task: config.task, taskFiles: taskRows, review: reviewRows }));
  const spendDigest = sha(JSON.stringify({ taskDigest, config: sha(fs.readFileSync(file)), runner: runnerRows }));
  return { root, file, config, taskDigest, spendDigest, budgetsReady };
}

function currentFreeze(p) {
  const freeze = stateRead(p.root, 'factory-freeze.json');
  if (!freeze || freeze.spendDigest !== p.spendDigest || !hash.test(freeze.sealSha256 ?? '')) return false;
  const file = join(p.root, 'SEALED.json');
  if (!fs.existsSync(file)) return false;
  safeStat(file, 'file');
  return sha(fs.readFileSync(file)) === freeze.sealSha256;
}

function requireBudgetConfig(p) {
  expect(p.budgetsReady, 'Every step and provider requires a positive spending cap before the freeze.');
}

function requireTask(p) {
  expect(approval(p.root, 'task', p.taskDigest), 'Missing or stale approval of the task packet and both reviews.');
}

function requireSpend(p) {
  expect(approval(p.root, 'spend', p.spendDigest), 'Missing or stale spending approval for this exact task, config, and runner.');
}

export function checkScoredGate(phase, configPath, stateDir) {
  expect(path.basename(configPath) === 'stage3.json', 'Scored execution requires explicit --config <private-root>/stage3.json.');
  const p = plan(privateRoot(path.dirname(configPath)));
  expect(path.resolve(stateDir) === join(p.root, 'state'), 'Scored state must be <private-root>/state, separate from the pilot.');
  if (fs.existsSync(stateDir)) safeStat(stateDir, 'dir');
  requireTask(p);
  requireBudgetConfig(p);
  expect(phase === 'freeze' || phase === 'run', 'Unknown scored gate.');
  if (phase === 'run') {
    requireSpend(p);
    expect(currentFreeze(p), 'Scored execution requires the current, approved factory freeze.');
  }
  return p;
}

function defaultRun(script, args, env) {
  const result = spawnSync(process.execPath, [join(here, script), ...args], {
    env, encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'], maxBuffer: 16 * 1024 * 1024,
  });
  if (result.error) throw result.error;
  const partialMeasure = script === 'measure-all.mjs' && result.status === 2;
  expect(result.status === 0 || partialMeasure,
    script + ' returned ' + (result.status ?? result.signal) + ': ' + (result.stdout ?? '').slice(-600));
  return result.stdout ?? '';
}

export function runFactory({ root: requestedRoot, phase = 'inspect', execute = false }, run = defaultRun) {
  expect(phases.includes(phase), 'Unknown phase.');
  const root = privateRoot(requestedRoot);
  const p = plan(root);
  const state = join(root, 'state');
  if (fs.existsSync(state)) safeStat(state, 'dir');
  const common = ['--config', p.file];
  const env = { ...process.env, STAGE3_CONFIG: p.file, STAGE3_STATE: state };
  for (const name of Object.keys(env)) if (name.startsWith('STAGE3_TEST_')) delete env[name];
  const frozen = currentFreeze(p);
  if (phase === 'inspect') {
    return { phase, taskDigest: p.taskDigest, spendDigest: p.spendDigest, budgetsReady: p.budgetsReady,
      taskApproved: approval(root, 'task', p.taskDigest), spendApproved: approval(root, 'spend', p.spendDigest), frozen };
  }
  requireTask(p);
  requireBudgetConfig(p);
  expect(execute || phase === 'publication', 'Write/launch phases require --execute; use inspect for a dry check.');
  if (phase === 'freeze') {
    expect(!frozen && !stateRead(root, 'factory-run.json'), 'Already frozen or started; use a new private root for a revised study.');
    // Before any scored work, refuse to replace a prior freeze, including a stale one.
    expect(!fs.existsSync(join(root, 'SEALED.json')), 'A scored seal already exists; use a new private root.');
    claim(root, 'factory-freeze-start.json', p.spendDigest);
    run('run.mjs', ['freeze', ...common], env);
    const seal = join(root, 'SEALED.json');
    safeStat(seal, 'file');
    put(root, 'factory-freeze.json', { spendDigest: p.spendDigest, sealSha256: sha(fs.readFileSync(seal)) });
    return { phase, frozen: true, spendDigest: p.spendDigest };
  }
  expect(frozen, 'Complete the scored freeze before this phase.');
  requireSpend(p);
  if (phase === 'run') {
    expect(!stateRead(root, 'factory-run.json'), 'Scored assignments are already recorded as dispatched.');
    // A crash or failure leaves a marker. Never blindly relaunch a paid scored batch.
    expect(!stateRead(root, 'factory-run-start.json'), 'Previous scored dispatch needs operator reconciliation; no automatic rerun.');
    claim(root, 'factory-run-start.json', p.spendDigest);
    let dispatched = 0;
    for (let rep = 1; rep <= p.config.chainsPerArmPerAgent; rep += 1) {
      for (let index = 0; index < identity.length; index += 1) {
        const agent = identity[index];
        const order = (rep + index) % 2 ? arms : arms.slice().reverse();
        for (const arm of order) {
          checkScoredGate('run', p.file, state);
          run('run.mjs', ['chain', ...common, '--agent', agent, '--arm', arm, '--rep', String(rep)], env);
          dispatched += 1;
        }
      }
    }
    put(root, 'factory-run.json', { spendDigest: p.spendDigest, dispatched });
    return { phase, dispatched };
  }
  expect(stateRead(root, 'factory-run.json')?.spendDigest === p.spendDigest, 'Finish or reconcile scored dispatch before measuring or auditing.');
  if (phase === 'measure') {
    expect(!stateRead(root, 'factory-measure.json'), 'Measurement already recorded.');
    const summary = join(state, 'logs', 'measure-summary.json');
    const before = fs.existsSync(summary) ? safeStat(summary, 'file') : null;
    run('measure-all.mjs', [...common, '--state', state], env);
    safeStat(join(state, 'logs'), 'dir');
    const after = safeStat(summary, 'file');
    expect(!before || before.ino !== after.ino || before.ctimeMs !== after.ctimeMs,
      'The measurement runner did not write a new summary.');
    const { eligible, valid, rejected, missing, rejectedBuilds } = json(summary);
    expect([eligible, valid, rejected, missing].every((n) => Number.isInteger(n) && n >= 0) &&
      eligible === valid + rejected + missing && Array.isArray(rejectedBuilds),
      'Measurement summary is malformed.');
    const complete = rejected + missing + rejectedBuilds.length === 0;
    put(root, 'factory-measure.json', { spendDigest: p.spendDigest, summarySha256: sha(fs.readFileSync(summary)), complete });
    return { phase, completed: true, complete };
  }
  const measurement = stateRead(root, 'factory-measure.json');
  const summary = join(state, 'logs', 'measure-summary.json');
  expect(measurement?.spendDigest === p.spendDigest && fs.existsSync(summary), 'Finish measurement before auditing or reporting.');
  safeStat(join(state, 'logs'), 'dir');
  safeStat(summary, 'file');
  expect(measurement.summarySha256 === sha(fs.readFileSync(summary)), 'Measurement summary changed after it was recorded.');
  if (phase === 'audit') {
    const scorecard = JSON.parse(run('scorecard.mjs', [...common, '--state', state], env));
    put(root, 'audit.json', { spendDigest: p.spendDigest, measurement, scorecard });
    return { phase, completed: true };
  }
  const audit = stateRead(root, 'audit.json');
  expect(audit?.spendDigest === p.spendDigest && audit?.measurement?.summarySha256 === measurement.summarySha256, 'Audit the receipts before reporting.');
  // The published figures are written by code from the audited scorecard, never retyped.
  const figures = publicSummary(audit.scorecard);
  const generated = { 'summary.json': JSON.stringify(figures, null, 2) + '\n', 'tables.md': renderTables(figures) };
  const publicationRoot = join(root, 'publication');
  if (phase === 'report') {
    fs.mkdirSync(publicationRoot, { mode: 0o700, recursive: true });
    safeStat(publicationRoot, 'dir');
    for (const [name, text] of Object.entries(generated)) {
      const target = join(publicationRoot, name);
      if (fs.existsSync(target)) safeStat(target, 'file');
      fs.writeFileSync(target, text, { mode: 0o600 });
    }
    return { phase, auditedScorecard: join(state, 'audit.json'), publicationRoot, generated: Object.keys(generated),
      instruction: 'Have the writing agent prepare a sanitized draft around summary.json and tables.md, quoting figures only from them. Nothing has been published.' };
  }
  for (const [name, text] of Object.entries(generated)) {
    const target = join(publicationRoot, name);
    expect(fs.existsSync(target) && safeStat(target, 'file') && fs.readFileSync(target, 'utf8') === text,
      'publication/' + name + ' is missing or differs from the audited scorecard; run the report phase again.');
  }
  const publication = entries(publicationRoot);
  const digest = sha(JSON.stringify({ spendDigest: p.spendDigest, audit: sha(fs.readFileSync(join(state, 'audit.json'))), files: publication }));
  return { phase, digest, approved: approval(root, 'publication', digest), published: false };
}

function main(args) {
  let phase = 'inspect';
  let execute = false;
  let root;
  if (args.length && !args[0].startsWith('--')) phase = args.shift();
  while (args.length) {
    const flag = args.shift();
    if (flag === '--root' && !root) root = args.shift();
    else if (flag === '--execute' && !execute) execute = true;
    else fail('Unknown or duplicate flag: ' + flag);
  }
  console.log(JSON.stringify(runFactory({ root, phase, execute }), null, 2));
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { main(process.argv.slice(2)); } catch (error) { console.error(error.message); process.exitCode = 1; }
}
