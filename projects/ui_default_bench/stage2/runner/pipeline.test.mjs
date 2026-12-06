// Regression checks for the scorer, the timing step and the timing wrapper,
// run against a disposable fixture: a tiny starter repository, a fake hidden
// check and a throwaway state directory. Nothing here launches an agent or
// spends money.
//
//   node --test stage2/runner/pipeline.test.mjs

import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const STAGE = path.resolve(HERE, '..');
const real = JSON.parse(fs.readFileSync(path.join(STAGE, 'stage2.json'), 'utf8'));

const FAKE_CHECK = `import fs from 'node:fs';
const a = process.argv; const at = (n) => a[a.indexOf(n) + 1];
const html = await (await fetch(at('--url'))).text();
const title = /<title>(.*?)<\\/title>/.exec(html)?.[1];
const mode = process.env.FAKE_MODE || 'ok';
if (mode === 'none') process.exit(0);
const metrics = mode === 'nometrics' ? {} : { coldReadyMs: 12, inputToPaintP75Ms: 3, title };
fs.writeFileSync(at('--out'), JSON.stringify({ app: 'editor', stage: at('--stage'), pass: mode !== 'failgate', gate: [{ id: 'loads', pass: mode !== 'failgate' }], metrics, errors: [] }));
if (mode === 'crash') process.exit(3);
`;

function git(cwd, ...args) {
  const result = spawnSync('git', ['-c', 'user.name=fixture', '-c', 'user.email=fixture@example.invalid', ...args], { cwd, encoding: 'utf8' });
  assert.equal(result.status, 0, `git ${args.join(' ')}: ${result.stderr}`);
  return result.stdout.trim();
}

// A copy of this stage with one no-build arm, a frozen fake check, and one
// release whose repository HEAD has moved on since the agent submitted.
function fixture({ measureLimit = 1000 } = {}) {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'stage2-fixture-')));
  const stage = path.join(root, 'stage2');
  const state = path.join(root, 'state');
  fs.mkdirSync(path.join(stage, 'runner'), { recursive: true });
  for (const dir of ['briefs', 'sim']) fs.cpSync(path.join(STAGE, dir), path.join(stage, dir), { recursive: true });
  for (const file of ['run.mjs', 'measure-all.mjs', 'launch.sh', 'package.json', 'package-lock.json']) fs.copyFileSync(path.join(HERE, file), path.join(stage, 'runner', file));

  const starter = path.join(root, 'starter');
  fs.mkdirSync(path.join(starter, 'example'), { recursive: true });
  fs.writeFileSync(path.join(starter, 'example/index.html'), '<!doctype html><title>starter</title>');
  git(starter, 'init', '-q');
  git(starter, 'add', '-A');
  git(starter, 'commit', '-q', '-m', 'starter');
  const starterCommit = git(starter, 'rev-parse', 'HEAD');

  const config = { ...real, arms: { a: { line: 'fixture', delivery: 'plain', localPath: starter, commit: starterCommit } }, chainsPerArm: 1, deliveries: { plain: { steps: [], serveRoot: '.', openPath: '/example/', sizeWholeRoot: false, brief: ['- fixture'] } }, limits: { ...real.limits, maxLoadPerCoreAtLaunch: 1000, maxLoadPerCoreAtMeasure: measureLimit } };
  fs.writeFileSync(path.join(stage, 'stage2.json'), JSON.stringify(config, null, 2));

  const checks = path.join(state, 'sealed/checks', config.app);
  fs.mkdirSync(checks, { recursive: true });
  fs.mkdirSync(path.join(state, 'sealed/changes'), { recursive: true });
  fs.writeFileSync(path.join(checks, 'check.mjs'), FAKE_CHECK);
  fs.writeFileSync(path.join(checks, 'gates.json'), JSON.stringify({ release: ['loads'], change1: ['loads'], change2: ['loads'] }));
  for (const n of [1, 2]) fs.writeFileSync(path.join(state, 'sealed/changes', `${config.app}-change-${n}.md`), `change ${n}`);

  const run = (script, args, env = {}) => spawnSync('node', [path.join(stage, 'runner', script), ...args], { encoding: 'utf8', env: { ...process.env, STAGE2_STATE: state, ...env } });
  const frozen = run('run.mjs', ['freeze']);
  assert.equal(frozen.status, 0, frozen.stderr);

  const dir = path.join(state, 'runs', `${config.app}-a-1`);
  const repo = path.join(dir, 'repo-release');
  fs.mkdirSync(dir, { recursive: true });
  git(root, 'clone', '-q', starter, repo);
  fs.mkdirSync(path.join(repo, config.simDir), { recursive: true });
  fs.copyFileSync(path.join(stage, 'sim', config.simFile), path.join(repo, config.simDir, config.simFile));
  const commit = (title) => {
    fs.writeFileSync(path.join(repo, 'example/index.html'), `<!doctype html><title>${title}</title>`);
    git(repo, 'add', '-A');
    git(repo, 'commit', '-q', '-m', title);
    return git(repo, 'rev-parse', 'HEAD');
  };
  const submitted = commit('submitted');
  const later = commit('moved-after-submission');
  const record = (sha) => fs.writeFileSync(path.join(dir, 'release.json'), JSON.stringify({ arm: 'a', rep: 1, link: 'release', capUsd: 2, base: starterCommit, submitted: sha, agent: { costUsd: 0 } }));
  record(submitted);
  const read = (name) => JSON.parse(fs.readFileSync(path.join(dir, name), 'utf8'));
  const link = ['--arm', 'a', '--rep', '1', '--link', 'release'];
  return { root, stage, dir, run, read, link, submitted, later, record, cleanup: () => fs.rmSync(root, { recursive: true, force: true }) };
}

