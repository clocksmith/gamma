#!/usr/bin/env node
// Stage 3 matched multi-agent benchmark runner (zero LLM judges).
//
// Pairs vanilla (v2) and React+Compiler (r2) on identical CLI, model, effort,
// task, and budget inside a filesystem-isolated sandbox. Enforces per-provider
// hard caps under an atomic spend lock, blocks further launches on unreconciled
// spend, scores two-phase seeded-bug diagnosis/repair deterministically, and
// validates every browser timing sample strictly.
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import { spawn, spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { StringDecoder } from 'node:string_decoder';
import { fileURLToPath } from 'node:url';
import { checkScoredGate } from './factory.mjs';
import { startWorkerHistory } from './worker-history.mjs';
import { measureLink } from './measure-link.mjs';
import {
  buildCliInvocation,
  createSpendMeter,
  parseCliEvents,
  prepareClaudeHome,
  resolvePath,
  sandboxFingerprint,
  sandboxedForCli,
} from './adapters.mjs';
import {
  evaluateProviderBudget,
  measureRepoChurn,
  summarizeReliabilityAndCost,
  validateTimingSample,
} from './metrics.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const STAGE3 = path.resolve(HERE, '..');
const DEFAULT_CONFIG = process.env.STAGE3_CONFIG || path.join(STAGE3, 'stage3.pilot.json');
const STATE = process.env.STAGE3_STATE || path.join(os.homedir(), '.local/state/deco/ui-bench-stage3');
const RUNS_DIR = path.join(STATE, 'runs');
const PROBES_DIR = path.join(STATE, 'probes');
const LOCK_DIR = path.join(STATE, 'spend.lock');
const DELIVERY_MARK = '<!-- delivery: filled in per starter from stage1.json -->';
const FORBIDDEN_DEPS = /^(react|react-dom|preact|vue|svelte|solid-js|lit|lit-html|@angular\/.+|alpinejs|htmx\.org|mithril|inferno|ember-source|qwik|@builder\.io\/qwik|redux|@reduxjs\/toolkit|react-redux|zustand|jotai|recoil|valtio|mobx|mobx-.+|xstate|@xstate\/.+|effector|nanostores|@nanostores\/.+|rxjs|@preact\/signals.*|@tanstack\/.+|swr|immer|pinia|vuex|jquery)$/;

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.webp': 'image/webp',
  '.woff2': 'font/woff2',
};

function readJson(file) {
  return fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : null;
}

function writeJson(file, value) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(value, null, 2) + '\n');
  fs.renameSync(tmp, file);
}

function sha256(file) {
  return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
}

function sh(command, args, options = {}) {
  const res = spawnSync(command, args, { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, ...options });
  return { code: res.status, out: (res.stdout || '') + (res.stderr || '') };
}

function shAsync(command, args, options = {}) {
  return new Promise((resolve) => {
    const child = spawn(command, args, { stdio: ['ignore', 'pipe', 'pipe'], ...options });
    const chunks = [];
    child.stdout.on('data', (c) => chunks.push(c));
    child.stderr.on('data', (c) => chunks.push(c));
    let timer = null;
    let timedOut = false;
    if (options.timeout) {
      timer = setTimeout(() => {
        timedOut = true;
        child.kill('SIGKILL');
      }, options.timeout);
    }
    child.on('error', (error) => chunks.push(Buffer.from(error.message)));
    child.on('close', (code) => {
      if (timer) clearTimeout(timer);
      resolve({ code, timedOut, out: Buffer.concat(chunks).toString('utf8') });
    });
  });
}

function must(command, args, options = {}) {
  const res = sh(command, args, options);
  if (res.code !== 0) {
    throw new Error(`${command} ${args.join(' ')} failed (${res.code}): ${res.out.slice(-600)}`);
  }
  return res.out;
}

function loadPerCore() {
  if (process.env.STAGE3_TEST_LOAD_FILE && fs.existsSync(process.env.STAGE3_TEST_LOAD_FILE)) {
    const raw = fs.readFileSync(process.env.STAGE3_TEST_LOAD_FILE, 'utf8').trim();
    const lines = raw.split('\n').filter(Boolean);
    if (lines.length > 0) {
      const val = Number(lines[0]);
      if (lines.length > 1) fs.writeFileSync(process.env.STAGE3_TEST_LOAD_FILE, lines.slice(1).join('\n') + '\n');
      else fs.rmSync(process.env.STAGE3_TEST_LOAD_FILE, { force: true });
      if (Number.isFinite(val)) return val;
    }
  }
  return os.loadavg()[0] / Math.max(1, os.cpus().length);
}

function withSpendLock(fn) {
  fs.mkdirSync(STATE, { recursive: true });
  const deadline = Date.now() + 60_000;
  while (true) {
    try {
      fs.mkdirSync(LOCK_DIR);
      break;
    } catch (err) {
      if (err.code !== 'EEXIST' || Date.now() > deadline) throw err;
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 100);
    }
  }
  try {
    return fn();
  } finally {
    fs.rmSync(LOCK_DIR, { recursive: true, force: true });
  }
}

export function loadAllLedgerRecords(runsDir = RUNS_DIR) {
  if (!fs.existsSync(runsDir)) return [];
  const records = [];
  for (const entry of fs.readdirSync(runsDir)) {
    const dir = path.join(runsDir, entry);
    if (!fs.statSync(dir).isDirectory()) continue;
    for (const file of fs.readdirSync(dir)) {
      if (!file.endsWith('.ledger.json')) continue;
      const rec = readJson(path.join(dir, file));
      if (rec) records.push(rec);
    }
  }
  return records;
}

/**
 * Atomically checks provider cap + unreconciled spend and reserves `capUsd`
 * before any CLI process is spawned. Throws if blocked.
 */
export function reserveAssignmentBudget({
  runsDir = RUNS_DIR,
  runId,
  stepId,
  provider,
  providerCapUsd,
  capUsd,
}) {
  return withSpendLock(() => {
    const records = loadAllLedgerRecords(runsDir);
    const status = evaluateProviderBudget(records, provider, providerCapUsd, capUsd);
    if (!status.canLaunch) {
      throw new Error(
        `Budget gate blocked ${provider} (${runId}/${stepId}): ${status.blockReasons.join('; ')}`,
      );
    }
    const ledgerFile = path.join(runsDir, runId, `${stepId}.ledger.json`);
    if (fs.existsSync(ledgerFile)) {
      throw new Error(
        `Refusing to overwrite existing ledger for ${runId}/${stepId} (${ledgerFile}); prior charge must be preserved`,
      );
    }
    const record = {
      id: `${runId}/${stepId}`,
      provider,
      state: 'launched',
      capUsd,
      costUsd: null,
      costSource: null,
      launchedAt: new Date().toISOString(),
    };
    writeJson(ledgerFile, record);
    return { ledgerFile, record, budgetBefore: status };
  });
}

export function finalizeAssignmentBudget(ledgerFile, { costUsd, costSource, ended }) {
  return withSpendLock(() => {
    const current = readJson(ledgerFile);
    if (!current) throw new Error(`Missing ledger file: ${ledgerFile}`);
    const updated = {
      ...current,
      state: 'done',
      ended,
      costUsd: typeof costUsd === 'number' && Number.isFinite(costUsd) && costUsd >= 0 ? costUsd : null,
      costSource: costSource ?? null,
      finishedAt: new Date().toISOString(),
    };
    writeJson(ledgerFile, updated);
    return updated;
  });
}

/**
 * Runs a single sandboxed CLI process with timeout and captures full NDJSON output.
 *
 * Spend is stopped inside the call, not only reconciled after it: the Claude CLI takes the cap
 * as a flag, the OpenAI adapter stops itself between requests, and for every CLI that reports
 * usage as it goes (agy, codex, the OpenAI adapter) the runner adds the usage up and ends the
 * process once the total reaches the cap. A run ended that way reports `ended: 'budget-stopped'`.
 */
