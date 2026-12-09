import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { measureLink } from './measure-link.mjs';
import { sampleStatus, seededOrder, summarizeMeasurements, timingPlan } from './measure-all.mjs';

const sha = 'a'.repeat(40);
const config = {
  mode: 'scored', task: { app: 'widget', id: 'example' },
  agents: { agent: { provider: 'test' } }, arms: { a: {}, b: {} }, chainsPerArmPerAgent: 1,
  links: ['release', 'diagnose'], limits: { maxLoadPerCoreAtMeasure: 0.5 },
  requiredGates: { release: ['test'] }, timingContract: { rerunsPerBuild: 5, requiredKeystrokes: 60 },
};
const measureOpts = { agentId: 'agent', armId: 'a', rep: 1, link: 'release', sample: 1 };
const sample = { coldReadyMs: 14, inputToPaintP75Ms: 3, inputToPaintP95Ms: 4,
  deliveredKeystrokes: 60, finalTextMatches: true, viewsConverged: true,
  browser: { version: 'synthetic', cpuThrottle: 4, width: 800, height: 600, cachePolicy: 'fresh' } };
function write(file, value) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, JSON.stringify(value));
}
function scratch(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'stage3-timing-test-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return dir;
}
const git = (args, cwd) => {
  const result = spawnSync('git', args, { cwd, encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  return result.stdout.trim();
};
const setup = (t) => {
  const dir = scratch(t);
  const source = path.join(dir, 'sample');
  fs.mkdirSync(source);
  git(['init', '-q'], source);
  git(['-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-q','--allow-empty','-m','fixture'], source);
  const commit = git(['rev-parse','HEAD'], source);
  const runDir = path.join(dir, 'runs', 'widget-agent-a-1');
  write(path.join(runDir, 'release.json'), { submitted: commit });
  write(path.join(runDir, 'score.release.json'), { pass: true, scoredCommit: commit });
  const deps = {
    runsDir: path.join(dir, 'runs'), readJson: (f) => JSON.parse(fs.readFileSync(f)), writeJson: write,
    cloneSnapshot: (_repo, dest, sha) => { git(['clone','-q','--no-local',source,dest]); git(['checkout','-q',sha],dest); },
    deliverWork: (_config, root) => ({ built: true, root, openPath: '/' }),
    serveDir: async () => ({ url: 'http://localhost:1', server: { close: (done) => done() } }),
    sealedRoot: () => dir, validateGateResult: () => ({ pass: true }), loadPerCore: () => 0.2,
    shAsync: async (_command, args) => { write(args.at(-1), { metrics: sample }); return { code: 0 }; },
  };
  return { runDir, deps };
};

test('single timing uses exact Git commit, validates exact input, and preserves first receipt', async (t) => {
  const { deps, runDir } = setup(t);
  const receipt = await measureLink(config, measureOpts, deps);
  assert.equal(receipt.valid, true);
  assert.equal(receipt.measuredCommit, receipt.submitted);
  assert.match(receipt.environment, /^[a-f0-9]{64}$/);
  assert(fs.existsSync(path.join(runDir, 'measure.release.1.json')));
  await assert.rejects(measureLink(config, measureOpts, deps), /overwrite/);
});
test('wrong text is rejected; load refusal leaves no overwritten or false receipt', async (t) => {
  const { deps, runDir } = setup(t);
  deps.shAsync = async (_cmd, args) => { write(args.at(-1), { metrics: { ...sample, finalTextMatches: false } }); return { code: 0 }; };
  assert.match((await measureLink(config, measureOpts, deps)).failure, /wrong-final-text/);
  deps.loadPerCore = () => 1;
  await assert.rejects(measureLink(config, { ...measureOpts, sample: 2 }, deps), { code: 'STAGE3_MEASURE_BUSY' });
  assert.equal(fs.existsSync(path.join(runDir, 'measure.release.2.json')), false);
});
test('timing plan excludes failed or diagnosis builds and retains bad commits and missing samples', (t) => {
  const dir = scratch(t);
  const writeRun = (arm, name, body) => write(path.join(dir, 'runs', 'widget-agent-' + arm + '-1', name + '.json'), body);
  writeRun('a', 'release', { submitted: sha });
  writeRun('a', 'score.release', { pass: true, scoredCommit: sha });
  writeRun('a', 'score.diagnose', { pass: true });
  writeRun('b', 'score.release', { pass: true, scoredCommit: sha });
  const plan = timingPlan(config, dir);
  assert.equal(plan.rows.length, 1);
  assert.equal(plan.rejected.length, 1);
  const row = plan.rows[0], contract = config.timingContract;
  writeRun('a', 'measure.release.1', { sample: 1, valid: true, submitted: sha, measuredCommit: sha,
    metrics: sample, environment: 'x', session: 'shared' });
  writeRun('a', 'measure.release.2', { sample: 2, valid: true, submitted: sha, measuredCommit: sha,
    metrics: sample, environment: 'x', session: 'shared' });
  const observations = Array.from({ length: 5 }, (_, i) => sampleStatus(dir, { ...row, sample: i + 1 }, contract));
  const summary = summarizeMeasurements(observations, plan.rejected, contract);
  assert.deepEqual([summary.valid,summary.rejected,summary.missing], [1,1,3]);
  assert.equal(summary.rows[1].failure, 'reused-browser-session');
  assert.deepEqual(seededOrder([1,2,3,4,5], 7), seededOrder([1,2,3,4,5], 7));
});
