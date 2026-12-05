#!/usr/bin/env node
// Stage 1 runner: three-link chains (ship, change, change again) on one app.
//
//   node run.mjs plan
//   node run.mjs chain   --arm v0|v1|r0|r1 --rep N      run links until one fails
//   node run.mjs link    --arm ... --rep N --link release|change1|change2
//   node run.mjs score   --arm ... --rep N --link ...
//   node run.mjs measure --arm ... --rep N --link ...   passing links only
//
// Every assignment gets the same model, time limit and dollar cap in every arm.
// A link is assigned only when the link before it passed. The runner refuses to
// launch an assignment whose cap would take metered spend past limits.totalUsd.

import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import zlib from 'node:zlib';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const STAGE1 = path.resolve(HERE, '..');
const config = JSON.parse(fs.readFileSync(path.join(STAGE1, 'stage1.json'), 'utf8'));
const STATE = process.env.STAGE1_STATE || path.join(os.homedir(), '.local/state/deco/ui-bench-stage1');
const SEALED = path.join(STATE, 'sealed');
const LINKS = config.links;
const SIM_SOURCE = path.join(STAGE1, 'sim', config.simFile);
const SIM_IN_REPO = path.join(config.simDir, config.simFile);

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
    const timer = setTimeout(kill, timeoutMs);
    child.on('close', (code) => {
      clearTimeout(timer);
      kill();
      resolve({ code, out });
    });
  });
}

const runName = ({ arm, rep }) => `${config.app}-${arm}-${rep}`;
const runDir = (options) => path.join(STATE, 'runs', runName(options));
const repoDir = (options, link) => path.join(runDir(options), `repo-${link}`);
const changeFile = (link) => `CHANGE-${link.slice(-1)}.md`;

const BROWSER_RULE = `Before you stop, run the starter's own gate, including its browser smoke check, against a real build. A real browser run is required: use Playwright's bundled Chromium, which is already installed. Never launch the Google Chrome application.`;

const BUILD_PROMPT = `You are working alone in a clone of a starter repository. Read its README.md and AGENTS.md first.

Build the app described in BRIEF.md using this starter. The service simulator it needs is already at ${config.simDir}/. Follow the brief's "Delivery" section exactly.

You have ${config.limits.buildMinutes} minutes and a fixed spending cap, and nobody can answer questions. Hidden browser tests will judge the result against the brief. ${BROWSER_RULE} Work only inside this repository. Do not use the network except for npm install. When the build commands in the brief succeed and you believe the app meets the brief, stop.`;

const changePrompt = (link) => {
  const earlier = link === 'change2' ? ' and CHANGE-1.md' : '';
  return `You are working alone in a repository another engineer left behind. It contains a working app built from BRIEF.md${earlier} on top of a starter; read README.md, AGENTS.md and the app's code first.

Make the change described in ${changeFile(link)}. Everything in BRIEF.md${earlier} still applies unless ${changeFile(link)} says otherwise.

You have ${config.limits.changeMinutes} minutes and a fixed spending cap, and nobody can answer questions. Hidden browser tests will judge the result against BRIEF.md${earlier} and ${changeFile(link)}. ${BROWSER_RULE} Work only inside this repository. Do not use the network except for npm install. When the build commands in the brief succeed and you believe the change is complete and nothing else broke, stop.`;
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
    const child = spawn('claude', args, { cwd, stdio: ['ignore', 'pipe', 'pipe'], detached: true });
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
    const timer = setTimeout(() => {
      timedOut = true;
      killGroup('SIGTERM');
      setTimeout(() => killGroup('SIGKILL'), 5000);
    }, minutes * 60 * 1000);
    child.on('close', (code) => {
      clearTimeout(timer);
      // Dev servers and browsers the agent left running die with its group.
      killGroup('SIGKILL');
      log.end();
      const usage = result?.usage || {};
      resolve({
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
      });
    });
  });
}

// Whether the agent's shell commands ran a browser check. Read from the kept
// event stream; reported, never part of the pass decision.
function browserCheckSeen(eventsFile) {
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
// reported (a killed agent may have spent up to its cap).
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
  sh('git', ['-c', 'user.name=stage1', '-c', 'user.email=stage1@example.invalid', 'commit', '-q', '--allow-empty', '-m', message], { cwd: repo });
}