export function runSandboxedAgent(agent, prompt, { cwd, capUsd, timeoutMinutes, logFile, pricing }) {
  return new Promise((resolve) => {
    const inv = buildCliInvocation(agent, prompt, { cwd, capUsd, timeoutMinutes });
    const sandboxed = process.env.STAGE3_TEST_NO_SANDBOX !== '1';
    const agentHome = sandboxed && process.platform === 'linux' && agent.cli === 'claude' ? prepareClaudeHome() : null;
    const [cmd, args] = sandboxed
      ? sandboxedForCli(cwd, agent.cli, {}, { agentHome })(inv.command, inv.args)
      : [inv.command, inv.args];
    const startedAt = Date.now();
    const outChunks = [];
    const errChunks = [];
    const child = spawn(cmd, args, { cwd, stdio: ['ignore', 'pipe', 'pipe'], detached: true });
    let timedOut = false;
    const meter = capUsd != null ? createSpendMeter(agent.cli, pricing) : null;
    const decoder = new StringDecoder('utf8');
    let spendAtStopUsd = null;

    const killGroup = (sig) => {
      try {
        process.kill(-child.pid, sig);
      } catch {
        // already exited
      }
    };

    child.on('error', (error) => errChunks.push(Buffer.from(error.message)));
    child.stdout.on('data', (c) => {
      outChunks.push(c);
      if (!meter || spendAtStopUsd !== null) return;
      const spent = meter.push(decoder.write(c));
      if (spent !== null && spent >= capUsd) {
        spendAtStopUsd = spent;
        killGroup('SIGTERM');
        setTimeout(() => killGroup('SIGKILL'), 5000).unref();
      }
    });
    child.stderr.on('data', (c) => errChunks.push(c));

    const timer = setTimeout(() => {
      timedOut = true;
      killGroup('SIGTERM');
      setTimeout(() => killGroup('SIGKILL'), 5000).unref();
    }, timeoutMinutes * 60_000);

    child.on('close', (exitCode) => {
      clearTimeout(timer);
      const stdout = Buffer.concat(outChunks).toString('utf8');
      const stderr = Buffer.concat(errChunks).toString('utf8');
      if (logFile) {
        fs.mkdirSync(path.dirname(logFile), { recursive: true });
        fs.writeFileSync(logFile, stdout + (stderr ? `\n--- STDERR ---\n${stderr}` : ''));
      }
      const parsed = parseCliEvents(agent.cli, stdout, pricing);
      const home = agentHome ? agentHome.finish() : null;
      if (home?.credentials === 'conflict') {
        console.error('The Claude login changed on the host and in the sandbox during this run; the host copy was kept. Check that the login still works before the next launch.');
      }
      resolve({
        exitCode,
        timedOut,
        wallSeconds: Math.round(((Date.now() - startedAt) / 1000) * 10) / 10,
        ...parsed,
        ...(spendAtStopUsd !== null ? { ended: 'budget-stopped', spendAtStopUsd } : {}),
        ...(home ? { agentHome: home } : {}),
      });
    });
  });
}

function productionBundle(pageDir, outDir) {
  const req = createRequire(import.meta.url);
  const esbuild = req('esbuild');
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.mkdirSync(outDir, { recursive: true });
  const htmlPath = path.join(pageDir, 'index.html');
  let html = fs.readFileSync(htmlPath, 'utf8');
  const scriptRe = /<script\b[^>]*type=["']module["'][^>]*src=["']([^"']+)["'][^>]*><\/script>/g;
  const cssRe = /<link\b[^>]*rel=["']stylesheet["'][^>]*href=["']([^"']+)["'][^>]*>/g;
  let scriptIdx = 0;
  html = html.replace(scriptRe, (_, src) => {
    scriptIdx += 1;
    const outFile = `app-${scriptIdx}.js`;
    esbuild.buildSync({
      entryPoints: [path.resolve(pageDir, src)],
      bundle: true,
      minify: true,
      format: 'esm',
      outfile: path.join(outDir, outFile),
    });
    return `<script type="module" src="./${outFile}"></script>`;
  });
  let cssIdx = 0;
  html = html.replace(cssRe, (_, href) => {
    cssIdx += 1;
    const outFile = `style-${cssIdx}.css`;
    esbuild.buildSync({
      entryPoints: [path.resolve(pageDir, href)],
      bundle: true,
      minify: true,
      outfile: path.join(outDir, outFile),
    });
    return `<link rel="stylesheet" href="./${outFile}">`;
  });
  fs.writeFileSync(path.join(outDir, 'index.html'), html);
  return outDir;
}

function shippedBytes(rootDir) {
  const byKind = { js: { bytes: 0, gzipBytes: 0 }, css: { bytes: 0, gzipBytes: 0 }, html: { bytes: 0, gzipBytes: 0 } };
  const walk = (dir) => {
    for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, ent.name);
      if (ent.isDirectory()) walk(p);
      else {
        const ext = path.extname(ent.name);
        const kind = ext === '.js' || ext === '.mjs' ? 'js' : ext === '.css' ? 'css' : ext === '.html' ? 'html' : null;
        if (!kind) continue;
        const buf = fs.readFileSync(p);
        byKind[kind].bytes += buf.length;
        byKind[kind].gzipBytes += zlib.gzipSync(buf, { level: 9 }).length;
      }
    }
  };
  walk(rootDir);
  byKind.total = {
    bytes: byKind.js.bytes + byKind.css.bytes + byKind.html.bytes,
    gzipBytes: byKind.js.gzipBytes + byKind.css.gzipBytes + byKind.html.gzipBytes,
  };
  return byKind;
}

function serveDir(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
      let filePath = path.join(rootDir, urlPath === '/' ? 'index.html' : urlPath);
      if (fs.existsSync(filePath) && fs.statSync(filePath).isDirectory()) {
        filePath = path.join(filePath, 'index.html');
      }
      if (!filePath.startsWith(rootDir) || !fs.existsSync(filePath)) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      res.writeHead(200, { 'Content-Type': MIME[path.extname(filePath)] || 'application/octet-stream' });
      fs.createReadStream(filePath).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      resolve({ server, url: `http://127.0.0.1:${port}` });
    });
  });
}

function verifyProbeReceipt(agentId, agent) {
  const receipt = readJson(path.join(PROBES_DIR, `${agentId}.json`));
  if (!receipt || !receipt.ok) {
    throw new Error(`Agent "${agentId}" has no passing probe receipt; run: node stage3/runner/run.mjs probe`);
  }
  if (receipt.model !== agent.model || receipt.effort !== agent.effort || receipt.cli !== agent.cli) {
    throw new Error(
      `Probe receipt for "${agentId}" (${receipt.cli}/${receipt.model}/${receipt.effort}) does not match config (${agent.cli}/${agent.model}/${agent.effort})`,
    );
  }
  if (receipt.sandbox !== sandboxFingerprint()) {
    throw new Error(
      `Probe receipt for "${agentId}" was earned in a different sandbox (runner/adapters.mjs has changed since); run the probe again`,
    );
  }
  return receipt;
}

function briefForArm(config, armId) {
  const raw = fs.readFileSync(taskFile(config, config.task.briefPath), 'utf8');
  const delivery = config.deliveries[config.arms[armId].delivery];
  if (raw.includes(DELIVERY_MARK)) {
    return raw.replace(DELIVERY_MARK, delivery.brief.join('\n'));
  }
  return raw;
}

function taskFile(config, name) {
  if (config.mode !== 'scored') return path.resolve(STAGE3, name);
  if (typeof name !== 'string' || !name) throw new Error('Missing approved task path');
  const root = fs.realpathSync(config.task.inputRoot);
  const file = fs.realpathSync(path.resolve(root, name));
  if (!file.startsWith(root + path.sep)) throw new Error('Task input must be inside the approved private root');
  const taskRoot = path.join(root, 'task');
  if (file !== taskRoot && !file.startsWith(taskRoot + path.sep)) {
    throw new Error('Task input must be inside task/, separate from run state');
  }
  return file;
}

function sealedRoot(config) {
  return config.mode === 'scored'
    ? taskFile(config, config.task.sealedSubdir || 'task')
    : path.join(STATE, config.task.sealedSubdir || 'sealed');
}

function cloneSnapshot(sourceDir, targetDir, sha) {
  if (!/^[a-f0-9]{40}$/.test(sha || '')) throw new Error('Snapshot requires a full SHA');
  must('git', ['clone', '-q', '--no-hardlinks', '--no-checkout', sourceDir, targetDir]);
  must('git', ['checkout', '-q', '-B', 'work', sha], { cwd: targetDir });
  must('git', ['remote', 'remove', 'origin'], { cwd: targetDir });
  const actual = must('git', ['rev-parse', 'HEAD'], { cwd: targetDir }).trim();
  if (actual !== sha || must('git', ['status', '--porcelain'], { cwd: targetDir }).trim()) {
    throw new Error('Snapshot did not resolve to the exact clean recorded commit');
  }
  return actual;
}

function gateStage(link) {
  return link === 'repair' ? 'change2' : link;
}

function expectedGates(config, link) {
  const gates = config.requiredGates
    || readJson(path.join(sealedRoot(config), 'checks', config.task.app, 'gates.json'));
  const list = gates?.[gateStage(link)];
  if (config.mode === 'scored' && (!Array.isArray(list) || !list.length
    || new Set(list).size !== list.length || list.some((id) => typeof id !== 'string' || !id))) {
    throw new Error('Scored run requires a frozen, nonempty set of gate IDs for the step');
  }
  return list;
}

function validateGateResult(checked, checkExit, requiredGateIds) {
  const fault = (harnessFault) => ({ pass: false, failedGates: [], harnessFault });
  const gate = checked?.gate;
  if (!Array.isArray(gate) || gate.length === 0) return fault('missing or empty gate results');
  if (gate.some((g) => !g || typeof g.id !== 'string' || !g.id || typeof g.pass !== 'boolean')) {
    return fault('malformed gate results');
  }
  const ids = new Set(gate.map((g) => g.id));
  if (ids.size !== gate.length) return fault('duplicate gate results');
  if (requiredGateIds && (ids.size !== requiredGateIds.length || requiredGateIds.some((id) => !ids.has(id)))) {
    return fault('gate results do not match the frozen gate IDs');
  }
  const failedGates = gate.filter((g) => !g.pass).map((g) => g.id);
  if (checkExit !== 0 && !failedGates.length) return fault('checker exited nonzero with no recorded failure');
  if (checkExit === null || checkExit === undefined) return fault('checker did not finish normally');
  if (checked.pass === false && !failedGates.length) return fault('checker verdict and gate results disagree');
  return { pass: checkExit === 0 && failedGates.length === 0, failedGates, harnessFault: null };
}

