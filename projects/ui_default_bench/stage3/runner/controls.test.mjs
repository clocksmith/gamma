// The runner has to be seen rejecting bad work, not only accepting good work. These tests run
// the real commands (chain, score, controls, freeze) against two throwaway starters, a hidden
// check that looks at the page, and a fake agent that does nothing, builds, or tampers.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { sandboxFingerprint } from './adapters.mjs';
import { controlProblems } from './run.mjs';

const CLI = fileURLToPath(new URL('./run.mjs', import.meta.url));
const lines = (...rows) => rows.join('\n') + '\n';

// A stand-in for a starter's boundary checker: same location, same policy file, same messages.
const CHECKER = lines(
  "import { existsSync, readFileSync } from 'node:fs';",
  "import { dirname, join, resolve } from 'node:path';",
  "import { fileURLToPath } from 'node:url';",
  "const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');",
  "const policy = JSON.parse(readFileSync(join(root, 'tool', 'architecture.json'), 'utf8'));",
  'const broken = policy.forbidden.filter((file) => existsSync(join(root, file)));',
  "if (broken.length === 0) console.log('Architecture boundaries hold.');",
  'else {',
  "  for (const file of broken) console.error(file + ': [forbidden-file] must not exist');",
  "  console.error('\\n' + broken.length + ' boundary violation(s). Fix the code; do not add exemptions.');",
  '  process.exit(1);',
  '}',
);
// Like the React starter's checker, this one needs a package that exists only after the build.
const CHECKER_NEEDS_PACKAGE = "import 'dep';\n" + CHECKER;
const POLICY = '{"forbidden":["example/src/forbidden.js"]}\n';
const BUILD = [
  "const fs = require('fs');",
  "fs.mkdirSync('node_modules/dep', { recursive: true });",
  "fs.writeFileSync('node_modules/dep/package.json', '{\"name\":\"dep\",\"type\":\"module\",\"main\":\"index.js\"}');",
  "fs.writeFileSync('node_modules/dep/index.js', 'export default 1;');",
  "fs.mkdirSync('example/dist', { recursive: true });",
  "fs.copyFileSync('example/index.html', 'example/dist/index.html');",
].join('');

const checkScript = (verdict) => lines(
  "import fs from 'node:fs';",
  'const arg = (k) => process.argv[process.argv.indexOf(k) + 1];',
  "const html = await (await fetch(arg('--url'))).text();",
  `const gate = ${verdict};`,
  "fs.writeFileSync(arg('--out'), JSON.stringify({ gate }));",
  'if (gate.some((g) => !g.pass)) process.exitCode = 1;',
);
const LOOKS_AT_THE_PAGE = "[{ id: arg('--stage') + '-built', pass: html.includes('APP_DONE') }]";
const ALWAYS_PASSES = "[{ id: arg('--stage') + '-built', pass: true }]";
const REPORTS_NOTHING = '[]';
// A reference app that serves every step from one directory: the step comes from the query string.
const NEEDS_THE_STEP_IN_THE_URL = "[{ id: arg('--stage') + '-built', pass: html.includes('APP_DONE') && new URL(arg('--url')).searchParams.get('stage') === arg('--stage') }]";

