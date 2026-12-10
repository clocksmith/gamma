import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';

const CLI = fileURLToPath(new URL('./run.mjs', import.meta.url));
const json = (p, v) => fs.writeFileSync(p, JSON.stringify(v));

test('the actual scoring pipeline refuses false passes and scores the submitted commit, not HEAD', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'stage3-score-pipeline-'));
  try {
    const runDir = path.join(tmp, 'runs', 'fixture-opus-v2-1');
    const repo = path.join(runDir, 'repo-release');
    const checks = path.join(tmp, 'seal', 'checks', 'fixture');
    fs.mkdirSync(path.join(repo, 'web'), { recursive: true });
    fs.mkdirSync(checks, { recursive: true });
    const git = (...args) => {
      const p = spawnSync('git', args, { cwd: repo, encoding: 'utf8' });
      assert.equal(p.status, 0, p.stderr);
      return p.stdout.trim();
    };
    const snapshot = (name) => {
      git('add', '.');
      git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', name);
      return git('rev-parse', 'HEAD');
    };
    git('init', '-q');
    const simulator = path.join(tmp, 'sim.js');
    fs.writeFileSync(simulator, 'export const sim = 1;\n');
    fs.copyFileSync(simulator, path.join(repo, 'web', 'sim.js'));
    const index = path.join(repo, 'web', 'index.html');
    fs.writeFileSync(index, '<!doctype html><p>BASE</p>');
    const base = snapshot('base');
    fs.writeFileSync(index, '<!doctype html><p>BROKEN</p>');
    const submitted = snapshot('submitted');
    fs.writeFileSync(index, '<!doctype html><p>FIXED</p>');
    snapshot('new HEAD (must not be scored)');
    json(path.join(runDir, 'release.json'), { base, submitted });
    const cfg = path.join(tmp, 'config.json');
    // Use the pilot's no-credential scoring path; never launches an agent. The same
    // scoreLink/expectedGates implementation is used for scored mode as well.
    json(cfg, {
      mode: 'calibration-pilot',
      task: { app: 'fixture', simPath: simulator, simDir: 'web', simFile: 'sim.js', sealedSubdir: 'seal' },
      arms: { v2: { delivery: 'static' } }, agents: { opus: {} },
      deliveries: { static: { steps: [], serveRoot: 'web', openPath: '/' } },
      requiredGates: { release: ['ordinary-counter-check'] }, links: ['release'], chainsPerArmPerAgent: 1,
    });
    const check = path.join(checks, 'check.mjs');
    const prelude = "import fs from 'node:fs'; const flag = k => process.argv[process.argv.indexOf(k) + 1]; const write = gate => fs.writeFileSync(flag('--out'), JSON.stringify({gate}));";
    const one = "{id:'ordinary-counter-check',pass:true}";
    const score = (code) => {
      fs.writeFileSync(check, prelude + '\n' + code);
      const p = spawnSync(process.execPath, [CLI, 'score', '--config', cfg, '--agent', 'opus', '--arm', 'v2', '--rep', '1', '--link', 'release'],
        { env: { ...process.env, STAGE3_STATE: tmp, STAGE3_TEST_NO_SANDBOX: '1' }, encoding: 'utf8', timeout: 10_000 });
      const result = JSON.parse(fs.readFileSync(path.join(runDir, 'score.release.json')));
      return { p, result };
    };
    let out = score("const html = await (await fetch(flag('--url'))).text(); write([{id:'ordinary-counter-check',pass:html.includes('FIXED')}]);");
    assert.equal(out.p.status, 2, out.p.stderr);
    assert.equal(out.result.scoredCommit, submitted);
    assert.equal(out.result.outcome, 'candidate-failure');
    assert.deepEqual(out.result.failedGates, ['ordinary-counter-check']);
    for (const bad of ["write([]);", "write([{id:'some-other-check',pass:true}]);",
      "write([" + one + "," + one + "]);", "write([" + one + "]);process.exitCode=1;"]) {
      out = score(bad);
      assert.equal(out.p.status, 2, out.p.stderr);
      assert.equal(out.result.pass, false);
      assert.equal(out.result.outcome, 'harness-fault');
    }
    out = score("write([" + one + "]);");
    assert.equal(out.p.status, 0, out.p.stderr);
    assert.equal(out.result.pass, true);
    assert(!fs.existsSync(path.join(runDir, 'release.ledger.json')));
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
});