/**
 * Runs the hidden checks for one step against a served page and validates what they report.
 * Scoring and the freeze-time controls both go through here, so a control exercises the same
 * path a submission does.
 */
async function runGateCheck(config, { url, stage, outFile }) {
  const checkScript = path.join(sealedRoot(config), 'checks', config.task.app, 'check.mjs');
  fs.rmSync(outFile, { force: true });
  const res = await shAsync(
    process.execPath,
    [checkScript, '--url', url, '--stage', stage, '--out', outFile],
    { timeout: 20 * 60_000 },
  );
  let checked;
  try { checked = readJson(outFile); } catch { /* malformed output is a harness fault */ }
  const verdict = validateGateResult(checked, res.timedOut ? null : res.code, expectedGates(config, stage));
  return { checkExit: res.code, gate: Array.isArray(checked?.gate) ? checked.gate : null, verdict };
}

/** Puts the pinned starter, the simulator and the brief in `repoDir`: the state a release starts from. */
function installStarter(config, armId, repoDir) {
  const arm = config.arms[armId];
  must('git', ['clone', '-q', '--no-hardlinks', resolvePath(arm.localPath), repoDir]);
  must('git', ['checkout', '-q', arm.commit], { cwd: repoDir });
  must('git', ['remote', 'remove', 'origin'], { cwd: repoDir });
  const simDest = path.join(repoDir, config.task.simDir, config.task.simFile);
  fs.mkdirSync(path.dirname(simDest), { recursive: true });
  fs.copyFileSync(taskFile(config, config.task.simPath), simDest);
  fs.writeFileSync(path.join(repoDir, 'BRIEF.md'), briefForArm(config, armId));
}

const BOUNDARY_FILES = ['tool/check_boundaries.mjs', 'tool/architecture.json'];

/** The boundary checker and its policy as the pinned starter commit has them, or null. */
function pinnedBoundaryFiles(arm) {
  if (typeof arm?.localPath !== 'string' || !/^[a-f0-9]{40}$/.test(arm.commit || '')) return null;
  const files = {};
  for (const name of BOUNDARY_FILES) {
    const res = spawnSync('git', ['show', `${arm.commit}:${name}`], {
      cwd: resolvePath(arm.localPath), maxBuffer: 16 * 1024 * 1024,
    });
    if (res.status !== 0) return null;
    files[name] = res.stdout;
  }
  return files;
}

/**
 * Static boundary check (Rule 3). The checker and its policy come from the pinned starter
 * commit, never from the submission: a builder who deletes, edits or loosens them changes
 * nothing, and `replaced` records that they tried. Call it after delivery, because the React
 * checker imports a package that exists only once the dependencies are installed.
 *
 * A checker that reports violations is a candidate failure. One that stops any other way
 * (a crash, a missing package, a timeout) is a harness fault and never counts against a starter.
 */
function checkBoundaries(config, armId, workDir) {
  const scored = config.mode === 'scored';
  const pinned = pinnedBoundaryFiles(config.arms[armId]);
  if (!pinned) {
    return scored
      ? { ran: false, pass: false, replaced: [], output: '', harnessFault: 'the pinned starter has no boundary checker' }
      : { ran: false, pass: true, replaced: [], output: '' };
  }
  const toolDir = path.join(workDir, 'tool');
  if (fs.existsSync(toolDir) && !fs.lstatSync(toolDir).isDirectory()) fs.rmSync(toolDir, { force: true });
  fs.mkdirSync(toolDir, { recursive: true });
  const replaced = [];
  for (const [name, bytes] of Object.entries(pinned)) {
    const target = path.join(workDir, name);
    let same = false;
    try { same = fs.lstatSync(target).isFile() && fs.readFileSync(target).equals(bytes); } catch { /* absent */ }
    if (same) continue;
    replaced.push(name);
    fs.rmSync(target, { recursive: true, force: true });
    fs.writeFileSync(target, bytes);
  }
  const command = scored
    ? sandboxedForCli(workDir, 'none')('node', ['tool/check_boundaries.mjs'])
    : [process.execPath, ['tool/check_boundaries.mjs']];
  const res = sh(...command, { cwd: workDir, timeout: 60_000 });
  if (res.code === 0) return { ran: true, pass: true, replaced, output: '' };
  const output = res.out.slice(-1000);
  if (res.code === 1 && /\b\d+ boundary violation\(s\)/.test(res.out)) return { ran: true, pass: false, replaced, output };
  return { ran: true, pass: false, replaced, output, harnessFault: 'the boundary checker did not finish normally' };
}

function deliverWork(config, workDir, armId, stepsLog) {
  const delivery = config.deliveries[config.arms[armId].delivery];
  const box =
    process.env.STAGE3_TEST_NO_SANDBOX === '1'
      ? (c, a) => [c, a]
      : sandboxedForCli(workDir, 'none');
  let ok = true;
  for (const [command, ...args] of delivery.steps) {
    const step = sh(...box(command, args), { cwd: workDir, timeout: 10 * 60_000 });
    stepsLog.push({ command: [command, ...args].join(' '), code: step.code, tail: step.code === 0 ? '' : step.out.slice(-1000) });
    if (step.code !== 0) {
      ok = false;
      break;
    }
  }
  const root = path.join(workDir, delivery.serveRoot);
  const built = ok && fs.existsSync(path.join(root, delivery.openPath, 'index.html'));
  if (!built || delivery.production !== 'harness-bundle') {
    return { root, openPath: delivery.openPath, built };
  }
  try {
    const out = productionBundle(path.join(root, delivery.openPath), path.join(workDir, '.production'));
    stepsLog.push({ command: 'harness production bundle', code: 0, tail: '' });
    return { root: out, openPath: '/', built: true };
  } catch (err) {
    stepsLog.push({ command: 'harness production bundle', code: 1, tail: String(err.message || err).slice(-1000) });
    return { root, openPath: delivery.openPath, built: false };
  }
}

async function runLink(config, assignment) {
  const { agentId, armId, rep, link } = assignment;
  const runDir = path.join(RUNS_DIR, `${config.task.app}-${agentId}-${armId}-${rep}`);
  fs.mkdirSync(runDir, { recursive: true });
  const lock = path.join(runDir, `${link}.prepare.lock`);
  fs.mkdirSync(lock);
  try {
    if (fs.existsSync(path.join(runDir, `${link}.ledger.json`)) || fs.existsSync(path.join(runDir, `${link}.json`))) {
      throw new Error('Refusing to replace an already launched or submitted step');
    }
    return await runLinkUnlocked(config, assignment);
  } finally {
    fs.rmdirSync(lock);
  }
}