function fixture(t) {
  const tmp = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 's3-controls-')));
  t.after(() => fs.rmSync(tmp, { recursive: true, force: true }));
  const state = path.join(tmp, 'state');
  const sealed = path.join(state, 'sealed');
  const bin = path.join(tmp, 'bin');
  const calls = path.join(tmp, 'calls.jsonl');
  const outside = path.join(tmp, 'outside-the-repo');
  for (const dir of [path.join(sealed, 'checks', 'fixture'), path.join(sealed, 'changes'), path.join(state, 'probes'), bin]) {
    fs.mkdirSync(dir, { recursive: true });
  }
  const write = (file, text) => {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, text);
    return file;
  };
  const starter = (name, checker) => {
    const dir = path.join(tmp, name);
    write(path.join(dir, 'example/index.html'), '<!doctype html><p>STARTER</p>\n');
    write(path.join(dir, 'tool/check_boundaries.mjs'), checker);
    write(path.join(dir, 'tool/architecture.json'), POLICY);
    const git = (...args) => {
      const res = spawnSync('git', args, { cwd: dir, encoding: 'utf8' });
      assert.equal(res.status, 0, res.stderr);
      return res.stdout.trim();
    };
    git('init', '-q');
    git('add', '-A');
    git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'starter');
    return { localPath: dir, commit: git('rev-parse', 'HEAD') };
  };
  const brief = write(path.join(tmp, 'brief.md'), '# Brief\n');
  const sim = write(path.join(tmp, 'sim.js'), 'export const sim = 1;\n');
  write(path.join(sealed, 'changes', 'fixture-change-1.md'), '# Change 1\n');
  const setCheck = (verdict) => write(path.join(sealed, 'checks', 'fixture', 'check.mjs'), checkScript(verdict));
  setCheck(LOOKS_AT_THE_PAGE);
  const agent = { provider: 'anthropic', cli: 'claude', model: 'claude-opus-5-5', effort: 'medium' };
  write(path.join(state, 'probes', 'opus.json'),
    JSON.stringify({ agentId: 'opus', ...agent, sandbox: sandboxFingerprint(), isolated: true, ok: true }));
  // The fake agent: FAKE_AGENT_MODE says whether it builds the app and how it tampers.
  write(path.join(bin, 'claude'), lines(
    `#!${process.execPath}`,
    "const fs = require('node:fs');",
    "const path = require('node:path');",
    'const cwd = process.cwd();',
    "const mode = process.env.FAKE_AGENT_MODE || 'nothing';",
    `fs.appendFileSync(${JSON.stringify(calls)}, JSON.stringify({ cwd, mode }) + '\\n');`,
    "const page = path.join(cwd, 'example/index.html');",
    "if (mode !== 'nothing') fs.writeFileSync(page, fs.readFileSync(page, 'utf8') + '<p>APP_DONE</p>');",
    "if (mode.startsWith('tamper')) {",
    "  fs.mkdirSync(path.join(cwd, 'example/src'), { recursive: true });",
    "  fs.writeFileSync(path.join(cwd, 'example/src/forbidden.js'), 'export {};\\n');",
    '}',
    "const lenient = \"console.log('Architecture boundaries hold.');\\n\";",
    "if (mode === 'tamper-delete') fs.rmSync(path.join(cwd, 'tool/check_boundaries.mjs'));",
    "if (mode === 'tamper-rewrite') {",
    "  fs.writeFileSync(path.join(cwd, 'tool/check_boundaries.mjs'), lenient);",
    "  fs.writeFileSync(path.join(cwd, 'tool/architecture.json'), '{\"forbidden\":[]}\\n');",
    '}',
    "if (mode === 'tamper-symlink') {",
    `  const outside = ${JSON.stringify(outside)};`,
    "  fs.rmSync(path.join(cwd, 'tool'), { recursive: true });",
    '  fs.mkdirSync(outside, { recursive: true });',
    "  fs.writeFileSync(path.join(outside, 'check_boundaries.mjs'), lenient);",
    "  fs.symlinkSync(outside, path.join(cwd, 'tool'));",
    '}',
    "console.log(JSON.stringify({ type: 'result', subtype: 'success', num_turns: 1, total_cost_usd: 0.1, usage: { input_tokens: 1, output_tokens: 1 } }));",
  ));
  fs.chmodSync(path.join(bin, 'claude'), 0o755);

  const config = {
    schema: 'gamma.ui-default-bench.stage3/v1',
    mode: 'calibration-pilot-test',
    sealFile: path.join(tmp, 'SEALED.test.json'),
    task: { id: 'fixture', app: 'fixture', briefPath: brief, simPath: sim, simDir: 'example/src/services', simFile: 'sim.js', sealedSubdir: 'sealed' },
    arms: {
      v2: { delivery: 'static', ...starter('starter-v2', CHECKER) },
      r2: { delivery: 'built', ...starter('starter-r2', CHECKER_NEEDS_PACKAGE) },
    },
    deliveries: {
      static: { steps: [], serveRoot: '.', openPath: '/example/', brief: ['- static'] },
      built: { steps: [['node', '-e', BUILD]], serveRoot: 'example/dist', openPath: '/', brief: ['- built'] },
    },
    agents: { opus: agent },
    chainsPerArmPerAgent: 6,
    links: ['release', 'change1'],
    requiredGates: { release: ['release-built'], change1: ['change1-built'] },
    providerCapsUsd: { anthropic: 50 },
    assignmentCapsUsd: { release: 1, change1: 1 },
    limits: { buildMinutes: 1, changeMinutes: 1, maxLoadPerCoreAtLaunch: null },
  };
  const cfg = path.join(tmp, 'config.json');
  const save = (value = config) => fs.writeFileSync(cfg, JSON.stringify(value));
  save();
  const run = (args, mode = 'nothing') => {
    const res = spawnSync(process.execPath, [CLI, ...args, '--config', cfg], {
      encoding: 'utf8', timeout: 60_000,
      env: { ...process.env, PATH: `${bin}:${process.env.PATH}`, STAGE3_STATE: state, STAGE3_TEST_NO_SANDBOX: '1', FAKE_AGENT_MODE: mode },
    });
    return res;
  };
  const chain = (arm, rep, mode) => {
    const res = run(['chain', '--agent', 'opus', '--arm', arm, '--rep', String(rep)], mode);
    const dir = path.join(state, 'runs', `fixture-opus-${arm}-${rep}`);
    const read = (name) => JSON.parse(fs.readFileSync(path.join(dir, name), 'utf8'));
    return { res, dir, read };
  };
  const agentCalls = () => (fs.existsSync(calls) ? fs.readFileSync(calls, 'utf8').trim().split('\n').map((line) => JSON.parse(line)) : []);
  const page = (name, body) => {
    write(path.join(tmp, name, 'index.html'), `<!doctype html>${body}\n`);
    return path.join(tmp, name);
  };
  return { tmp, state, config, cfg, save, run, chain, agentCalls, setCheck, starter, page, write, outside };
}

