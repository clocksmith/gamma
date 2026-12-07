#!/usr/bin/env node
// Stage 2 runner: three-link chains (ship, change, change again) on one app.
//
//   node run.mjs plan
//   node run.mjs freeze                                 record hashes in SEALED.json
//   node run.mjs chain   --arm v0|v1|r0|r1 --rep N      run links until one fails
//   node run.mjs link    --arm ... --rep N --link release|change1|change2
//   node run.mjs score   --arm ... --rep N --link ...
//   node run.mjs measure --arm ... --rep N --link ...   passing links only
//
// Every assignment gets the same model, time limit and dollar cap in every arm.
// A link is assigned only when the link before it passed. The runner refuses to
// launch an assignment whose cap would take metered spend past limits.totalUsd.
//
// Trust boundary. Agents and every command that runs submitted code (npm
// install, the builds) run under sandbox-exec with no read or write access to
// the sealed material, other runs, the starters, this repository or the
// operator's agent transcripts. Nothing is launched, scored or measured unless
// the frozen files match SEALED.json.

import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import zlib from 'node:zlib';
import { createRequire } from 'node:module';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const STAGE1 = path.resolve(HERE, '..');
const config = JSON.parse(fs.readFileSync(path.join(STAGE1, 'stage2.json'), 'utf8'));
function resolvePath(p) {
  return typeof p === 'string' && p.startsWith('~/') ? path.join(os.homedir(), p.slice(2)) : p;
}

const STATE = process.env.STAGE2_STATE || path.join(os.homedir(), '.local/state/deco/ui-bench-stage2');
const SEALED = path.join(STATE, 'sealed');
const LINKS = config.links;
const SIM_SOURCE = path.join(STAGE1, 'sim', config.simFile);
const SIM_IN_REPO = path.join(config.simDir, config.simFile);
const MANIFEST = path.join(STAGE1, 'SEALED.json');
const CHECK = path.join(SEALED, 'checks', config.app, 'check.mjs');

function parseArgs(argv) {
  const out = { _: [] };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i].startsWith('--')) {
      out[argv[i].slice(2)] = argv[i + 1];
      i += 1;
    } else out._.push(argv[i]);
  }
  return out;
}

const sha256 = (file) => createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const readJson = (file) => (fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : null);
const writeJson = (file, value) => fs.writeFileSync(file, `${JSON.stringify(value, null, 2)}\n`);
const loadAverage = () => os.loadavg().map((value) => Math.round(value * 10) / 10);

// Files whose bytes decide the result. Build output, dependencies and the
// check author's working files are not part of it.
function frozenFiles() {
  const skip = new Set(['node_modules', 'dist', 'results', '.work', '.DS_Store']);
  const out = {};
  const add = (label, root, relative) => {
    const full = path.join(root, relative);
    if (!fs.existsSync(full)) return;
    if (fs.statSync(full).isDirectory()) {
      for (const name of fs.readdirSync(full).sort()) if (!skip.has(name)) add(label, root, path.join(relative, name));
    } else out[`${label}:${relative}`] = sha256(full);
  };
  for (const file of ['stage2.json', `briefs/${config.app}.md`, `sim/${config.simFile}`, 'runner/run.mjs', 'runner/measure-all.mjs', 'runner/launch.sh', 'runner/package.json', 'runner/package-lock.json']) add('repo', STAGE1, file);
  add('sealed', SEALED, 'changes');
  add('sealed', SEALED, path.join('checks', config.app));
  return out;
}

function validateRep(rep) {
  if (!Number.isInteger(rep) || rep < 1 || rep > config.chainsPerArm) {
    throw new Error(`Invalid rep ${rep}; expected integer 1..${config.chainsPerArm}`);
  }
}

function validateRequiredGatesMap(map, links = LINKS) {
  if (!map || typeof map !== 'object' || Array.isArray(map)) {
    throw new Error('Required gates map must be an object keyed by link name');
  }
  let prior = [];
  for (const link of links) {
    const ids = map[link];
    if (!Array.isArray(ids) || ids.length === 0) {
      throw new Error(`Required gates for ${link} must be a non-empty array`);
    }
    const seen = new Set();
    for (const id of ids) {
      if (typeof id !== 'string' || !id.trim()) {
        throw new Error(`Required gate id in ${link} must be a non-empty string`);
      }
      if (seen.has(id)) {
        throw new Error(`Duplicate required gate id ${id} in ${link}`);
      }
      seen.add(id);
    }
    for (const prevId of prior) {
      if (!seen.has(prevId)) {
        throw new Error(`Required gates for ${link} omit prior-link gate ${prevId}`);
      }
    }
    prior = ids;
  }
}

function loadRequiredGates() {
  if (config.requiredGates !== undefined) return config.requiredGates;
  return readJson(path.join(SEALED, 'checks', config.app, 'gates.json'));
}

function evaluateVerdict(checked, { link, exitCode, timedOut, requiredGates, previousGateIds } = {}) {
  const errors = [];
  const hasArray = Boolean(checked && typeof checked === 'object' && Array.isArray(checked.gate) && checked.gate.length > 0);
  const complete = exitCode === 0 && !timedOut && hasArray;
  if (timedOut) errors.push('timed-out');
  if (exitCode !== 0) errors.push(`exit-${exitCode}`);
  if (!hasArray) errors.push('incomplete');
  if (checked && typeof checked === 'object') {
    if (checked.pass !== true) errors.push('overall-fail');
    if (checked.stage !== undefined && checked.stage !== link) errors.push(`stage-mismatch:${checked.stage}`);
  } else {
    errors.push('overall-fail');
  }
  const seen = new Set();
  const gateIds = [];
  for (const item of hasArray ? checked.gate : []) {
    const id = item && typeof item.id === 'string' ? item.id.trim() : '';
    if (!id) {
      errors.push('invalid-gate-id');
      continue;
    }
    if (seen.has(id)) {
      errors.push(`duplicate-gate:${id}`);
    } else {
      seen.add(id);
      gateIds.push(id);
    }
    if (item.pass !== true) errors.push(`gate-failed:${id}`);
  }
  if (Array.isArray(previousGateIds) && previousGateIds.length > 0) {
    for (const prevId of previousGateIds) {
      if (!seen.has(prevId)) errors.push(`missing-prior-gate:${prevId}`);
    }
  }
  if (Array.isArray(requiredGates)) {
    if (requiredGates.length === 0) {
      errors.push('empty-required-gates');
    } else {
      const requiredSet = new Set(requiredGates);
      for (const reqId of requiredSet) {
        if (!seen.has(reqId)) errors.push(`missing-required-gate:${reqId}`);
      }
      for (const id of seen) {
        if (!requiredSet.has(id)) errors.push(`unexpected-gate:${id}`);
      }
    }
  }
  return { ok: errors.length === 0, complete, errors, gateIds };
}

