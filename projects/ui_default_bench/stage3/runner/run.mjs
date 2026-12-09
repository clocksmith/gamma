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
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import { spawn, spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { checkScoredGate } from './factory.mjs';
import { startWorkerHistory } from './worker-history.mjs';
import { measureLink } from './measure-link.mjs';
import {
  buildCliInvocation,
  parseCliEvents,
  resolvePath,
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
 * Deterministic two-phase seeded-bug diagnosis scorer (Rule 2).
 * Passes iff `reproCommand` FAILS (non-zero exit) on `faultedDir` AND PASSES
 * (exit 0) on `cleanControlDir`. No LLM judge.
 */
export function scoreDeterministicDiagnosis({ faultedDir, cleanControlDir, reproCommand, reproArgs }) {
  const onFaulted = spawnSync(reproCommand, reproArgs, {
    cwd: faultedDir,
    encoding: 'utf8',
    timeout: 120_000,
  });
  const onClean = spawnSync(reproCommand, reproArgs, {
    cwd: cleanControlDir,
    encoding: 'utf8',
    timeout: 120_000,
  });
  const distinguishes = onFaulted.status !== 0 && onClean.status === 0;
  return {
    pass: distinguishes,
    faultedExitCode: onFaulted.status,
    cleanExitCode: onClean.status,
    reason: distinguishes
      ? 'repro-distinguishes-fault-from-clean-control'
      : onFaulted.status === 0
        ? 'repro-passed-on-faulted-snapshot'
        : 'repro-failed-on-clean-control',
  };
}

/**
 * Runs a single sandboxed CLI process with timeout and captures full NDJSON output.
 */
export function runSandboxedAgent(agent, prompt, { cwd, capUsd, timeoutMinutes, logFile, pricing }) {
  return new Promise((resolve) => {
    const inv = buildCliInvocation(agent, prompt, { cwd, capUsd, timeoutMinutes });
    const [cmd, args] =
      process.env.STAGE3_TEST_NO_SANDBOX === '1'
        ? [inv.command, inv.args]
        : sandboxedForCli(cwd, agent.cli)(inv.command, inv.args);
    const startedAt = Date.now();
    const outChunks = [];
    const errChunks = [];
    const child = spawn(cmd, args, { cwd, stdio: ['ignore', 'pipe', 'pipe'], detached: true });
    let timedOut = false;

    const killGroup = (sig) => {
      try {
        process.kill(-child.pid, sig);
      } catch {
        // already exited
      }
    };

    child.on('error', (error) => errChunks.push(Buffer.from(error.message)));
    child.stdout.on('data', (c) => outChunks.push(c));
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
      resolve({
        exitCode,
        timedOut,
        wallSeconds: Math.round(((Date.now() - startedAt) / 1000) * 10) / 10,
        ...parsed,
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
  const simSrc = taskFile(config, config.task.simPath);
  const simRel = path.join(config.task.simDir, config.task.simFile);

  fs.rmSync(repoDir, { recursive: true, force: true });
  fs.mkdirSync(runDir, { recursive: true });

  if (linkIndex === 0) {
    must('git', ['clone', '-q', '--no-hardlinks', resolvePath(arm.localPath), repoDir]);
    must('git', ['checkout', '-q', arm.commit], { cwd: repoDir });
    must('git', ['remote', 'remove', 'origin'], { cwd: repoDir });
    const simDest = path.join(repoDir, simRel);
    fs.mkdirSync(path.dirname(simDest), { recursive: true });
    fs.copyFileSync(simSrc, simDest);
    fs.writeFileSync(path.join(repoDir, 'BRIEF.md'), briefForArm(config, armId));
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
      const fault = faultFor(config, armId);
      const patch = taskFile(config, fault.patchPath);
      must('git', ['apply', '--check', patch], { cwd: repoDir });
      must('git', ['apply', patch], { cwd: repoDir });
      const symptom = fs.readFileSync(taskFile(config, fault.symptomPath), 'utf8');
      fs.writeFileSync(path.join(repoDir, 'SYMPTOM.md'), symptom);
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

function faultFor(config, armId) {
  const value = config.task.diagnosis?.faultsByArm?.[armId];
  if (!value || ['patchPath', 'symptomPath', 'checkPath', 'assertionId']
    .some((key) => typeof value[key] !== 'string' || !value[key])) {
    throw new Error('The approved task must define the fault, public symptom, checker and assertion ID for each arm');
  }
  return value;
}

function readRepro(workDir) {
  const filename = path.join(workDir, 'REPRO.json');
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
    const cleanRec = readJson(path.join(runDir, 'change2.json'));
    if (!cleanRec?.submitted) throw new Error('The diagnosis has no pinned clean control');
    const temp = fs.mkdtempSync(path.join(runDir, 'diagnosis-control-'));
    try {
      const cleanWorkDir = path.join(temp, 'app');
      cloneSnapshot(path.join(runDir, 'repo-change2'), cleanWorkDir, cleanRec.submitted);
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

  // Static boundary check (Rule 3).
  let boundaries = { ran: false, pass: true, output: '' };
  if (fs.existsSync(path.join(workDir, 'tool/check_boundaries.mjs'))) {
    const boundaryCmd = ['node', ['tool/check_boundaries.mjs']];
    const box = config.mode === 'scored'
      ? sandboxedForCli(workDir, 'none')(...boundaryCmd)
      : [process.execPath, boundaryCmd[1]];
    const b = sh(...box, { cwd: workDir, timeout: 60_000 });
    boundaries = { ran: true, pass: b.code === 0, output: b.code === 0 ? '' : b.out.slice(-1000) };
  }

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

  let gate = null;
  let gatePass = false;
  let checkExit = null;
  let repair = null;
  let harnessFault = null;
  if (built) {
    const checkScript = path.join(sealedRoot(config), 'checks', config.task.app, 'check.mjs');
    const outFile = path.join(runDir, `check.${link}.json`);
    fs.rmSync(outFile, { force: true });
    const { server, url } = await serveDir(fs.realpathSync(distDir));
    try {
      const checkRes = await shAsync(
        process.execPath,
        [checkScript, '--url', `${url}${openPath}`, '--stage', gateStage(link), '--out', outFile],
        { timeout: 20 * 60_000 },
      );
      checkExit = checkRes.code;
      let checked;
      try { checked = readJson(outFile); } catch { /* malformed output is a harness fault */ }
      const verdict = validateGateResult(checked, checkRes.timedOut ? null : checkExit, expectedGates(config, link));
      harnessFault = verdict.harnessFault;
      gate = Array.isArray(checked?.gate) ? checked.gate : null;
      gatePass = verdict.pass;
      if (gatePass && link === 'repair') {
        repair = await checkRepair(config, { armId, runDir, workDir, url: `${url}${openPath}`, linkRec });
        if (repair.harnessFault) harnessFault = repair.harnessFault;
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
      const isolated = (iso.stdout || '').trim() === 'ISO_OK';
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

function cmdFreeze(config, configPath) {
  const scored = config.mode === 'scored';
  const manifestPath = scored
    ? path.join(config.task.inputRoot, 'SEALED.json')
    : path.join(STAGE3, config.sealFile || 'SEALED.pilot.json');
  if (scored && fs.existsSync(manifestPath)) throw new Error('Refusing to overwrite the scored freeze');
  for (const [armId, arm] of Object.entries(config.arms)) {
    const p = resolvePath(arm.localPath);
    if (!fs.existsSync(p)) throw new Error(`Missing starter repo for ${armId}: ${p}`);
    must('git', ['rev-parse', '--verify', `${arm.commit}^{commit}`], { cwd: p });
  }
  const files = {
    [path.relative(STAGE3, configPath)]: sha256(configPath),
    'runner/adapters.mjs': sha256(path.join(HERE, 'adapters.mjs')),
    'runner/metrics.mjs': sha256(path.join(HERE, 'metrics.mjs')),
    'runner/run.mjs': sha256(path.join(HERE, 'run.mjs')),
    'runner/launch-pilot.sh': sha256(path.join(HERE, 'launch-pilot.sh')),
  };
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
    for (const file of ['launch.sh', 'factory.mjs', 'measure-all.mjs', 'measure-link.mjs',
      'openai_api_agent.mjs', 'package.json', 'package-lock.json']) {
      if (fs.existsSync(path.join(HERE, file))) files[`runner/${file}`] = sha256(path.join(HERE, file));
    }
    files['stage3.json'] = sha256(configPath);
    for (const step of ['release', 'change1', 'change2']) expectedGates(config, step);
    for (const arm of Object.keys(config.arms)) {
      const fault = faultFor(config, arm);
      for (const key of ['patchPath', 'symptomPath', 'checkPath']) taskFile(config, fault[key]);
    }
  }
  writeJson(manifestPath, {
    frozenAt: new Date().toISOString(),
    mode: config.mode,
    task: config.task,
    files,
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
  if (scored && ['freeze', 'chain', 'link', 'score', 'measure'].includes(cmd)) {
    if (process.env.STAGE3_TEST_NO_SANDBOX || process.env.STAGE3_TEST_LOAD_FILE) {
      throw new Error('Test overrides are forbidden in scored mode');
    }
    if (process.platform !== 'linux' && ['chain', 'link'].includes(cmd)) {
      throw new Error('Scored agent launches require the Linux isolation environment');
    }
    checkScoredGate(cmd === 'freeze' ? 'freeze' : 'run', configPath, STATE);
  }
  if (cmd === 'plan') return cmdPlan(config);
  if (cmd === 'probe') return cmdProbe(config);
  if (cmd === 'freeze') return cmdFreeze(config, configPath);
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
  throw new Error('Usage: run.mjs plan | probe | freeze | report | chain --agent <id> --arm <v2|r2> --rep <N>');
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  Promise.resolve(main()).catch((err) => {
    console.error(err.message || err);
    process.exitCode = err.exitCode || 1;
  });
}

export { measureRepoChurn, summarizeReliabilityAndCost, validateTimingSample };
