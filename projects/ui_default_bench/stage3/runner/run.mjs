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
    if (options.timeout) {
      timer = setTimeout(() => child.kill('SIGTERM'), options.timeout);
    }
    child.on('close', (code) => {
      if (timer) clearTimeout(timer);
      resolve({ code, out: Buffer.concat(chunks).toString('utf8') });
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
  const raw = fs.readFileSync(path.resolve(STAGE3, config.task.briefPath), 'utf8');
  const delivery = config.deliveries[config.arms[armId].delivery];
  if (raw.includes(DELIVERY_MARK)) {
    return raw.replace(DELIVERY_MARK, delivery.brief.join('\n'));
  }
  return raw;
}

function sealedRoot(config) {
  return path.join(STATE, config.task.sealedSubdir || 'sealed');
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

async function runLink(config, { agentId, armId, rep, link }) {
  const agent = config.agents[agentId];
  const arm = config.arms[armId];
  if (!agent) throw new Error(`Unknown agent: ${agentId}`);
  if (!arm) throw new Error(`Unknown arm: ${armId}`);
  verifyProbeReceipt(agentId, agent);

  if (typeof config.limits.maxLoadPerCoreAtLaunch === 'number') {
    const lpc = loadPerCore();
    if (lpc > config.limits.maxLoadPerCoreAtLaunch) {
      console.error(`Machine too busy to launch: load per core ${lpc.toFixed(2)}`);
      process.exit(3);
    }
  }

  const runId = `${config.task.app}-${agentId}-${armId}-${rep}`;
  const runDir = path.join(RUNS_DIR, runId);
  const repoDir = path.join(runDir, `repo-${link}`);
  const linkIndex = config.links.indexOf(link);
  const simSrc = path.resolve(STAGE3, config.task.simPath);
  const simRel = path.join(config.task.simDir, config.task.simFile);

  fs.rmSync(repoDir, { recursive: true, force: true });
  fs.mkdirSync(runDir, { recursive: true });

  if (linkIndex === 0) {
    must('git', ['clone', '-q', '--no-hardlinks', resolvePath(arm.localPath), repoDir]);
    must('git', ['checkout', '-q', arm.commit], { cwd: repoDir });
    const simDest = path.join(repoDir, simRel);
    fs.mkdirSync(path.dirname(simDest), { recursive: true });
    fs.copyFileSync(simSrc, simDest);
    fs.writeFileSync(path.join(repoDir, 'BRIEF.md'), briefForArm(config, armId));
  } else {
    const prevLink = config.links[linkIndex - 1];
    const prevRec = readJson(path.join(runDir, `${prevLink}.json`));
    if (!prevRec?.submitted) throw new Error(`Previous link ${prevLink} has no submitted commit`);
    const prevRepo = path.join(runDir, `repo-${prevLink}`);
    must('git', ['clone', '-q', '--no-hardlinks', '--no-checkout', prevRepo, repoDir]);
    must('git', ['checkout', '-q', '-B', 'work', prevRec.submitted], { cwd: repoDir });
    const changePath = path.join(sealedRoot(config), 'changes', `${config.task.app}-change-${link.slice(-1)}.md`);
    fs.writeFileSync(path.join(repoDir, 'CHANGE.md'), fs.readFileSync(changePath, 'utf8'));
  }

  must('git', ['config', 'user.email', 'bench@local'], { cwd: repoDir });
  must('git', ['config', 'user.name', 'Stage3 Bench'], { cwd: repoDir });
  must('git', ['add', '-A'], { cwd: repoDir });
  must('git', ['commit', '-q', '-m', `base:${link}`, '--allow-empty'], { cwd: repoDir });
  const baseSha = must('git', ['rev-parse', 'HEAD'], { cwd: repoDir }).trim();

  const capUsd = config.assignmentCapsUsd[link];
  const timeoutMinutes = link === 'release' ? config.limits.buildMinutes : config.limits.changeMinutes;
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

async function scoreLink(config, { agentId, armId, rep, link }) {
  const runId = `${config.task.app}-${agentId}-${armId}-${rep}`;
  const runDir = path.join(RUNS_DIR, runId);
  const linkRec = readJson(path.join(runDir, `${link}.json`));
  if (!linkRec?.submitted) throw new Error(`Missing submitted commit for ${runId}/${link}`);

  const workDir = path.join(runDir, `score-${link}`);
  fs.rmSync(workDir, { recursive: true, force: true });
  must('git', ['clone', '-q', '--no-hardlinks', '--no-checkout', path.join(runDir, `repo-${link}`), workDir]);
  must('git', ['checkout', '-q', '-B', 'submitted', linkRec.submitted], { cwd: workDir });

  const simSrc = path.resolve(STAGE3, config.task.simPath);
  const simPath = path.join(workDir, config.task.simDir, config.task.simFile);
  const simUnmodified = fs.existsSync(simPath) && sha256(simPath) === sha256(simSrc);
  const churn = measureRepoChurn(workDir, linkRec.base, linkRec.submitted);

  // Static boundary check (Rule 3).
  let boundaries = { ran: false, pass: true, output: '' };
  if (fs.existsSync(path.join(workDir, 'tool/check_boundaries.mjs'))) {
    const b = sh(process.execPath, ['tool/check_boundaries.mjs'], { cwd: workDir, timeout: 60_000 });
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
  let checkExit = null;
  let harnessFault = null;
  if (built) {
    const checkScript = path.join(sealedRoot(config), 'checks', config.task.app, 'check.mjs');
    const outFile = path.join(runDir, `check.${link}.json`);
    fs.rmSync(outFile, { force: true });
    const { server, url } = await serveDir(fs.realpathSync(distDir));
    try {
      const checkRes = await shAsync(
        process.execPath,
        [checkScript, '--url', `${url}${openPath}`, '--stage', link, '--out', outFile],
        { timeout: 20 * 60_000 },
      );
      checkExit = checkRes.code;
      const checked = readJson(outFile);
      if (!checked || !Array.isArray(checked.gate)) {
        harnessFault = `check.mjs exited ${checkRes.code} without a valid gate array: ${checkRes.out.slice(-500)}`;
      } else {
        gate = checked.gate;
      }
    } finally {
      server.close();
    }
  }

  const failedGates = gate ? gate.filter((g) => !g.pass).map((g) => g.id) : [];
  const pass = Boolean(
    !harnessFault &&
      built &&
      simUnmodified &&
      simRefs.length === 0 &&
      forbiddenDeps.length === 0 &&
      gate &&
      failedGates.length === 0,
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
  const manifestPath = path.join(STAGE3, config.sealFile || 'SEALED.pilot.json');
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
  const configPath = DEFAULT_CONFIG;
  const config = readJson(configPath);
  if (!config) throw new Error(`Missing Stage 3 config: ${configPath}`);
  if (cmd === 'plan') return cmdPlan(config);
  if (cmd === 'probe') return cmdProbe(config);
  if (cmd === 'freeze') return cmdFreeze(config, configPath);
  if (cmd === 'report') return cmdReport(config);
  if (cmd === 'chain') {
    return runChain(config, { agentId: flags.agent, armId: flags.arm, rep: Number(flags.rep || 1) });
  }
  if (cmd === 'link') {
    return runLink(config, { agentId: flags.agent, armId: flags.arm, rep: Number(flags.rep || 1), link: flags.link });
  }
  if (cmd === 'score') {
    return scoreLink(config, { agentId: flags.agent, armId: flags.arm, rep: Number(flags.rep || 1), link: flags.link });
  }
  throw new Error('Usage: run.mjs plan | probe | freeze | report | chain --agent <id> --arm <v2|r2> --rep <N>');
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  Promise.resolve(main()).catch((err) => {
    console.error(err.message || err);
    process.exit(1);
  });
}

export { measureRepoChurn, summarizeReliabilityAndCost, validateTimingSample };
