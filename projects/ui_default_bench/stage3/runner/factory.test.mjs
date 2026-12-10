import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { checkScoredGate, runFactory } from './factory.mjs';

const put = (file, data) => fs.writeFileSync(file, JSON.stringify(data));
function fixture(t) {
  const root = fs.mkdtempSync(join(fs.realpathSync(os.tmpdir()), 'stage3-factory-test-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  for (const directory of ['task', 'task/sealed', 'review', 'publication']) fs.mkdirSync(join(root, directory));
  for (const file of ['task/brief.md', 'task/sim.js', 'task/sealed/check.mjs', 'review/vanilla.md', 'review/react.md']) {
    fs.writeFileSync(join(root, file), file);
  }
  const config = {
    mode: 'scored', sealFile: 'SEALED.json', task: {
      inputRoot: root, briefPath: 'task/brief.md', simPath: 'task/sim.js', sealedSubdir: 'task/sealed',
    },
    agents: {
      opus: { provider: 'anthropic', cli: 'claude', model: 'opus', effort: 'medium' },
      neon: { provider: 'gemini', cli: 'agy', model: 'neon', effort: 'medium', pricing: { inputPerM: 2.5, outputPerM: 15 } },
      'sol-api': { provider: 'openai', cli: 'openai-api', model: 'sol', effort: 'medium', pricing: { inputPerM: 5, outputPerM: 20 } },
    },
    arms: { v2: {}, r2: {} },
    links: ['release', 'change1', 'change2', 'diagnose', 'repair'],
    chainsPerArmPerAgent: 1,
    limits: { maxLoadPerCoreAtLaunch: 1 },
    assignmentCapsUsd: { release: 2, change1: 0.9, change2: 0.9, diagnose: 1, repair: 1 },
    providerCapsUsd: { anthropic: 12, gemini: 12, openai: 12 },
  };
  const cfg = join(root, 'stage3.json');
  put(cfg, config);
  const calls = [];
  const state = join(root, 'state');
  const stub = (script, args, env) => {
    calls.push([script, args]);
    assert.equal(env.STAGE3_STATE, state);
    assert.ok(args.includes(cfg));
    if (args[0] === 'freeze') put(join(root, 'SEALED.json'), { fixtureOnly: true });
    if (script === 'measure-all.mjs') {
      fs.mkdirSync(join(state, 'logs'), { recursive: true });
      put(join(state, 'logs', 'measure-summary.json'), { eligible: 1, valid: 1, rejected: 0, missing: 0, rejectedBuilds: [] });
    }
    return script === 'scorecard.mjs' ? JSON.stringify({ fixtureOnly: true }) : '';
  };
  const run = (phase = 'inspect', execute = false, driver = stub) => runFactory({ root, phase, execute }, driver);
  const approve = (name, digest) => put(join(root, 'approve-' + name + '.json'), { digest });
  return { root, cfg, config, state, calls, run, approve };
}

test('inspection launches nothing, freeze and spend gates are independent', (t) => {
  const x = fixture(t);
  const info = x.run();
  assert.equal(info.taskApproved, false);
  assert.equal(info.spendApproved, false);
  assert.deepEqual(x.calls, []);
  assert.throws(() => x.run('freeze', true), /task packet/);
  x.approve('task', info.taskDigest);
  assert.throws(() => x.run('freeze'), /--execute/);
  assert.equal(x.run('freeze', true).frozen, true);
  assert.throws(() => x.run('run', true), /spending approval/);
  x.approve('spend', info.spendDigest);
  assert.equal(x.run('run', true).dispatched, 6);
  const ids = x.calls.filter(([, args]) => args[0] === 'chain').map(([, args]) =>
    [args[args.indexOf('--agent') + 1], args[args.indexOf('--arm') + 1]].join(':'));
  assert.equal(new Set(ids).size, 6);
  assert.throws(() => x.run('run', true), /already recorded/);
});

test('a changed artifact, plan or seal blocks scored execution', (t) => {
  const x = fixture(t);
  let info = x.run();
  x.approve('task', info.taskDigest);
  x.run('freeze', true);
  x.approve('spend', info.spendDigest);
  fs.appendFileSync(join(x.root, 'task/sealed/check.mjs'), 'new check');
  assert.throws(() => x.run('run', true), /task packet/);
  info = x.run();
  x.approve('task', info.taskDigest);
  assert.throws(() => x.run('run', true), /spending approval|freeze/);
  x.approve('spend', info.spendDigest);
  assert.throws(() => checkScoredGate('run', x.cfg, x.state), /freeze/);
  assert.throws(() => checkScoredGate('run', x.cfg, x.root), /state.*separate/);
});

test('an interrupted dispatch is not automatically repeated', (t) => {
  const x = fixture(t);
  const info = x.run();
  x.approve('task', info.taskDigest);
  x.run('freeze', true);
  x.approve('spend', info.spendDigest);
  let count = 0;
  assert.throws(() => x.run('run', true, () => { count += 1; throw new Error('fake launcher failure'); }), /fake launcher/);
  assert.throws(() => x.run('run', true, () => { count += 1; }), /operator reconciliation/);
  assert.equal(count, 1);
});

test('measurement, audit and separate publication approval run in order and never publish', (t) => {
  const x = fixture(t);
  const info = x.run();
  x.approve('task', info.taskDigest);
  x.run('freeze', true);
  x.approve('spend', info.spendDigest);
  assert.throws(() => x.run('measure', true), /dispatch/);
  x.run('run', true);
  assert.throws(() => x.run('report', true), /measurement/);
  x.run('measure', true);
  assert.throws(() => x.run('report', true), /Audit/);
  x.run('audit', true);
  const report = x.run('report', true);
  assert.match(report.instruction, /Nothing has been published/);
  // The figures are written by code from the audited scorecard.
  assert.deepEqual(report.generated, ['summary.json', 'tables.md']);
  const summary = JSON.parse(fs.readFileSync(join(x.root, 'publication/summary.json'), 'utf8'));
  assert.equal(summary.schema, 'gamma.ui-stage3-public-summary/v1');
  fs.writeFileSync(join(x.root, 'publication/report.md'), 'sanitized fixture summary');
  const first = x.run('publication');
  assert.equal(first.approved, false);
  x.approve('publication', first.digest);
  assert.deepEqual(x.run('publication'), { ...first, approved: true, published: false });
  fs.appendFileSync(join(x.root, 'publication/report.md'), ' changed');
  assert.equal(x.run('publication').approved, false);
  assert.equal(x.calls.filter(([name]) => name === 'scorecard.mjs').length, 1);
  // A retyped or edited figure stops the publication step until the report phase rewrites it.
  const tables = join(x.root, 'publication/tables.md');
  fs.writeFileSync(tables, fs.readFileSync(tables, 'utf8').replace('Assigned chains: n/a', 'Assigned chains: 6'));
  assert.throws(() => x.run('publication'), /tables\.md is missing or differs from the audited scorecard/);
  fs.rmSync(join(x.root, 'publication/summary.json'));
  assert.throws(() => x.run('publication'), /summary\.json is missing or differs/);
  x.run('report', true);
  assert.equal(x.run('publication').approved, false);
});

test('a decorative approval flag or an unpriced route is refused', (t) => {
  const x = fixture(t);
  put(x.cfg, { ...x.config, launchApproved: true });
  assert.throws(() => x.run(), /launchApproved: it approves nothing/);
  put(x.cfg, { ...x.config, launchApproved: false });
  assert.throws(() => x.run(), /launchApproved/);
  const unpriced = structuredClone(x.config);
  delete unpriced.agents.neon.pricing;
  put(x.cfg, unpriced);
  assert.throws(() => x.run(), /price table/);
  put(x.cfg, x.config);
  assert.equal(x.run().taskApproved, false);
});

test('Git-root inputs, symlinks, and temporary public configs are rejected', (t) => {
  const x = fixture(t);
  fs.mkdirSync(join(x.root, '.git'));
  assert.throws(() => x.run(), /outside Git/);
  fs.rmdirSync(join(x.root, '.git'));
  fs.symlinkSync(join(x.root, 'task/brief.md'), join(x.root, 'task/link.md'));
  assert.throws(() => x.run(), /regular files/);
  fs.unlinkSync(join(x.root, 'task/link.md'));
  x.config.assignmentCapsUsd.diagnose = null;
  put(x.cfg, x.config);
  const info = x.run();
  assert.equal(info.budgetsReady, false);
  x.approve('task', info.taskDigest);
  assert.throws(() => x.run('freeze', true), /positive spending cap/);
});


test('a timing summary reports missing samples without blocking audit', (t) => {
  const x = fixture(t);
  const info = x.run();
  x.approve('task', info.taskDigest);
  x.run('freeze', true);
  x.approve('spend', info.spendDigest);
  x.run('run', true);
  const partial = x.run('measure', true, () => {
    fs.mkdirSync(join(x.state, 'logs'));
    put(join(x.state, 'logs', 'measure-summary.json'),
      { eligible: 5, valid: 3, missing: 2, rejected: 0, rejectedBuilds: [] });
  });
  assert.equal(partial.complete, false);
  assert.equal(x.run('audit', true).completed, true);
});
