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
import os from 'node:os';
import path from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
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
    const box = sandboxedForCli(cwd, agent.cli);
    const [cmd, args] = box(inv.command, inv.args);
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
  const anyFailed = Object.values(results).some((r) => !r.ok);
  if (anyFailed) process.exit(2);
}

function cmdFreeze(config, configPath) {
  for (const [armId, arm] of Object.entries(config.arms)) {
    const p = resolvePath(arm.localPath);
    if (!fs.existsSync(p)) throw new Error(`Missing starter repo for ${armId}: ${p}`);
    const check = spawnSync('git', ['rev-parse', '--verify', `${arm.commit}^{commit}`], { cwd: p, encoding: 'utf8' });
    if (check.status !== 0) throw new Error(`Missing commit ${arm.commit} in ${p}`);
  }
  const files = {
    [path.relative(STAGE3, configPath)]: sha256(configPath),
    'runner/adapters.mjs': sha256(path.join(HERE, 'adapters.mjs')),
    'runner/metrics.mjs': sha256(path.join(HERE, 'metrics.mjs')),
    'runner/run.mjs': sha256(path.join(HERE, 'run.mjs')),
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

function main() {
  const [cmd] = process.argv.slice(2);
  const configPath = DEFAULT_CONFIG;
  const config = readJson(configPath);
  if (!config) throw new Error(`Missing Stage 3 config: ${configPath}`);
  if (cmd === 'plan') return cmdPlan(config);
  if (cmd === 'probe') return cmdProbe(config);
  if (cmd === 'freeze') return cmdFreeze(config, configPath);
  if (cmd === 'report') {
    const records = loadAllLedgerRecords();
    const summary = {};
    for (const [provider, cap] of Object.entries(config.providerCapsUsd)) {
      summary[provider] = evaluateProviderBudget(records, provider, cap, 0);
    }
    console.log(JSON.stringify({ mode: config.mode, providers: summary }, null, 2));
    return;
  }
  throw new Error('Usage: run.mjs plan | probe | freeze | report');
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  Promise.resolve(main()).catch((err) => {
    console.error(err.message || err);
    process.exit(1);
  });
}

export { measureRepoChurn, summarizeReliabilityAndCost, validateTimingSample };