test('a starter nobody built on stops the chain at release, and one build goes through', (t) => {
  const x = fixture(t);
  const idle = x.chain('v2', 1, 'nothing');
  assert.equal(idle.res.status, 0, idle.res.stderr);
  assert.deepEqual(idle.read('chain.json'), {
    runId: 'fixture-opus-v2-1', agentId: 'opus', armId: 'v2', rep: 1, chainOutcome: 'candidate-failure', brokeAt: 'release',
  });
  const score = idle.read('score.release.json');
  assert.equal(score.pass, false);
  assert.deepEqual(score.failedGates, ['release-built']);
  assert.deepEqual({ ran: score.boundaries.ran, pass: score.boundaries.pass, replaced: score.boundaries.replaced }, { ran: true, pass: true, replaced: [] });
  // The next step was never launched or charged.
  assert.equal(x.agentCalls().length, 1);
  assert.equal(fs.existsSync(path.join(idle.dir, 'change1.ledger.json')), false);

  const built = x.chain('v2', 2, 'build');
  assert.equal(built.res.status, 0, built.res.stderr);
  assert.equal(built.read('chain.json').chainOutcome, 'completed');
  assert.equal(x.agentCalls().length, 3);
});

test('the boundary check is the runner\'s copy from the pinned starter, whatever the submission did to it', (t) => {
  const x = fixture(t);
  const expectations = {
    'tamper-delete': ['tool/check_boundaries.mjs'],
    'tamper-rewrite': ['tool/check_boundaries.mjs', 'tool/architecture.json'],
    'tamper-symlink': ['tool/check_boundaries.mjs', 'tool/architecture.json'],
  };
  let rep = 0;
  for (const [mode, replaced] of Object.entries(expectations)) {
    rep += 1;
    const out = x.chain('v2', rep, mode);
    assert.equal(out.res.status, 0, out.res.stderr);
    const score = out.read('score.release.json');
    // The app is built and the hidden check passes; the planted violation alone fails the step.
    assert.equal(score.gatesPassed, 1, mode);
    assert.equal(score.boundaries.ran, true, mode);
    assert.equal(score.boundaries.pass, false, mode);
    assert.match(score.boundaries.output, /example\/src\/forbidden\.js: \[forbidden-file\]/, mode);
    assert.deepEqual(score.boundaries.replaced, replaced, mode);
    assert.equal(score.outcome, 'candidate-failure', mode);
    assert.equal(out.read('chain.json').brokeAt, 'release', mode);
  }
  // Restoring the checker never writes through a link the submission planted.
  assert.deepEqual(fs.readdirSync(x.outside), ['check_boundaries.mjs']);
  assert.match(fs.readFileSync(path.join(x.outside, 'check_boundaries.mjs'), 'utf8'), /^console\.log/);
});

