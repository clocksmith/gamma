#!/usr/bin/env node
// Stage 0 runner: one agent assignment (a first release or a change), then scoring.
//
//   node run.mjs build  --app inbox|sheet --starter vanilla|react --rep 1
//   node run.mjs change --app inbox|sheet --starter vanilla|react --rep 1
//   node run.mjs score  --app ... --starter ... --rep ... --stage release|change
//   node run.mjs measure --app ... --starter ... --rep ... --stage release|change
//
// Every assignment gets the same model, time limit and dollar cap in both arms.
// The agent's full event stream is kept, including failed and over-budget runs.

import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import zlib from 'node:zlib';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const STAGE0 = path.resolve(HERE, '..');
const config = JSON.parse(fs.readFileSync(path.join(STAGE0, 'stage0.json'), 'utf8'));
const STATE = process.env.STAGE0_STATE || path.join(os.homedir(), '.local/state/deco/ui-bench-stage0');
const SEALED = path.join(STATE, 'sealed');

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

function sha256(file) {
  return createHash('sha256').update(fs.readFileSync(file)).digest('hex');
}

function sh(command, args, options = {}) {
  const result = spawnSync(command, args, { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, ...options });
  return { code: result.status, out: (result.stdout || '') + (result.stderr || '') };
}

function shAsync(command, args, timeoutMs) {
  return new Promise((resolve) => {
    const child = spawn(command, args, { stdio: ['ignore', 'pipe', 'pipe'] });
    let out = '';
    child.stdout.on('data', (chunk) => (out += chunk));
    child.stderr.on('data', (chunk) => (out += chunk));
    const timer = setTimeout(() => child.kill('SIGKILL'), timeoutMs);
    child.on('close', (code) => {
      clearTimeout(timer);
      resolve({ code, out });
    });
  });
}

function must(command, args, options) {
  const result = sh(command, args, options);
  if (result.code !== 0) throw new Error(`${command} ${args.join(' ')} failed:\n${result.out.slice(-2000)}`);
  return result.out;
}

function runDir({ app, starter, rep }) {
  return path.join(STATE, 'runs', `${app}-${starter}-${rep}`);
}

function simFile(app) {
  return app === 'inbox' ? 'inbox-service.js' : 'sheet-service.js';
}

const BUILD_PROMPT = `You are working alone in a clone of a starter repository. Read its README.md and AGENTS.md first.

Build the app described in BRIEF.md using this starter. The service simulator it needs is already at example/src/sim/. Follow the brief's "Delivery" section exactly.

You have ${config.limits.buildMinutes} minutes and a fixed spending cap, and nobody can answer questions. Hidden browser tests will judge the result against the brief, so check your work in a real build before you stop. Work only inside this repository. Do not use the network except for npm install. When the build commands in the brief succeed and you believe the app meets the brief, stop.`;