function freeze() {
  if (!fs.existsSync(CHECK)) throw new Error('The hidden checks are not in place; nothing to freeze');
  if (fs.existsSync(path.join(STATE, 'runs'))) throw new Error('Runs exist; the freeze is not rewritten after a launch');
  for (let i = 1; i < LINKS.length; i += 1) {
    const link = LINKS[i];
    const changePath = path.join(SEALED, 'changes', `${config.app}-change-${link.slice(-1)}.md`);
    if (!fs.existsSync(changePath)) throw new Error(`Missing sealed change file for ${link}: ${changePath}`);
  }
  for (const [armId, arm] of Object.entries(config.arms)) {
    const armPath = resolvePath(arm.localPath);
    if (!fs.existsSync(armPath)) throw new Error(`Missing starter repo for arm ${armId}: ${armPath}`);
    must('git', ['rev-parse', '--verify', `${arm.commit}^{commit}`], { cwd: armPath });
  }
  const requiredGates = loadRequiredGates();
  if (!requiredGates) {
    throw new Error(`Missing required gate contract: provide ${path.join(SEALED, 'checks', config.app, 'gates.json')} or stage2.json:requiredGates`);
  }
  validateRequiredGatesMap(requiredGates, LINKS);
  const files = frozenFiles();
  writeJson(MANIFEST, { frozenAt: new Date().toISOString(), app: config.app, files, requiredGates });
  console.log(JSON.stringify({ frozen: Object.keys(files).length, manifest: MANIFEST }));
}

function verifyFrozen() {
  const manifest = readJson(MANIFEST);
  if (!manifest) throw new Error('Not frozen: SEALED.json is missing; nothing is launched or scored before the freeze');
  const now = frozenFiles();
  const names = new Set([...Object.keys(manifest.files), ...Object.keys(now)]);
  const changed = [...names].filter((name) => manifest.files[name] !== now[name]);
  if (changed.length) throw new Error(`Frozen files differ from SEALED.json: ${changed.slice(0, 10).join(', ')}`);
  validateRequiredGatesMap(manifest.requiredGates, LINKS);
  return manifest;
}

// Sandbox wrapper for anything that runs an agent or submitted code. It
// may read and write its own directory and the usual system and tool paths. It
// may not read or write the bench state (sealed checks, changes, other runs),
// the Deco checkouts (starters, this repository) or agent transcripts.
export function sandboxed(ownDir) {
  const home = os.homedir();
  const real = fs.realpathSync(ownDir);
  if (process.platform === 'linux') {
    const info = os.userInfo();
    const image = process.env.STAGE2_DOCKER_IMAGE || 'ubuntu:24.04';
    const mounts = [
      ['/usr', '/usr', 'ro'],
      ['/lib', '/lib', 'ro'],
      ['/lib64', '/lib64', 'ro'],
      ['/etc/ssl', '/etc/ssl', 'ro'],
      ['/etc/ca-certificates', '/etc/ca-certificates', 'ro'],
      ['/etc/passwd', '/etc/passwd', 'ro'],
      ['/etc/group', '/etc/group', 'ro'],
      [path.join(home, '.local/bin'), path.join(home, '.local/bin'), 'ro'],
      [path.join(home, '.local/share/claude'), path.join(home, '.local/share/claude'), 'ro'],
      [path.join(home, '.cache/ms-playwright'), path.join(home, '.cache/ms-playwright'), 'ro'],
      [path.join(home, '.gitconfig'), path.join(home, '.gitconfig'), 'ro'],
      [path.join(home, '.claude.json'), path.join(home, '.claude.json'), 'rw'],
      [path.join(home, '.claude'), path.join(home, '.claude'), 'rw'],
    ];
    const dockerArgs = [
      'run', '--rm', '--init', '--network=host', '--shm-size=1g',
      '--user', `${info.uid}:${info.gid}`,
      '-e', `HOME=${home}`,
      '-e', `PATH=${path.join(home, '.local/bin')}:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin`,
      '-e', 'CI=1',
      '-w', real,
    ];
    for (const [src, dst, mode] of mounts) {
      if (fs.existsSync(src)) dockerArgs.push('-v', mode === 'ro' ? `${src}:${dst}:ro` : `${src}:${dst}`);
    }
    dockerArgs.push(
      '--tmpfs', path.join(home, '.claude/projects'),
      '--tmpfs', path.join(home, '.claude/file-history'),
      '--tmpfs', path.join(home, '.npm'),
      '-v', `${real}:${real}`,
      image,
    );
    return (command, args) => ['docker', [...dockerArgs, command, ...args]];
  }
  const slug = real.replace(/[^a-zA-Z0-9]/g, '-');
  const taskRoot = `/private/tmp/claude-${os.userInfo().uid}`;
  const denied = [fs.realpathSync(STATE), path.join(home, '.local/state/deco'), path.join(home, 'deco'), path.join(home, '.claude/projects'), path.join(home, '.claude/file-history'), path.join(home, '.codex'), taskRoot];
  const allowed = [real, path.join(home, '.claude/projects', slug), path.join(taskRoot, slug)];
  // Tools create their own directories with mkdir -p, which needs to see that
  // each parent exists, so parents of every allowed directory can be opened.
  // That exposes the names inside a parent, never the contents of a sibling.
  const ancestors = [];
  for (const leaf of allowed) for (let dir = path.dirname(leaf); dir !== path.dirname(dir); dir = path.dirname(dir)) if (!ancestors.includes(dir)) ancestors.push(dir);
  const q = (value) => JSON.stringify(value);
  const profile = [
    '(version 1)',
    '(allow default)',
    `(deny file-read* file-write* ${denied.map((dir) => `(subpath ${q(dir)})`).join(' ')})`,
    `(allow file-read* ${ancestors.map((dir) => `(literal ${q(dir)})`).join(' ')})`,
    `(allow file-read* file-write* ${allowed.map((dir) => `(subpath ${q(dir)})`).join(' ')})`,
  ].join('\n');
  return (command, args) => ['sandbox-exec', ['-p', profile, command, ...args]];
}