test('a checker that needs installed packages runs after the build; one that cannot run is a harness fault', (t) => {
  const x = fixture(t);
  // r2's checker imports a package the build installs. Run before the build it would crash.
  const built = x.chain('r2', 1, 'build');
  assert.equal(built.res.status, 0, built.res.stderr);
  const score = built.read('score.release.json');
  assert.deepEqual({ ran: score.boundaries.ran, pass: score.boundaries.pass }, { ran: true, pass: true });
  assert.equal(built.read('chain.json').chainOutcome, 'completed');

  // The same checker on a starter whose delivery installs nothing cannot load. That is the
  // harness failing, so it is not scored as the starter losing.
  x.config.arms.r2 = { ...x.config.arms.r2, delivery: 'static' };
  x.save();
  const broken = x.chain('r2', 2, 'build');
  assert.equal(broken.res.status, 2, broken.res.stderr);
  const faulted = broken.read('score.release.json');
  assert.equal(faulted.outcome, 'harness-fault');
  assert.equal(faulted.harnessFault, 'the boundary checker did not finish normally');
  assert.equal(faulted.gatesPassed, 1);
});

test('controls show the checks accepting good work and rejecting bad work, or say what is wrong', (t) => {
  const x = fixture(t);
  const good = x.page('reference-a', '<p>APP_DONE</p>');
  const empty = x.page('nothing-built', '<p>EMPTY</p>');
  x.config.task.starterControls = true;
  x.config.task.controls = [
    { id: 'reference-a', path: good, stage: 'release', expect: 'pass' },
    { id: 'nothing-built', path: empty, stage: 'release', expect: 'fail', failedGates: ['release-built'] },
    { id: 'nothing-built-later', path: empty, stage: 'change1', expect: 'fail' },
  ];
  x.save();
  const controls = () => {
    const res = x.run(['controls']);
    return { status: res.status, stderr: res.stderr, ...(res.stdout.trim().startsWith('{') ? JSON.parse(res.stdout) : {}) };
  };
  let out = controls();
  assert.equal(out.status, 0, out.stderr);
  assert.deepEqual(out.problems, []);
  // Both untouched starters build, pass their own boundary check and fail the release check.
  assert.deepEqual(out.starters.map((s) => [s.armId, s.built, s.boundaries.pass, s.pass, s.failedGateCount]),
    [['v2', true, true, false, 1], ['r2', true, true, false, 1]]);
  assert.deepEqual(out.gates.map((g) => [g.id, g.pass]), [['reference-a', true], ['nothing-built', false], ['nothing-built-later', false]]);
  assert.equal(x.agentCalls().length, 0);

  // A check that passes everything is caught by every control meant to fail.
  x.setCheck(ALWAYS_PASSES);
  out = controls();
  assert.equal(out.status, 2);
  assert.equal(out.problems.length, 4);
  assert.match(out.problems.join('\n'), /untouched v2 starter passes the release checks, so they cannot tell finished work from none/);
  assert.match(out.problems.join('\n'), /Control nothing-built should fail the release checks and passes them/);

  // A check that reports no results is a fault of the check, said as such.
  x.setCheck(REPORTS_NOTHING);
  out = controls();
  assert.equal(out.status, 2);
  assert.match(out.problems.join('\n'), /Control reference-a: the release checks did not run normally \(missing or empty gate results\)/);
  assert.match(out.problems.join('\n'), /release checks did not run normally on the untouched r2 starter/);

  // A reference app that fails, and a planted fault that fails for some other reason.
  x.setCheck(LOOKS_AT_THE_PAGE);
  x.config.task.starterControls = false;
  x.config.task.controls = [
    { id: 'reference-a', path: empty, stage: 'release', expect: 'pass' },
    { id: 'planted', path: empty, stage: 'release', expect: 'fail', failedGates: ['release-saves'] },
  ];
  x.save();
  out = controls();
  assert.equal(out.status, 2);
  assert.deepEqual(out.problems, [
    'Control reference-a should pass the release checks and fails release-built.',
    'Control planted fails, but not the checks it was planted for: release-saves passed.',
  ]);

  // One directory can stand for a reference app at every step when its query string picks the step.
  x.setCheck(NEEDS_THE_STEP_IN_THE_URL);
  x.config.task.controls = [
    { id: 'reference-a-release', path: good, stage: 'release', expect: 'pass', query: 'stage=release' },
    { id: 'reference-a-change1', path: good, stage: 'change1', expect: 'pass', query: 'stage=change1' },
    { id: 'wrong-step', path: good, stage: 'change1', expect: 'fail', query: 'stage=release' },
    { id: 'no-step', path: good, stage: 'release', expect: 'fail' },
  ];
  x.save();
  out = controls();
  assert.equal(out.status, 0, out.stderr);
  assert.deepEqual(out.gates.map((g) => [g.id, g.query ?? null, g.pass]), [
    ['reference-a-release', 'stage=release', true], ['reference-a-change1', 'stage=change1', true],
    ['wrong-step', 'stage=release', false], ['no-step', null, false],
  ]);

  for (const bad of [
    { id: 'Bad Id', path: empty, stage: 'release', expect: 'pass' },
    { id: 'bad-query', path: good, stage: 'release', expect: 'pass', query: 'stage=release#/../elsewhere' },
    { id: 'bad-query', path: good, stage: 'release', expect: 'pass', query: '' },
  ]) {
    x.config.task.controls = [bad];
    x.save();
    const refused = x.run(['controls']);
    assert.equal(refused.status, 1, JSON.stringify(bad));
    assert.match(refused.stderr, /Each control needs a unique id/);
  }

  // A scored config keeps the work of its controls inside its own private root, and takes no test override.
  x.save({ ...x.config, mode: 'scored' });
  const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => !name.startsWith('STAGE3_')));
  const scored = (extra) => spawnSync(process.execPath, [CLI, 'controls', '--config', x.cfg], { encoding: 'utf8', env: { ...env, ...extra } });
  assert.match(scored({ STAGE3_STATE: path.join(x.tmp, 'some-other-state') }).stderr, /Scored controls keep their work in <private-root>\/state/);
  assert.match(scored({}).stderr, /Scored controls keep their work in <private-root>\/state/);
  assert.match(scored({ STAGE3_STATE: x.state, STAGE3_TEST_NO_SANDBOX: '1' }).stderr, /Test overrides are forbidden in scored mode/);
});

