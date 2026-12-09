import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { validateTimingSample } from './metrics.mjs';
import { assignments, matchingIdentity, SHA } from './receipts.mjs';

function verifyLoad(config, loadPerCore) {
  const limit = config.limits?.maxLoadPerCoreAtMeasure;
  const current = loadPerCore();
  if (!Number.isFinite(limit) || limit <= 0 || !Number.isFinite(current) || current < 0) {
    throw new Error('Scored timing requires a finite positive pre-measure load limit');
  }
  if (current > limit) {
    const error = new Error('Machine too busy to measure under the sealed limit');
    error.code = 'STAGE3_MEASURE_BUSY';
    throw error;
  }
  return current;
}

function environmentFor(metrics) {
  const browser = metrics.browser;
  if (!browser || typeof browser.version !== 'string' || !browser.version ||
      !Number.isFinite(browser.cpuThrottle) || browser.cpuThrottle <= 0 ||
      !Number.isInteger(browser.width) || browser.width <= 0 || !Number.isInteger(browser.height) || browser.height <= 0 ||
      typeof browser.cachePolicy !== 'string' || !browser.cachePolicy) return null;
  // Hash machine identifier and browser settings instead of exposing a private hostname.
  return crypto.createHash('sha256').update(JSON.stringify({
    host: os.hostname(), platform: os.platform(), arch: os.arch(), release: os.release(),
    cores: os.cpus().length, cpu: os.cpus()[0]?.model, node: process.version,
    browser: [browser.version, browser.cpuThrottle, browser.width, browser.height, browser.cachePolicy],
  })).digest('hex');
}

export async function measureLink(config, { agentId, armId, rep, link, sample, requiredGateIds }, {
  runsDir, readJson, writeJson, shAsync, cloneSnapshot, deliverWork, serveDir, sealedRoot,
  validateGateResult, loadPerCore,
}) {
  const row = assignments(config).find((x) => x.agentId === agentId && x.armId === armId && x.rep === rep);
  const contract = config.timingContract ?? {};
  if (config.mode !== 'scored' || !row || !config.links.includes(link) || link === 'diagnose' ||
      !Number.isInteger(sample) || sample < 1 || sample > contract.rerunsPerBuild ||
      !Number.isInteger(contract.rerunsPerBuild) || contract.rerunsPerBuild < 5 ||
      contract.requiredKeystrokes !== 60) {
    throw new Error('Invalid scored timing assignment or sample');
  }
  const gates = requiredGateIds ?? config.requiredGates?.[link === 'repair' ? 'change2' : link];
  if (!Array.isArray(gates) || gates.length === 0) throw new Error('No frozen gate list for timing');
  const runDir = path.join(runsDir, row.runId);
  const rec = readJson(path.join(runDir, link + '.json'));
  const score = readJson(path.join(runDir, 'score.' + link + '.json'));
  if (!rec || !score || score.pass !== true || !matchingIdentity(row, rec, link) || !matchingIdentity(row, score, link) ||
      !SHA.test(rec.submitted ?? '') || score.scoredCommit !== rec.submitted) {
    throw new Error('Timing must use an exact passing submission');
  }
  const receiptFile = path.join(runDir, 'measure.' + link + '.' + sample + '.json');
  if (fs.existsSync(receiptFile)) throw new Error('Refusing to overwrite a timing receipt');
  verifyLoad(config, loadPerCore);
  const lock = path.join(runsDir, '..', 'active-timing-sample.lock');
  fs.mkdirSync(lock);
  let tmp;
  let measuredCommit = null;
  let loadBefore = null;
  try {
    if (fs.existsSync(receiptFile)) throw new Error('Refusing to overwrite a timing receipt');
    tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'stage3-measure-'));
    const work = path.join(tmp, 'snapshot');
    const session = crypto.randomUUID();
    const write = ({ valid, metrics = null, environment = null, failure = null }) => {
      const receipt = {
        ...row, link, sample, session, submitted: rec.submitted, measuredCommit,
        valid, metrics, environment, failure, loadBefore, loadAfter: loadPerCore(),
      };
      writeJson(receiptFile, receipt);
      return receipt;
    };
    try {
      await cloneSnapshot(path.join(runDir, 'repo-' + link), work, rec.submitted);
      measuredCommit = spawnSync('git', ['rev-parse', 'HEAD'], { cwd: work, encoding: 'utf8' }).stdout?.trim();
      if (measuredCommit !== rec.submitted) return write({ valid: false, failure: 'mismatched-snapshot' });
      const delivery = await deliverWork(config, work, armId, []);
      if (!delivery.built) return write({ valid: false, failure: 'failed to rebuild exact passing submission' });
      loadBefore = verifyLoad(config, loadPerCore);
      const output = path.join(tmp, 'timing-check.json');
      const stage = link === 'repair' ? 'change2' : link;
      const checkerDir = path.join(sealedRoot(config), 'checks', config.task.app);
      const checker = path.join(checkerDir, 'check.mjs');
      const driver = path.join(checkerDir, 'measure.mjs');
      const { server, url } = await serveDir(fs.realpathSync(delivery.root));
      const page = new URL(delivery.openPath, url).href;
      let metrics;
      try {
        const args = ['--url', page, '--stage', stage];
        const result = await shAsync(process.execPath, [checker, ...args, '--out', output], { timeout: 20 * 60_000 });
        const checked = readJson(output);
        const verdict = validateGateResult(checked, result.code, gates);
        if (result.timedOut || !verdict?.pass) {
          return write({ valid: false, failure: 'frozen checker did not pass while measuring' });
        }
        metrics = checked?.metrics;
        // Optionally separate correctness from timing. The frozen timing driver must
        // open its own fresh browser, and still has to emit the full verified evidence.
        if (fs.existsSync(driver)) {
          loadBefore = verifyLoad(config, loadPerCore);
          const timed = path.join(tmp, 'timing-driver.json');
          const run = await shAsync(process.execPath, [driver, ...args, '--out', timed], { timeout: 20 * 60_000 });
          if (run.timedOut || run.code !== 0) {
            return write({ valid: false, failure: 'frozen timing driver did not exit cleanly' });
          }
          metrics = readJson(timed)?.metrics;
        }
      } finally {
        await new Promise((resolve) => { server.close(resolve); server.closeAllConnections?.(); });
      }
      const failures = validateTimingSample(metrics, contract).reasons;
      if (Array.isArray(metrics?.notes) && metrics.notes.length) failures.push('checker reported timing warnings');
      const environment = metrics && environmentFor(metrics);
      if (!environment) failures.push('missing pinned browser conditions in timing receipt');
      return write({ valid: !failures.length, failure: failures.length ? failures.join(', ') : null, metrics, environment });
    } catch (error) {
      if (error.code === 'STAGE3_MEASURE_BUSY') throw error;
      return write({ valid: false, failure: 'measurement infrastructure: ' + String(error.message).slice(0, 300) });
    }
  } finally {
    if (tmp) fs.rmSync(tmp, { recursive: true, force: true });
    fs.rmdirSync(lock);
  }
}