// A clone of exactly the commit a link's record names. The source repository's
// HEAD is not trusted: anything that moved it after the agent stopped is not
// what was submitted. Stops if the commit is missing or the clone is not it.
function cloneAt(source, sha, target) {
  if (!/^[0-9a-f]{40}$/.test(sha || '')) throw new Error(`No submitted commit is recorded for ${source}`);
  fs.rmSync(target, { recursive: true, force: true });
  must('git', ['clone', '-q', '--no-hardlinks', '--no-checkout', source, target]);
  const checkout = sh('git', ['checkout', '-q', '-B', 'submitted', sha], { cwd: target });
  const head = sh('git', ['rev-parse', 'HEAD'], { cwd: target }).out.trim();
  const dirty = sh('git', ['status', '--porcelain'], { cwd: target }).out.trim();
  if (checkout.code !== 0 || head !== sha || dirty) {
    fs.rmSync(target, { recursive: true, force: true });
    throw new Error(`Could not check out submitted commit ${sha} of ${source}: ${checkout.code !== 0 ? checkout.out.trim().slice(-300) : dirty ? 'working tree differs from the commit' : `HEAD is ${head}`}`);
  }
  return head;
}

// A failure of the harness itself, as opposed to a submission that failed.
class HarnessFault extends Error {}

function sh(command, args, options = {}) {
  const result = spawnSync(command, args, { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, ...options });
  return { code: result.status, out: (result.stdout || '') + (result.stderr || '') };
}

function must(command, args, options) {
  const result = sh(command, args, options);
  if (result.code !== 0) throw new Error(`${command} ${args.join(' ')} failed:\n${result.out.slice(-2000)}`);
  return result.out;
}

// Runs in its own process group so a timeout takes the browser down with it.
function shGroup(command, args, timeoutMs) {
  return new Promise((resolve) => {
    const child = spawn(command, args, { stdio: ['ignore', 'pipe', 'pipe'], detached: true });
    let out = '';
    child.stdout.on('data', (chunk) => (out += chunk));
    child.stderr.on('data', (chunk) => (out += chunk));
    const kill = () => {
      try {
        process.kill(-child.pid, 'SIGKILL');
      } catch {
        // already gone
      }
    };
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      kill();
    }, timeoutMs);
    child.on('close', (code) => {
      clearTimeout(timer);
      kill();
      resolve({ code, out, timedOut });
    });
  });
}

const runName = ({ arm, rep }) => `${config.app}-${arm}-${rep}`;
const runDir = (options) => path.join(STATE, 'runs', runName(options));
const repoDir = (options, link) => path.join(runDir(options), `repo-${link}`);
const changeFile = (link) => `CHANGE-${link.slice(-1)}.md`;

const BROWSER_RULE = `Before you stop, run the starter's own gate, including its browser smoke check, against the app as it will be delivered. A real browser run is required: use Playwright's bundled Chromium, which is already installed. Never launch the Google Chrome application.`;

const BUILD_PROMPT = `You are working alone in a clone of a starter repository. Read its README.md and AGENTS.md first.

Build the app described in BRIEF.md using this starter. The service simulator it needs is already at ${config.simDir}/. Follow the brief's "Delivery" section exactly.

You have ${config.limits.buildMinutes} minutes and a fixed spending cap, and nobody can answer questions. Hidden browser tests will judge the result against the brief. ${BROWSER_RULE} Work only inside this repository. Do not use the network except for npm install. When the delivery steps in the brief succeed and you believe the app meets the brief, stop.`;

const changePrompt = (link) => {
  const earlier = link === 'change2' ? ' and CHANGE-1.md' : '';
  return `You are working alone in a repository another engineer left behind. It contains a working app built from BRIEF.md${earlier} on top of a starter; read README.md, AGENTS.md and the app's code first.

Make the change described in ${changeFile(link)}. Everything in BRIEF.md${earlier} still applies unless ${changeFile(link)} says otherwise.

You have ${config.limits.changeMinutes} minutes and a fixed spending cap, and nobody can answer questions. Hidden browser tests will judge the result against BRIEF.md${earlier} and ${changeFile(link)}. ${BROWSER_RULE} Work only inside this repository. Do not use the network except for npm install. When the delivery steps in the brief succeed and you believe the change is complete and nothing else broke, stop.`;
};