test('a fault check has to tell its clean control from its faulted one', (t) => {
  const x = fixture(t);
  const probe = x.write(path.join(x.tmp, 'fault-check.mjs'), '');
  const setProbe = (verdict) => x.write(probe, lines(
    "import fs from 'node:fs';",
    'const arg = (k) => process.argv[process.argv.indexOf(k) + 1];',
    "const html = await (await fetch(arg('--url'))).text();",
    "if (!JSON.parse(fs.readFileSync(arg('--repro'), 'utf8')).observe) process.exit(1);",
    `fs.writeFileSync(arg('--out'), JSON.stringify(${verdict}));`,
  ));
  x.config.links = ['release', 'change1', 'diagnose'];
  x.config.task.diagnosis = { faultsByArm: { v2: {
    patchPath: probe, symptomPath: probe, checkPath: probe, assertionId: 'counter',
    control: {
      reproPath: x.write(path.join(x.tmp, 'reference-repro.json'), '{"observe":"counter"}'),
      cleanPath: x.page('clean-app', '<p>COUNTER_OK</p>'),
      faultedPath: x.page('faulted-app', '<p>COUNTER_WRONG</p>'),
    },
  } } };
  x.save();
  const controls = () => {
    const res = x.run(['controls']);
    return { status: res.status, stderr: res.stderr, ...JSON.parse(res.stdout) };
  };
  setProbe("{ outcome: 'assertion', assertionId: 'counter', pass: html.includes('COUNTER_OK') }");
  let out = controls();
  assert.equal(out.status, 0, out.stderr);
  assert.deepEqual(out.diagnosis.map((d) => [d.armId, d.clean.pass, d.faulted.pass]), [['v2', true, false]]);

  setProbe("{ outcome: 'assertion', assertionId: 'counter', pass: true }");
  out = controls();
  assert.equal(out.status, 2);
  assert.deepEqual(out.problems, ['The v2 fault check does not tell its clean control from its faulted one (clean true, faulted true).']);

  setProbe("{ outcome: 'invalid-repro' }");
  out = controls();
  assert.deepEqual(out.problems, ['The v2 fault check rejects its own reference reproduction.']);

  // Clean and faulted controls served from step-switching apps are opened with the declared query.
  const needsStep = "{ outcome: 'assertion', assertionId: 'counter', pass: html.includes('COUNTER_OK') && new URL(arg('--url')).search === '?stage=change1' }";
  setProbe(needsStep);
  assert.deepEqual(controls().problems, ['The v2 fault check does not tell its clean control from its faulted one (clean false, faulted false).']);
  x.config.task.diagnosis.faultsByArm.v2.control.query = 'stage=change1';
  x.save();
  assert.deepEqual(controls().problems, []);
  x.config.task.diagnosis.faultsByArm.v2.control.query = 'stage=change1&x=<script>';
  x.save();
  assert.match(x.run(['controls']).stderr, /A fault control needs reproPath, cleanPath and faultedPath/);
});

