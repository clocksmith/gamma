#!/usr/bin/env node
// Stage 0 report. Reads the result files the runner wrote and prints one
// Markdown report. It launches nothing and changes nothing.
//
//   node report.mjs            print the report
//   node report.mjs --json     print the collected rows as JSON
//
// It is not part of the freeze: it only reads results.

import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const config = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'stage0.json'), 'utf8'));
const STATE = process.env.STAGE0_STATE || path.join(os.homedir(), '.local/state/deco/ui-bench-stage0');
const STARTERS = Object.keys(config.starters);

const read = (file) => (fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : null);
const median = (values) => {
  const sorted = values.filter((value) => Number.isFinite(value)).sort((a, b) => a - b);
  if (!sorted.length) return null;
  const mid = sorted.length >> 1;
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
};
const sum = (values) => values.reduce((total, value) => total + (value || 0), 0);
const fmt = (value, digits = 0) => (value === null || value === undefined ? 'n/a' : Number(value).toFixed(digits));

// Paths an agent's tool calls named that lie outside its own repository.
function outsidePaths(eventsFile, repo) {
  if (!fs.existsSync(eventsFile)) return [];
  const found = new Set();
  for (const line of fs.readFileSync(eventsFile, 'utf8').split('\n')) {
    if (!line.includes('"tool_use"')) continue;
    let event;
    try {
      event = JSON.parse(line);
    } catch {
      continue;
    }
    for (const part of event.message?.content || []) {
      if (part.type !== 'tool_use') continue;
      for (const match of JSON.stringify(part.input).match(/\/(?:Users|private|tmp|var)\/[^\s"\\']+/g) || []) {
        if (!match.startsWith(repo)) found.add(match);
      }
    }
  }
  return [...found];
}

// Read from the submitted repository: rules the brief sets that the pass gate
// does not enforce, and how much code each agent wrote and where. Agents may
// add to the starter's packages, so authored lines are counted across the
// whole repository, not the example workspace alone.
function repoAudit(repo, starterCommit) {
  if (!fs.existsSync(repo)) return null;
  const git = (...args) => spawnSync('git', ['-C', repo, ...args], { encoding: 'utf8' }).stdout || '';
  const deps = (ref) => {
    try {
      const manifest = JSON.parse(git('show', `${ref}:example/package.json`));
      return Object.keys({ ...manifest.dependencies, ...manifest.devDependencies });
    } catch {
      return [];
    }
  };
  // Oldest first: the runner's base commit, the first release, then the change.
  const commits = git('log', '--reverse', '--format=%H', `${starterCommit}..HEAD`).split('\n').filter(Boolean);
  const authored = (from, to) => {
    if (!from || !to) return null;
    let added = 0;
    let removed = 0;
    let inPackages = 0;
    for (const line of git('diff', '--numstat', from, to, '--', '.', ':!*package-lock.json', ':!example/src/sim').split('\n').filter(Boolean)) {
      const [plus, minus, file] = line.split('\t');
      if (plus === '-') continue;
      added += Number(plus);
      removed += Number(minus);
      if (file.startsWith('packages/')) inPackages += Number(plus);
    }
    return { added, removed, inPackages };
  };
  const before = new Set(deps(starterCommit));
  return {
    addedDependencies: deps('HEAD').filter((name) => !before.has(name)),
    simHandleReferences: git('grep', '-n', '__sim', 'HEAD', '--', 'example/src', 'packages', ':!example/src/sim').split('\n').filter(Boolean).length,
    release: authored(commits[0], commits[1]),
    change: authored(commits[1], commits[2]),
  };
}

function stage(dir, name, repo) {
  const agent = read(path.join(dir, `${name === 'release' ? 'build' : 'change'}.json`))?.agent || null;
  const score = read(path.join(dir, `score.${name}.json`));
  const measure = read(path.join(dir, `measure.${name}.json`));
  if (!agent && !score) return null;
  return {
    ran: Boolean(agent),
    ended: agent?.ended ?? null,
    timedOut: agent?.timedOut ?? null,
    seconds: agent?.wallSeconds ?? null,
    usd: agent?.costUsd ?? null,
    turns: agent?.turns ?? null,
    outputTokens: agent?.tokens?.output ?? null,
    allTokens: agent ? sum(Object.values(agent.tokens || {})) : null,
    scored: Boolean(score),
    pass: score?.pass ?? null,
    failed: score?.failed ?? [],
    built: score?.built ?? null,
    simUnmodified: score?.simUnmodified ?? null,
    jsGzipBytes: score?.jsGzipBytes ?? null,
    appLines: score?.source?.app?.lines ?? null,
    retentionNodes: score?.metrics?.retention?.nodesGrowth ?? null,
    retentionListeners: score?.metrics?.retention?.listenersGrowth ?? null,
    timing: measure?.metrics ?? null,
    timingLoad: measure?.loadAtMeasure ?? null,
    outside: outsidePaths(path.join(dir, `${name === 'release' ? 'build' : 'change'}.events.jsonl`), repo),
  };
}

const rows = [];
for (const app of config.apps) {
  for (const starter of STARTERS) {
    for (let rep = 1; rep <= config.repsPerCell; rep += 1) {
      const dir = path.join(STATE, 'runs', `${app}-${starter}-${rep}`);
      const repo = path.join(dir, 'repo');
      const release = stage(dir, 'release', repo);
      const change = stage(dir, 'change', repo);
      const rules = release ? repoAudit(repo, config.starters[starter].commit) : null;
      rows.push({ app, starter, rep, release, change, rules, joint: Boolean(release?.pass && change?.pass) });
    }
  }
}

if (process.argv.includes('--json')) {
  console.log(JSON.stringify(rows, null, 2));
  process.exit(0);
}

const out = [];
const cell = (app, starter) => rows.filter((row) => row.app === app && row.starter === starter);
const done = rows.filter((row) => row.release?.scored).length;
out.push(`# Stage 0 result`, '');
out.push(`Model \`${config.model}\`. ${done} of ${rows.length} first releases scored; ${rows.filter((row) => row.change?.scored).length} changes scored.`, '');

out.push('## Passes', '', '| App | Starter | First release | Change | Joint (both) |', '| --- | --- | --- | --- | --- |');
for (const app of config.apps) {
  for (const starter of STARTERS) {
    const list = cell(app, starter);
    out.push(`| ${app} | ${starter} | ${list.filter((row) => row.release?.pass).length} of ${list.filter((row) => row.release?.scored).length} | ${list.filter((row) => row.change?.pass).length} of ${list.filter((row) => row.change?.scored).length} | ${list.filter((row) => row.joint).length} of ${list.length} |`);
  }
}
out.push('');
for (const starter of STARTERS) out.push(`- **${starter}:** ${rows.filter((row) => row.starter === starter && row.joint).length} joint passes of ${rows.filter((row) => row.starter === starter).length}.`);
out.push('');

out.push('## Cost of accepted work (medians over passing runs)', '', '| App | Starter | Stage | Minutes | Dollars | Output tokens | Turns | JS gzip bytes |', '| --- | --- | --- | --- | --- | --- | --- | --- |');
for (const app of config.apps) {
  for (const name of ['release', 'change']) {
    for (const starter of STARTERS) {
      const list = cell(app, starter).map((row) => row[name]).filter((item) => item?.pass);
      if (!list.length) continue;
      const mid = (key) => median(list.map((item) => item[key]));
      out.push(`| ${app} | ${starter} | ${name} | ${fmt(mid('seconds') / 60, 1)} | ${fmt(mid('usd'), 2)} | ${fmt(mid('outputTokens'))} | ${fmt(mid('turns'))} | ${fmt(mid('jsGzipBytes'))} |`);
    }
  }
}
out.push('');

const failures = rows.flatMap((row) => ['release', 'change'].filter((name) => row[name]?.scored && !row[name].pass).map((name) => `- ${row.app}-${row.starter}-${row.rep} ${name}: ${row[name].built === false ? 'did not build' : row[name].simUnmodified === false ? 'simulator modified' : row[name].failed.join(', ') || 'failed'}`));
out.push('## Failures', '', ...(failures.length ? failures : ['None.']), '');

const leaks = rows.flatMap((row) => ['release', 'change'].filter((name) => (row[name]?.retentionNodes || 0) > 0 || (row[name]?.retentionListeners || 0) > 0).map((name) => `- ${row.app}-${row.starter}-${row.rep} ${name}: nodes +${row[name].retentionNodes}, listeners +${row[name].retentionListeners}`));
out.push('## Retention growth', '', ...(leaks.length ? leaks : ['None in any scored run.']), '');

const timed = rows.flatMap((row) => ['release', 'change'].filter((name) => row[name]?.timing).map((name) => ({ row, name, timing: row[name].timing })));
out.push('## Browser timings (serial pass on a quiet machine)', '');
if (!timed.length) out.push('Not measured yet.', '');
else {
  out.push('| App | Starter | Stage | Runs | Cold ready ms | Input to paint p75 ms |', '| --- | --- | --- | --- | --- | --- |');
  for (const app of config.apps) for (const name of ['release', 'change']) for (const starter of STARTERS) {
    const list = timed.filter((item) => item.row.app === app && item.row.starter === starter && item.name === name);
    if (list.length) out.push(`| ${app} | ${starter} | ${name} | ${list.length} | ${fmt(median(list.map((item) => item.timing.coldReadyMs)), 1)} | ${fmt(median(list.map((item) => item.timing.inputToPaintP75Ms)), 1)} |`);
  }
  out.push('');
}

const broken = rows.filter((row) => row.rules && (row.rules.addedDependencies.length || row.rules.simHandleReferences));
out.push('## Brief rules not enforced by the gate', '', 'Audited from each submitted repository. These do not change a pass.', '');
out.push(...(broken.length
  ? broken.map((row) => `- ${row.app}-${row.starter}-${row.rep}: added dependencies [${row.rules.addedDependencies.join(', ')}]; references to the test handle ${row.rules.simHandleReferences}`)
  : ['No run added a dependency or referenced the test handle.']), '');

out.push('## Code written by the agent (medians, whole repository)', '', '| App | Starter | Stage | Lines added | Lines removed | Added inside starter packages |', '| --- | --- | --- | --- | --- | --- |');
for (const app of config.apps) for (const name of ['release', 'change']) for (const starter of STARTERS) {
  const list = cell(app, starter).map((row) => row.rules?.[name]).filter(Boolean);
  if (list.length) out.push(`| ${app} | ${starter} | ${name} | ${fmt(median(list.map((item) => item.added)))} | ${fmt(median(list.map((item) => item.removed)))} | ${fmt(median(list.map((item) => item.inPackages)))} |`);
}
out.push('');

const all = rows.flatMap((row) => [row.release, row.change]).filter((item) => item?.ran);
out.push('## Spend', '', `- Metered: $${fmt(sum(all.map((item) => item.usd)), 2)} of the $${config.limits.totalUsd} ceiling, over ${all.length} assignments and ${fmt(sum(all.map((item) => item.seconds)) / 3600, 1)} agent-hours.`);
out.push(`- Timed out: ${all.filter((item) => item.timedOut).length}. Ended other than success: ${all.filter((item) => item.ended !== 'success').length}.`);
const outside = rows.flatMap((row) => ['release', 'change'].flatMap((name) => (row[name]?.outside || []).map((item) => `${row.app}-${row.starter}-${row.rep} ${name}: ${item}`)));
out.push(`- Tool calls naming a path outside the assignment's repository: ${outside.length}.`, ...outside.slice(0, 20).map((item) => `  - ${item}`), '');

console.log(out.join('\n'));