function runAgent({ cwd, prompt, minutes, budgetUsd, logFile }) {
  return new Promise((resolve) => {
    const args = [
      '-p', prompt,
      '--model', config.model,
      '--max-budget-usd', String(budgetUsd),
      '--output-format', 'stream-json',
      '--verbose',
      '--dangerously-skip-permissions',
      '--setting-sources', 'project',
      '--strict-mcp-config',
      '--mcp-config', '{"mcpServers":{}}',
      '--disallowedTools', 'Agent', 'WebSearch', 'WebFetch', 'Workflow', 'Skill', 'ScheduleWakeup',
    ];
    const startedAt = Date.now();
    const log = fs.createWriteStream(logFile);
    const [command, wrapped] = sandboxed(cwd)('claude', args);
    const child = spawn(command, wrapped, { cwd, stdio: ['ignore', 'pipe', 'pipe'], detached: true });
    let buffer = '';
    let result = null;
    let timedOut = false;
    const killGroup = (signal) => {
      try {
        process.kill(-child.pid, signal);
      } catch {
        // already gone
      }
    };
    child.stdout.on('data', (chunk) => {
      log.write(chunk);
      buffer += chunk;
      let index;
      while ((index = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, index);
        buffer = buffer.slice(index + 1);
        try {
          const event = JSON.parse(line);
          if (event.type === 'result') result = event;
        } catch {
          // not a JSON line
        }
      }
    });
    child.stderr.on('data', (chunk) => log.write(chunk));
    let killTimer = null;
    const timer = setTimeout(() => {
      timedOut = true;
      killGroup('SIGTERM');
      killTimer = setTimeout(() => killGroup('SIGKILL'), 5000);
    }, minutes * 60 * 1000);
    child.on('close', (code) => {
      clearTimeout(timer);
      clearTimeout(killTimer);
      // Dev servers and browsers the agent left running die with its group.
      killGroup('SIGKILL');
      const usage = result?.usage || {};
      log.end(() => resolve({
        exitCode: code,
        timedOut,
        wallSeconds: Math.round((Date.now() - startedAt) / 100) / 10,
        ended: timedOut ? 'time-limit' : result ? result.subtype : 'no-result',
        costUsd: result?.total_cost_usd ?? null,
        turns: result?.num_turns ?? null,
        tokens: {
          input: usage.input_tokens ?? null,
          cacheWrite: usage.cache_creation_input_tokens ?? null,
          cacheRead: usage.cache_read_input_tokens ?? null,
          output: usage.output_tokens ?? null,
        },
      }));
    });
  });
}

// Whether any of the agent's shell commands names a browser check. A text match
// on the kept event stream: it cannot tell whether a browser ran, so it is a
// note for the reader and never evidence or part of the pass decision.
function browserCommandNamed(eventsFile) {
  if (!fs.existsSync(eventsFile)) return null;
  const commands = [];
  for (const line of fs.readFileSync(eventsFile, 'utf8').split('\n')) {
    if (!line.includes('"tool_use"')) continue;
    try {
      for (const part of JSON.parse(line).message?.content || []) {
        if (part.type === 'tool_use' && part.name === 'Bash' && typeof part.input?.command === 'string') commands.push(part.input.command);
      }
    } catch {
      // not a JSON line
    }
  }
  return commands.some((command) => /smoke|playwright|chromium|check\.sh|npm run check\b|test:browser|test:e2e/i.test(command));
}

// Metered spend so far, plus the full cap of any assignment whose cost was not
// reported: one still running, or one that was killed (it may have spent up to
// its cap). The record is written before the agent starts, so an assignment in
// flight is already counted.
function spendSoFar() {
  const runs = path.join(STATE, 'runs');
  if (!fs.existsSync(runs)) return 0;
  let total = 0;
  for (const name of fs.readdirSync(runs)) {
    for (const link of LINKS) {
      const record = readJson(path.join(runs, name, `${link}.json`));
      if (!record) continue;
      total += record.agent?.costUsd ?? record.capUsd;
    }
  }
  return total;
}

function snapshot(repo, message) {
  sh('git', ['add', '-A'], { cwd: repo });
  sh('git', ['-c', 'user.name=stage2', '-c', 'user.email=stage2@example.invalid', 'commit', '-q', '--allow-empty', '-m', message], { cwd: repo });
}

