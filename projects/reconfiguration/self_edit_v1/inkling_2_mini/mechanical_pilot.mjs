import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { appendFile, readFile, writeFile } from 'node:fs/promises';
import { sep } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createNativeGpuHost } from './server/native-gpu-host.js';
import { dr, DOPPLER_VERSION } from 'dopplerx/compat';
import { configureDeviceMemoryBudget } from 'dopplerx/partitions';
import { activateOverlay, closeHooks, readRecurrentWeights, scheduleCalls, setMessageSuppression } from './node_modules/dopplerx/src/research/inkling-self-edit.mjs';
import { installNodeFileFetchShim } from './node_modules/dopplerx/src/tooling/node-file-fetch.js';

const [directory, run, replayPath, pilotDirectory, pilotMode] = process.argv.slice(2);
const baseHash = 'ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17';
const expected = 'inkling-2-mini-text-bf16-af32';
const sha = data => createHash('sha256').update(data).digest('hex');
const readJson = async file => JSON.parse(await readFile(file));
const log = async (kind, data = {}) => {
  await appendFile(run + '.jsonl', JSON.stringify({ kind, at: new Date().toISOString(), ...data }) + '\n');
  console.log(kind);
};
assert.equal(DOPPLER_VERSION, '0.2.10');
const manifestText = await readFile(directory + '/manifest.json', 'utf8');
assert.equal(sha(manifestText), baseHash);
const manifest = JSON.parse(manifestText);
const inventory = await readJson('recurrent-gate-inventory.json');
assert.equal(inventory.base_manifest_sha256, baseHash);
const model = (await readJson('shared/config/chat-models.json')).find(model => model.id === expected);
assert.equal(model.identity, 'sha256:' + baseHash);
const options = structuredClone(model.loadOptions);
const { inference } = options.runtimeConfig;
inference.kvcache.maxSeqLen = 2048;
Object.assign(inference.session, { prefillTokenChunkSize: 32, prefillMaxInFlightChunks: 1, prefillChunkSubmitMode: 'sync' });
inference.session.kvcache.maxSeqLen = 2048;

const rejectExternalFetch = async url => { throw new Error('External fetch blocked: ' + new URL(url).protocol); };
globalThis.fetch = rejectExternalFetch;
installNodeFileFetchShim();
const gpu = createNativeGpuHost(() => import('webgpu'));
const signal = AbortSignal.timeout(14 * 60 * 1000);
let session;

