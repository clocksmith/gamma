import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { buildScorecard } from './scorecard.mjs';

const config = {
  mode: 'scored', task: { app: 'widget', id: 'workflow' }, arms: { a: {}, b: {} },
  agents: { m: { provider: 'test', model: 'fixture', cli: 'fixture', effort: 'medium' } },
  chainsPerArmPerAgent: 2, links: ['release', 'change1', 'change2', 'diagnose', 'repair'],
  timingContract: { requiredKeystrokes: 60, rerunsPerBuild: 5 }, providerCapsUsd: { test: 40 },
  assignmentCapsUsd: { release: 1, change1: 1, change2: 1, diagnose: 1, repair: 1 },
};
test('scorecard retains all assigned chains and spend; cannot hide unlaunched or interrupted work', (t) => {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'stage3-scorecard-test-'));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  const commit = 'a'.repeat(40);
  const write = (run, name, v) => {
    const file = path.join(directory, 'runs', run, name + '.json');
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, JSON.stringify(v));
  };
  const finished = (run, link, outcome = 'completed') => {
    write(run, link, { submitted: commit, agent: { wallSeconds: 2 } });
    write(run, 'score.' + link, { scoredCommit: commit, pass: outcome === 'completed', outcome });
    write(run, link + '.ledger', { id: run + '/' + link, provider: 'test', state: 'done', capUsd: 1, costUsd: 0.1 });
  };
  for (const link of config.links) finished('widget-m-a-1', link);
  for (const link of config.links.slice(0,4)) finished('widget-m-b-1', link, link === 'diagnose' ? 'candidate-failure' : 'completed');
  write('widget-m-a-2', 'release.ledger', { id:'widget-m-a-2/release', provider:'test', state:'launched', capUsd:1, costUsd:null });
  const summary = buildScorecard(config, directory);
  const a = summary.byAgent.m.arms.a, b = summary.byAgent.m.arms.b;
  assert.equal(summary.assigned, 4);
  assert.equal(a.assigned, 2);
  assert.equal(a.completed, 1);
  assert.equal(a.incomplete, 1);
  assert.equal(a.costPerCompletedUsd, null);
  assert.equal(a.meteredSpendUsd, 0.5);
  assert.equal(b.assigned, 2);
  assert.equal(b.candidateFailures, 1);
  assert.equal(b.steps.diagnose.entered, 1);
  assert.equal(b.steps.repair.entered, 0);
  assert.equal(summary.providers.test.reservedUsd, 1);
  assert.equal(summary.timing.valid, 0);
  assert.equal(summary.timing.missing, 35);
  assert.deepEqual(summary.issues, []);
  write('widget-m-b-2','score.release',{pass:true,scoredCommit:commit,outcome:'completed'});
  const invalid = buildScorecard(config, directory);
  assert.equal(invalid.byAgent.m.arms.b.harnessFaults, 1);
  assert.match(invalid.issues[0].problem, /exact submitted/);
});