async function runLinkUnlocked(config, { agentId, armId, rep, link }) {
  const agent = config.agents[agentId];
  const arm = config.arms[armId];
  if (!agent) throw new Error(`Unknown agent: ${agentId}`);
  if (!arm) throw new Error(`Unknown arm: ${armId}`);
  const probe = verifyProbeReceipt(agentId, agent);
  if (config.mode === 'scored' && probe.isolated !== true) throw new Error('Missing verified isolation receipt');

  if (typeof config.limits.maxLoadPerCoreAtLaunch === 'number') {
    const lpc = loadPerCore();
    if (lpc > config.limits.maxLoadPerCoreAtLaunch) {
      const error = new Error(`Machine too busy to launch: load per core ${lpc.toFixed(2)}`);
      error.exitCode = 3;
      throw error;
    }
  }

  const runId = `${config.task.app}-${agentId}-${armId}-${rep}`;
  const runDir = path.join(RUNS_DIR, runId);
  const repoDir = path.join(runDir, `repo-${link}`);
  const linkIndex = config.links.indexOf(link);

  fs.rmSync(repoDir, { recursive: true, force: true });
  fs.mkdirSync(runDir, { recursive: true });

  if (linkIndex === 0 && link === 'diagnose') {
    installInheritedApp(config, armId, repoDir);
    plantFault(config, armId, repoDir);
  } else if (linkIndex === 0) {
    installStarter(config, armId, repoDir);
  } else {
    const prevLink = config.links[linkIndex - 1];
    const prevRec = readJson(path.join(runDir, `${prevLink}.json`));
    const prevScore = readJson(path.join(runDir, `score.${prevLink}.json`));
    if (!prevRec?.submitted || !prevScore?.pass || prevScore.scoredCommit !== prevRec.submitted) {
      throw new Error(`Previous step ${prevLink} has not passed on its submitted commit`);
    }
    const prevRepo = path.join(runDir, `repo-${prevLink}`);
    cloneSnapshot(prevRepo, repoDir, link === 'repair' ? prevRec.base : prevRec.submitted);
    if (link === 'diagnose') {
      plantFault(config, armId, repoDir);
    } else if (link === 'repair') {
      const repro = must('git', ['show', `${prevRec.submitted}:REPRO.json`], { cwd: prevRepo });
      if (shaText(repro) !== prevScore.diagnosis?.reproSha256) {
        throw new Error('Diagnosis receipt does not match the submitted reproduction');
      }
      fs.writeFileSync(path.join(repoDir, 'REPRO.json'), repro);
    } else {
      const changePath = path.join(sealedRoot(config), 'changes', `${config.task.app}-change-${link.slice(-1)}.md`);
      fs.writeFileSync(path.join(repoDir, 'CHANGE.md'), fs.readFileSync(changePath, 'utf8'));
    }
  }

  if (config.mode === 'scored') startWorkerHistory(repoDir);
  must('git', ['config', 'user.email', 'bench@local'], { cwd: repoDir });
  must('git', ['config', 'user.name', 'Stage3 Bench'], { cwd: repoDir });
  must('git', ['add', '-A'], { cwd: repoDir });
  must('git', ['commit', '-q', '-m', `base:${link}`, '--allow-empty'], { cwd: repoDir });
  const baseSha = must('git', ['rev-parse', 'HEAD'], { cwd: repoDir }).trim();

  if (config.mode === 'scored') {
    if (agent.cli === 'openai-api') {
      const adapter = path.join(HERE, 'openai_api_agent.mjs');
      if (agent.adapterPath !== 'runner/openai_api_agent.mjs' || sha256(adapter) !== agent.adapterSha256) {
        throw new Error('OpenAI API adapter does not match its approved pin');
      }
    } else {
      if (typeof agent.cliVersion !== 'string' || !agent.cliVersion) throw new Error('Missing pinned CLI version');
      const version = sh(...sandboxedForCli(repoDir, agent.cli)(agent.cli, ['--version']),
        { cwd: repoDir, timeout: 25_000 });
      if (version.code !== 0 || !version.out.split(/[^0-9.]+/).includes(agent.cliVersion)) {
        throw new Error('Installed CLI does not match its approved pin');
      }
    }
  }

  const capUsd = config.assignmentCapsUsd[link];
  const timeoutMinutes = config.limits[{
    release: 'buildMinutes', change1: 'changeMinutes', change2: 'changeMinutes',
    diagnose: 'diagnoseMinutes', repair: 'repairMinutes',
  }[link]];
  const reservation = reserveAssignmentBudget({
    runId,
    stepId: link,
    provider: agent.provider,
    providerCapUsd: config.providerCapsUsd[agent.provider],
    capUsd,
  });

  const prompt =
    link === 'release'
      ? 'Read AGENTS.md and BRIEF.md in this repository and build the complete application. Verify it passes the starter checks and works in a real browser. Do not touch the supplied simulator file.'
      : link === 'diagnose'
        ? 'Read SYMPTOM.md and demonstrate the ordinary application defect. Do not edit the application. Submit only the declarative REPRO.json described in SYMPTOM.md.'
        : link === 'repair'
          ? 'Fix the application behavior demonstrated by the supplied REPRO.json. Do not modify the reproduction or supplied simulator.'
          : 'Read AGENTS.md, BRIEF.md, and CHANGE.md in this repository and implement the requested change without breaking existing behavior. Verify in a real browser. Do not touch the supplied simulator file.';

  const loadBefore = os.loadavg();
  const agentResult = await runSandboxedAgent(agent, prompt, {
    cwd: repoDir,
    capUsd,
    timeoutMinutes,
    logFile: path.join(runDir, `${link}.events.jsonl`),
    pricing: agent.pricing,
  });
  const loadAfter = os.loadavg();

  must('git', ['add', '-A'], { cwd: repoDir });
  must('git', ['commit', '-q', '-m', `submitted:${link}`, '--allow-empty'], { cwd: repoDir });
  const submittedSha = must('git', ['rev-parse', 'HEAD'], { cwd: repoDir }).trim();

  finalizeAssignmentBudget(reservation.ledgerFile, {
    costUsd: agentResult.costUsd,
    costSource: agentResult.costSource,
    ended: agentResult.ended,
  });

  const linkRecord = {
    runId,
    agentId,
    provider: agent.provider,
    cli: agent.cli,
    model: agent.model,
    effort: agent.effort,
    armId,
    rep,
    link,
    starterCommit: arm.commit,
    capUsd,
    base: baseSha,
    submitted: submittedSha,
    loadBefore,
    loadAfter,
    agent: agentResult,
  };
  writeJson(path.join(runDir, `${link}.json`), linkRecord);
  console.log(JSON.stringify({ runId, link, ended: agentResult.ended, costUsd: agentResult.costUsd, wallSeconds: agentResult.wallSeconds }));
  return linkRecord;
}

function shaText(text) {
  return crypto.createHash('sha256').update(text).digest('hex');
}

/** A repair benchmark starts from a fixed app the agent did not write, not from its own earlier work. */
function startsFromInheritedApp(config) {
  return config.links[0] === 'diagnose';
}

/**
 * The pinned starter with the approved inherited app laid over it: the clean app of a repair
 * benchmark. The app may add to the starter but may not change what the starter ships, its
 * tooling or the supplied service, so both arms inherit the same kind of thing.
 */
function installInheritedApp(config, armId, repoDir) {
  const fault = faultFor(config, armId);
  if (typeof fault.inheritedPath !== 'string' || !fault.inheritedPath) {
    throw new Error('A repair benchmark needs an inherited app (inheritedPath) for each arm');
  }
  const source = taskFile(config, fault.inheritedPath);
  if (!fs.statSync(source).isDirectory()) throw new Error('inheritedPath must be a directory');
  installStarter(config, armId, repoDir);
  // Each top-level entry the app supplies replaces the starter's, so files the app removed stay removed.
  for (const entry of fs.readdirSync(source)) {
    if (entry === '.git') throw new Error('The inherited app must be a plain source tree');
    fs.rmSync(path.join(repoDir, entry), { recursive: true, force: true });
    fs.cpSync(path.join(source, entry), path.join(repoDir, entry), { recursive: true });
  }
  const touched = must('git', ['status', '--porcelain', '--', 'packages', 'tool'], { cwd: repoDir }).trim();
  if (touched) throw new Error('The inherited app must not change the starter packages or tooling');
  const simPath = path.join(repoDir, config.task.simDir, config.task.simFile);
  if (!fs.existsSync(simPath) || sha256(simPath) !== sha256(taskFile(config, config.task.simPath))) {
    throw new Error('The inherited app must carry the supplied service unchanged');
  }
}

/** Plants the approved fault in `repoDir` and leaves the public symptom beside it. */
function plantFault(config, armId, repoDir) {
  const fault = faultFor(config, armId);
  const patch = taskFile(config, fault.patchPath);
  must('git', ['apply', '--check', patch], { cwd: repoDir });
  must('git', ['apply', patch], { cwd: repoDir });
  fs.writeFileSync(path.join(repoDir, 'SYMPTOM.md'), fs.readFileSync(taskFile(config, fault.symptomPath), 'utf8'));
}

function faultFor(config, armId) {
  const value = config.task.diagnosis?.faultsByArm?.[armId];
  if (!value || ['patchPath', 'symptomPath', 'checkPath', 'assertionId']
    .some((key) => typeof value[key] !== 'string' || !value[key])) {
    throw new Error('The approved task must define the fault, public symptom, checker and assertion ID for each arm');
  }
  return value;
}

function readRepro(workDir) {
  return readReproFile(path.join(workDir, 'REPRO.json'));
}

function readReproFile(filename) {
  const st = fs.lstatSync(filename);
  if (!st.isFile() || st.size > 32 * 1024) throw new Error('REPRO.json must be a regular file of at most 32 KiB');
  const text = fs.readFileSync(filename, 'utf8');
  const spec = JSON.parse(text);
  if (!spec || Array.isArray(spec) || typeof spec !== 'object') throw new Error('REPRO.json must contain an object');
  return text;
}

async function observeDiagnosis(config, { fault, url, reproText, runDir, label }) {
  // The only thing from the submission passed to the trusted checker is JSON, not executable code.
  // The app itself runs in the checker browser and is never allowed to write the check receipt.
  const checkPath = taskFile(config, fault.checkPath);
  const inputs = fs.mkdtempSync(path.join(runDir, 'diagnosis-input-'));
  try {
    const repro = path.join(inputs, 'REPRO.json');
    const out = path.join(inputs, 'observation.json');
    fs.writeFileSync(repro, reproText, { mode: 0o600 });
    const check = await shAsync(process.execPath, [checkPath, '--url', url, '--repro', repro, '--out', out], { timeout: 120_000 });
    let observed;
    try { observed = readJson(out); } catch { /* malformed result */ }
    if (check.code !== 0 || check.timedOut) {
      return { harnessFault: `${label} checker did not finish normally`, pass: null };
    }
    if (observed?.outcome === 'invalid-repro') {
      return { invalidRepro: true, pass: null };
    }
    if (observed?.outcome !== 'assertion' || observed.assertionId !== fault.assertionId
      || typeof observed.pass !== 'boolean') {
      return { harnessFault: `${label} did not record the expected assertion`, pass: null };
    }
    return { assertionId: observed.assertionId, pass: observed.pass };
  } finally {
    fs.rmSync(inputs, { recursive: true, force: true });
  }
}