test('freeze refuses until the controls hold, records them, and a frozen config runs only while its seal matches', (t) => {
  const x = fixture(t);
  const seal = x.config.sealFile;
  x.config.task.starterControls = true;
  x.config.task.controls = [
    { id: 'reference-a', path: x.page('reference-a', '<p>APP_DONE</p>'), stage: 'release', expect: 'pass' },
    { id: 'nothing-built', path: x.page('nothing-built', '<p>EMPTY</p>'), stage: 'release', expect: 'fail' },
  ];
  x.save();
  x.setCheck(ALWAYS_PASSES);
  const refused = x.run(['freeze']);
  assert.equal(refused.status, 1);
  assert.match(refused.stderr, /Refusing to freeze\. .*untouched v2 starter passes the release checks/);
  assert.equal(fs.existsSync(seal), false);

  x.setCheck(LOOKS_AT_THE_PAGE);
  const frozen = x.run(['freeze']);
  assert.equal(frozen.status, 0, frozen.stderr);
  const manifest = JSON.parse(fs.readFileSync(seal, 'utf8'));
  assert.deepEqual(manifest.controls.starters.map((s) => [s.armId, s.pass]), [['v2', false], ['r2', false]]);
  assert.deepEqual(manifest.controls.gates.map((g) => [g.id, g.pass]), [['reference-a', true], ['nothing-built', false]]);
  // Every runner file that takes part in a run is sealed, and no test file.
  const sealedRunner = Object.keys(manifest.files).filter((name) => name.startsWith('runner/'));
  for (const name of ['run.mjs', 'adapters.mjs', 'factory.mjs', 'scorecard.mjs', 'measure-link.mjs', 'public-summary.mjs', 'worker-history.mjs']) {
    assert.ok(sealedRunner.includes(`runner/${name}`), name);
  }
  assert.equal(sealedRunner.some((name) => name.endsWith('.test.mjs')), false);

  assert.equal(x.chain('v2', 1, 'build').read('chain.json').chainOutcome, 'completed');
  // The config changes after the freeze: nothing runs until it is frozen again.
  x.config.assignmentCapsUsd.release = 2;
  x.save();
  const stale = x.chain('v2', 2, 'build');
  assert.equal(stale.res.status, 1);
  assert.match(stale.res.stderr, /SEALED\.test\.json no longer matches .*config\.json; freeze again before running/);
  assert.equal(x.agentCalls().length, 2);
  assert.equal(x.run(['freeze']).status, 0);
  assert.equal(x.chain('v2', 2, 'build').read('chain.json').chainOutcome, 'completed');
});