test('scoring and timing use the submitted commit, not the repository HEAD', (t) => {
  const f = fixture();
  t.after(f.cleanup);
  const scored = f.run('run.mjs', ['score', ...f.link]);
  assert.equal(scored.status, 0, scored.stderr);
  assert.equal(f.read('score.release.json').scoredCommit, f.submitted);
  assert.notEqual(f.submitted, f.later);
  assert.equal(f.read('score.release.json').metrics.title, 'submitted');
  assert.equal(f.read('score.release.json').pass, true);
  const measured = f.run('run.mjs', ['measure', ...f.link]);
  assert.equal(measured.status, 0, measured.stderr);
  const receipt = f.read('measure.release.json');
  assert.equal(receipt.valid, true);
  assert.equal(receipt.measuredCommit, f.submitted);
  assert.equal(receipt.metrics.title, 'submitted');
});

test('a submitted commit that cannot be checked out stops scoring and leaves an explicit timing failure', (t) => {
  const f = fixture();
  t.after(f.cleanup);
  assert.equal(f.run('run.mjs', ['score', ...f.link]).status, 0);
  f.record('0123456789abcdef0123456789abcdef01234567');
  const measured = f.run('run.mjs', ['measure', ...f.link]);
  assert.equal(measured.status, 2, measured.stderr);
  assert.equal(f.read('measure.release.json').valid, false);
  assert.match(f.read('measure.release.json').failure, /Could not check out submitted commit/);
  fs.rmSync(path.join(f.dir, 'score.release.json'));
  const scored = f.run('run.mjs', ['score', ...f.link]);
  assert.equal(scored.status, 1);
  assert.match(scored.stderr, /Could not check out submitted commit/);
  assert.equal(fs.existsSync(path.join(f.dir, 'score.release.json')), false);
});

test('a failing link is a result; a check that crashes is a harness fault with a non-zero exit', (t) => {
  const f = fixture();
  t.after(f.cleanup);
  const failed = f.run('run.mjs', ['score', ...f.link], { FAKE_MODE: 'failgate' });
  assert.equal(failed.status, 0, failed.stderr);
  assert.equal(f.read('score.release.json').pass, false);
  assert.equal(f.read('score.release.json').harnessFault, undefined);
  for (const mode of ['crash', 'none']) {
    const crashed = f.run('run.mjs', ['score', ...f.link], { FAKE_MODE: mode });
    assert.equal(crashed.status, 2, `${mode}: ${crashed.stderr}`);
    assert.equal(f.read('score.release.json').pass, false);
    assert.ok(f.read('score.release.json').harnessFault);
  }
  const chained = f.run('run.mjs', ['chain', '--arm', 'a', '--rep', '1']);
  assert.equal(chained.status, 2);
  assert.doesNotMatch(chained.stdout, /chainBrokeAt/);
});

test('a measurement with no valid timings exits non-zero and writes the reason', (t) => {
  const f = fixture();
  t.after(f.cleanup);
  assert.equal(f.run('run.mjs', ['score', ...f.link]).status, 0);
  for (const mode of ['none', 'crash', 'nometrics', 'failgate']) {
    const measured = f.run('run.mjs', ['measure', ...f.link], { FAKE_MODE: mode });
    assert.equal(measured.status, 2, `${mode}: ${measured.stderr}`);
    const receipt = f.read('measure.release.json');
    assert.equal(receipt.valid, false, mode);
    assert.ok(receipt.failure, mode);
    assert.equal(receipt.metrics, null, mode);
  }
});

test('the timing wrapper accounts for every eligible link and fails unless all are valid', (t) => {
  const f = fixture();
  t.after(f.cleanup);
  assert.equal(f.run('run.mjs', ['score', ...f.link]).status, 0);
  const bad = f.run('measure-all.mjs', [], { FAKE_MODE: 'none' });
  assert.equal(bad.status, 2, bad.stderr);
  assert.deepEqual(JSON.parse(bad.stdout.trim().split('\n').pop()), { eligible: 1, valid: 0, failed: 1, missing: 0 });
  const good = f.run('measure-all.mjs', []);
  assert.equal(good.status, 0, good.stderr);
  assert.deepEqual(JSON.parse(good.stdout.trim().split('\n').pop()), { eligible: 1, valid: 1, failed: 0, missing: 0 });
});

test('a link never measured because the machine stayed busy is reported missing, not passed over', (t) => {
  const f = fixture({ measureLimit: -1 });
  t.after(f.cleanup);
  assert.equal(f.run('run.mjs', ['score', ...f.link]).status, 0);
  assert.equal(f.run('run.mjs', ['measure', ...f.link]).status, 3);
  const all = f.run('measure-all.mjs', ['--tries', '2', '--wait-seconds', '0']);
  assert.equal(all.status, 2, all.stderr);
  assert.deepEqual(JSON.parse(all.stdout.trim().split('\n').pop()), { eligible: 1, valid: 0, failed: 0, missing: 1 });
});

test('the seal covers the timing wrapper and the launch driver', (t) => {
  const f = fixture();
  t.after(f.cleanup);
  for (const file of ['measure-all.mjs', 'launch.sh']) {
    const target = path.join(f.stage, 'runner', file);
    const original = fs.readFileSync(target);
    fs.appendFileSync(target, '\n# edited after the freeze\n');
    const refused = f.run('run.mjs', ['score', ...f.link]);
    assert.equal(refused.status, 1, file);
    assert.match(refused.stderr, new RegExp(`Frozen files differ from SEALED.json: repo:runner/${file.replace('.', '\\.')}`));
    fs.writeFileSync(target, original);
  }
  assert.equal(f.run('run.mjs', ['score', ...f.link]).status, 0);
});