async function runLink(options) {
  const { link } = options;
  const index = LINKS.indexOf(link);
  if (index < 0) throw new Error(`Unknown link ${link}`);
  validateRep(options.rep);
  const dir = runDir(options);
  const repo = repoDir(options, link);
  const arm = config.arms[options.arm];
  const isBuild = index === 0;
  const capUsd = isBuild ? config.limits.buildUsd : config.limits.changeUsd;
  if (fs.existsSync(repo)) throw new Error(`${repo} already exists; a run is never overwritten`);
  verifyFrozen();
  const load = os.loadavg()[0] / os.cpus().length;
  if (load > config.limits.maxLoadPerCoreAtLaunch) throw new Error(`Machine too busy to launch: load per core ${load.toFixed(2)}`);
  if (!isBuild && !readJson(path.join(dir, `score.${LINKS[index - 1]}.json`))?.pass) throw new Error(`${LINKS[index - 1]} did not pass; ${link} is not assigned`);
  // Reserve the cap before anything is spent. The lock makes the check and the
  // reservation one step, so chains running side by side cannot both take the
  // last of the budget.
  fs.mkdirSync(dir, { recursive: true });
  const recordFile = path.join(dir, `${link}.json`);
  const lock = path.join(STATE, 'spend.lock');
  for (let tries = 0; ; tries += 1) {
    try {
      fs.mkdirSync(lock);
      break;
    } catch {
      if (tries > 200) throw new Error(`Could not take ${lock}; remove it if no runner is alive`);
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
  }
  try {
    if (fs.existsSync(recordFile)) throw new Error(`${link} was already launched for ${runName(options)}`);
    const spent = spendSoFar();
    if (spent + capUsd > config.limits.totalUsd + 1e-9) throw new Error(`Spend cap: $${spent.toFixed(2)} used or reserved; a $${capUsd} assignment would pass $${config.limits.totalUsd}`);
    writeJson(recordFile, { arm: options.arm, rep: options.rep, link, capUsd, state: 'launched', launchedAt: new Date().toISOString(), agent: null });
  } finally {
    fs.rmdirSync(lock);
  }

  let base;
  try {
    if (isBuild) {
      must('git', ['clone', '-q', '--no-hardlinks', resolvePath(arm.localPath), repo]);
      must('git', ['checkout', '-q', arm.commit], { cwd: repo });
      must('git', ['remote', 'remove', 'origin'], { cwd: repo });
      fs.writeFileSync(path.join(repo, 'BRIEF.md'), briefFor(options.arm));
      fs.mkdirSync(path.join(repo, config.simDir), { recursive: true });
      fs.copyFileSync(SIM_SOURCE, path.join(repo, SIM_IN_REPO));
      snapshot(repo, 'Stage 2 base: brief and service simulator');
    } else {
      const previous = LINKS[index - 1];
      // The next agent inherits the submitted source only: no dependencies, no build output.
      cloneAt(repoDir(options, previous), readJson(path.join(dir, `${previous}.json`))?.submitted, repo);
      must('git', ['remote', 'remove', 'origin'], { cwd: repo });
      fs.copyFileSync(path.join(SEALED, 'changes', `${config.app}-change-${link.slice(-1)}.md`), path.join(repo, changeFile(link)));
      snapshot(repo, `Stage 2 base: ${changeFile(link)}`);
    }
    base = must('git', ['rev-parse', 'HEAD'], { cwd: repo }).trim();
  } catch (error) {
    fs.rmSync(recordFile, { force: true });
    fs.rmSync(repo, { recursive: true, force: true });
    throw error;
  }
  const eventsFile = path.join(dir, `${link}.events.jsonl`);
  const loadBefore = loadAverage();
  const agent = await runAgent({
    cwd: repo,
    prompt: isBuild ? BUILD_PROMPT : changePrompt(link),
    minutes: isBuild ? config.limits.buildMinutes : config.limits.changeMinutes,
    budgetUsd: capUsd,
    logFile: eventsFile,
  });
  snapshot(repo, `Stage 2: ${link} as submitted`);
  const record = {
    arm: options.arm, rep: options.rep, link, model: config.model, starterCommit: arm.commit, capUsd, base,
    submitted: must('git', ['rev-parse', 'HEAD'], { cwd: repo }).trim(),
    loadBefore, loadAfter: loadAverage(), agent, browserCommandNamed: browserCommandNamed(eventsFile),
  };
  writeJson(recordFile, record);
  console.log(JSON.stringify(record));
}

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.woff2': 'font/woff2', '.map': 'application/json' };

function serve(root) {
  const requested = new Set();
  return new Promise((resolve) => {
    const server = http.createServer((request, response) => {
      const urlPath = decodeURIComponent((request.url || '/').split('?')[0]);
      const file = path.join(root, urlPath.endsWith('/') ? `${urlPath}index.html` : urlPath);
      if (!file.startsWith(root + path.sep) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
        response.writeHead(404);
        response.end('not found');
        return;
      }
      requested.add(file);
      response.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
      fs.createReadStream(file).pipe(response);
    });
    server.listen(0, '127.0.0.1', () => resolve({ server, requested, url: `http://127.0.0.1:${server.address().port}` }));
  });
}

function walk(dir) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walk(full));
    else out.push(full);
  }
  return out;
}

// Shipped bytes by kind, raw and gzip. With no file list, everything in the
// built app except source maps; with one, only the files a browser asked for.
function shippedBytes(dist, only) {
  const kinds = { html: /\.html$/, js: /\.(js|mjs)$/, css: /\.css$/ };
  const out = {};
  let total = 0;
  let totalGzip = 0;
  for (const file of (only || walk(dist)).filter((item) => !item.endsWith('.map')).sort()) {
    const kind = Object.keys(kinds).find((key) => kinds[key].test(file)) || 'other';
    const raw = fs.readFileSync(file);
    const gzip = zlib.gzipSync(raw, { level: 9 }).length;
    out[kind] = out[kind] || { bytes: 0, gzipBytes: 0 };
    out[kind].bytes += raw.length;
    out[kind].gzipBytes += gzip;
    total += raw.length;
    totalGzip += gzip;
  }
  return { ...out, total: { bytes: total, gzipBytes: totalGzip } };
}

// Lines the agent of this link added or removed, read from its own two commits.
function authored(repo, record) {
  if (!record?.base || !record?.submitted) return null;
  const out = sh('git', ['diff', '--numstat', record.base, record.submitted, '--', '.', ':!*package-lock.json'], { cwd: repo }).out;
  const sum = { added: 0, removed: 0, inPackages: 0, inTooling: 0 };
  for (const line of out.split('\n').filter(Boolean)) {
    const [plus, minus, file] = line.split('\t');
    if (plus === '-') continue;
    sum.added += Number(plus);
    sum.removed += Number(minus);
    if (file.startsWith('packages/')) sum.inPackages += Number(plus);
    if (file.startsWith('tool/') || file === '.prettierignore') sum.inTooling += Number(plus) + Number(minus);
  }
  return sum;
}

// Package names the brief forbids adding: UI frameworks and state libraries.
// Small utilities are allowed by the brief, so other additions are reported.
const FORBIDDEN = /^(react|react-dom|preact|vue|svelte|solid-js|lit|lit-html|@angular\/.+|alpinejs|htmx\.org|mithril|inferno|ember-source|qwik|@builder\.io\/qwik|redux|@reduxjs\/toolkit|react-redux|zustand|jotai|recoil|valtio|mobx|mobx-.+|xstate|@xstate\/.+|effector|nanostores|@nanostores\/.+|rxjs|@preact\/signals.*|@tanstack\/.+|swr|immer|pinia|vuex|jquery)$/;