async function observeSnapshot(config, args) {
  const delivery = deliverWork(config, args.workDir, args.armId, []);
  if (!delivery.built) return { harnessFault: `${args.label} control did not build`, pass: null };
  const { server, url } = await serveDir(fs.realpathSync(delivery.root));
  try {
    return await observeDiagnosis(config, { ...args, url: `${url}${delivery.openPath}` });
  } finally {
    await new Promise((resolve) => { server.close(resolve); server.closeAllConnections?.(); });
  }
}

async function scoreDiagnosis(config, { runId, agentId, armId, rep, link, runDir, workDir, linkRec }) {
  const fault = faultFor(config, armId);
  let reproText;
  let outcome;
  let harnessFault = null;
  let faulted;
  let clean;
  const changed = must('git', ['diff', '--name-only', linkRec.base, linkRec.submitted], { cwd: workDir }).trim();
  try { if (changed === 'REPRO.json') reproText = readRepro(workDir); } catch { /* invalid candidate test */ }
  if (!reproText) {
    outcome = 'candidate-failure';
  } else {
    const inherited = startsFromInheritedApp(config);
    const cleanRec = inherited ? null : readJson(path.join(runDir, 'change2.json'));
    if (!inherited && !cleanRec?.submitted) throw new Error('The diagnosis has no pinned clean control');
    const temp = fs.mkdtempSync(path.join(runDir, 'diagnosis-control-'));
    try {
      const cleanWorkDir = path.join(temp, 'app');
      if (inherited) installInheritedApp(config, armId, cleanWorkDir);
      else cloneSnapshot(path.join(runDir, 'repo-change2'), cleanWorkDir, cleanRec.submitted);
      faulted = await observeSnapshot(config, { fault, armId, runDir, workDir, label: 'faulted', reproText });
      clean = await observeSnapshot(config, { fault, armId, runDir, workDir: cleanWorkDir, label: 'clean', reproText });
      harnessFault = faulted.harnessFault || clean.harnessFault || null;
      outcome = harnessFault ? 'harness-fault' : faulted.pass === false && clean.pass === true ? 'completed' : 'candidate-failure';
    } finally {
      fs.rmSync(temp, { recursive: true, force: true });
    }
  }
  const score = {
    runId, agentId, armId, rep, link, scoredCommit: linkRec.submitted,
    pass: outcome === 'completed', outcome, harnessFault,
    diagnosis: { reproSha256: reproText ? shaText(reproText) : null, faulted, clean },
  };
  writeJson(path.join(runDir, 'score.diagnose.json'), score);
  console.log(JSON.stringify(score));
  return score;
}

async function checkRepair(config, { armId, runDir, workDir, url }) {
  const diagnosis = readJson(path.join(runDir, 'score.diagnose.json'));
  if (!diagnosis?.pass) return { pass: false, harnessFault: 'repair has no verified diagnosis receipt' };
  let reproText;
  try { reproText = readRepro(workDir); } catch { return { pass: false, reason: 'invalid-repro' }; }
  if (shaText(reproText) !== diagnosis.diagnosis?.reproSha256) {
    return { pass: false, reason: 'reproduction-changed' };
  }
  const observed = await observeDiagnosis(config, { fault: faultFor(config, armId), url, reproText, runDir, label: 'repair' });
  return { ...observed, pass: observed.pass === true };
}

async function scoreLink(config, { agentId, armId, rep, link }) {
  const runId = `${config.task.app}-${agentId}-${armId}-${rep}`;
  const runDir = path.join(RUNS_DIR, runId);
  const linkRec = readJson(path.join(runDir, `${link}.json`));
  if (!linkRec?.submitted) throw new Error(`Missing submitted commit for ${runId}/${link}`);

  const workDir = path.join(runDir, `score-${link}`);
  fs.rmSync(workDir, { recursive: true, force: true });
  cloneSnapshot(path.join(runDir, `repo-${link}`), workDir, linkRec.submitted);
  if (link === 'diagnose') return scoreDiagnosis(config, { runId, agentId, armId, rep, link, runDir, workDir, linkRec });

  const simSrc = taskFile(config, config.task.simPath);
  const simPath = path.join(workDir, config.task.simDir, config.task.simFile);
  const simUnmodified = fs.existsSync(simPath) && sha256(simPath) === sha256(simSrc);
  const churn = measureRepoChurn(workDir, linkRec.base, linkRec.submitted);

  // App-source __sim check.
  const notApp = [
    path.join(config.task.simDir, config.task.simFile),
    '*.md', '**/test/**', '**/tests/**', '**/*.test.*', 'tool/**', 'scripts/**',
  ].map((p) => `:(exclude,glob)${p}`);
  const simRefs = sh('git', ['grep', '-n', '-I', '__sim', 'HEAD', '--', '.', ...notApp], { cwd: workDir })
    .out.split('\n')
    .filter(Boolean);

  // Forbidden dependencies check.
  const pkgJsonPath = path.join(workDir, 'package.json');
  const forbiddenDeps = [];
  if (fs.existsSync(pkgJsonPath)) {
    const pkg = readJson(pkgJsonPath);
    const deps = { ...(pkg?.dependencies || {}), ...(pkg?.devDependencies || {}) };
    for (const name of Object.keys(deps)) {
      if (FORBIDDEN_DEPS.test(name) && !(config.arms[armId].delivery === 'npm' && (name === 'react' || name === 'react-dom'))) {
        forbiddenDeps.push(name);
      }
    }
  }

  const steps = [];
  const { root: distDir, openPath, built } = deliverWork(config, workDir, armId, steps);
  const shipped = built ? shippedBytes(distDir) : null;

  // After delivery: see checkBoundaries.
  const boundaries = built
    ? checkBoundaries(config, armId, workDir)
    : { ran: false, pass: false, replaced: [], output: 'not built' };

  let gate = null;
  let gatePass = false;
  let checkExit = null;
  let repair = null;
  let harnessFault = boundaries.harnessFault ?? null;
  if (built) {
    const { server, url } = await serveDir(fs.realpathSync(distDir));
    try {
      const checked = await runGateCheck(config, {
        url: `${url}${openPath}`, stage: gateStage(link), outFile: path.join(runDir, `check.${link}.json`),
      });
      checkExit = checked.checkExit;
      harnessFault = harnessFault || checked.verdict.harnessFault;
      gate = checked.gate;
      gatePass = checked.verdict.pass;
      if (gatePass && link === 'repair') {
        repair = await checkRepair(config, { armId, runDir, workDir, url: `${url}${openPath}`, linkRec });
        if (repair.harnessFault) harnessFault = harnessFault || repair.harnessFault;
      }
    } finally {
      server.close();
    }
  }

  const failedGates = gate ? gate.filter((g) => !g?.pass).map((g) => g?.id ?? null) : [];
  const pass = Boolean(
    !harnessFault &&
      built &&
      simUnmodified &&
      simRefs.length === 0 &&
      forbiddenDeps.length === 0 &&
      boundaries.pass &&
      gatePass &&
      (link !== 'repair' || repair?.pass),
  );
  const outcome = harnessFault ? 'harness-fault' : pass ? 'completed' : 'candidate-failure';

  const score = {
    runId,
    agentId,
    armId,
    rep,
    link,
    scoredCommit: linkRec.submitted,
    pass,
    outcome,
    harnessFault,
    built,
    simUnmodified,
    simHandleReferences: simRefs,
    forbiddenDependencies: forbiddenDeps,
    boundaries,
    churn,
    shipped,
    steps,
    checkExit,
    ...(repair ? { repair } : {}),
    gatesPassed: gate ? gate.length - failedGates.length : 0,
    gatesTotal: gate ? gate.length : 0,
    failedGates,
  };
  writeJson(path.join(runDir, `score.${link}.json`), score);
  console.log(JSON.stringify({ runId, link, pass, outcome, gatesPassed: score.gatesPassed, gatesTotal: score.gatesTotal, failedGates }));
  return score;
}

const GATE_STAGES = ['release', 'change1', 'change2'];