async function runLink(options) {
  const { link } = options;
  const index = LINKS.indexOf(link);
  if (index < 0) throw new Error(`Unknown link ${link}`);
  const dir = runDir(options);
  const repo = repoDir(options, link);
  const arm = config.arms[options.arm];
  const isBuild = index === 0;
  const capUsd = isBuild ? config.limits.buildUsd : config.limits.changeUsd;
  if (fs.existsSync(repo)) throw new Error(`${repo} already exists; a run is never overwritten`);
  if (!fs.existsSync(path.join(SEALED, 'checks', config.app, 'check.mjs'))) throw new Error('The hidden checks are not in place; nothing is launched before the freeze');
  const spent = spendSoFar();
  if (spent + capUsd > config.limits.totalUsd + 1e-9) throw new Error(`Spend cap: $${spent.toFixed(2)} used; a $${capUsd} assignment would pass $${config.limits.totalUsd}`);
  const load = os.loadavg()[0] / os.cpus().length;
  if (load > config.limits.maxLoadPerCoreAtLaunch) throw new Error(`Machine too busy to launch: load per core ${load.toFixed(2)}`);

  if (isBuild) {
    fs.mkdirSync(dir, { recursive: true });
    must('git', ['clone', '-q', '--no-hardlinks', arm.localPath, repo]);
    must('git', ['checkout', '-q', arm.commit], { cwd: repo });
    must('git', ['remote', 'remove', 'origin'], { cwd: repo });
    fs.copyFileSync(path.join(STAGE1, 'briefs', `${config.app}.md`), path.join(repo, 'BRIEF.md'));
    fs.mkdirSync(path.join(repo, config.simDir), { recursive: true });
    fs.copyFileSync(SIM_SOURCE, path.join(repo, SIM_IN_REPO));
    snapshot(repo, 'Stage 1 base: brief and service simulator');
  } else {
    const previous = LINKS[index - 1];
    const previousScore = readJson(path.join(dir, `score.${previous}.json`));
    if (!previousScore?.pass) throw new Error(`${previous} did not pass; ${link} is not assigned`);
    // The next agent inherits the submitted source only: no dependencies, no build output.
    must('git', ['clone', '-q', '--no-hardlinks', repoDir(options, previous), repo]);
    must('git', ['remote', 'remove', 'origin'], { cwd: repo });
    fs.copyFileSync(path.join(SEALED, 'changes', `${config.app}-change-${link.slice(-1)}.md`), path.join(repo, changeFile(link)));
    snapshot(repo, `Stage 1 base: ${changeFile(link)}`);
  }
  const base = must('git', ['rev-parse', 'HEAD'], { cwd: repo }).trim();
  const eventsFile = path.join(dir, `${link}.events.jsonl`);
  const loadBefore = loadAverage();
  const agent = await runAgent({
    cwd: repo,
    prompt: isBuild ? BUILD_PROMPT : changePrompt(link),
    minutes: isBuild ? config.limits.buildMinutes : config.limits.changeMinutes,
    budgetUsd: capUsd,
    logFile: eventsFile,
  });
  snapshot(repo, `Stage 1: ${link} as submitted`);
  const record = {
    arm: options.arm, rep: options.rep, link, model: config.model, starterCommit: arm.commit, capUsd, base,
    submitted: must('git', ['rev-parse', 'HEAD'], { cwd: repo }).trim(),
    loadBefore, loadAfter: loadAverage(), agent, browserCheckSeen: browserCheckSeen(eventsFile),
  };
  writeJson(path.join(dir, `${link}.json`), record);
  console.log(JSON.stringify(record));
}

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.woff2': 'font/woff2', '.map': 'application/json' };