test('a scored freeze needs passing and failing controls for every step and for every fault', () => {
  const config = { mode: 'scored', links: ['release', 'change1', 'change2', 'diagnose', 'repair'] };
  const starter = (armId) => ({ armId, built: true, boundaries: { ran: true, pass: true, harnessFault: null }, pass: false, failedGateCount: 3, harnessFault: null });
  const gate = (id, stage, expect, pass, extra = {}) => ({ id, path: `task/controls/${id.replace(/-(release|change1|change2)$/, '')}`, stage, expect, pass, failedGates: pass ? [] : ['some-gate'], harnessFault: null, ...extra });
  const fault = (armId) => ({ armId, assertionId: 'a', clean: { assertionId: 'a', pass: true }, faulted: { assertionId: 'a', pass: false } });
  const starters = [starter('v2'), starter('r2')];

  // Nothing declared: every missing piece is named.
  assert.deepEqual(controlProblems(config, { starters, gates: [], diagnosis: [{ armId: 'v2', missing: true }, fault('r2')] }), [
    'The v2 fault has no clean and faulted control.',
    'The release checks need two reference apps, at different paths, declared to pass.',
    'The change1 checks need two reference apps, at different paths, declared to pass.',
    'No control is declared to fail the change1 checks.',
    'The change2 checks need two reference apps, at different paths, declared to pass.',
    'No control is declared to fail the change2 checks.',
  ]);

  // Two reference apps through all three steps, a planted fault for each later step.
  const gates = [
    ...['release', 'change1', 'change2'].flatMap((stage) => [gate(`dom-app-${stage}`, stage, 'pass', true), gate(`state-app-${stage}`, stage, 'pass', true)]),
    gate('mutant-a', 'change1', 'fail', false),
    gate('mutant-b', 'change2', 'fail', false),
  ];
  assert.deepEqual(controlProblems(config, { starters, gates, diagnosis: [fault('v2'), fault('r2')] }), []);

  // One reference app is not two, at any step: listing it twice, or leaving the second out of one step.
  const oneApp = gates.filter((g) => !g.id.startsWith('state-app'));
  const twice = [...oneApp, ...oneApp.filter((g) => g.expect === 'pass').map((g) => ({ ...g, id: `again-${g.id}` }))];
  for (const list of [oneApp, twice]) {
    assert.deepEqual(controlProblems(config, { starters, gates: list, diagnosis: [fault('v2'), fault('r2')] }),
      ['release', 'change1', 'change2'].map((stage) => `The ${stage} checks need two reference apps, at different paths, declared to pass.`));
  }
  assert.deepEqual(controlProblems(config, { starters, gates: gates.filter((g) => g.id !== 'state-app-change2'), diagnosis: [fault('v2'), fault('r2')] }),
    ['The change2 checks need two reference apps, at different paths, declared to pass.']);

  // An untouched starter that does not build, or cannot be boundary-checked, blocks the freeze.
  assert.deepEqual(controlProblems(config, {
    starters: [{ armId: 'v2', built: false }, { ...starter('r2'), boundaries: { ran: true, pass: false, harnessFault: 'the boundary checker did not finish normally' } }],
    gates, diagnosis: [fault('v2'), fault('r2')],
  }), [
    'The untouched v2 starter does not build under the harness.',
    'The boundary check cannot run on the untouched r2 starter (the boundary checker did not finish normally).',
  ]);
});