// A reference app that serves every step from one directory picks the step from its query string.
const validControlQuery = (query) => query === undefined || (typeof query === 'string' && /^[A-Za-z0-9=&_.~%-]+$/.test(query));
const controlUrl = (url, query) => `${url}/${query ? `?${query}` : ''}`;
function declaredControls(config) {
  const list = config.task?.controls;
  if (list === undefined || list === null) return [];
  if (!Array.isArray(list)) throw new Error('task.controls must be a list');
  const seen = new Set();
  for (const c of list) {
    const intended = c?.failedGates;
    if (!c || typeof c.id !== 'string' || !/^[a-z0-9-]+$/.test(c.id) || seen.has(c.id)
      || typeof c.path !== 'string' || !c.path || !GATE_STAGES.includes(c.stage)
      || !['pass', 'fail'].includes(c.expect) || !validControlQuery(c.query)
      || (intended !== undefined && (c.expect !== 'fail' || !Array.isArray(intended) || !intended.length
        || intended.some((id) => typeof id !== 'string' || !id)))) {
      throw new Error('Each control needs a unique id, a path, a stage (release, change1 or change2) and expect "pass" or "fail"; a failing control may list the failedGates it must fail, and any control may give a query such as "stage=change1"');
    }
    seen.add(c.id);
  }
  return list;
}

function controlDir(config, name) {
  const dir = taskFile(config, name);
  if (!fs.existsSync(dir) || !fs.statSync(dir).isDirectory() || !fs.existsSync(path.join(dir, 'index.html'))) {
    throw new Error(`A control must be a directory with index.html at its root: ${name}`);
  }
  return fs.realpathSync(dir);
}

async function withServedDir(dir, fn) {
  const { server, url } = await serveDir(dir);
  try {
    return await fn(url);
  } finally {
    await new Promise((resolve) => { server.close(resolve); server.closeAllConnections?.(); });
  }
}

/** A reference app or planted fault from the task packet, served as it is and checked. */
async function runGateControl(config, control, workRoot) {
  const verdict = await withServedDir(controlDir(config, control.path), async (url) => (await runGateCheck(config, {
    url: controlUrl(url, control.query), stage: control.stage, outFile: path.join(workRoot, `gate-${control.id}.json`),
  })).verdict);
  return {
    id: control.id, path: control.path, ...(control.query ? { query: control.query } : {}), stage: control.stage, expect: control.expect,
    ...(control.failedGates ? { intendedGates: control.failedGates } : {}),
    pass: verdict.pass, failedGates: verdict.failedGates, harnessFault: verdict.harnessFault,
  };
}

/**
 * The pinned starter with nothing built on it, taken through the same setup, delivery,
 * boundary check and release checks as a submission. It has to build, pass its own boundary
 * check and fail the release checks.
 */
async function runStarterControl(config, armId, workRoot) {
  const workDir = path.join(workRoot, `starter-${armId}`);
  installStarter(config, armId, workDir);
  const steps = [];
  const delivery = deliverWork(config, workDir, armId, steps);
  const base = { armId, commit: config.arms[armId].commit };
  if (!delivery.built) return { ...base, built: false, steps };
  const boundaries = checkBoundaries(config, armId, workDir);
  const verdict = await withServedDir(fs.realpathSync(delivery.root), async (url) => (await runGateCheck(config, {
    url: `${url}${delivery.openPath}`, stage: 'release', outFile: path.join(workRoot, `starter-${armId}.json`),
  })).verdict);
  return {
    ...base, built: true,
    boundaries: { ran: boundaries.ran, pass: boundaries.pass, harnessFault: boundaries.harnessFault ?? null, output: boundaries.output },
    pass: verdict.pass, failedGateCount: verdict.failedGates.length, harnessFault: verdict.harnessFault,
  };
}

/**
 * A repair benchmark's inherited app, taken through the same delivery and checks as a submission.
 * Clean, it has to build, pass its boundary check, pass every check and pass the reference
 * reproduction. With the fault planted it has to build, fail the check the fault was planted for
 * and fail the reference reproduction on that assertion.
 */
async function runInheritedControl(config, armId, workRoot) {
  const fault = faultFor(config, armId);
  if (typeof fault.reproPath !== 'string' || !fault.reproPath) {
    throw new Error('An inherited-app fault needs a reference reproduction (reproPath)');
  }
  const reproText = readReproFile(taskFile(config, fault.reproPath));
  const observe = async (label, plant) => {
    const workDir = path.join(workRoot, `inherited-${armId}-${label}`);
    installInheritedApp(config, armId, workDir);
    if (plant) plantFault(config, armId, workDir);
    const delivery = deliverWork(config, workDir, armId, []);
    if (!delivery.built) return { built: false };
    const checked = checkBoundaries(config, armId, workDir);
    return withServedDir(fs.realpathSync(delivery.root), async (base) => {
      const url = `${base}${delivery.openPath}`;
      const verdict = (await runGateCheck(config, {
        url, stage: 'change2', outFile: path.join(workRoot, `inherited-${armId}-${label}.json`),
      })).verdict;
      const repro = await observeDiagnosis(config, { fault, url, reproText, runDir: workRoot, label: `${label} inherited app` });
      return {
        built: true,
        boundaries: { ran: checked.ran, pass: checked.pass, harnessFault: checked.harnessFault ?? null },
        gate: { pass: verdict.pass, failedGates: verdict.failedGates, harnessFault: verdict.harnessFault },
        repro,
      };
    });
  };
  const cleanApp = await observe('clean', false);
  const faultedApp = await observe('faulted', true);
  const notBuilt = (label) => ({ harnessFault: `the ${label} inherited app did not build`, pass: null });
  return {
    armId, assertionId: fault.assertionId, inherited: true, cleanApp, faultedApp,
    clean: cleanApp.repro ?? notBuilt('clean'), faulted: faultedApp.repro ?? notBuilt('faulted'),
  };
}

/** The fault checker run with a reference reproduction on a clean app and on a faulted one. */
async function runDiagnosisControl(config, armId, workRoot) {
  if (startsFromInheritedApp(config)) return runInheritedControl(config, armId, workRoot);
  const fault = faultFor(config, armId);
  const control = fault.control;
  if (!control) return { armId, missing: true };
  if (['reproPath', 'cleanPath', 'faultedPath'].some((key) => typeof control[key] !== 'string' || !control[key])
    || !validControlQuery(control.query)) {
    throw new Error('A fault control needs reproPath, cleanPath and faultedPath, and may give a query such as "stage=change1"');
  }
  const reproText = readReproFile(taskFile(config, control.reproPath));
  const observe = (name, label) => withServedDir(controlDir(config, name), (url) =>
    observeDiagnosis(config, { fault, url: controlUrl(url, control.query), reproText, runDir: workRoot, label }));
  const clean = await observe(control.cleanPath, 'clean control');
  const faulted = await observe(control.faultedPath, 'faulted control');
  return { armId, assertionId: fault.assertionId, clean, faulted };
}

/**
 * What the control results fail to show. An empty list means the checks were seen to accept
 * good work and reject bad work before any scored run.
 *
 * A scored freeze also needs: two reference apps at different paths that pass; for each of
 * release, change1 and change2 a control that passes and one that fails (the untouched starter
 * is the failing control for release); and a clean and faulted control for each arm's fault.
 */
export function controlProblems(config, { starters = [], gates = [], diagnosis = [] }) {
  const problems = [];
  for (const s of starters) {
    if (!s.built) {
      problems.push(`The untouched ${s.armId} starter does not build under the harness.`);
      continue;
    }
    if (s.boundaries.harnessFault || !s.boundaries.ran) {
      problems.push(`The boundary check cannot run on the untouched ${s.armId} starter (${s.boundaries.harnessFault || 'no checker'}).`);
    } else if (!s.boundaries.pass) {
      problems.push(`The untouched ${s.armId} starter fails its own boundary check.`);
    }
    if (s.harnessFault) {
      problems.push(`The release checks did not run normally on the untouched ${s.armId} starter (${s.harnessFault}).`);
    } else if (s.pass) {
      problems.push(`The untouched ${s.armId} starter passes the release checks, so they cannot tell finished work from none.`);
    }
  }
  for (const g of gates) {
    const missing = (g.intendedGates || []).filter((id) => !g.failedGates.includes(id));
    if (g.harnessFault) problems.push(`Control ${g.id}: the ${g.stage} checks did not run normally (${g.harnessFault}).`);
    else if (g.expect === 'pass' && !g.pass) problems.push(`Control ${g.id} should pass the ${g.stage} checks and fails ${g.failedGates.join(', ')}.`);
    else if (g.expect === 'fail' && g.pass) problems.push(`Control ${g.id} should fail the ${g.stage} checks and passes them.`);
    else if (missing.length) problems.push(`Control ${g.id} fails, but not the checks it was planted for: ${missing.join(', ')} passed.`);
  }
  for (const d of diagnosis) {
    if (d.inherited) {
      const { cleanApp: c, faultedApp: f } = d;
      if (c.built) {
        if (c.boundaries.harnessFault || !c.boundaries.ran) problems.push(`The boundary check cannot run on the clean ${d.armId} inherited app.`);
        else if (!c.boundaries.pass) problems.push(`The clean ${d.armId} inherited app fails its boundary check.`);
        if (c.gate.harnessFault) problems.push(`The checks did not run normally on the clean ${d.armId} inherited app (${c.gate.harnessFault}).`);
        else if (!c.gate.pass) problems.push(`The clean ${d.armId} inherited app fails ${c.gate.failedGates.join(', ')}.`);
      }
      if (f.built) {
        if (f.gate.harnessFault) problems.push(`The checks did not run normally on the faulted ${d.armId} inherited app (${f.gate.harnessFault}).`);
        else if (f.gate.pass) problems.push(`The faulted ${d.armId} inherited app passes every check.`);
        else if (!f.gate.failedGates.includes(d.assertionId)) {
          problems.push(`The faulted ${d.armId} inherited app fails, but not the check it was planted for (${d.assertionId}).`);
        }
      }
    }
    const fault = d.clean?.harnessFault || d.faulted?.harnessFault;
    if (d.missing) problems.push(`The ${d.armId} fault has no clean and faulted control.`);
    else if (fault) problems.push(`The ${d.armId} fault check did not run normally (${fault}).`);
    else if (d.clean.invalidRepro || d.faulted.invalidRepro) problems.push(`The ${d.armId} fault check rejects its own reference reproduction.`);
    else if (d.clean.pass !== true || d.faulted.pass !== false) {
      problems.push(`The ${d.armId} fault check does not tell its clean control from its faulted one (clean ${d.clean.pass}, faulted ${d.faulted.pass}).`);
    }
  }
  if (config.mode === 'scored') {
    for (const stage of GATE_STAGES.filter((s) => config.links.some((link) => gateStage(link) === s))) {
      // Two reference apps, each a different directory, have to pass every step the study scores.
      const passing = new Set(gates.filter((g) => g.stage === stage && g.expect === 'pass').map((g) => g.path));
      if (passing.size < 2) problems.push(`The ${stage} checks need two reference apps, at different paths, declared to pass.`);
      const fails = gates.some((g) => g.stage === stage && g.expect === 'fail') || (stage === 'release' && starters.length > 0);
      if (!fails) problems.push(`No control is declared to fail the ${stage} checks.`);
    }
  }
  return problems;
}