const probe = [
  { role: 'user', content: 'A switch starts in A. Press p: A→B. Press q: B→D. Press p: D→C. Press q: C→E. After p q p q, give only its ending letter.' },
];
const candidates = [32, 33, 34, 35, 36, 37, 38, 39];
const zeros = Array(8).fill(0);
const positive = Array(8).fill(0.125);
const negative = Array(8).fill(-0.125);
const maxDelta = (left, right) => Math.max(...left.map((x, i) => Math.abs(x - right[i])));
try {
  const access = await gpu.open({ model, mode: 'whole-model', manifestBytes: Buffer.from(manifestText) });
  await configureDeviceMemoryBudget({ maxBytes: options.runtimeConfig.shared.bufferPool.budget.maxTotalBytes });
  await log('opening', { checkpoint: baseHash, context: 2048, version: DOPPLER_VERSION });
  session = await dr.open({
    manifest, manifestText, manifestHash: baseHash, baseUrl: pathToFileURL(directory + sep).href,
  }, { ...options, signal });
  assert.equal(session.manifestHash.replace(/^sha256:/, ''), baseHash);
  assert.equal(session.advanced.getGenerationGeometry().maxSeqLen, 2048);
  const matrixBytes = await readRecurrentWeights(directory, inventory);
  await log('ready', { vendor: session.deviceInfo.vendor, targets: matrixBytes.size });
  const rows = {};
  async function record(label, prompts = probe) {
    signal.throwIfAborted();
    session.resetGenerationState();
    const before = scheduleCalls();
    const start = performance.now();
    const result = await session.advanced.prefillWithTokenLogits(prompts, candidates, { useChatTemplate: true, signal });
    await access.settle();
    assert.equal(access.outOfMemory().count, 0);
    assert(scheduleCalls() > before);
    const logits = Array.from(result.logits);
    assert(logits.every(Number.isFinite));
    assert.equal(logits.length, candidates.length);
    const row = { logits, promptIdsHash: sha(JSON.stringify(Array.from(result.tokens))), tokens: result.tokens.length,
      scheduleCalls: scheduleCalls() - before, seconds: (performance.now() - start) / 1000 };
    rows[label] = row;
    await log(label, row);
    return row;
  }
  const first = await record('base');
  if (replayPath) {
    const origin = await readJson(replayPath);
    assert.equal(first.promptIdsHash, origin.base.promptIdsHash);
    const artifact = await activateOverlay(matrixBytes, origin.overlay.coefficients);
    assert.equal(artifact.sha256, origin.overlay.sha256);
    const reopened = await record('fresh-process-edited');
    const diff = maxDelta(origin.positive.logits, reopened.logits);
    assert(diff <= 1e-5, `Fresh-process edit drift ${diff}`);
    await log('fresh-process-passed', { diff, artifact: artifact.sha256 });
    if (pilotDirectory) {
      const { runMatchedPilot, runFramingDiagnostic } = await import('./matched_pilot.mjs');
      if (pilotMode === 'framing') {
        await runFramingDiagnostic({ directory: pilotDirectory, session, signal,
          activate: coefficients => activateOverlay(matrixBytes, coefficients), log });
      } else {
        await runMatchedPilot({ directory: pilotDirectory, session, signal,
          activate: coefficients => activateOverlay(matrixBytes, coefficients), suppress: setMessageSuppression, log });
      }
    }
  } else {
    await record('base-repeat');
    await activateOverlay(matrixBytes, zeros);
    await record('zero-overlay');
    const overlay = await activateOverlay(matrixBytes, positive);
    await log('positive-identity', { sha256: overlay.sha256 });
    await record('positive');
    await activateOverlay(matrixBytes, negative);
    await record('negative');
    await activateOverlay(matrixBytes, positive);
    await record('positive-repeat');
    await activateOverlay(matrixBytes, zeros);
    await record('restored');
    const long = await record('divergent-long', [{ role: 'user', content: 'Unrelated history.' + ' red'.repeat(1060) }]);
    assert(long.tokens > 1024 && long.tokens < 2048);
    await record('after-ring-wrap');
    setMessageSuppression(true);
    await record('zero-messages');
    setMessageSuppression(false);
    await record('after-message-control');
    const noise = Math.max(...['base-repeat', 'zero-overlay', 'restored', 'after-ring-wrap', 'after-message-control']
      .map(name => maxDelta(first.logits, rows[name].logits)), maxDelta(rows.positive.logits, rows['positive-repeat'].logits));
    const positiveDelta = maxDelta(first.logits, rows.positive.logits);
    const negativeDelta = maxDelta(first.logits, rows.negative.logits);
    const stateDelta = maxDelta(first.logits, rows['zero-messages'].logits);
    assert(noise <= 1e-5, `State or rollback drift ${noise}`);
    assert(Math.min(positiveDelta, negativeDelta, stateDelta) > Math.max(1e-4, 5 * noise), 'Intervention failed sensitivity');
    await writeFile(run + '.replay.json', JSON.stringify({ base: first, positive: rows.positive, overlay }, null, 2) + '\n', { flag: 'wx' });
    await log('passed', { noise, positiveDelta, negativeDelta, stateDelta, scoreScope: 'eight forced-position logits' });
  }
} finally {
  await session?.close();
  closeHooks();
  await gpu.close();
}