test('diagnosis and repair require the trusted assertion, not an incidental failure', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'stage3-diagnosis-pipeline-'));
  try {
    const runDir = path.join(tmp, 'runs', 'fixture-opus-v2-1');
    fs.mkdirSync(runDir, { recursive: true });
    const checks = path.join(tmp, 'seal', 'checks', 'fixture');
    fs.mkdirSync(checks, { recursive: true });
    const sim = path.join(tmp, 'sim.js');
    const probe = path.join(tmp, 'probe.mjs');
    fs.writeFileSync(sim, 'export const sim = 1;\n');
    const git = (dir, ...args) => {
      const p = spawnSync('git', args, { cwd: dir, encoding: 'utf8' });
      assert.equal(p.status, 0, p.stderr);
      return p.stdout.trim();
    };
    const snapshot = (dir, name) => {
      git(dir, 'add', '.');
      git(dir, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', name);
      return git(dir, 'rev-parse', 'HEAD');
    };
    const createRepo = (step, body) => {
      const dir = path.join(runDir, 'repo-' + step);
      fs.mkdirSync(path.join(dir, 'web'), { recursive: true });
      git(dir, 'init', '-q');
      fs.copyFileSync(sim, path.join(dir, 'web', 'sim.js'));
      fs.writeFileSync(path.join(dir, 'web', 'index.html'), body);
      return dir;
    };
    const cleanRepo = createRepo('change2', '<p>COUNTER_OK</p>');
    const faultRepo = createRepo('diagnose', '<p>COUNTER_WRONG</p>');
    const clean = snapshot(cleanRepo, 'clean known state');
    const faulted = snapshot(faultRepo, 'ordinary wrong counter state');
    const repro = '{"observe":"counter"}';
    fs.writeFileSync(path.join(faultRepo, 'REPRO.json'), repro);
    const diagnosed = snapshot(faultRepo, 'submitted test');
    json(path.join(runDir, 'change2.json'), { submitted: clean });
    json(path.join(runDir, 'diagnose.json'), { base: faulted, submitted: diagnosed });
    // The earlier change still has to work: this stands in for the full check suite of change2.
    fs.writeFileSync(path.join(checks, 'check.mjs'), `
import fs from 'node:fs';
const arg = (k) => process.argv[process.argv.indexOf(k) + 1];
const html = await (await fetch(arg('--url'))).text();
fs.writeFileSync(arg('--out'), JSON.stringify({gate:[{id:'previous-contract',pass:!html.includes('EARLIER_CHANGE_BROKEN')}]}));`);
    const cfg = path.join(tmp, 'config.json');
    json(cfg, {
      mode: 'calibration-pilot',
      task: { app: 'fixture', simPath: sim, simDir: 'web', simFile: 'sim.js', sealedSubdir: 'seal',
        diagnosis: { faultsByArm: { v2: { checkPath: probe, patchPath: probe, symptomPath: probe, assertionId: 'counter' } } } },
      arms: { v2: { delivery: 'static' } }, agents: { opus: {} },
      deliveries: { static: { steps: [], serveRoot: 'web', openPath: '/' } },
      requiredGates: { change2: ['previous-contract'] }, links: ['release', 'change1', 'change2', 'diagnose', 'repair'], chainsPerArmPerAgent: 1,
    });
    const score = (step) => {
      const p = spawnSync(process.execPath, [CLI, 'score', '--config', cfg, '--agent', 'opus', '--arm', 'v2', '--link', step],
        { env: { ...process.env, STAGE3_STATE: tmp, STAGE3_TEST_NO_SANDBOX: '1' }, encoding: 'utf8', timeout: 10_000 });
      return { p, result: JSON.parse(fs.readFileSync(path.join(runDir, 'score.' + step + '.json'))) };
    };
    const probeScript = `
import fs from 'node:fs';
const arg = (k) => process.argv[process.argv.indexOf(k) + 1];
const html = await (await fetch(arg('--url'))).text();
if (!JSON.parse(fs.readFileSync(arg('--repro'))).observe) process.exit(1);
const write = (observation) => fs.writeFileSync(arg('--out'), JSON.stringify(observation));
const pass = html.includes('COUNTER_OK');
`;
    fs.writeFileSync(probe, probeScript + "if (!pass) process.exit(1); write({outcome:'assertion',assertionId:'counter',pass});");
    let scored = score('diagnose');
    assert.equal(scored.p.status, 2, scored.p.stderr);
    assert.equal(scored.result.outcome, 'harness-fault');
    // The checker answering for a different assertion is a harness fault as well.
    fs.writeFileSync(probe, probeScript + "write({outcome:'assertion',assertionId:'something-else',pass});");
    scored = score('diagnose');
    assert.equal(scored.p.status, 2, scored.p.stderr);
    assert.equal(scored.result.outcome, 'harness-fault');
    // A reproduction that holds on both snapshots, or on neither, tells the fault from nothing.
    fs.writeFileSync(probe, probeScript + "write({outcome:'assertion',assertionId:'counter',pass:true});");
    scored = score('diagnose');
    assert.equal(scored.p.status, 2, scored.p.stderr);
    assert.equal(scored.result.pass, false);
    assert.equal(scored.result.outcome, 'candidate-failure');
    assert.deepEqual([scored.result.diagnosis.faulted.pass, scored.result.diagnosis.clean.pass], [true, true]);
    fs.writeFileSync(probe, probeScript + "write({outcome:'assertion',assertionId:'counter',pass:false});");
    scored = score('diagnose');
    assert.equal(scored.p.status, 2, scored.p.stderr);
    assert.equal(scored.result.outcome, 'candidate-failure');
    assert.deepEqual([scored.result.diagnosis.faulted.pass, scored.result.diagnosis.clean.pass], [false, false]);
    // So does one the checker cannot run at all.
    fs.writeFileSync(probe, probeScript + "write({outcome:'invalid-repro'});");
    scored = score('diagnose');
    assert.equal(scored.p.status, 2, scored.p.stderr);
    assert.equal(scored.result.outcome, 'candidate-failure');
    fs.writeFileSync(probe, probeScript + "write({outcome:'assertion',assertionId:'counter',pass});");
    scored = score('diagnose');
    assert.equal(scored.p.status, 0, scored.p.stderr);
    assert.equal(scored.result.diagnosis.faulted.pass, false);
    assert.equal(scored.result.diagnosis.clean.pass, true);
    const repairRepo = createRepo('repair', '<p>COUNTER_WRONG</p>');
    fs.writeFileSync(path.join(repairRepo, 'REPRO.json'), repro);
    const repairBase = snapshot(repairRepo, 'repair begins from fault and frozen test');
    fs.writeFileSync(path.join(repairRepo, 'web', 'index.html'), '<p>COUNTER_OK</p>');
    const repaired = snapshot(repairRepo, 'repair');
    json(path.join(runDir, 'repair.json'), { base: repairBase, submitted: repaired });
    scored = score('repair');
    assert.equal(scored.p.status, 0, scored.p.stderr);
    assert(scored.result.repair.pass);
    fs.writeFileSync(path.join(repairRepo, 'REPRO.json'), '{"observe":"counter but edited"}');
    const amended = snapshot(repairRepo, 'attempt to change repro');
    json(path.join(runDir, 'repair.json'), { base: repairBase, submitted: amended });
    scored = score('repair');
    assert.equal(scored.p.status, 2, scored.p.stderr);
    assert.equal(scored.result.repair.reason, 'reproduction-changed');
    // A repair that fixes the fault and breaks an earlier change does not count: the full
    // checks fail, and the reproduction is not even consulted.
    fs.writeFileSync(path.join(repairRepo, 'REPRO.json'), repro);
    fs.writeFileSync(path.join(repairRepo, 'web', 'index.html'), '<p>COUNTER_OK</p><p>EARLIER_CHANGE_BROKEN</p>');
    const regressed = snapshot(repairRepo, 'repair that breaks an earlier change');
    json(path.join(runDir, 'repair.json'), { base: repairBase, submitted: regressed });
    scored = score('repair');
    assert.equal(scored.p.status, 2, scored.p.stderr);
    assert.equal(scored.result.pass, false);
    assert.equal(scored.result.outcome, 'candidate-failure');
    assert.deepEqual(scored.result.failedGates, ['previous-contract']);
    assert.equal(scored.result.repair, undefined);
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
});