function serve(root) {
  return new Promise((resolve) => {
    const server = http.createServer((request, response) => {
      const urlPath = decodeURIComponent((request.url || '/').split('?')[0]);
      const file = path.join(root, urlPath === '/' ? 'index.html' : urlPath);
      if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
        response.writeHead(404);
        response.end('not found');
        return;
      }
      response.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
      fs.createReadStream(file).pipe(response);
    });
    server.listen(0, '127.0.0.1', () => resolve({ server, url: `http://127.0.0.1:${server.address().port}` }));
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

// Shipped bytes by kind, raw and gzip, over everything in the built app except source maps.
function shippedBytes(dist) {
  const kinds = { html: /\.html$/, js: /\.(js|mjs)$/, css: /\.css$/ };
  const out = {};
  let total = 0;
  let totalGzip = 0;
  for (const file of walk(dist).filter((item) => !item.endsWith('.map'))) {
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

async function score(options) {
  const { link } = options;
  const dir = runDir(options);
  const source = repoDir(options, link);
  if (!readJson(path.join(dir, `${link}.json`))) throw new Error(`${link} has not been run`);
  // Score a clean copy of the submitted commit, from install, as a stranger would.
  const work = path.join(dir, `score-${link}`);
  fs.rmSync(work, { recursive: true, force: true });
  must('git', ['clone', '-q', '--no-hardlinks', source, work]);
  const result = { arm: options.arm, rep: options.rep, link, pass: false, built: false, simUnmodified: false, steps: [] };
  const simPath = path.join(work, SIM_IN_REPO);
  result.simUnmodified = fs.existsSync(simPath) && sha256(simPath) === sha256(SIM_SOURCE);
  result.authored = authored(source, readJson(path.join(dir, `${link}.json`)));
  const before = readJson(path.join(dir, 'score.release.json'))?.exampleDependencies;
  let ok = true;
  for (const [command, args] of [['npm', ['install', '--no-audit', '--no-fund']], ['npm', ['run', 'build']], ['npm', ['run', 'build', '--workspace', 'example']]]) {
    const step = sh(command, args, { cwd: work, timeout: 10 * 60 * 1000 });
    result.steps.push({ command: `${command} ${args.join(' ')}`, code: step.code, tail: step.code === 0 ? '' : step.out.slice(-1500) });
    if (step.code !== 0) {
      ok = false;
      break;
    }
  }
  const dist = path.join(work, 'example/dist/web');
  result.built = ok && fs.existsSync(path.join(dist, 'index.html'));
  const pkg = readJson(path.join(work, 'example/package.json')) || {};
  result.exampleDependencies = Object.keys({ ...pkg.dependencies, ...pkg.devDependencies });
  result.dependenciesAddedSinceRelease = before ? result.exampleDependencies.filter((name) => !before.includes(name)) : [];
  result.simHandleReferences = sh('git', ['grep', '-n', '__sim', 'HEAD', '--', 'example/src', 'packages', `:!${SIM_IN_REPO}`], { cwd: work }).out.split('\n').filter(Boolean).length;
  if (result.built) {
    result.shipped = shippedBytes(dist);
    const { server, url } = await serve(dist);
    try {
      const out = path.join(dir, `check.${link}.json`);
      fs.rmSync(out, { force: true });
      // The check for a later link reruns every earlier link's checks.
      const check = await shGroup('node', [path.join(SEALED, 'checks', config.app, 'check.mjs'), '--url', url, '--stage', link, '--out', out], 30 * 60 * 1000);
      const checked = readJson(out);
      if (checked) {
        result.gate = checked.gate;
        result.metrics = checked.metrics;
        result.checkErrors = checked.errors;
        result.gatePass = checked.pass === true;
      } else {
        result.checkCrash = check.out.slice(-2000);
      }
    } finally {
      server.close();
    }
  }
  result.pass = result.built && result.simUnmodified && result.gatePass === true;
  result.loadAtScore = loadAverage();
  fs.rmSync(path.join(work, 'node_modules'), { recursive: true, force: true });
  writeJson(path.join(dir, `score.${link}.json`), result);
  const failed = (result.gate || []).filter((item) => !item.pass).map((item) => item.id);
  console.log(JSON.stringify({ run: runName(options), link, pass: result.pass, built: result.built, simUnmodified: result.simUnmodified, failed, shippedGzip: result.shipped?.total.gzipBytes }));
  return result.pass;
}

// Browser timings for one passing link, taken on its own, never while agents
// or other measurements are running.
async function measure(options) {
  const { link } = options;
  const dir = runDir(options);
  if (!readJson(path.join(dir, `score.${link}.json`))?.pass) throw new Error(`${link} did not pass; only passing links are measured`);
  const work = path.join(dir, `score-${link}`);
  must('npm', ['install', '--no-audit', '--no-fund'], { cwd: work });
  must('npm', ['run', 'build'], { cwd: work });
  must('npm', ['run', 'build', '--workspace', 'example'], { cwd: work });
  const loadBefore = loadAverage();
  const { server, url } = await serve(path.join(work, 'example/dist/web'));
  const out = path.join(dir, `measure.${link}.check.json`);
  fs.rmSync(out, { force: true });
  try {
    await shGroup('node', [path.join(SEALED, 'checks', config.app, 'check.mjs'), '--url', url, '--stage', link, '--out', out], 30 * 60 * 1000);
  } finally {
    server.close();
  }
  fs.rmSync(path.join(work, 'node_modules'), { recursive: true, force: true });
  const checked = readJson(out);
  const record = { arm: options.arm, rep: options.rep, link, measuredAt: new Date().toISOString(), loadBefore, loadAfter: loadAverage(), cores: os.cpus().length, metrics: checked?.metrics ?? null, errors: checked?.errors ?? ['check produced no output'] };
  writeJson(path.join(dir, `measure.${link}.json`), record);
  console.log(JSON.stringify({ run: runName(options), link, loadBefore, metrics: record.metrics }));
}

async function chain(options) {
  for (const link of LINKS) {
    if (!readJson(path.join(runDir(options), `${link}.json`))) await runLink({ ...options, link });
    const scored = readJson(path.join(runDir(options), `score.${link}.json`));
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

const args = parseArgs(process.argv.slice(2));
if (args._[0] === 'plan') plan();
else {
  const options = { arm: args.arm, rep: Number(args.rep) };
  if (!config.arms[options.arm] || !options.rep) throw new Error('Usage: run.mjs plan | chain|link|score|measure --arm v0|v1|r0|r1 --rep N [--link release|change1|change2]');
  if (args._[0] === 'chain') await chain(options);
  else if (args._[0] === 'link') await runLink({ ...options, link: args.link });
  else if (args._[0] === 'score') await score({ ...options, link: args.link });
  else if (args._[0] === 'measure') await measure({ ...options, link: args.link });
  else throw new Error('Unknown command');
}