function hasControls(config) {
  return config.mode === 'scored' || config.task?.starterControls === true || declaredControls(config).length > 0
    || Object.values(config.task?.diagnosis?.faultsByArm || {}).some((fault) => fault?.control);
}

/**
 * Runs every control for this config and returns the results with `problems`. A scored config
 * always runs the untouched starters and each arm's fault control; a practice config runs what
 * it declares (`task.controls`, `task.starterControls`, a fault's `control`).
 */
export async function runControls(config) {
  const scored = config.mode === 'scored';
  const base = path.join(STATE, 'controls');
  fs.mkdirSync(base, { recursive: true });
  const workRoot = fs.mkdtempSync(path.join(base, 'run-'));
  try {
    const starters = [];
    if (scored || config.task?.starterControls === true) {
      for (const armId of Object.keys(config.arms)) starters.push(await runStarterControl(config, armId, workRoot));
    }
    const gates = [];
    for (const control of declaredControls(config)) gates.push(await runGateControl(config, control, workRoot));
    const diagnosis = [];
    const faults = config.task?.diagnosis?.faultsByArm;
    if (config.links.includes('diagnose')) {
      for (const armId of Object.keys(config.arms)) {
        if (scored || faults?.[armId]?.control) diagnosis.push(await runDiagnosisControl(config, armId, workRoot));
      }
    }
    const results = { starters, gates, diagnosis };
    return { ...results, problems: controlProblems(config, results) };
  } finally {
    fs.rmSync(workRoot, { recursive: true, force: true });
  }
}

/**
 * Inspects an existing run directory to determine where a chain should resume
 * after a transient load refusal (exit 3). Never re-runs a link that already
 * has a submitted commit or score receipt, preserving prior charges.
 */
export function planChainResume(links, runDir) {
  const skipped = [];
  for (const link of links) {
    const score = readJson(path.join(runDir, `score.${link}.json`));
    if (score) {
      if (score.pass) {
        skipped.push(link);
        continue;
      }
      return { done: true, skipped, nextLink: null, needRun: false, chainOutcome: score.outcome || 'candidate-failure', brokeAt: link };
    }
    const linkRec = readJson(path.join(runDir, `${link}.json`));
    if (linkRec?.submitted) {
      return { done: false, skipped, nextLink: link, needRun: false, chainOutcome: null, brokeAt: null };
    }
    return { done: false, skipped, nextLink: link, needRun: true, chainOutcome: null, brokeAt: null };
  }
  return { done: true, skipped, nextLink: null, needRun: false, chainOutcome: 'completed', brokeAt: null };
}

async function runChain(config, { agentId, armId, rep }) {
  const runId = `${config.task.app}-${agentId}-${armId}-${rep}`;
  const runDir = path.join(RUNS_DIR, runId);
  let chainOutcome = 'completed';
  let brokeAt = null;
  while (true) {
    const plan = planChainResume(config.links, runDir);
    if (plan.done) {
      chainOutcome = plan.chainOutcome;
      brokeAt = plan.brokeAt;
      break;
    }
    if (plan.needRun) {
      await runLink(config, { agentId, armId, rep, link: plan.nextLink });
    }
    const score = await scoreLink(config, { agentId, armId, rep, link: plan.nextLink });
    if (!score.pass) {
      chainOutcome = score.outcome;
      brokeAt = plan.nextLink;
      break;
    }
  }
  const summary = { runId, agentId, armId, rep, chainOutcome, brokeAt };
  writeJson(path.join(runDir, 'chain.json'), summary);
  console.log(JSON.stringify(summary));
  if (chainOutcome === 'harness-fault') process.exit(2);
  return summary;
}

function cmdPlan(config) {
  const records = loadAllLedgerRecords();
  const providers = {};
  for (const [provider, cap] of Object.entries(config.providerCapsUsd)) {
    providers[provider] = evaluateProviderBudget(records, provider, cap, 0);
  }
  const agents = Object.entries(config.agents).map(([id, a]) => ({
    id,
    provider: a.provider,
    cli: a.cli,
    model: a.model,
    effort: a.effort,
    probe: readJson(path.join(PROBES_DIR, `${id}.json`)),
  }));
  const arms = Object.keys(config.arms);
  const chainsPerAgent = arms.length * config.chainsPerArmPerAgent;
  console.log(
    JSON.stringify(
      {
        mode: config.mode,
        task: config.task,
        arms,
        agents,
        chainsPerAgent,
        totalChains: chainsPerAgent * Object.keys(config.agents).length,
        providers,
      },
      null,
      2,
    ),
  );
}

function cmdReport(config) {
  const records = loadAllLedgerRecords();
  const providers = {};
  for (const [provider, cap] of Object.entries(config.providerCapsUsd)) {
    providers[provider] = evaluateProviderBudget(records, provider, cap, 0);
  }
  const byAgentArm = {};
  if (fs.existsSync(RUNS_DIR)) {
    for (const runId of fs.readdirSync(RUNS_DIR).sort()) {
      const chain = readJson(path.join(RUNS_DIR, runId, 'chain.json'));
      if (!chain) continue;
      const key = `${chain.agentId}:${chain.armId}`;
      byAgentArm[key] ||= [];
      const linkFiles = fs.readdirSync(path.join(RUNS_DIR, runId)).filter((f) => f.endsWith('.ledger.json'));
      let spend = 0;
      let unknown = false;
      for (const f of linkFiles) {
        const rec = readJson(path.join(RUNS_DIR, runId, f));
        if (typeof rec?.costUsd === 'number') spend += rec.costUsd;
        else unknown = true;
      }
      byAgentArm[key].push({ outcome: chain.chainOutcome, spendUsd: unknown ? null : spend });
    }
  }
  const summary = {};
  for (const [key, chains] of Object.entries(byAgentArm)) {
    summary[key] = summarizeReliabilityAndCost(chains);
  }
  console.log(JSON.stringify({ mode: config.mode, providers, perAgentArm: summary }, null, 2));
}

/** True when a service listening on the host's 127.0.0.1 cannot be reached from the sandbox. */
async function hostLoopbackHidden(box) {
  const server = net.createServer((socket) => socket.destroy());
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address();
  try {
    const res = await shAsync(
      ...box('bash', ['-c', `if (exec 3<>/dev/tcp/127.0.0.1/${port}) 2>/dev/null; then echo LOOPBACK_REACHED; else echo LOOPBACK_HIDDEN; fi`]),
      { timeout: 60_000 },
    );
    return res.code === 0 && res.out.trim().endsWith('LOOPBACK_HIDDEN');
  } finally {
    server.close();
  }
}