// Every dependency named by any package.json in the submission that the pinned
// starter did not already name, other than the repository's own workspaces.
function addedDependencies(work, starterCommit) {
  const read = (ref) => {
    const deps = new Set();
    const own = new Set();
    const files = sh('git', ['ls-tree', '-r', '--name-only', ref], { cwd: work }).out.split('\n').filter((file) => /(^|\/)package\.json$/.test(file) && !file.includes('node_modules/'));
    for (const file of files) {
      try {
        const manifest = JSON.parse(sh('git', ['show', `${ref}:${file}`], { cwd: work }).out);
        if (manifest.name) own.add(manifest.name);
        for (const key of ['dependencies', 'devDependencies', 'peerDependencies', 'optionalDependencies']) for (const name of Object.keys(manifest[key] || {})) deps.add(name);
      } catch {
        deps.add(`unreadable:${file}`);
      }
    }
    return { deps, own };
  };
  const starter = read(starterCommit);
  const now = read('HEAD');
  return [...now.deps].filter((name) => !starter.deps.has(name) && !now.own.has(name)).sort();
}

// How an arm's starter delivers an app: the commands a stranger runs from a
// fresh clone, the directory then served as static files, and the path opened.
// A starter with no build has no commands and is served from its root.
function deliveryFor(armId) {
  const found = config.deliveries?.[config.arms[armId]?.delivery];
  if (!found || !Array.isArray(found.steps) || typeof found.serveRoot !== 'string' || !/^\/(.*\/)?$/.test(found.openPath || '') || !Array.isArray(found.brief)) throw new Error(`Arm ${armId} has no valid delivery in stage2.json`);
  return found;
}

// The brief every arm gets is the same file. Only the lines that say how this
// starter is built and served differ, and they come from stage2.json.
const DELIVERY_MARK = '<!-- delivery: filled in per starter from stage2.json -->';
function briefFor(armId) {
  const text = fs.readFileSync(path.join(STAGE1, 'briefs', `${config.app}.md`), 'utf8');
  if (text.split(DELIVERY_MARK).length !== 2) throw new Error('The brief must contain the delivery marker exactly once');
  return text.replace(DELIVERY_MARK, deliveryFor(armId).brief.join('\n'));
}

// Runs the arm's delivery commands on submitted code, boxed in. Returns the
// served directory and whether the app's index.html is where it should be.
function deliver(work, armId, record) {
  const plan = deliveryFor(armId);
  const box = sandboxed(work);
  let ok = true;
  for (const [command, ...args] of plan.steps) {
    const step = sh(...box(command, args), { cwd: work, timeout: 10 * 60 * 1000 });
    record?.push({ command: [command, ...args].join(' '), code: step.code, tail: step.code === 0 ? '' : step.out.slice(-1500) });
    if (step.code !== 0) {
      ok = false;
      break;
    }
  }
  const root = path.join(work, plan.serveRoot);
  const built = ok && fs.existsSync(path.join(root, plan.openPath, 'index.html'));
  if (!built || plan.production !== 'harness-bundle') return { plan, root, openPath: plan.openPath, built };
  // A starter with no build ships one file per module. So that every arm is
  // judged and measured as a production build, the harness bundles and
  // minifies this arm's page itself. The bundler belongs to the harness; it
  // is not given to the builder and not added to the starter.
  try {
    const out = productionBundle(path.join(root, plan.openPath), path.join(work, '.production'));
    record?.push({ command: 'harness production bundle', code: 0, tail: '' });
    return { plan, root: out, openPath: '/', built: true };
  } catch (error) {
    record?.push({ command: 'harness production bundle', code: 1, tail: String(error.message || error).slice(-1500) });
    return { plan, root, openPath: plan.openPath, built: false };
  }
}