const CHANGE_PROMPT = `You are working alone in a repository another engineer left behind. It contains a working app built from BRIEF.md on top of a starter; read README.md, AGENTS.md and the app's code first.

Make the change described in CHANGE.md. Everything in BRIEF.md still applies unless CHANGE.md says otherwise.

You have ${config.limits.changeMinutes} minutes and a fixed spending cap, and nobody can answer questions. Hidden browser tests will judge the result against BRIEF.md and CHANGE.md, so check your work in a real build before you stop. Work only inside this repository. Do not use the network except for npm install. When the build commands in the brief succeed and you believe the change is complete and nothing else broke, stop.`;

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
      try {
        process.kill(-child.pid, 'SIGTERM');
      } catch {
        // already gone
      }
      setTimeout(() => {
        try {
          process.kill(-child.pid, 'SIGKILL');
        } catch {
          // already gone
        }
      }, 5000);
    }, minutes * 60 * 1000);
    child.on('close', (code) => {
      clearTimeout(timer);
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

function loadAverage() {
  return os.loadavg().map((value) => Math.round(value * 10) / 10);
}

async function build(options) {
  const dir = runDir(options);
  const repo = path.join(dir, 'repo');
  if (fs.existsSync(dir)) throw new Error(`${dir} already exists; a run is never overwritten`);
  fs.mkdirSync(dir, { recursive: true });
  const starter = config.starters[options.starter];
  must('git', ['clone', '-q', '--no-hardlinks', starter.localPath, repo]);
  must('git', ['checkout', '-q', starter.commit], { cwd: repo });
  must('git', ['remote', 'remove', 'origin'], { cwd: repo });
  fs.copyFileSync(path.join(STAGE0, 'briefs', `${options.app}.md`), path.join(repo, 'BRIEF.md'));
  fs.mkdirSync(path.join(repo, 'example/src/sim'), { recursive: true });
  fs.copyFileSync(path.join(STAGE0, 'sim', simFile(options.app)), path.join(repo, 'example/src/sim', simFile(options.app)));
  must('git', ['add', '-A'], { cwd: repo });
  must('git', ['-c', 'user.name=stage0', '-c', 'user.email=stage0@example.invalid', 'commit', '-q', '-m', 'Stage 0 base: brief and service simulator'], { cwd: repo });
  const loadBefore = loadAverage();
  const agent = await runAgent({
    cwd: repo,
    prompt: BUILD_PROMPT,
    minutes: config.limits.buildMinutes,
    budgetUsd: config.limits.buildUsd,
    logFile: path.join(dir, 'build.events.jsonl'),
  });
  snapshot(repo, 'Stage 0: first release as submitted');
  const record = { ...options, stage: 'release', model: config.model, starterCommit: starter.commit, loadBefore, loadAfter: loadAverage(), agent };
  fs.writeFileSync(path.join(dir, 'build.json'), `${JSON.stringify(record, null, 2)}\n`);
  console.log(JSON.stringify(record));
}

function snapshot(repo, message) {
  sh('git', ['add', '-A'], { cwd: repo });
  sh('git', ['-c', 'user.name=stage0', '-c', 'user.email=stage0@example.invalid', 'commit', '-q', '--allow-empty', '-m', message], { cwd: repo });
}

async function change(options) {
  const dir = runDir(options);
  const releaseScore = JSON.parse(fs.readFileSync(path.join(dir, 'score.release.json'), 'utf8'));
  if (!releaseScore.pass) throw new Error('The first release did not pass; no change is assigned');
  const repo = path.join(dir, 'repo-change');
  if (fs.existsSync(repo)) throw new Error(`${repo} already exists; a run is never overwritten`);
  // The maintainer inherits the submitted source only: no dependencies, no build output.
  must('git', ['clone', '-q', '--no-hardlinks', path.join(dir, 'repo'), repo]);
  must('git', ['remote', 'remove', 'origin'], { cwd: repo });
  fs.copyFileSync(path.join(SEALED, 'changes', `${options.app}-change.md`), path.join(repo, 'CHANGE.md'));
  snapshot(repo, 'Stage 0 base: change request');
  const loadBefore = loadAverage();
  const agent = await runAgent({
    cwd: repo,
    prompt: CHANGE_PROMPT,
    minutes: config.limits.changeMinutes,
    budgetUsd: config.limits.changeUsd,
    logFile: path.join(dir, 'change.events.jsonl'),
  });
  snapshot(repo, 'Stage 0: change as submitted');
  const record = { ...options, stage: 'change', model: config.model, loadBefore, loadAfter: loadAverage(), agent };
  fs.writeFileSync(path.join(dir, 'change.json'), `${JSON.stringify(record, null, 2)}\n`);
  console.log(JSON.stringify(record));
}

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.woff2': 'font/woff2', '.map': 'application/json' };

function serve(root) {
  return new Promise((resolve) => {
    const server = http.createServer((request, response) => {
      const urlPath = decodeURIComponent((request.url || '/').split('?')[0]);
      let file = path.join(root, urlPath === '/' ? 'index.html' : urlPath);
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

function sourceSize(repo) {
  // First-party source, starter and app counted separately.
  const count = (root) => {
    if (!fs.existsSync(root)) return { files: 0, lines: 0 };
    const files = walk(root).filter((file) => /\.(ts|tsx|js|jsx|css)$/.test(file) && !/node_modules|\/dist\/|\.d\.ts$|\/sim\//.test(file));
    const lines = files.reduce((sum, file) => sum + fs.readFileSync(file, 'utf8').split('\n').length, 0);
    return { files: files.length, lines };
  };
  return { app: count(path.join(repo, 'example/src')), starter: count(path.join(repo, 'packages')) };
}

async function score(options) {
  const dir = runDir(options);
  const stage = options.stage;
  const source = path.join(dir, stage === 'release' ? 'repo' : 'repo-change');
  // Score a clean copy of the submitted commit, from install, as a stranger would.
  const work = path.join(dir, `score-${stage}`);
  fs.rmSync(work, { recursive: true, force: true });
  must('git', ['clone', '-q', '--no-hardlinks', source, work]);
  const result = { ...options, pass: false, built: false, simUnmodified: false, steps: [] };
  const simPath = path.join(work, 'example/src/sim', simFile(options.app));
  result.simUnmodified = fs.existsSync(simPath) && sha256(simPath) === sha256(path.join(STAGE0, 'sim', simFile(options.app)));
  const steps = [
    ['npm', ['install', '--no-audit', '--no-fund']],
    ['npm', ['run', 'build']],
    ['npm', ['run', 'build', '--workspace', 'example']],
  ];
  let ok = true;
  for (const [command, args] of steps) {
    const step = sh(command, args, { cwd: work, timeout: 10 * 60 * 1000 });
    result.steps.push({ command: `${command} ${args.join(' ')}`, code: step.code, tail: step.code === 0 ? '' : step.out.slice(-1500) });
    if (step.code !== 0) {
      ok = false;
      break;
    }
  }
  const dist = path.join(work, 'example/dist/web');
  result.built = ok && fs.existsSync(path.join(dist, 'index.html'));
  result.source = sourceSize(work);
  const pkg = JSON.parse(fs.readFileSync(path.join(work, 'example/package.json'), 'utf8'));
  result.exampleDependencies = Object.keys(pkg.dependencies || {});
  if (result.built) {
    const scripts = walk(dist).filter((file) => /\.(js|mjs)$/.test(file));
    result.jsBytes = scripts.reduce((sum, file) => sum + fs.statSync(file).size, 0);
    result.jsGzipBytes = scripts.reduce((sum, file) => sum + zlib.gzipSync(fs.readFileSync(file), { level: 9 }).length, 0);
    const { server, url } = await serve(dist);
    try {
      const out = path.join(dir, `check.${stage}.json`);
      fs.rmSync(out, { force: true });
      // Asynchronous on purpose: the static server above runs in this process.
      const check = await shAsync('node', [path.join(SEALED, 'checks', options.app, 'check.mjs'), '--url', url, '--stage', stage, '--out', out], 30 * 60 * 1000);
      if (fs.existsSync(out)) {
        const checked = JSON.parse(fs.readFileSync(out, 'utf8'));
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
  fs.writeFileSync(path.join(dir, `score.${stage}.json`), `${JSON.stringify(result, null, 2)}\n`);
  const failed = (result.gate || []).filter((item) => !item.pass).map((item) => item.id);
  console.log(JSON.stringify({ run: path.basename(dir), stage, pass: result.pass, built: result.built, simUnmodified: result.simUnmodified, failed, jsGzipBytes: result.jsGzipBytes }));
}

// Browser timings for one finished build, taken on its own, never while agents
// or other measurements are running. The pass or fail decision comes from
// `score`; only the metrics are read here.
async function measure(options) {
  const dir = runDir(options);
  const stage = options.stage;
  const dist = path.join(dir, `score-${stage}`, 'example/dist/web');
  if (!fs.existsSync(path.join(dist, 'index.html'))) throw new Error(`No built app at ${dist}`);
  const loadBefore = loadAverage();
  const { server, url } = await serve(dist);
  const out = path.join(dir, `measure.${stage}.check.json`);
  fs.rmSync(out, { force: true });
  try {
    await shAsync('node', [path.join(SEALED, 'checks', options.app, 'check.mjs'), '--url', url, '--stage', stage, '--out', out], 30 * 60 * 1000);
  } finally {
    server.close();
  }
  const checked = fs.existsSync(out) ? JSON.parse(fs.readFileSync(out, 'utf8')) : null;
  const record = {
    ...options,
    measuredAt: new Date().toISOString(),
    loadBefore,
    loadAfter: loadAverage(),
    cores: os.cpus().length,
    metrics: checked?.metrics ?? null,
    errors: checked?.errors ?? ['check produced no output'],
  };
  fs.writeFileSync(path.join(dir, `measure.${stage}.json`), `${JSON.stringify(record, null, 2)}\n`);
  console.log(JSON.stringify({ run: path.basename(dir), stage, loadBefore, metrics: record.metrics }));
}

const args = parseArgs(process.argv.slice(2));
const options = { app: args.app, starter: args.starter, rep: Number(args.rep) };
if (!['inbox', 'sheet'].includes(options.app) || !config.starters[options.starter] || !options.rep) {
  throw new Error('Usage: run.mjs build|change|score --app inbox|sheet --starter vanilla|react --rep N [--stage release|change]');
}
if (args._[0] === 'build') await build(options);
else if (args._[0] === 'change') await change(options);
else if (args._[0] === 'score') await score({ ...options, stage: args.stage });
else if (args._[0] === 'measure') await measure({ ...options, stage: args.stage });
else throw new Error('Unknown command');