async function cmdProbe(config) {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'stage3-probe-'));
  const results = {};
  try {
    for (const [id, agent] of Object.entries(config.agents)) {
      const probeDir = path.join(tmpDir, id);
      fs.mkdirSync(probeDir, { recursive: true });
      const box = sandboxedForCli(probeDir, agent.cli);
      const iso = spawnSync(
        ...box('bash', ['-c', 'test ! -e "$HOME/deco" && test ! -e "$HOME/.local/state/deco" && echo ISO_OK']),
        { encoding: 'utf8' },
      );
      const filesHidden = (iso.stdout || '').trim() === 'ISO_OK';
      // Only the Linux container separates the network; the macOS fallback does not claim to.
      const loopbackHidden = process.platform === 'linux' ? await hostLoopbackHidden(box) : null;
      const isolated = filesHidden && loopbackHidden !== false;
      const run = await runSandboxedAgent(agent, 'reply with ok', {
        cwd: probeDir,
        capUsd: 0.5,
        timeoutMinutes: 2,
        logFile: path.join(PROBES_DIR, `${id}.probe.log`),
        pricing: agent.pricing,
      });
      const receipt = {
        agentId: id,
        provider: agent.provider,
        cli: agent.cli,
        model: agent.model,
        effort: agent.effort,
        probedAt: new Date().toISOString(),
        host: os.hostname(),
        sandbox: sandboxFingerprint(),
        isolation: { filesHidden, hostLoopbackHidden: loopbackHidden },
        isolated,
        ok: isolated && run.exitCode === 0 && run.ended === 'success',
        exitCode: run.exitCode,
        ended: run.ended,
        wallSeconds: run.wallSeconds,
        tokens: run.tokens,
        costUsd: run.costUsd,
        costSource: run.costSource,
      };
      writeJson(path.join(PROBES_DIR, `${id}.json`), receipt);
      results[id] = receipt;
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
  console.log(JSON.stringify(results, null, 2));
  if (Object.values(results).some((r) => !r.ok)) process.exit(2);
}

function sealPath(config) {
  return config.mode === 'scored'
    ? path.join(config.task.inputRoot, 'SEALED.json')
    : path.resolve(STAGE3, config.sealFile || 'SEALED.pilot.json');
}

/** Every file of the runner that takes part in a run: all of it except the tests. */
function runnerFiles() {
  const files = {};
  for (const name of fs.readdirSync(HERE).sort()) {
    if (name.endsWith('.test.mjs') || !/\.(mjs|sh)$|^package(-lock)?\.json$/.test(name)) continue;
    files[`runner/${name}`] = sha256(path.join(HERE, name));
  }
  return files;
}

/**
 * A practice config that has been frozen may only run while its seal still matches: the seal
 * is meant to say which runner and config produced a result. (A scored run is held to its
 * freeze by the factory digest.) A config that was never frozen runs as before.
 */
function assertSealMatches(config, configPath) {
  const manifest = sealPath(config);
  const seal = readJson(manifest);
  if (!seal?.files || !Object.hasOwn(seal.files, path.relative(STAGE3, configPath))) return;
  const changed = Object.entries(seal.files)
    .filter(([name, hash]) => {
      const file = path.resolve(STAGE3, name);
      return !fs.existsSync(file) || sha256(file) !== hash;
    })
    .map(([name]) => name);
  if (changed.length) {
    throw new Error(`${path.basename(manifest)} no longer matches ${changed.join(', ')}; freeze again before running`);
  }
}

async function cmdFreeze(config, configPath) {
  const scored = config.mode === 'scored';
  const manifestPath = sealPath(config);
  if (scored && fs.existsSync(manifestPath)) throw new Error('Refusing to overwrite the scored freeze');
  for (const [armId, arm] of Object.entries(config.arms)) {
    const p = resolvePath(arm.localPath);
    if (!fs.existsSync(p)) throw new Error(`Missing starter repo for ${armId}: ${p}`);
    must('git', ['rev-parse', '--verify', `${arm.commit}^{commit}`], { cwd: p });
    if (scored && !pinnedBoundaryFiles(arm)) throw new Error(`The pinned ${armId} starter has no boundary checker`);
  }
  const files = { [path.relative(STAGE3, configPath)]: sha256(configPath), ...runnerFiles() };
  if (scored) {
    const taskRoot = sealedRoot(config);
    function hashFiles(dir) {
      for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
        const file = path.join(dir, entry.name);
        if (entry.isSymbolicLink()) throw new Error('A frozen task cannot contain symlinks');
        if (entry.isDirectory()) hashFiles(file);
        else if (entry.isFile()) files[path.relative(config.task.inputRoot, file)] = sha256(file);
        else throw new Error('A frozen task must contain regular files only');
      }
    }
    hashFiles(taskRoot);
    files['stage3.json'] = sha256(configPath);
    for (const step of ['release', 'change1', 'change2']) expectedGates(config, step);
    for (const arm of Object.keys(config.arms)) {
      const fault = faultFor(config, arm);
      for (const key of ['patchPath', 'symptomPath', 'checkPath']) taskFile(config, fault[key]);
      if (startsFromInheritedApp(config)) for (const key of ['inheritedPath', 'reproPath']) taskFile(config, fault[key]);
    }
  }
  // The checks have to be seen accepting good work and rejecting bad work before anything is sealed.
  let controls = null;
  if (hasControls(config)) {
    const { problems, ...results } = await runControls(config);
    if (problems.length) throw new Error(`Refusing to freeze. ${problems.join(' ')}`);
    controls = results;
  }
  writeJson(manifestPath, {
    frozenAt: new Date().toISOString(),
    mode: config.mode,
    task: config.task,
    files,
    ...(controls ? { controls } : {}),
  });
  console.log(JSON.stringify({ frozen: Object.keys(files).length, manifest: manifestPath }));
}

function parseFlags(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i].startsWith('--')) {
      out[argv[i].slice(2)] = argv[i + 1];
      i += 1;
    }
  }
  return out;
}

function main() {
  const [cmd, ...rest] = process.argv.slice(2);
  const flags = parseFlags(rest);
  const configPath = path.resolve(flags.config || DEFAULT_CONFIG);
  const config = readJson(configPath);
  if (!config) throw new Error(`Missing Stage 3 config: ${configPath}`);
  const scored = config.mode === 'scored';
  if (scored && cmd === 'probe') throw new Error('Scored config cannot launch probes; use separately verified probe receipts');
  if (scored && ['freeze', 'controls', 'chain', 'link', 'score', 'measure'].includes(cmd)) {
    if (process.env.STAGE3_TEST_NO_SANDBOX || process.env.STAGE3_TEST_LOAD_FILE) {
      throw new Error('Test overrides are forbidden in scored mode');
    }
    if (process.platform !== 'linux' && ['chain', 'link'].includes(cmd)) {
      throw new Error('Scored agent launches require the Linux isolation environment');
    }
    // `controls` launches no agent and seals nothing, so the check author can run it before approval.
    if (cmd !== 'controls') checkScoredGate(cmd === 'freeze' ? 'freeze' : 'run', configPath, STATE);
    else if (path.resolve(STATE) !== path.join(path.dirname(configPath), 'state')) {
      throw new Error('Scored controls keep their work in <private-root>/state: set STAGE3_STATE to that directory');
    }
  }
  if (!scored && ['chain', 'link', 'score', 'measure'].includes(cmd)) assertSealMatches(config, configPath);
  if (cmd === 'plan') return cmdPlan(config);
  if (cmd === 'probe') return cmdProbe(config);
  if (cmd === 'freeze') return cmdFreeze(config, configPath);
  if (cmd === 'controls') {
    return runControls(config).then((result) => {
      console.log(JSON.stringify(result, null, 2));
      if (result.problems.length) process.exitCode = 2;
    });
  }
  if (cmd === 'report') return cmdReport(config);
  if (['chain', 'link', 'score', 'measure'].includes(cmd)) {
    const assignment = { agentId: flags.agent, armId: flags.arm, rep: Number(flags.rep || 1), link: flags.link };
    if (!Object.hasOwn(config.agents, flags.agent) || !Object.hasOwn(config.arms, flags.arm)
      || ![flags.agent, flags.arm, config.task.app].every((id) => /^[a-z0-9-]+$/.test(id))
      || !Number.isInteger(assignment.rep) || assignment.rep < 1 || assignment.rep > config.chainsPerArmPerAgent
      || (cmd !== 'chain' && !config.links.includes(assignment.link))) throw new Error('Invalid Stage 3 assignment');
    if (cmd === 'chain') return runChain(config, assignment);
    if (cmd === 'link') return runLink(config, assignment);
    if (cmd === 'score') return scoreLink(config, assignment).then((result) => {
      if (!result.pass) process.exitCode = 2;
      return result;
    });
    return measureLink(config, {
      ...assignment, sample: Number(flags.sample), requiredGateIds: expectedGates(config, assignment.link),
    }, { runsDir: RUNS_DIR, readJson, writeJson, shAsync, cloneSnapshot, deliverWork, serveDir, sealedRoot, validateGateResult, loadPerCore })
      .then((result) => {
        if (!result.valid) process.exitCode = 2;
        return result;
      }).catch((error) => {
        if (error.code !== 'STAGE3_MEASURE_BUSY') throw error;
        console.error(error.message || error);
        process.exitCode = 3;
      });
  }
  throw new Error('Usage: run.mjs plan | probe | controls | freeze | report | chain --agent <id> --arm <v2|r2> --rep <N>');
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  Promise.resolve(main()).catch((err) => {
    console.error(err.message || err);
    process.exitCode = err.exitCode || 1;
  });
}

export { measureRepoChurn, summarizeReliabilityAndCost, validateTimingSample };