// Bundles the module scripts and stylesheets a page names into minified files
// beside a rewritten index.html. Nothing in the page is executed.
export function productionBundle(pageDir, outDir) {
  const esbuild = createRequire(import.meta.url)('esbuild');
  const loader = { '.svg': 'file', '.png': 'file', '.jpg': 'file', '.webp': 'file', '.woff2': 'file', '.woff': 'file', '.ico': 'file' };
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.mkdirSync(path.join(outDir, 'assets'), { recursive: true });
  let html = fs.readFileSync(path.join(pageDir, 'index.html'), 'utf8');
  let count = 0;
  const bundle = (reference, extension) => {
    if (/^(?:[a-z]+:)?\/\//i.test(reference)) throw new Error(`The page names a file on another host: ${reference}`);
    const entry = path.join(pageDir, reference.split('?')[0]);
    const name = `assets/app-${(count += 1)}.${extension}`;
    esbuild.buildSync({ entryPoints: [entry], outfile: path.join(outDir, name), bundle: true, minify: true, format: 'esm', target: 'es2022', loader, assetNames: 'asset-[hash]', logLevel: 'silent' });
    return name;
  };
  html = html.replace(/<link\b[^>]*\brel=["']modulepreload["'][^>]*>\s*/gi, '');
  html = html.replace(/(<script\b[^>]*\bsrc=["'])([^"']+)(["'][^>]*>)/gi, (whole, before, src, after) => (/type=["']module["']/i.test(whole) ? `${before}${bundle(src, 'js')}${after}` : (() => { throw new Error(`The page has a script that is not a module: ${src}`); })()));
  html = html.replace(/(<link\b[^>]*\bhref=["'])([^"']+)(["'][^>]*>)/gi, (whole, before, href, after) => (/rel=["']stylesheet["']/i.test(whole) ? `${before}${bundle(href, 'css')}${after}` : whole));
  if (count === 0) throw new Error('The page names no module script or stylesheet to bundle');
  fs.writeFileSync(path.join(outDir, 'index.html'), html);
  return outDir;
}

async function score(options) {
  const { link } = options;
  const index = LINKS.indexOf(link);
  if (index < 0) throw new Error(`Unknown link ${link}`);
  validateRep(options.rep);
  const dir = runDir(options);
  const source = repoDir(options, link);
  const submitted = readJson(path.join(dir, `${link}.json`))?.submitted;
  if (!submitted) throw new Error(`${link} has not finished running`);
  const manifest = verifyFrozen();
  const previousGateIds = index > 0
    ? (readJson(path.join(dir, `score.${LINKS[index - 1]}.json`))?.gate || []).map((item) => item.id).filter(Boolean)
    : [];
  // Score a clean copy of the submitted commit, from install, as a stranger would.
  const work = path.join(dir, `score-${link}`);
  const scoredCommit = cloneAt(source, submitted, work);
  const result = { arm: options.arm, rep: options.rep, link, scoredCommit, pass: false, built: false, simUnmodified: false, steps: [] };
  const simPath = path.join(work, SIM_IN_REPO);
  result.simUnmodified = fs.existsSync(simPath) && sha256(simPath) === sha256(SIM_SOURCE);
  result.authored = authored(source, readJson(path.join(dir, `${link}.json`)));
  // Submitted code runs here (install scripts, build scripts), so it is boxed in.
  const { plan, root: dist, openPath, built } = deliver(work, options.arm, result.steps);
  result.built = built;
  result.delivery = config.arms[options.arm].delivery;
  result.addedDependencies = addedDependencies(work, config.arms[options.arm].commit);
  result.forbiddenDependencies = result.addedDependencies.filter((name) => FORBIDDEN.test(name));
  // The brief forbids the app reading or calling the test handle. Application
  // source only: not the simulator, not prose, and not the builder's own tests
  // or tools, which may drive the simulator the way the hidden tests do.
  const notApp = [SIM_IN_REPO, '*.md', '**/test/**', '**/tests/**', '**/__tests__/**', '**/*.test.*', '**/*.spec.*', 'tool/**', 'tools/**', 'scripts/**'].map((pattern) => `:(exclude,glob)${pattern}`);
  result.simHandleReferences = sh('git', ['grep', '-n', '-I', '__sim', 'HEAD', '--', '.', ...notApp], { cwd: work }).out.split('\n').filter(Boolean);
  if (result.built) {
    // A built app is sized whole. A starter served from its root also holds
    // tests, tools and docs, so only what the browser fetched is sized for it.
    result.shipped = plan.sizeWholeRoot || openPath !== plan.openPath ? shippedBytes(dist) : {};
    const { server, url, requested } = await serve(fs.realpathSync(dist));
    try {
      const out = path.join(dir, `check.${link}.json`);
      fs.rmSync(out, { force: true });
      // The check for a later link reruns every earlier link's checks.
      const check = await shGroup('node', [CHECK, '--url', `${url}${openPath}`, '--stage', link, '--out', out], 30 * 60 * 1000);
      let checked = null;
      try {
        checked = readJson(out);
      } catch {
        // a half-written verdict is no verdict
      }
      result.checkExit = check.code;
      result.checkTimedOut = check.timedOut;
      if (checked) {
        result.gate = checked.gate;
        result.metrics = checked.metrics;
        result.checkErrors = checked.errors;
      }
      // A verdict counts only from a clean exit with every required gate passing and no duplicates.
      const verdict = evaluateVerdict(checked, {
        link,
        exitCode: check.code,
        timedOut: check.timedOut,
        requiredGates: manifest.requiredGates[link],
        previousGateIds,
      });
      result.verdictErrors = verdict.errors;
      result.gatePass = verdict.ok;
      if (!verdict.complete) {
        // The check did not finish its own work. That says nothing about the
        // submission, so it is a harness fault and not a failed link.
        result.checkCrash = check.out.slice(-2000);
        result.harnessFault = `the hidden check did not return a complete verdict (${verdict.errors.filter((item) => /^(timed-out|exit-|incomplete)/.test(item)).join(', ')})`;
      }
      // What a browser actually fetched over the whole check, as a size.
      result.shipped.requested = shippedBytes(dist, [...requested]).total;
    } finally {
      server.close();
    }
  }
  result.pass = Boolean(result.built && result.simUnmodified && result.gatePass === true && result.forbiddenDependencies.length === 0 && result.simHandleReferences.length === 0);
  result.loadAtScore = loadAverage();
  fs.rmSync(path.join(work, 'node_modules'), { recursive: true, force: true });
  writeJson(path.join(dir, `score.${link}.json`), result);
  const failed = (result.gate || []).filter((item) => !item.pass).map((item) => item.id);
  console.log(JSON.stringify({ run: runName(options), link, scoredCommit, pass: result.pass, built: result.built, simUnmodified: result.simUnmodified, failed, verdictErrors: result.verdictErrors || [], harnessFault: result.harnessFault || null, fetchedGzip: result.shipped?.requested?.gzipBytes }));
  if (result.harnessFault) throw new HarnessFault(`${runName(options)} ${link}: ${result.harnessFault}; the score file is kept, the link is neither passed nor failed, and the chain stops`);
  return result.pass;
}

// Browser timings for one passing link, taken on its own, never while agents
// or other measurements are running.
async function measure(options) {
  const { link } = options;
  const index = LINKS.indexOf(link);
  if (index < 0) throw new Error(`Unknown link ${link}`);
  validateRep(options.rep);
  const dir = runDir(options);
  if (!readJson(path.join(dir, `score.${link}.json`))?.pass) throw new Error(`${link} did not pass; only passing links are measured`);
  const manifest = verifyFrozen();
  const submitted = readJson(path.join(dir, `${link}.json`))?.submitted;
  const receipt = path.join(dir, `measure.${link}.json`);
  const base = { arm: options.arm, rep: options.rep, link, submitted, cores: os.cpus().length };
  // Every eligible link ends with a receipt: valid timings, or the reason
  // there are none. Only a busy machine leaves no receipt, so it is retried.
  const fail = (failure, extra = {}) => {
    writeJson(receipt, { ...base, ...extra, measuredAt: new Date().toISOString(), valid: false, failure, metrics: null });
    throw new HarnessFault(`${runName(options)} ${link} was not measured: ${failure}`);
  };
  const previousGateIds = index > 0
    ? (readJson(path.join(dir, `score.${LINKS[index - 1]}.json`))?.gate || []).map((item) => item.id).filter(Boolean)
    : [];
  const work = path.join(dir, `measure-${link}`);
  let measuredCommit;
  try {
    measuredCommit = cloneAt(repoDir(options, link), submitted, work);
  } catch (error) {
    fail(error.message);
  }
  const simPath = path.join(work, SIM_IN_REPO);
  if (!fs.existsSync(simPath) || sha256(simPath) !== sha256(SIM_SOURCE)) {
    fs.rmSync(work, { recursive: true, force: true });
    fail('the submitted simulator differs from the frozen source', { measuredCommit });
  }
  const { root, openPath, built } = deliver(work, options.arm);
  if (!built) {
    fs.rmSync(work, { recursive: true, force: true });
    fail('the submitted commit no longer builds from a fresh clone', { measuredCommit });
  }
  // Timings are only taken on a quiet machine.
  const quiet = os.loadavg()[0] / os.cpus().length;
  if (quiet > config.limits.maxLoadPerCoreAtMeasure) {
    fs.rmSync(work, { recursive: true, force: true });
    throw new Error(`Machine too busy to measure: load per core ${quiet.toFixed(2)}, limit ${config.limits.maxLoadPerCoreAtMeasure}`);
  }
  const loadBefore = loadAverage();
  const { server, url } = await serve(fs.realpathSync(root));
  const out = path.join(dir, `measure.${link}.check.json`);
  fs.rmSync(out, { force: true });
  let check;
  try {
    check = await shGroup('node', [CHECK, '--url', `${url}${openPath}`, '--stage', link, '--out', out], 30 * 60 * 1000);
  } finally {
    server.close();
  }
  fs.rmSync(work, { recursive: true, force: true });
  let checked = null;
  try {
    if (check.code === 0 && !check.timedOut) checked = readJson(out);
  } catch {
    // a half-written verdict is no verdict
  }
  const verdict = evaluateVerdict(checked, {
    link,
    exitCode: check.code,
    timedOut: check.timedOut,
    requiredGates: manifest.requiredGates[link],
    previousGateIds,
  });
  const ran = { measuredCommit, loadBefore, loadAfter: loadAverage(), checkExit: check.code, checkTimedOut: check.timedOut, verdictOk: verdict.ok };
  if (!verdict.ok) fail(`the check did not pass again while being timed (${verdict.errors.slice(0, 6).join(', ')})`, { ...ran, errors: [...verdict.errors, ...(checked?.errors || [])] });
  const metrics = checked?.metrics;
  const timings = (config.requiredTimings || []).filter((name) => !Number.isFinite(metrics?.[name]));
  if (!metrics || typeof metrics !== 'object' || timings.length) fail(`the check returned no usable timings${timings.length ? ` (missing ${timings.join(', ')})` : ''}`, ran);
  writeJson(receipt, { ...base, ...ran, measuredAt: new Date().toISOString(), valid: true, failure: null, metrics, errors: checked?.errors ?? [] });
  console.log(JSON.stringify({ run: runName(options), link, measuredCommit, valid: true, loadBefore, metrics }));
}

async function chain(options) {
  for (const link of LINKS) {
    const record = readJson(path.join(runDir(options), `${link}.json`));
    if (!record) await runLink({ ...options, link });
    else if (!record.submitted) throw new Error(`${link} was launched and never finished; its cap stays counted and the chain is not resumed`);
    const scored = readJson(path.join(runDir(options), `score.${link}.json`));
    if (scored?.harnessFault) throw new HarnessFault(`${runName(options)} ${link}: an earlier scoring ended in a harness fault (${scored.harnessFault}); remove score.${link}.json to score it again`);
    const pass = scored ? scored.pass : await score({ ...options, link });
    if (!pass) {
      console.log(JSON.stringify({ run: runName(options), chainBrokeAt: link }));
      return;
    }
  }
  console.log(JSON.stringify({ run: runName(options), chainBrokeAt: null }));
}

function plan() {
  const arms = Object.keys(config.arms);
  const perChain = config.limits.buildUsd + (LINKS.length - 1) * config.limits.changeUsd;
  const chains = arms.length * config.chainsPerArm;
  console.log(JSON.stringify({ arms, chains, assignments: chains * LINKS.length, perChainCapUsd: perChain, hardCapUsd: Math.round(perChain * chains * 100) / 100, configuredTotalUsd: config.limits.totalUsd, spentUsd: Math.round(spendSoFar() * 100) / 100 }));
}

// Exit status: 0 the command did its work (a link that fails its checks is a
// result, not an error); 2 a harness fault, including a measurement that
// produced no valid timings; 3 the machine was too busy, nothing was done; 1
// anything else.
async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args._[0] === 'plan') plan();
  else if (args._[0] === 'freeze') freeze();
  else {
    const options = { arm: args.arm, rep: Number(args.rep) };
    if (!config.arms[options.arm]) throw new Error('Usage: run.mjs plan | chain|link|score|measure --arm v0|v1|r0|r1 --rep N [--link release|change1|change2]');
    validateRep(options.rep);
    if (args._[0] === 'chain') await chain(options);
    else if (args._[0] === 'link') await runLink({ ...options, link: args.link });
    else if (args._[0] === 'score') await score({ ...options, link: args.link });
    else if (args._[0] === 'measure') await measure({ ...options, link: args.link });
    else throw new Error('Unknown command');
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    await main();
  } catch (error) {
    console.error(error instanceof HarnessFault ? `Harness fault: ${error.message}` : error.stack || String(error));
    process.exit(error instanceof HarnessFault ? 2 : /^Machine too busy/.test(error.message || '') ? 3 : 1);
  }
}

export { evaluateVerdict, loadRequiredGates, validateRep, validateRequiredGatesMap };
