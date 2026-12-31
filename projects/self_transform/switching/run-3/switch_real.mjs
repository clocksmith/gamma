/**
 * Real-Inkling resident adapter switching harness v7 (plus tiny-model --dry-run).
 *
 * Uses Doppler's public scoped-session calls (dr.open, prepareLoRA,
 * activatePreparedLoRA, unloadLoRA, resetGenerationState,
 * createGenerationContext, stream with maxTokens=1 + onLogits) and reuses
 * Reploid's Jupiter loader discipline (scripts/train-inkling-projected-lora.js).
 *
 * v7 changes over v6 (real/, real-v4/, real-v5/, and real-v6/ left unchanged):
 *   - Tracks GPUDevice.lost per device instead of globally: once the model is
 *     open, only loss of env.device (including reason="destroyed" before
 *     close()) stops the test as device_lost. Loss or destruction of any other
 *     device (e.g. Doppler's detectUnifiedMemory() or detectLocalResources()
 *     helper devices) is written into report.otherDeviceLosses as a note and
 *     never stops the run.
 *   - If opening fails before env.device exists, the original error stays the
 *     headline and recorded helper/other losses stand beside it in
 *     report.otherDeviceLosses; a loss with a reason other than "destroyed"
 *     still gives device_lost.
 *   - Stops with status="output_invalid" (recording callNumber, promptIndex,
 *     and token, never device_lost or a failed switch) when Doppler rejects an
 *     invalid/empty generation boundary after onLogits with
 *     DOPPLER_GENERATION_OUTPUT_INVALID (e.g. a special first token like
 *     200006).
 *   - Adds built-in mistakes output_invalid and
 *     session_device_destroyed_before_close, plus dry-run trials calling
 *     Doppler's real detectUnifiedMemory() against a made-up navigator.gpu.
 *
 * Modes:
 *   --check-adapters   Verify the two pinned on-disk Inkling adapters + file hash lists.
 *   --dry-run          Run full protocol on the tiny CPU fixture into a new --out folder.
 *   --real             Run full protocol on pinned stock Inkling on Jupiter into a new --out folder.
 *
 * Run --real via run_real.sh so the shared GPU timing lock, sha256sum -c --quiet
 * file checks, and outer 25-minute process timeout wrap the whole run.
 * Writes only inside --out, no retry.
 */
import { createHash } from 'node:crypto';
import fsSync from 'node:fs';
import fs from 'node:fs/promises';
import { createRequire } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';

export const SCHEMA = 'self_transform.real_switching_test/v7';
export const BASE_MODEL_ID = 'inkling-2-mini-text-bf16-af32';
export const BASE_MODEL_IDENTITY = 'sha256:ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17';
export const BASE_HF_REPO = 'thinkingmachines/Inkling-2-Mini';
export const BASE_HF_REVISION = 'c9d028302cd0f035fdf8e7e91f089a4ce94d2195';
export const BASE_VOCAB_SIZE = 200058;
export const DEFAULT_TIMEOUT_MS = 25 * 60 * 1000;
export const SWITCH_LIMIT_MS = 1000;
export const SWITCH_COUNT = 40;
export const MEMORY_SAMPLE_EVERY = 10;
export const SCORE_MAX_SEQ_LEN = 512;
// Inkling KV cache at maxSeqLen=512 is ~192 MiB plus loop conv state; 512 MiB gives >2.5x headroom.
export const CONTEXT_MAX_BYTES = 512 * 1024 * 1024;
export const EXPECTED_CLEAN_CALLS = 152;

export const DOPPLERX_FILES_LIST_FILE = 'dopplerx-0.3.0-files.sha256';
export const DOPPLERX_FILES_LIST_SHA256 = '8921c3a82748251a29c51ae382e43720a05e92f3d5ff077e06b472da05ad938c';
export const REPLOID_FILES_LIST_FILE = 'reploid-files.sha256';
export const REPLOID_FILES_LIST_SHA256 = '05f7f1afc61eb41910c2027ee01a6f02f460360554ceb9e41d872b26457e0470';

export const ALLOWED_FAULTS = new Set([
  '',
  'leftover_adapter',
  'one_bit_left',
  'stale_cache_accepted',
  'halfway_switch_failure',
  'empty_saved_context',
  'late_bit_flip',
  'short_scores',
  'chip_noise',
  'missing_reuse_stat',
  'close_failed',
  'silent_plain_after_timed',
  'b_no_effect_in_context',
  'unexpected_plain_reuse',
  'device_lost',
  'device_lost_mid_switch',
  'device_lost_last_call',
  'device_lost_during_close',
  'device_lost_after_abort_75ms',
  'direct_a_to_b_leftover',
  'direct_b_to_a_leftover',
  'active_lora_changed_during_scoring',
  'zero_submits_counted',
  'output_invalid',
  'session_device_destroyed_before_close',
  'batching_setting_ignored',
  'batched_call_recorded',
]);

export const DEFAULT_REAL_ADAPTERS = Object.freeze([
  Object.freeze({
    label: 'A',
    id: 'inkling-tensor-byte-range-723d55cd6fd306fc',
    relDir: 'docs/evidence/inkling-adapter-studies/tensor-byte-range',
    expectedBytes: 2218848,
    expectedWeightsSha256: '723d55cd6fd306fc7cc7d8e1f90ceab34a809e64bdb4ab2aa82d61e7d82b22ec',
    expectedConfigSha256: '6ad4c1005b08cb40e78d1a1de41de7109ab7fc3c85ec2d1480f8c530e32a7cf0',
    expectedIdentity: 'sha256:4cedc8d5ff09e994dda2e765ff0567bef063a7f575b0b87451b73431a7db2b86',
  }),
  Object.freeze({
    label: 'B',
    id: 'inkling-strict-range-string-11ea4b7da3fc20e3',
    relDir: 'docs/evidence/inkling-adapter-studies/strict-range-string',
    expectedBytes: 2218848,
    expectedWeightsSha256: '11ea4b7da3fc20e348dea00be65d3e0d2f8bfa3ff135d36d80d6d23619349509',
    expectedConfigSha256: '6ad4c1005b08cb40e78d1a1de41de7109ab7fc3c85ec2d1480f8c530e32a7cf0',
    expectedIdentity: 'sha256:82f989695f746341b7d58c4397657c933ce2e478bee7c1fc39270204ca9c9ccb',
  }),
]);

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const INKLING_MATRICES = Object.freeze({
  q_proj: 'q_proj.linear', k_proj: 'k_proj.linear', v_proj: 'v_proj.linear',
  o_proj: 'o_proj.linear', o_gate_proj: 'o_proj.gate_proj',
});
const RANGE_SYSTEM = 'Return the HTTP byte range header value as a JSON string to read exactly this tensor from its shard. Offsets start at zero and the last byte in a Range header is inclusive.';

export const PROMPTS_32 = Object.freeze([
  [
    { role: 'system', content: RANGE_SYSTEM },
    { role: 'user', content: JSON.stringify({ name: 'synthetic.private_mesh_probe', shard: 0, offset: 1200, storedBytes: 21, dtype: 'U8', shape: [21] }) },
  ],
  ...Array.from({ length: 15 }, (_, k) => [
    { role: 'system', content: RANGE_SYSTEM },
    { role: 'user', content: JSON.stringify({ name: `synthetic.switch_probe_${k + 1}`, shard: k % 4, offset: 256 * (k + 1), storedBytes: 32 + 17 * k, dtype: ['U8', 'BF16', 'F16', 'F32'][k % 4], shape: [32 + 17 * k] }) },
  ]),
  ...[
    'What is 17 plus 25? Reply with the number only.',
    'What is 9 times 8? Reply with the number only.',
    'Name the third planet from the Sun in one word.',
    'Name the chemical symbol for gold in one word.',
    'How many hours are in three days? Reply with the number only.',
    'What is the capital of Japan? Reply in one word.',
    'Which month comes immediately after August?',
    'What is 144 divided by 12? Reply with the number only.',
    'Return valid JSON with one key "ok" set to true.',
    'Is 29 a prime number? Reply Yes or No.',
    'How many sides does an octagon have? Reply with the number only.',
    'What color do blue and yellow paint make? Reply in one word.',
    'Which continent contains Brazil? Reply in two words.',
    'What is 1000 minus 375? Reply with the number only.',
    'Name the freezing point of water in Celsius. Reply with the number only.',
    'What letter comes right before M in the English alphabet?',
  ].map(content => [{ role: 'user', content }]),
]);

export const CTX_TURN_1 = Object.freeze([{ role: 'user', content: 'Keep this marker for the next turn: cedar-417.' }]);
export const CTX_TURN_2 = Object.freeze([
  { role: 'user', content: 'Keep this marker for the next turn: cedar-417.' },
  { role: 'assistant', content: 'Noted cedar-417.' },
  { role: 'user', content: 'Repeat the marker from the first message.' },
]);

if (new Set(PROMPTS_32.map(p => JSON.stringify(p))).size !== 32) throw new Error('PROMPTS_32 must contain 32 distinct prompts.');

export class SwitchTestError extends Error {
  constructor(status, message, detail = null) {
    super(message);
    this.name = 'SwitchTestError';
    this.status = status;
    this.detail = detail;
  }
}

const sha256Hex = data => createHash('sha256').update(data).digest('hex');
const roundMs = v => Math.round(v * 1000) / 1000;
const imp = (root, rel) => import(pathToFileURL(path.join(root, rel)).href);

export function createInitialProgress() {
  return {
    step: 'init',
    completedSteps: [],
    expectedCleanCalls: EXPECTED_CLEAN_CALLS,
    completedCalls: 0,
    inFlightCall: null,
    inFlightSwitch: null,
    lastCompletedCall: null,
    activeLoRA: null,
    adaptersPrepared: false,
    counts: {
      step0Pass1: 0,
      step0Pass2: 0,
      adapterRefs: 0,
      timedSwitches: 0,
      baseParity32: 0,
      generationContextCalls: 0,
      badAdapterCalls: 0,
      repeatChecks: 0,
    },
  };
}

export function createInitialSummary() {
  return {
    complete: false,
    vocabSize: null,
    noiseCheck32: null,
    preparedAdapters: null,
    switches: null,
    baseParity32: null,
    generationContextCheck: null,
    badAdapterRollback: null,
    memorySamples: [],
    batchingCheck: null,
    gpuSubmissions: null,
    calls: [],
    totalScoreCalls: 0,
  };
}

export function isDeviceLostError(err) {
  if (!err) return false;
  const code = String(err?.code || '');
  const text = String(err?.message || err);
  return code === 'DOPPLER_GPU_DEVICE_LOST'
    || code === 'COMMAND_DEVICE_LOST'
    || /VK_ERROR_DEVICE_LOST|DXGI_ERROR_DEVICE_HUNG|DXGI_ERROR_DEVICE_REMOVED|DOPPLER_GPU_DEVICE_LOST|COMMAND_DEVICE_LOST|GPUDeviceLost|\bdevice\s+lost\b/i.test(text);
}

export function isOutputInvalidError(err) {
  if (!err) return false;
  if (String(err?.code || '') === 'DOPPLER_GENERATION_OUTPUT_INVALID') return true;
  if (err?.cause && isOutputInvalidError(err.cause)) return true;
  if (Array.isArray(err?.errors) && err.errors.some(isOutputInvalidError)) return true;
  return false;
}

export function createDeviceLossTracker(runStartMs) {
  let closing = false;
  let nextDeviceId = 1;
  let sessionDevice = null;
  let sessionDeviceId = null;
  let errorRecordedLoss = null;
  const deviceIds = new WeakMap();
  const lossesByDevice = new WeakMap();
  const observedDevices = new WeakSet();
  const observedAdapters = new WeakSet();
  const lossRecords = [];
  const waiters = new Set();
  let wrappedGpu = null;
  let origRequestAdapter = null;

  const ensureDeviceId = (device) => {
    let id = deviceIds.get(device);
    if (id === undefined) {
      id = nextDeviceId++;
      deviceIds.set(device, id);
    }
    return id;
  };

  const getActionableLoss = () => {
    if (sessionDevice !== null) {
      return lossesByDevice.get(sessionDevice) ?? errorRecordedLoss ?? null;
    }
    // Before env.device exists (during open_model), only a non-"destroyed" loss
    // or an explicit device-lost error upgrades to device_lost; helper devices
    // destroyed during probing stand beside the original open error as notes.
    const nonDestroyed = lossRecords.find((entry) => entry.reason !== 'destroyed');
    return nonDestroyed ?? errorRecordedLoss ?? null;
  };

  const notifyWaitersIfActionable = () => {
    const actionable = getActionableLoss();
    if (!actionable) return;
    for (const resolve of waiters) resolve(actionable);
    waiters.clear();
  };

  const recordForDevice = (device, info, source = 'device.lost') => {
    const reason = info?.reason ? String(info.reason) : 'unknown';
    const isSession = sessionDevice !== null && device === sessionDevice;
    // Only ignore our own teardown "destroyed" on the session's device (or during
    // open-failure teardown after markClosing() when env.device was never established).
    // A "destroyed" on the session's own device BEFORE markClosing() still counts as a loss.
    if (closing && reason === 'destroyed' && (isSession || sessionDevice === null)) return;
    if (device && lossesByDevice.has(device)) return;
    const deviceId = device ? ensureDeviceId(device) : null;
    const rawMsg = String(info?.message ?? '').trim();
    const entry = {
      deviceId,
      reason,
      message: rawMsg || 'GPU device lost',
      source,
      observedAt: new Date().toISOString(),
      wallMs: roundMs(performance.now() - runStartMs),
    };
    if (device) {
      lossesByDevice.set(device, entry);
    } else if (!errorRecordedLoss) {
      errorRecordedLoss = entry;
    }
    lossRecords.push(entry);
    notifyWaitersIfActionable();
  };

  const observeDevice = (device) => {
    if (!device || observedDevices.has(device) || typeof device.lost?.then !== 'function') return device;
    observedDevices.add(device);
    ensureDeviceId(device);
    Promise.resolve(device.lost).then(
      (info) => recordForDevice(device, info, 'device.lost'),
      (err) => recordForDevice(device, { reason: 'device-lost-rejected', message: String(err?.message || err) }, 'device.lost')
    );
    return device;
  };

  const setSessionDevice = (device) => {
    if (!device) return;
    observeDevice(device);
    sessionDevice = device;
    sessionDeviceId = ensureDeviceId(device);
    notifyWaitersIfActionable();
  };

  const installOnNavigatorGpu = () => {
    const gpu = globalThis.navigator?.gpu;
    if (!gpu || typeof gpu.requestAdapter !== 'function') return;
    if (wrappedGpu === gpu) return;
    try {
      const savedProp = gpu.requestAdapter;
      const orig = savedProp.bind(gpu);
      gpu.requestAdapter = async (...args) => {
        const adapter = await orig(...args);
        if (adapter && typeof adapter.requestDevice === 'function' && !observedAdapters.has(adapter)) {
          observedAdapters.add(adapter);
          const origRequestDevice = adapter.requestDevice.bind(adapter);
          adapter.requestDevice = async (...devArgs) => observeDevice(await origRequestDevice(...devArgs));
        }
        return adapter;
      };
      wrappedGpu = gpu;
      origRequestAdapter = savedProp;
    } catch {
      // Fallback: setSessionDevice(device) still attaches to env.device after open.
    }
  };

  const restoreNavigatorGpu = () => {
    if (wrappedGpu && origRequestAdapter) {
      try { wrappedGpu.requestAdapter = origRequestAdapter; } catch {}
    }
    wrappedGpu = null;
    origRequestAdapter = null;
  };

  const getOtherDeviceLosses = () => {
    const actionable = getActionableLoss();
    return lossRecords
      .filter((entry) => {
        if (sessionDevice !== null) return entry.deviceId !== sessionDeviceId;
        return entry !== actionable;
      })
      .map((entry) => ({
        ...entry,
        note: sessionDevice !== null
          ? 'Non-session GPU device closed or lost; recorded as note only (not env.device).'
          : 'GPU device closed or lost while opening before env.device was established.',
      }));
  };

  return {
    observeDevice,
    setSessionDevice,
    installOnNavigatorGpu,
    restoreNavigatorGpu,
    markClosing() { closing = true; },
    getLoss: getActionableLoss,
    getSessionLoss() { return sessionDevice ? (lossesByDevice.get(sessionDevice) ?? errorRecordedLoss ?? null) : null; },
    getOtherDeviceLosses,
    async waitForLoss(ms = 50) {
      const existing = getActionableLoss();
      if (existing) return existing;
      await Promise.resolve();
      const afterTick = getActionableLoss();
      if (afterTick) return afterTick;
      if (!(ms > 0)) return null;
      return new Promise((resolve) => {
        const onLoss = (info) => { clearTimeout(t); waiters.delete(onLoss); resolve(info); };
        const t = setTimeout(() => { waiters.delete(onLoss); resolve(getActionableLoss()); }, ms);
        waiters.add(onLoss);
      });
    },
    recordFromError(err) {
      const existing = getActionableLoss();
      if (existing) return existing;
      if (isDeviceLostError(err)) {
        recordForDevice(sessionDevice, { reason: 'unknown', message: String(err?.message || err) }, 'error');
        return getActionableLoss();
      }
      return null;
    },
  };
}

export function installQueueSubmitCounter(device) {
  const queue = device?.queue;
  if (!queue || typeof queue.submit !== 'function') {
    throw new SwitchTestError('open_failed', 'GPUDevice.queue.submit is unavailable; cannot count GPU submissions.');
  }
  let submits = 0;
  let commandBuffers = 0;
  const origSubmit = queue.submit.bind(queue);
  try {
    queue.submit = function countedSubmit(buffers) {
      submits += 1;
      commandBuffers += Array.isArray(buffers) ? buffers.length : 1;
      return origSubmit(buffers);
    };
  } catch (err) {
    throw new SwitchTestError('open_failed', `Failed to wrap GPUDevice.queue.submit for submission counting: ${err?.message || err}`);
  }
  return {
    getCounts() { return { submits, commandBuffers }; },
    restore() { try { queue.submit = origSubmit; } catch {} },
  };
}

export function summarizeBatchingCheck(calls) {
  let maxPrefillRecordOps = 0;
  let maxPrefillRecordPasses = 0;
  let allCallsUnbatched = true;
  let activePlanAlwaysUnbatched = true;
  const modes = new Set();
  for (const row of calls) {
    modes.add(row.activeLoRA ?? 'plain');
    if (row.prefillRecordOps > maxPrefillRecordOps) maxPrefillRecordOps = row.prefillRecordOps;
    if (row.prefillRecordPasses > maxPrefillRecordPasses) maxPrefillRecordPasses = row.prefillRecordPasses;
    if (row.prefillRecordOps !== 0 || row.prefillRecordPasses !== 0) allCallsUnbatched = false;
    if (row.disableCommandBatching !== true) activePlanAlwaysUnbatched = false;
  }
  return {
    callsChecked: calls.length,
    allCallsUnbatched: calls.length > 0 ? allCallsUnbatched : null,
    activePlanAlwaysUnbatched: calls.length > 0 ? activePlanAlwaysUnbatched : null,
    maxPrefillRecordOps,
    maxPrefillRecordPasses,
    activeStatesObserved: [...modes],
  };
}

export function summarizeGpuSubmissions(calls) {
  if (!Array.isArray(calls) || calls.length === 0) {
    return {
      available: true,
      totalCallsMeasured: 0,
      totalSubmits: 0,
      totalCommandBuffers: 0,
      minSubmitsPerCall: null,
      medianSubmitsPerCall: null,
      maxSubmitsPerCall: null,
      minCall: null,
      maxCall: null,
    };
  }
  let totalSubmits = 0, totalCommandBuffers = 0;
  let minEntry = calls[0], maxEntry = calls[0];
  const counts = [];
  for (const row of calls) {
    if (!Number.isSafeInteger(row.gpuSubmits)) continue;
    totalSubmits += row.gpuSubmits;
    totalCommandBuffers += row.gpuCommandBuffers ?? 0;
    counts.push(row.gpuSubmits);
    if (row.gpuSubmits < minEntry.gpuSubmits) minEntry = row;
    if (row.gpuSubmits > maxEntry.gpuSubmits) maxEntry = row;
  }
  if (counts.length === 0) {
    return {
      available: false,
      totalCallsMeasured: 0,
      totalSubmits: 0,
      totalCommandBuffers: 0,
      minSubmitsPerCall: null,
      medianSubmitsPerCall: null,
      maxSubmitsPerCall: null,
      minCall: null,
      maxCall: null,
    };
  }
  counts.sort((a, b) => a - b);
  return {
    available: true,
    totalCallsMeasured: counts.length,
    totalSubmits,
    totalCommandBuffers,
    minSubmitsPerCall: minEntry.gpuSubmits,
    medianSubmitsPerCall: counts[Math.floor(counts.length / 2)],
    maxSubmitsPerCall: maxEntry.gpuSubmits,
    minCall: { callNumber: minEntry.callNumber, label: minEntry.label, gpuSubmits: minEntry.gpuSubmits },
    maxCall: { callNumber: maxEntry.callNumber, label: maxEntry.label, gpuSubmits: maxEntry.gpuSubmits },
  };
}

/** Read disableCommandBatching back from the opened session's own execution plan BEFORE Call #1. */
export function verifyExecutionPlanBeforeFirstCall(session) {
  const stats = session.advanced?.getStats?.() ?? null;
  const statsPlan = stats?.executionPlan ?? null;
  let resolvedSession = null;
  try {
    resolvedSession = session.advanced?.getResolvedRuntimeSession?.() ?? null;
  } catch {
    resolvedSession = null;
  }
  const primaryStatsFlag = statsPlan?.primary?.disableCommandBatching;
  const fallbackStatsFlag = statsPlan?.fallback ? statsPlan.fallback.disableCommandBatching : true;
  const primaryResolvedFlag = resolvedSession?.execution?.primary?.defaultDisableCommandBatching;
  const fallbackResolvedFlag = resolvedSession?.execution?.fallback
    ? resolvedSession.execution.fallback.defaultDisableCommandBatching
    : true;
  const decodeLoop = resolvedSession?.runtime?.session?.decodeLoop ?? null;
  const decodeLoopFlag = decodeLoop?.disableCommandBatching;

  const ok = primaryStatsFlag === true
    && fallbackStatsFlag === true
    && primaryResolvedFlag === true
    && fallbackResolvedFlag === true
    && decodeLoopFlag === true;

  const snapshot = {
    verifiedBeforeFirstCall: ok,
    statsPrimaryDisableCommandBatching: primaryStatsFlag ?? null,
    statsFallbackDisableCommandBatching: statsPlan?.fallback ? (statsPlan.fallback.disableCommandBatching ?? null) : null,
    resolvedPrimaryDisableCommandBatching: primaryResolvedFlag ?? null,
    resolvedFallbackDisableCommandBatching: resolvedSession?.execution?.fallback
      ? (resolvedSession.execution.fallback.defaultDisableCommandBatching ?? null)
      : null,
    decodeLoop: decodeLoop ? structuredClone(decodeLoop) : null,
    activePlanIdAtStart: statsPlan?.activePlanIdAtStart ?? null,
    primaryPlanId: statsPlan?.primary?.id ?? resolvedSession?.execution?.primary?.id ?? null,
    resolvedRuntimeSessionId: resolvedSession?.id ?? null,
  };

  return { ok, snapshot };
}

function formatDeviceLossError(deviceLoss, rawErr, progress) {
  const whereParts = [];
  if (progress?.step) whereParts.push(progress.step);
  if (progress?.inFlightCall) {
    const c = progress.inFlightCall;
    const pText = c.promptIndex !== null && c.promptIndex !== undefined ? `, prompt ${c.promptIndex}` : '';
    const subText = Number.isSafeInteger(c.gpuSubmits) ? `, gpuSubmits=${c.gpuSubmits}` : '';
    whereParts.push(`call #${c.callNumber} (${c.label}${pText}, activeLoRA=${c.activeLoRA ?? 'plain'}${subText})`);
  } else if (progress?.inFlightSwitch) {
    const s = progress.inFlightSwitch;
    whereParts.push(`switch "${s.label}" -> ${s.target ?? 'plain'}`);
  } else if (Number.isSafeInteger(progress?.completedCalls)) {
    whereParts.push(`after ${progress.completedCalls} completed call(s)`);
  }
  const where = whereParts.length > 0 ? ` during ${whereParts.join(' ')}` : '';
  const rawText = rawErr ? String(rawErr?.message || rawErr) : '';
  const rawSuffix = rawText && !deviceLoss.message.includes(rawText) ? ` [raw error: ${rawText}]` : '';
  return `GPU device lost (reason=${deviceLoss.reason})${where}: ${deviceLoss.message}${rawSuffix}`;
}

function summarizeSwitches(records, allExactBitMatch = true) {
  const med = xs => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)];
  const onlyTimes = records.map(r => r.switchOnlyMs);
  const totalTimes = records.map(r => r.switchToFirstScoresMs);
  const transitionsCovered = {};
  for (const r of records) {
    if (r.transition) transitionsCovered[r.transition] = (transitionsCovered[r.transition] ?? 0) + 1;
  }
  return {
    count: records.length,
    targetCount: SWITCH_COUNT,
    limitMs: SWITCH_LIMIT_MS,
    maxSwitchOnlyMs: onlyTimes.length > 0 ? Math.max(...onlyTimes) : null,
    medianSwitchOnlyMs: onlyTimes.length > 0 ? med(onlyTimes) : null,
    maxSwitchToFirstScoresMs: totalTimes.length > 0 ? Math.max(...totalTimes) : null,
    medianSwitchToFirstScoresMs: totalTimes.length > 0 ? med(totalTimes) : null,
    allExactBitMatch: records.length > 0 ? allExactBitMatch : null,
    transitionsCovered,
    records,
  };
}

export function compareBitwiseFloat32(left, right) {
  if (!(left instanceof Float32Array) || !(right instanceof Float32Array) || left.length !== right.length) {
    throw new SwitchTestError('internal_error', 'Float32Array score buffer mismatch.');
  }
  const lb = new Uint32Array(left.buffer, left.byteOffset, left.length);
  const rb = new Uint32Array(right.buffer, right.byteOffset, right.length);
  let diffCount = 0, firstDiffIndex = -1, maxAbsDiff = 0;
  for (let i = 0; i < lb.length; i++) {
    if (lb[i] !== rb[i]) {
      diffCount += 1;
      if (firstDiffIndex === -1) firstDiffIndex = i;
      const d = Math.abs(left[i] - right[i]);
      if (d > maxAbsDiff) maxAbsDiff = d;
    }
  }
  return {
    equal: diffCount === 0, length: lb.length, diffCount, firstDiffIndex, maxAbsDiff,
    ...(firstDiffIndex >= 0 ? {
      leftBitsHex: lb[firstDiffIndex].toString(16).padStart(8, '0'),
      rightBitsHex: rb[firstDiffIndex].toString(16).padStart(8, '0'),
      leftValue: left[firstDiffIndex], rightValue: right[firstDiffIndex],
    } : {}),
  };
}

export function sampleProcessMemory() {
  const m = process.memoryUsage();
  return { rssBytes: m.rss, heapUsedBytes: m.heapUsed, heapTotalBytes: m.heapTotal, externalBytes: m.external, arrayBuffersBytes: m.arrayBuffers };
}

async function atomicWriteReport(outDir, report) {
  const target = path.join(outDir, 'report.json');
  const tmp = path.join(outDir, 'report.json.tmp');
  await fs.writeFile(tmp, JSON.stringify(report, null, 2) + '\n', { mode: 0o600 });
  await fs.rename(tmp, target);
  return target;
}

function resolveCheckout(envName, fallback, probeRel) {
  const raw = process.env[envName] || fallback;
  if (!raw || !String(raw).trim()) throw new SwitchTestError('config_error', `Missing ${envName} (needed for ${probeRel}).`);
  const resolved = path.resolve(raw);
  if (!fsSync.existsSync(path.join(resolved, probeRel))) throw new SwitchTestError('config_error', `${envName} (${resolved}) does not contain ${probeRel}.`);
  return resolved;
}

/** Verify a pinned .sha256 list beside switch_real.mjs and compare all listed files under rootDir. */
export async function verifySha256List({ listFile, expectedListSha256, rootDir, requireAllMatch = true }) {
  const listPath = path.join(SCRIPT_DIR, listFile);
  if (!fsSync.existsSync(listPath)) {
    throw new SwitchTestError('config_error', `Missing pinned hash list beside switch_real.mjs: ${listFile}`);
  }
  const listBytes = await fs.readFile(listPath);
  const actualListSha256 = sha256Hex(listBytes);
  if (actualListSha256 !== expectedListSha256) {
    throw new SwitchTestError(
      'config_error',
      `Hash list ${listFile} digest ${actualListSha256} != pinned ${expectedListSha256}.`,
      { listFile, actualListSha256, expectedListSha256 }
    );
  }
  const lines = listBytes.toString('utf8').split(/\r?\n/).filter(Boolean);
  const entries = lines.map((line, idx) => {
    const m = /^([0-9a-f]{64})  (.+)$/.exec(line);
    if (!m) throw new SwitchTestError('config_error', `Malformed entry on line ${idx + 1} of ${listFile}.`);
    return { hash: m[1], relPath: m[2] };
  });
  let matchedFiles = 0, mismatchCount = 0, missingCount = 0;
  const sampleMismatches = [];
  if (rootDir) {
    const batchSize = 64;
    for (let i = 0; i < entries.length; i += batchSize) {
      const chunk = entries.slice(i, i + batchSize);
      await Promise.all(chunk.map(async ({ hash, relPath }) => {
        const full = path.join(rootDir, relPath);
        let bytes;
        try { bytes = await fs.readFile(full); }
        catch {
          missingCount += 1;
          if (sampleMismatches.length < 5) sampleMismatches.push({ path: relPath, reason: 'missing' });
          return;
        }
        if (sha256Hex(bytes) === hash) matchedFiles += 1;
        else {
          mismatchCount += 1;
          if (sampleMismatches.length < 5) sampleMismatches.push({ path: relPath, reason: 'hash_mismatch' });
        }
      }));
    }
  }
  const allMatched = Boolean(rootDir) && matchedFiles === entries.length && mismatchCount === 0 && missingCount === 0;
  const summary = {
    file: listFile,
    listSha256: `sha256:${actualListSha256}`,
    totalFiles: entries.length,
    matchedFiles,
    mismatchCount,
    missingCount,
    allMatched,
  };
  if (requireAllMatch && !allMatched) {
    throw new SwitchTestError(
      'config_error',
      `${listFile} check failed against ${rootDir}: ${matchedFiles}/${entries.length} matched, ${mismatchCount} mismatched, ${missingCount} missing.`,
      { ...summary, sampleMismatches }
    );
  }
  return summary;
}

/** In --real mode, ONLY Reploid's installed node_modules/dopplerx is permitted (one Doppler only). */
export function resolveDopplerRoot({ mode, reploidDir, dopplerDir }) {
  const packaged = reploidDir ? path.join(reploidDir, 'node_modules', 'dopplerx') : '';
  const hasPackaged = Boolean(packaged && fsSync.existsSync(path.join(packaged, 'src', 'index.js')));
  const hasLocal = Boolean(dopplerDir && fsSync.existsSync(path.join(dopplerDir, 'src', 'index.js')));
  if (mode === 'real') {
    if (process.env.DOPPLER_SOURCE_URL) throw new SwitchTestError('config_error', 'Unset DOPPLER_SOURCE_URL in --real mode; use installed dopplerx only.');
    if (!hasPackaged) throw new SwitchTestError('config_error', 'Missing installed REPLOID_DIR/node_modules/dopplerx; --real refuses mixing a separate checkout.');
    return { root: packaged, source: 'installed-dopplerx' };
  }
  if (hasLocal) return { root: path.resolve(dopplerDir), source: 'doppler-dir' };
  if (hasPackaged) return { root: packaged, source: 'installed-dopplerx' };
  throw new SwitchTestError('config_error', 'Set DOPPLER_DIR to an unpacked dopplerx package or Doppler checkout (or install REPLOID_DIR/node_modules/dopplerx).');
}

/** Strictly verify the two pinned on-disk Inkling adapters + base manifest BEFORE opening any model. */
export async function validatePinnedInklingInputs({ reploidDir, dopplerRoot, adapterDirs = null }) {
  const catalog = JSON.parse(await fs.readFile(path.join(reploidDir, 'shared/config/chat-models.json'), 'utf8'));
  const baseModel = catalog.find(m => m.id === BASE_MODEL_ID && m.identity === BASE_MODEL_IDENTITY);
  if (!baseModel) throw new SwitchTestError('adapters_invalid', `Pinned ${BASE_MODEL_ID} (${BASE_MODEL_IDENTITY}) missing from catalog.`);

  const manifestFile = path.join(reploidDir, `shared/config/model-manifests/${BASE_MODEL_IDENTITY.slice(7)}.json`);
  const baseManifestBytes = await fs.readFile(manifestFile);
  if (`sha256:${sha256Hex(baseManifestBytes)}` !== BASE_MODEL_IDENTITY) {
    throw new SwitchTestError('adapters_invalid', 'Bundled Inkling base manifest digest does not match BASE_MODEL_IDENTITY.');
  }
  const baseManifest = JSON.parse(baseManifestBytes.toString('utf8'));
  const lmHeadShape = baseManifest.tensors?.['lm_head.weight']?.shape;
  if (!Array.isArray(lmHeadShape) || lmHeadShape[0] !== BASE_VOCAB_SIZE) {
    throw new SwitchTestError('adapters_invalid', `Unexpected base lm_head shape: ${JSON.stringify(lmHeadShape)}.`);
  }

  const { parseLoRATensorName, loadLoRAFromManifest } = await imp(dopplerRoot, 'src/experimental/adapters/lora-loader.js');
  const dirs = adapterDirs ?? DEFAULT_REAL_ADAPTERS.map(a => path.join(reploidDir, a.relDir));
  if (!Array.isArray(dirs) || dirs.length !== 2) {
    throw new SwitchTestError('adapters_invalid', 'Exactly two pinned Inkling adapter folders are required; nothing is made or downloaded.');
  }

  const validated = [];
  for (let idx = 0; idx < 2; idx++) {
    const pin = DEFAULT_REAL_ADAPTERS[idx];
    const dir = path.resolve(dirs[idx]);
    const weightsPath = path.join(dir, 'adapter_model.safetensors');
    const configPath = path.join(dir, 'adapter_config.json');
    if (!fsSync.existsSync(weightsPath) || !fsSync.existsSync(configPath)) {
      throw new SwitchTestError('adapters_invalid', `Adapter ${pin.label} missing safetensors or adapter_config.json in ${dir}.`);
    }
    const [weightsBytes, configBytes] = await Promise.all([fs.readFile(weightsPath), fs.readFile(configPath)]);
    const weightsSha256 = sha256Hex(weightsBytes), configSha256 = sha256Hex(configBytes);
    if (weightsBytes.length !== pin.expectedBytes) {
      throw new SwitchTestError('adapters_invalid', `Adapter ${pin.label} size ${weightsBytes.length} != pinned ${pin.expectedBytes}.`);
    }
    if (weightsSha256 !== pin.expectedWeightsSha256) {
      throw new SwitchTestError('adapters_invalid', `Adapter ${pin.label} weights sha256 ${weightsSha256} != pinned ${pin.expectedWeightsSha256}.`);
    }
    if (configSha256 !== pin.expectedConfigSha256) {
      throw new SwitchTestError('adapters_invalid', `Adapter ${pin.label} config sha256 ${configSha256} != pinned ${pin.expectedConfigSha256}.`);
    }

    const config = JSON.parse(configBytes.toString('utf8'));
    if (config.peft_type !== 'LORA' || config.base_model_name_or_path !== BASE_HF_REPO || config.revision !== BASE_HF_REVISION) {
      throw new SwitchTestError('adapters_invalid', `Adapter ${pin.label} is not trained for ${BASE_HF_REPO}@${BASE_HF_REVISION}.`);
    }
    const rank = config.r, alpha = config.lora_alpha;
    const targets = Array.isArray(config.target_modules) ? [...config.target_modules].sort() : [];
    const headerLen = Number(weightsBytes.readBigUInt64LE(0));
    if (!Number.isSafeInteger(rank) || rank <= 0 || !Number.isFinite(alpha) || targets.length === 0
      || !Number.isSafeInteger(headerLen) || headerLen <= 0 || headerLen > weightsBytes.length - 8) {
      throw new SwitchTestError('adapters_invalid', `Adapter ${pin.label} has invalid config or safetensors header.`);
    }

    const expected = new Map();
    for (let layer = 0; layer < baseManifest.architecture.numLayers; layer++) {
      for (const proj of targets) {
        const tensor = INKLING_MATRICES[proj];
        const entry = tensor && baseManifest.tensors[`model.layers.${layer}.self_attn.${tensor}.weight`];
        if (!entry) throw new SwitchTestError('adapters_invalid', `Adapter ${pin.label} target ${proj} incompatible with stock Inkling.`);
        expected.set(`${layer}/${proj}/a`, [rank, entry.shape[1]]);
        expected.set(`${layer}/${proj}/b`, [entry.shape[0], rank]);
      }
    }
    const header = JSON.parse(weightsBytes.subarray(8, 8 + headerLen).toString('utf8'));
    for (const [name, desc] of Object.entries(header)) {
      if (name === '__metadata__') continue;
      const p = parseLoRATensorName(name);
      const key = p && `${p.layer}/${p.module}/${p.kind}`;
      if (!expected.has(key) || JSON.stringify(expected.get(key)) !== JSON.stringify(desc.shape)) {
        throw new SwitchTestError('adapters_invalid', `Adapter ${pin.label} tensor ${name} shape mismatches stock Inkling.`);
      }
      expected.delete(key);
    }
    if (expected.size > 0) throw new SwitchTestError('adapters_invalid', `Adapter ${pin.label} missing ${expected.size} Inkling tensors.`);

    const catalogEntry = (baseModel.availableAdapters || []).find(a => a.id === pin.id);
    if (!catalogEntry
      || catalogEntry.baseModelIdentity !== BASE_MODEL_IDENTITY
      || catalogEntry.weightsLayout !== 'peft'
      || catalogEntry.identity !== pin.expectedIdentity
      || catalogEntry.artifact?.hash !== `sha256:${pin.expectedWeightsSha256}`
      || catalogEntry.artifact?.sizeBytes !== pin.expectedBytes) {
      throw new SwitchTestError('adapters_invalid', `Adapter ${pin.label} (${pin.id}) missing or mismatched in chat-models.json.`);
    }

    const fetchLocal = async url => {
      if (url !== catalogEntry.manifest.weightsPath) throw new SwitchTestError('network_blocked', `Blocked unexpected adapter URL ${url}`);
      return weightsBytes.buffer.slice(weightsBytes.byteOffset, weightsBytes.byteOffset + weightsBytes.length);
    };
    const parsedLora = await loadLoRAFromManifest(catalogEntry.manifest, { weightsLayout: 'peft', fetchUrl: fetchLocal });
    if (parsedLora.identity?.digest !== pin.expectedIdentity) {
      throw new SwitchTestError('adapters_invalid', `Adapter ${pin.label} Doppler digest ${parsedLora.identity?.digest} != pinned ${pin.expectedIdentity}.`);
    }

    validated.push({
      label: pin.label, id: pin.id, name: catalogEntry.manifest.name, dir, weightsFile: weightsPath, configFile: configPath,
      sizeBytes: weightsBytes.length, weightsSha256: `sha256:${weightsSha256}`, configSha256: `sha256:${configSha256}`,
      executionIdentity: parsedLora.identity.digest, rank, alpha, targetModules: targets, layerCount: parsedLora.layers.size,
      bytes: weightsBytes, manifest: catalogEntry.manifest, loadOptions: { weightsLayout: 'peft', fetchUrl: fetchLocal },
    });
  }
  if (validated[0].weightsSha256 === validated[1].weightsSha256) {
    throw new SwitchTestError('adapters_invalid', 'Adapters A and B must be distinct files.');
  }
  return { baseModel, adapters: validated };
}

export function createSerializedSwitchController(session, {
  expectedVocabSize, fault = '', settleGpu = null, checkGpuOom = null, checkDeviceLost = null, signal = null,
  getQueueSubmitCounts = null, progress = null, summary = null, runStartMs = performance.now(),
} = {}) {
  let busy = false;
  let scoreCalls = 0;
  let expectedActiveLoRA = session.activeLoRA ?? null;
  async function exclusive(fn) {
    signal?.throwIfAborted();
    checkDeviceLost?.();
    if (busy) throw new SwitchTestError('concurrency_violation', 'Switch or request already in progress.');
    busy = true;
    try { return await fn(); } finally { busy = false; }
  }
  function assertActiveLoRA(expectedName, where) {
    if (progress) progress.activeLoRA = session.activeLoRA ?? null;
    if (session.activeLoRA !== expectedName) {
      throw new SwitchTestError(
        'switch_state_mismatch',
        `After ${where}, expected session.activeLoRA=${expectedName ?? 'null'}, got ${session.activeLoRA ?? 'null'}.`,
        { where, expected: expectedName, actual: session.activeLoRA }
      );
    }
  }
  return {
    get isBusy() { return busy; },
    get scoreCalls() { return scoreCalls; },
    get expectedActiveLoRA() { return expectedActiveLoRA; },
    async switchToPrepared(prepared, label = '') {
      return exclusive(async () => {
        const expectedName = prepared === null ? null : prepared.name;
        const switchLabel = label || `switch to ${expectedName ?? 'plain'}`;
        if (progress) {
          progress.inFlightSwitch = {
            label: switchLabel,
            step: progress.step,
            from: session.activeLoRA ?? null,
            target: expectedName,
            startedAtWallMs: roundMs(performance.now() - runStartMs),
          };
        }
        const t0 = performance.now();
        session.resetGenerationState();
        if (prepared === null) {
          await session.unloadLoRA();
          session.resetGenerationState();
        } else {
          await session.activatePreparedLoRA(prepared);
        }
        await settleGpu?.();
        await Promise.resolve();
        signal?.throwIfAborted();
        checkGpuOom?.();
        checkDeviceLost?.();
        assertActiveLoRA(expectedName, switchLabel);
        expectedActiveLoRA = expectedName;
        if (progress) progress.inFlightSwitch = null;
        return performance.now() - t0;
      });
    },
    async switchToManifest(manifest, loadOptions = {}, label = '') {
      return exclusive(async () => {
        const expectedName = manifest?.name ?? manifest?.id ?? null;
        const switchLabel = label || `manifest switch to ${expectedName ?? 'plain'}`;
        if (progress) {
          progress.inFlightSwitch = {
            label: switchLabel,
            step: progress.step,
            from: session.activeLoRA ?? null,
            target: expectedName,
            startedAtWallMs: roundMs(performance.now() - runStartMs),
          };
        }
        const t0 = performance.now();
        if (fault === 'halfway_switch_failure') {
          await session.unloadLoRA();
          session.resetGenerationState();
          await session.loadLoRA(manifest, { ...loadOptions, signal });
          assertActiveLoRA(expectedName, switchLabel);
          expectedActiveLoRA = expectedName;
          if (progress) progress.inFlightSwitch = null;
          return performance.now() - t0;
        }
        const prepared = await session.prepareLoRA(manifest, { ...loadOptions, signal });
        try {
          session.resetGenerationState();
          await session.activatePreparedLoRA(prepared);
        } finally { prepared.release(); }
        await settleGpu?.();
        await Promise.resolve();
        signal?.throwIfAborted();
        checkGpuOom?.();
        checkDeviceLost?.();
        assertActiveLoRA(expectedName, switchLabel);
        expectedActiveLoRA = expectedName;
        if (progress) progress.inFlightSwitch = null;
        return performance.now() - t0;
      });
    },
    async scorePrompt(messages, {
      generationContext = null, resetBefore = true, expectReuse = false,
      unexpectedReuseStatus = 'unexpected_reuse', unexpectedReuseDetail = null,
      label = '', promptIndex = null, countKey = null,
    } = {}) {
      return exclusive(async () => {
        const callNumber = scoreCalls + 1;
        const callLabel = label || `call_${callNumber}`;
        assertActiveLoRA(expectedActiveLoRA, `before scoring ${callLabel}`);
        const activeAtStart = expectedActiveLoRA;
        if (progress) {
          progress.activeLoRA = activeAtStart;
          progress.inFlightCall = {
            callNumber,
            step: progress.step,
            label: callLabel,
            promptIndex,
            activeLoRA: activeAtStart,
            hasGenerationContext: Boolean(generationContext),
            startedAtWallMs: roundMs(performance.now() - runStartMs),
            gpuSubmits: 0,
            gpuCommandBuffers: 0,
          };
        }
        if (resetBefore && !generationContext) {
          session.resetGenerationState();
          assertActiveLoRA(expectedActiveLoRA, `after reset before ${callLabel}`);
        }
        const submitsBefore = getQueueSubmitCounts ? getQueueSubmitCounts() : null;
        let capturedLogits = null, capturedToken = null, logitsCalls = 0;
        const t0 = performance.now();
        try {
          for await (const _ev of session.stream(messages, {
            maxTokens: 1, temperature: 0, topK: 1, topP: 1, repetitionPenalty: 1, useChatTemplate: true,
            ...(generationContext ? { generationContext } : {}),
            onLogits: (logits, meta) => { logitsCalls += 1; capturedLogits = Float32Array.from(logits); capturedToken = meta?.tokenId ?? null; },
            signal,
          })) { signal?.throwIfAborted(); }
          await settleGpu?.();
        } catch (streamErr) {
          if (submitsBefore && progress?.inFlightCall) {
            const afterFail = getQueueSubmitCounts();
            progress.inFlightCall.gpuSubmits = afterFail.submits - submitsBefore.submits;
            progress.inFlightCall.gpuCommandBuffers = afterFail.commandBuffers - submitsBefore.commandBuffers;
          }
          if (isOutputInvalidError(streamErr)) {
            if (progress?.inFlightCall) {
              progress.inFlightCall.token = capturedToken;
            }
            const pText = promptIndex !== null && promptIndex !== undefined ? `, prompt ${promptIndex}` : '';
            throw new SwitchTestError(
              'output_invalid',
              `Call #${callNumber} (${callLabel}${pText}) rejected generation output (token=${capturedToken ?? 'unknown'}): ${streamErr?.message || streamErr}`,
              {
                callNumber,
                label: callLabel,
                promptIndex,
                token: capturedToken,
                activeLoRA: session.activeLoRA ?? null,
                gpuSubmits: progress?.inFlightCall?.gpuSubmits ?? null,
                gpuCommandBuffers: progress?.inFlightCall?.gpuCommandBuffers ?? null,
                errorCode: String(streamErr?.code || 'DOPPLER_GENERATION_OUTPUT_INVALID'),
                rawError: String(streamErr?.message || streamErr),
              }
            );
          }
          throw streamErr;
        }
        const wallMs = performance.now() - t0;
        const submitsAfter = getQueueSubmitCounts ? getQueueSubmitCounts() : null;
        const gpuSubmits = submitsBefore && submitsAfter ? (submitsAfter.submits - submitsBefore.submits) : null;
        const gpuCommandBuffers = submitsBefore && submitsAfter ? (submitsAfter.commandBuffers - submitsBefore.commandBuffers) : null;
        if (progress?.inFlightCall) {
          progress.inFlightCall.gpuSubmits = gpuSubmits;
          progress.inFlightCall.gpuCommandBuffers = gpuCommandBuffers;
        }
        await Promise.resolve();
        signal?.throwIfAborted();
        checkGpuOom?.();
        checkDeviceLost?.();
        assertActiveLoRA(expectedActiveLoRA, `after scoring ${callLabel}`);
        if (getQueueSubmitCounts && (!Number.isSafeInteger(gpuSubmits) || gpuSubmits <= 0)) {
          throw new SwitchTestError(
            'missing_submission_evidence',
            `Call #${callNumber} (${callLabel}) counted ${gpuSubmits} GPU submissions; 0 submissions means missing submission evidence.`,
            { callNumber, label: callLabel, promptIndex, activeLoRA: session.activeLoRA ?? null, gpuSubmits, gpuCommandBuffers }
          );
        }
        if (logitsCalls !== 1 || !(capturedLogits instanceof Float32Array) || capturedToken === null) {
          throw new SwitchTestError('scoring_error', `Expected 1 next-word logit observation, got ${logitsCalls}.`, { callNumber, label: callLabel, promptIndex });
        }
        if (capturedLogits.length !== expectedVocabSize) {
          throw new SwitchTestError(
            'score_length_mismatch',
            `Expected ${expectedVocabSize} scores from getGenerationGeometry().vocabSize, got ${capturedLogits.length}.`,
            { expectedVocabSize, observedLength: capturedLogits.length, callNumber }
          );
        }
        for (let i = 0; i < capturedLogits.length; i++) {
          if (!Number.isFinite(capturedLogits[i])) throw new SwitchTestError('non_finite_logits', `Non-finite logit at index ${i}.`, { callNumber, index: i });
        }
        const stats = session.advanced?.getStats?.();
        if (!stats || !Number.isSafeInteger(stats.reusedPrefixTokens) || stats.reusedPrefixTokens < 0) {
          throw new SwitchTestError('missing_stats', 'session.advanced.getStats().reusedPrefixTokens is missing or invalid.', { stats, callNumber });
        }
        if (!Number.isSafeInteger(stats.prefillRecordOps) || stats.prefillRecordOps < 0
          || !Number.isSafeInteger(stats.prefillRecordPasses) || stats.prefillRecordPasses < 0) {
          throw new SwitchTestError('missing_stats', 'session.advanced.getStats().prefillRecordOps or prefillRecordPasses is missing or invalid.', { stats, callNumber });
        }
        const activePlanId = stats.executionPlan?.finalActivePlanId ?? stats.executionPlan?.activePlanIdAtStart ?? 'primary';
        const activePlan = activePlanId === 'finiteness-fallback'
          ? stats.executionPlan?.fallback
          : stats.executionPlan?.primary;
        const planDisableBatching = activePlan?.disableCommandBatching === true
          && stats.executionPlan?.primary?.disableCommandBatching === true;
        const callRecord = {
          callNumber,
          step: progress?.step ?? null,
          label: callLabel,
          promptIndex,
          activeLoRA: session.activeLoRA ?? null,
          wallMs: roundMs(wallMs),
          gpuSubmits,
          gpuCommandBuffers,
          prefillRecordOps: stats.prefillRecordOps,
          prefillRecordPasses: stats.prefillRecordPasses,
          disableCommandBatching: planDisableBatching,
        };
        if (stats.prefillRecordOps !== 0 || stats.prefillRecordPasses !== 0) {
          if (summary) {
            summary.calls.push(callRecord);
            summary.batchingCheck = summarizeBatchingCheck(summary.calls);
            summary.gpuSubmissions = summarizeGpuSubmissions(summary.calls);
          }
          throw new SwitchTestError(
            'unexpected_batched_call',
            `Call #${callNumber} (${callLabel}, activeLoRA=${session.activeLoRA ?? 'plain'}) recorded a prefill batch (prefillRecordOps=${stats.prefillRecordOps}, prefillRecordPasses=${stats.prefillRecordPasses}); stopping before the next call.`,
            callRecord
          );
        }
        if (!planDisableBatching) {
          if (summary) {
            summary.calls.push(callRecord);
            summary.batchingCheck = summarizeBatchingCheck(summary.calls);
            summary.gpuSubmissions = summarizeGpuSubmissions(summary.calls);
          }
          throw new SwitchTestError(
            'batching_not_disabled',
            `Active execution plan no longer has disableCommandBatching=true after call #${callNumber} (${callLabel}, activeLoRA=${session.activeLoRA ?? 'plain'}).`,
            { ...callRecord, executionPlan: stats.executionPlan ?? null }
          );
        }
        if (!expectReuse && stats.reusedPrefixTokens !== 0) {
          throw new SwitchTestError(
            unexpectedReuseStatus,
            unexpectedReuseStatus === 'stale_context_reused'
              ? `Saved conversation or working cache was reused across switch (reusedPrefixTokens=${stats.reusedPrefixTokens}).`
              : `Unexpected prefix reuse outside the single A->A saved-conversation check (reusedPrefixTokens=${stats.reusedPrefixTokens} on call #${callNumber}).`,
            { ...(unexpectedReuseDetail || {}), callNumber, reusedPrefixTokens: stats.reusedPrefixTokens, activeLoRA: session.activeLoRA }
          );
        }
        scoreCalls = callNumber;
        if (summary) {
          summary.totalScoreCalls = scoreCalls;
          summary.calls.push(callRecord);
          summary.batchingCheck = summarizeBatchingCheck(summary.calls);
          summary.gpuSubmissions = summarizeGpuSubmissions(summary.calls);
        }
        if (progress) {
          progress.completedCalls = scoreCalls;
          progress.activeLoRA = session.activeLoRA ?? null;
          if (countKey && Object.prototype.hasOwnProperty.call(progress.counts, countKey)) {
            progress.counts[countKey] += 1;
          }
          progress.lastCompletedCall = {
            callNumber,
            step: progress.step,
            label: callLabel,
            promptIndex,
            activeLoRA: session.activeLoRA ?? null,
            token: capturedToken,
            reusedPrefixTokens: stats.reusedPrefixTokens,
            prefillRecordOps: stats.prefillRecordOps,
            prefillRecordPasses: stats.prefillRecordPasses,
            gpuSubmits,
            gpuCommandBuffers,
            wallMs: roundMs(wallMs),
          };
          progress.inFlightCall = null;
        }
        const logitsSha256 = sha256Hex(Buffer.from(capturedLogits.buffer, capturedLogits.byteOffset, capturedLogits.byteLength));
        return {
          token: capturedToken, logits: capturedLogits, logitsSha256,
          reusedPrefixTokens: stats.reusedPrefixTokens,
          prefillRecordOps: stats.prefillRecordOps, prefillRecordPasses: stats.prefillRecordPasses,
          gpuSubmits, gpuCommandBuffers, wallMs, callNumber,
        };
      });
    },
  };
}

function assertContextCached(ctx, where) {
  const st = ctx.getStats?.();
  if (!st || st.status !== 'cached' || !Number.isSafeInteger(st.cachedTokens) || st.cachedTokens <= 0) {
    throw new SwitchTestError('context_not_cached', `GenerationContext was not cached at ${where}: ${JSON.stringify(st)}.`, { where, contextStats: st });
  }
  return st;
}

/** Shared switching protocol executed identically on real Inkling and on the tiny dry-run fixture. */
export async function runSwitchingProtocol({
  session, adapterA, adapterB, badManifest,
  prompts32 = PROMPTS_32, ctxTurn1 = CTX_TURN_1, ctxTurn2 = CTX_TURN_2,
  inspectGpuMemory = () => null, settleGpu = null, checkGpuOom = null, checkDeviceLost = null,
  getQueueSubmitCounts = null, onExecutionPlan = null, checkpoint = async () => {},
  fault = '', signal = null,
  progress = createInitialProgress(),
  summary = createInitialSummary(),
  runStartMs = performance.now(),
}) {
  const markStepDone = async (name) => {
    if (!progress.completedSteps.includes(name)) progress.completedSteps.push(name);
    await checkpoint();
  };

  // Pre-call plan check: read disableCommandBatching back from the opened session's own plan BEFORE Call #1.
  checkDeviceLost?.();
  progress.step = 'verify_plan';
  const planCheck = verifyExecutionPlanBeforeFirstCall(session);
  onExecutionPlan?.(planCheck.snapshot);
  if (!planCheck.ok) {
    throw new SwitchTestError(
      'batching_not_disabled',
      `Opened session plan does not confirm disableCommandBatching=true before Call #1 (stats.primary=${String(planCheck.snapshot.statsPrimaryDisableCommandBatching)}, resolved.primary=${String(planCheck.snapshot.resolvedPrimaryDisableCommandBatching)}, decodeLoop=${String(planCheck.snapshot.decodeLoop?.disableCommandBatching)}).`,
      { executionPlan: planCheck.snapshot }
    );
  }
  const geometry = session.advanced?.getGenerationGeometry?.();
  if (!geometry || !Number.isSafeInteger(geometry.vocabSize) || geometry.vocabSize < 2) {
    throw new SwitchTestError('geometry_invalid', 'session.advanced.getGenerationGeometry().vocabSize is missing or invalid.', { geometry });
  }
  const expectedVocabSize = geometry.vocabSize;
  summary.vocabSize = expectedVocabSize;
  summary.batchingCheck = summarizeBatchingCheck(summary.calls);
  summary.gpuSubmissions = summarizeGpuSubmissions(summary.calls);
  await markStepDone('verify_plan');

  const ctl = createSerializedSwitchController(session, {
    expectedVocabSize, fault, settleGpu, checkGpuOom, checkDeviceLost, signal, getQueueSubmitCounts, progress, summary, runStartMs,
  });
  const probe = prompts32[0];

  // Helper: when scores differ with expected activeLoRA and zero unexpected reuse, repeat once and report both.
  async function failScoresDiffer(where, observed, expectedRef, repeatFn, { repeatKind = 'same_state_repeat', ...extra } = {}) {
    const firstCmp = compareBitwiseFloat32(observed.logits, expectedRef.logits);
    const repeated = await repeatFn();
    await checkpoint();
    const repeatVsRef = compareBitwiseFloat32(repeated.logits, expectedRef.logits);
    const repeatVsFirst = compareBitwiseFloat32(repeated.logits, observed.logits);
    const isCold = repeatKind === 'cold_repeat';
    throw new SwitchTestError(
      'scores_differ_cause_unknown',
      `Scores differ, cause unknown (${where}; ${isCold ? 'cold repeat on an empty conversation' : 'repeated once in the same state'}).`,
      {
        where,
        ...extra,
        first: { callNumber: observed.callNumber, token: observed.token, expectedToken: expectedRef.token, reusedPrefixTokens: observed.reusedPrefixTokens, comparison: firstCmp },
        repeat: {
          kind: repeatKind,
          label: isCold ? 'cold repeat' : 'same-state repeat',
          callNumber: repeated.callNumber,
          token: repeated.token,
          expectedToken: expectedRef.token,
          reusedPrefixTokens: repeated.reusedPrefixTokens,
          vsReference: repeatVsRef,
          vsFirst: repeatVsFirst,
        },
      }
    );
  }

  // Step 0: Measure plain-model repeatability on ALL 32 distinct prompts twice BEFORE any adapter touches the model.
  if (session.activeLoRA !== null) throw new SwitchTestError('dirty_initial_state', `Expected plain session, got ${session.activeLoRA}.`);
  progress.step = 'step0_noise_pass1';
  progress.activeLoRA = null;
  summary.noiseCheck32 = {
    repeatable: null,
    pass1Completed: 0,
    pass2Completed: 0,
    promptsChecked: 0,
    pass1MeanWallMs: null,
    meanWallMs: null,
  };
  const baseBefore = [];
  let pass1WallSum = 0;
  for (let i = 0; i < prompts32.length; i++) {
    const r = await ctl.scorePrompt(prompts32[i], {
      label: `step0_pass1_prompt_${i}`, promptIndex: i, countKey: 'step0Pass1',
    });
    baseBefore.push(r);
    pass1WallSum += r.wallMs;
    summary.noiseCheck32.pass1Completed = baseBefore.length;
    summary.noiseCheck32.pass1MeanWallMs = roundMs(pass1WallSum / baseBefore.length);
    await checkpoint();
  }
  await markStepDone('step0_noise_pass1');

  progress.step = 'step0_noise_pass2';
  for (let i = 0; i < prompts32.length; i++) {
    const rep = await ctl.scorePrompt(prompts32[i], {
      label: `step0_pass2_prompt_${i}`, promptIndex: i, countKey: 'step0Pass2',
    });
    summary.noiseCheck32.pass2Completed = i + 1;
    const cmp = compareBitwiseFloat32(baseBefore[i].logits, rep.logits);
    if (!cmp.equal || baseBefore[i].token !== rep.token) {
      summary.noiseCheck32.repeatable = false;
      summary.noiseCheck32.promptsChecked = i + 1;
      summary.noiseCheck32.failedPromptIndex = i;
      throw new SwitchTestError(
        'chip_not_repeatable',
        `Plain model differed on prompt ${i} across two identical pre-adapter runs; chip is not bit-repeatable, so switching is not blamed.`,
        { promptIndex: i, checkedPrompts: i + 1, token1: baseBefore[i].token, token2: rep.token, comparison: cmp }
      );
    }
    summary.noiseCheck32.promptsChecked = i + 1;
    await checkpoint();
  }
  const plainProbe = baseBefore[0];
  summary.noiseCheck32.repeatable = true;
  summary.noiseCheck32.meanWallMs = summary.noiseCheck32.pass1MeanWallMs;
  await markStepDone('step0_noise_pass2');

  let prepA = null, prepB = null;
  try {
    checkDeviceLost?.();
    progress.step = 'prepare_adapters';
    const tPrep0 = performance.now();
    prepA = await session.prepareLoRA(adapterA.manifest, { ...adapterA.loadOptions, signal });
    checkDeviceLost?.();
    prepB = await session.prepareLoRA(adapterB.manifest, { ...adapterB.loadOptions, signal });
    checkDeviceLost?.();
    if ((adapterA.executionIdentity && prepA.identity.digest !== adapterA.executionIdentity)
      || (adapterB.executionIdentity && prepB.identity.digest !== adapterB.executionIdentity)
      || prepA.identity.digest === prepB.identity.digest) {
      throw new SwitchTestError('adapters_invalid', 'Prepared adapter digests failed verification.');
    }
    progress.adaptersPrepared = true;
    summary.preparedAdapters = { prepareMs: roundMs(performance.now() - tPrep0), A: { name: prepA.name, digest: prepA.identity.digest }, B: { name: prepB.name, digest: prepB.identity.digest } };
    await markStepDone('prepare_adapters');

    // Capture independent reference scores for A and B from clean plain state (plain -> A -> plain -> B -> plain)
    // so reference B never follows A directly.
    progress.step = 'capture_refs';
    await ctl.switchToPrepared(prepA, 'reference A');
    const refA = await ctl.scorePrompt(probe, { label: 'ref_A_probe', promptIndex: 0, countKey: 'adapterRefs' });
    await checkpoint();
    if (compareBitwiseFloat32(refA.logits, plainProbe.logits).equal) throw new SwitchTestError('adapter_no_effect', 'Adapter A matched plain base on probe.');
    await ctl.switchToPrepared(null, 'unload A before reference B');
    await ctl.switchToPrepared(prepB, 'reference B');
    const refB = await ctl.scorePrompt(probe, { label: 'ref_B_probe', promptIndex: 0, countKey: 'adapterRefs' });
    await checkpoint();
    if (compareBitwiseFloat32(refB.logits, plainProbe.logits).equal || compareBitwiseFloat32(refB.logits, refA.logits).equal) {
      throw new SwitchTestError('adapter_no_effect', 'Adapter B did not differ from both plain base and adapter A on probe.');
    }
    await ctl.switchToPrepared(null, 'pre-timed unload');
    summary.memorySamples.push({ atSwitch: 0, gpu: inspectGpuMemory(), process: sampleProcessMemory() });
    await markStepDone('capture_refs');

    // 40 timed switches covering all six directed transitions (cycle: A, plain, B, A, B, plain; starts from plain, 40th is A):
    // record switchOnlyMs (<1,000 ms fixed limit) AND switchToFirstScoresMs.
    progress.step = 'timed_switches';
    const switchCycle = [
      { key: 'A', target: prepA, name: prepA.name, ref: refA },
      { key: 'plain', target: null, name: null, ref: plainProbe },
      { key: 'B', target: prepB, name: prepB.name, ref: refB },
      { key: 'A', target: prepA, name: prepA.name, ref: refA },
      { key: 'B', target: prepB, name: prepB.name, ref: refB },
      { key: 'plain', target: null, name: null, ref: plainProbe },
    ];
    let currentKey = 'plain';
    const switchRecords = [];
    summary.switches = summarizeSwitches(switchRecords, true);
    for (let i = 0; i < SWITCH_COUNT; i++) {
      signal?.throwIfAborted();
      const stepSpec = switchCycle[i % switchCycle.length];
      const { target, name: expectedName, ref: expectedRef, key: toKey } = stepSpec;
      const transition = `${currentKey} -> ${toKey}`;

      const tSpan0 = performance.now();
      const switchOnlyMs = await ctl.switchToPrepared(target, `timed switch ${i + 1} (${transition})`);
      if (switchOnlyMs >= SWITCH_LIMIT_MS) {
        throw new SwitchTestError('switch_limit_exceeded', `Switch ${i + 1} (${transition}) took ${roundMs(switchOnlyMs)} ms >= ${SWITCH_LIMIT_MS} ms.`);
      }
      const obs = await ctl.scorePrompt(probe, {
        label: `timed_switch_${i + 1}_probe`, promptIndex: 0, countKey: 'timedSwitches',
      });
      const switchToFirstScoresMs = performance.now() - tSpan0;
      const cmp = compareBitwiseFloat32(obs.logits, expectedRef.logits);
      if (!cmp.equal || obs.token !== expectedRef.token) {
        summary.switches = summarizeSwitches(switchRecords, false);
        await failScoresDiffer(
          `switch ${i + 1} (${transition}, ${expectedName ?? 'plain'})`, obs, expectedRef,
          () => ctl.scorePrompt(probe, { label: `repeat_timed_switch_${i + 1}`, promptIndex: 0, countKey: 'repeatChecks' }),
          { switchIndex: i + 1, transition, target: expectedName ?? 'plain' }
        );
      }
      switchRecords.push({
        index: i + 1, transition, target: expectedName ?? 'plain',
        switchOnlyMs: roundMs(switchOnlyMs), switchToFirstScoresMs: roundMs(switchToFirstScoresMs),
        scoreWallMs: roundMs(obs.wallMs), gpuSubmits: obs.gpuSubmits,
        prefillRecordOps: obs.prefillRecordOps, prefillRecordPasses: obs.prefillRecordPasses,
        token: obs.token, exactBitMatch: true,
      });
      currentKey = toKey;
      summary.switches = summarizeSwitches(switchRecords, true);
      if ((i + 1) % MEMORY_SAMPLE_EVERY === 0) summary.memorySamples.push({ atSwitch: i + 1, gpu: inspectGpuMemory(), process: sampleProcessMemory() });
      // Checkpoint strictly outside switchOnlyMs and switchToFirstScoresMs timing brackets.
      await checkpoint();
    }
    await markStepDone('timed_switches');

    // Adapter out -> 32 distinct prompts match pre-adapter plain baseline bit-for-bit.
    progress.step = 'base_parity_32';
    summary.baseParity32 = { count: 0, targetCount: prompts32.length, allExactBitMatch: null };
    await ctl.switchToPrepared(null, 'post-timed unload');
    for (let i = 0; i < prompts32.length; i++) {
      signal?.throwIfAborted();
      const after = await ctl.scorePrompt(prompts32[i], {
        label: `base_parity_prompt_${i}`, promptIndex: i, countKey: 'baseParity32',
      });
      const cmp = compareBitwiseFloat32(after.logits, baseBefore[i].logits);
      if (!cmp.equal || after.token !== baseBefore[i].token) {
        summary.baseParity32.allExactBitMatch = false;
        summary.baseParity32.failedPromptIndex = i;
        await failScoresDiffer(
          `plain parity prompt ${i}`, after, baseBefore[i],
          () => ctl.scorePrompt(prompts32[i], { label: `repeat_base_parity_prompt_${i}`, promptIndex: i, countKey: 'repeatChecks' }),
          { promptIndex: i }
        );
      }
      summary.baseParity32.count = i + 1;
      await checkpoint();
    }
    summary.baseParity32.allExactBitMatch = true;
    await markStepDone('base_parity_32');

    // Saved conversation (GenerationContext): verify cached before switching, reused ONLY under A->A, refused under B and plain.
    progress.step = 'generation_context';
    summary.generationContextCheck = {
      coldBDiffersFromPlain: null,
      cachedUnderA: null,
      reusedUnderA: null,
      refusedLiveActivate: null,
      AtoB: null,
      AtoPlain: null,
      postUnloadPlainNoContext: null,
    };
    const runColdCtx = async (target, messages, label) => {
      await ctl.switchToPrepared(target, `cold-ref-${label}`);
      const fresh = session.createGenerationContext({ maxBytes: CONTEXT_MAX_BYTES });
      try {
        const res = await ctl.scorePrompt(messages, {
          generationContext: fresh, label: `ctx_cold_ref_${label}`, countKey: 'generationContextCalls',
        });
        const stats = assertContextCached(fresh, `cold-ref-${label}`);
        await checkpoint();
        return { ...res, cachedTokens: stats.cachedTokens };
      } finally { fresh.close(); }
    };
    const coldPlainCtx = await runColdCtx(null, ctxTurn2, 'plain');
    await ctl.switchToPrepared(null, 'cold-plain-raw');
    const coldPlainRaw = await ctl.scorePrompt(ctxTurn2, { label: 'ctx_cold_plain_raw', countKey: 'generationContextCalls' });
    await checkpoint();
    const coldBCtx = await runColdCtx(prepB, ctxTurn2, 'B');
    const coldBVsPlain = compareBitwiseFloat32(coldBCtx.logits, coldPlainCtx.logits);
    if (coldBVsPlain.equal) {
      summary.generationContextCheck.coldBDiffersFromPlain = false;
      throw new SwitchTestError('adapter_no_effect', 'Adapter B reference scores on saved-conversation Turn 2 matched plain base.', { comparison: coldBVsPlain });
    }
    summary.generationContextCheck.coldBDiffersFromPlain = true;

    // Positive control (the ONE place prefix reuse is expected): A -> A saves Turn 1 and reuses it on Turn 2.
    await ctl.switchToPrepared(prepA, 'positive-control-A');
    const sameCtx = session.createGenerationContext({ maxBytes: CONTEXT_MAX_BYTES });
    let reusedUnderA = 0, cachedUnderA = 0;
    try {
      await ctl.scorePrompt(ctxTurn1, { generationContext: sameCtx, label: 'ctx_same_A_turn1', countKey: 'generationContextCalls' });
      cachedUnderA = assertContextCached(sameCtx, 'positive-control-turn1').cachedTokens;
      summary.generationContextCheck.cachedUnderA = cachedUnderA;
      await checkpoint();
      reusedUnderA = (await ctl.scorePrompt(ctxTurn2, {
        generationContext: sameCtx, expectReuse: true, label: 'ctx_same_A_turn2', countKey: 'generationContextCalls',
      })).reusedPrefixTokens;
      summary.generationContextCheck.reusedUnderA = reusedUnderA;
      await checkpoint();
      if (!(reusedUnderA > 0)) throw new SwitchTestError('same_adapter_context_missed', 'Saved conversation from A was not reused under A.', { cachedUnderA, reusedUnderA });
    } finally { sameCtx.close(); }

    // Switching while tokens remain live must be refused before reset (and must leave activeLoRA unchanged).
    await ctl.switchToPrepared(prepA, 'live-activate-check-A');
    await ctl.scorePrompt(ctxTurn1, { label: 'ctx_live_activate_turn1', countKey: 'generationContextCalls' });
    let refusedLiveActivate = false;
    try { await session.activatePreparedLoRA(prepB); }
    catch (err) { if (/Reset generation state/.test(String(err?.message || err))) refusedLiveActivate = true; else throw err; }
    summary.generationContextCheck.refusedLiveActivate = refusedLiveActivate;
    await checkpoint();
    if (!refusedLiveActivate) throw new SwitchTestError('stale_context_reused', 'activatePreparedLoRA did not refuse live un-reset session.');
    if (session.activeLoRA !== prepA.name) {
      throw new SwitchTestError('switch_state_mismatch', `Refused live activatePreparedLoRA altered activeLoRA: expected ${prepA.name}, got ${session.activeLoRA}.`, { expected: prepA.name, actual: session.activeLoRA });
    }

    // Cross-adapter refusal (A -> B) and adapter-to-plain refusal (A -> plain).
    const checkStaleRefused = async (target, coldRef, label) => {
      await ctl.switchToPrepared(prepA, `stale-check-A-before-${label}`);
      const ctx = session.createGenerationContext({ maxBytes: CONTEXT_MAX_BYTES });
      try {
        await ctl.scorePrompt(ctxTurn1, { generationContext: ctx, label: `ctx_A_to_${label}_turn1`, countKey: 'generationContextCalls' });
        const savedBeforeSwitch = assertContextCached(ctx, `before-switch-to-${label}`);
        await checkpoint();
        await ctl.switchToPrepared(target, `stale-check-A-to-${label}`);
        const res = await ctl.scorePrompt(ctxTurn2, {
          generationContext: ctx,
          unexpectedReuseStatus: 'stale_context_reused',
          unexpectedReuseDetail: { label, savedBeforeSwitch },
          label: `ctx_A_to_${label}_turn2`,
          countKey: 'generationContextCalls',
        });
        const afterStats = assertContextCached(ctx, `after-refusal-${label}`);
        if (afterStats.cachedTokens !== coldRef.cachedTokens) {
          throw new SwitchTestError('context_split_mismatch', `Turn 2 under ${label} cached ${afterStats.cachedTokens} tokens vs cold ref ${coldRef.cachedTokens}.`, { label, afterStats, coldCachedTokens: coldRef.cachedTokens });
        }
        const cmp = compareBitwiseFloat32(res.logits, coldRef.logits);
        if (!cmp.equal || res.token !== coldRef.token) {
          await failScoresDiffer(`saved context A -> ${label} (reusedPrefixTokens=0)`, res, coldRef, async () => {
            const repCtx = session.createGenerationContext({ maxBytes: CONTEXT_MAX_BYTES });
            try {
              return await ctl.scorePrompt(ctxTurn2, {
                generationContext: repCtx, label: `repeat_cold_ctx_A_to_${label}`, countKey: 'repeatChecks',
              });
            } finally { repCtx.close(); }
          }, { repeatKind: 'cold_repeat', label, savedBeforeSwitch });
        }
        await checkpoint();
        return { savedTokensBeforeSwitch: savedBeforeSwitch.cachedTokens, reusedPrefixTokens: res.reusedPrefixTokens, coldRefCachedTokens: coldRef.cachedTokens };
      } finally { ctx.close(); }
    };
    summary.generationContextCheck.AtoB = await checkStaleRefused(prepB, coldBCtx, 'B');
    summary.generationContextCheck.AtoPlain = await checkStaleRefused(null, coldPlainCtx, 'plain');

    // End-result check after unload+reset without GenerationContext (note: real Doppler also clears working KV on generation start).
    await ctl.switchToPrepared(prepA, 'post-unload-setup-A');
    await ctl.scorePrompt(ctxTurn1, { label: 'ctx_post_unload_setup_turn1', countKey: 'generationContextCalls' });
    await checkpoint();
    await ctl.switchToPrepared(null, 'post-unload-to-plain');
    const resRawPlain = await ctl.scorePrompt(ctxTurn2, {
      resetBefore: false, unexpectedReuseStatus: 'stale_context_reused',
      label: 'ctx_post_unload_plain_turn2', countKey: 'generationContextCalls',
    });
    const cmpRawPlain = compareBitwiseFloat32(resRawPlain.logits, coldPlainRaw.logits);
    if (!cmpRawPlain.equal || resRawPlain.token !== coldPlainRaw.token) {
      await failScoresDiffer(
        'post-unload non-context plain turn (reusedPrefixTokens=0)', resRawPlain, coldPlainRaw,
        () => ctl.scorePrompt(ctxTurn2, { label: 'repeat_cold_post_unload_plain', countKey: 'repeatChecks' }),
        { repeatKind: 'cold_repeat' }
      );
    }
    summary.generationContextCheck.postUnloadPlainNoContext = { reusedPrefixTokens: resRawPlain.reusedPrefixTokens, exactColdParity: true };
    await markStepDone('generation_context');

    // Incompatible adapter refused -> old adapter A stays active with exact scores.
    progress.step = 'bad_adapter_rollback';
    summary.badAdapterRollback = { rejected: null, rejectionMessage: null, activeAfter: null, exactScoreMatch: null };
    await ctl.switchToPrepared(prepA, 'pre-bad-adapter-A');
    const beforeBad = await ctl.scorePrompt(probe, { label: 'bad_adapter_before_probe', promptIndex: 0, countKey: 'badAdapterCalls' });
    await checkpoint();
    if (!compareBitwiseFloat32(beforeBad.logits, refA.logits).equal || beforeBad.token !== refA.token) {
      await failScoresDiffer(
        'pre-bad-adapter probe on A', beforeBad, refA,
        () => ctl.scorePrompt(probe, { label: 'repeat_pre_bad_adapter_probe', promptIndex: 0, countKey: 'repeatChecks' })
      );
    }
    let rejectionMessage = '';
    try { await ctl.switchToManifest(badManifest, {}, 'incompatible bad adapter'); } catch (err) {
      if (err instanceof SwitchTestError) throw err;
      rejectionMessage = String(err?.message || err);
    }
    progress.inFlightSwitch = null;
    progress.activeLoRA = session.activeLoRA ?? null;
    summary.badAdapterRollback.rejectionMessage = rejectionMessage || null;
    summary.badAdapterRollback.activeAfter = session.activeLoRA ?? null;
    if (!/no compatible weight/.test(rejectionMessage)) {
      summary.badAdapterRollback.rejected = false;
      throw new SwitchTestError('bad_adapter_not_rolled_back', `Expected incompatible-weight rejection, got: ${rejectionMessage || 'accepted'}.`);
    }
    summary.badAdapterRollback.rejected = true;
    if (session.activeLoRA !== prepA.name) {
      throw new SwitchTestError('bad_adapter_not_rolled_back', `Old adapter lost after failed switch: activeLoRA=${session.activeLoRA}.`, { rejectionMessage, activeAfter: session.activeLoRA });
    }
    const afterBad = await ctl.scorePrompt(probe, { label: 'bad_adapter_after_probe', promptIndex: 0, countKey: 'badAdapterCalls' });
    const cmpBad = compareBitwiseFloat32(afterBad.logits, refA.logits);
    if (!cmpBad.equal || afterBad.token !== refA.token) {
      summary.badAdapterRollback.exactScoreMatch = false;
      await failScoresDiffer(
        'post-rejected-bad-adapter probe on A', afterBad, refA,
        () => ctl.scorePrompt(probe, { label: 'repeat_post_bad_adapter_probe', promptIndex: 0, countKey: 'repeatChecks' }),
        { rejectionMessage, activeAfter: session.activeLoRA }
      );
    }
    summary.badAdapterRollback.exactScoreMatch = true;
    await markStepDone('bad_adapter_rollback');

    summary.totalScoreCalls = ctl.scoreCalls;
    summary.complete = true;
    progress.step = 'completed';
    progress.inFlightCall = null;
    progress.inFlightSwitch = null;
    return { passed: true, status: 'passed', summary, progress };
  } finally {
    prepA?.release();
    prepB?.release();
  }
}

/** Real Jupiter Inkling loader using ONLY Reploid's installed dopplerx and direct device.queue.onSubmittedWorkDone(). */
async function openRealInklingEnvironment({ reploidDir, dopplerRoot, modelDir, validatedAdapters, baseModel, ctl, deviceLossTracker }) {
  const { memoryGuard, verifyWeights } = await imp(reploidDir, 'scripts/inkling-browser-ttft.js');
  const { createNativeGpuHost, withGpuMemoryCheck } = await imp(reploidDir, 'server/native-gpu-host.js');
  const pin = JSON.parse(await fs.readFile(path.join(reploidDir, 'shared/config/doppler-package.json'), 'utf8'));
  const doppler = await imp(dopplerRoot, 'src/index.js');
  if (doppler.DOPPLER_VERSION !== pin.version) throw new SwitchTestError('config_error', `Installed dopplerx ${doppler.DOPPLER_VERSION} != pinned ${pin.version}.`);
  const memory = await imp(dopplerRoot, 'src/partitions.js');
  const tooling = await imp(dopplerRoot, 'src/tooling/node-file-fetch.js');

  await memoryGuard(true);
  const verifiedFiles = await verifyWeights(modelDir, baseModel);
  ctl.signal.throwIfAborted();
  const manifestText = await fs.readFile(path.join(modelDir, 'manifest.json'), 'utf8');
  if (`sha256:${sha256Hex(manifestText)}` !== BASE_MODEL_IDENTITY) throw new SwitchTestError('config_error', 'Model manifest.json digest mismatch.');

  const loadOptions = structuredClone(baseModel.loadOptions);
  loadOptions.runtimeConfig.inference.kvcache.maxSeqLen = SCORE_MAX_SEQ_LEN;
  loadOptions.runtimeConfig.inference.session.kvcache.maxSeqLen = SCORE_MAX_SEQ_LEN;
  // v5: run every prompt in small individual submissions; Doppler merges this key-by-key with the
  // manifest's other seven decodeLoop fields in decode-session-config.js:89-92 (mergeRuntimeValues).
  loadOptions.runtimeConfig.inference.session.decodeLoop = {
    ...(loadOptions.runtimeConfig.inference.session.decodeLoop || {}),
    disableCommandBatching: true,
  };
  loadOptions.runtimeConfig.inference.chatTemplate = { enabled: true, type: 'inkling2', thinking: false };

  const origFetch = globalThis.fetch;
  globalThis.fetch = (url, opts) => {
    const href = String(url?.url ?? url);
    if (/^https?:/i.test(href)) throw new SwitchTestError('network_blocked', `Blocked network fetch: ${href}`);
    return origFetch(url, opts);
  };
  const monitor = setInterval(() => { void memoryGuard(false).catch(err => ctl.abort(err)); }, 2000);
  monitor.unref?.();

  const reploidReq = createRequire(path.join(reploidDir, 'package.json'));
  const gpu = createNativeGpuHost(() => import(pathToFileURL(reploidReq.resolve('webgpu')).href));
  let session = null, access = null, device = null;
  const openStart = performance.now();
  try {
    tooling.installNodeFileFetchShim();
    access = await gpu.open({ model: baseModel, mode: 'whole-model', manifestBytes: Buffer.from(manifestText) });
    deviceLossTracker?.installOnNavigatorGpu?.();
    await memory.configureDeviceMemoryBudget({ maxBytes: loadOptions.runtimeConfig.shared.bufferPool.budget.maxTotalBytes });
    ctl.signal.throwIfAborted();
    await withGpuMemoryCheck(access, async () => {
      session = await doppler.dr.open(
        { manifest: JSON.parse(manifestText), manifestText, manifestHash: BASE_MODEL_IDENTITY.slice(7), baseUrl: pathToFileURL(path.resolve(modelDir) + path.sep).href },
        { ...loadOptions, signal: ctl.signal }
      );
    });
    ctl.signal.throwIfAborted();
    device = await access.getDevice();
    deviceLossTracker?.observeDevice?.(device);
    const geom = session?.advanced?.getGenerationGeometry?.();
    const vendor = session?.deviceInfo?.vendor?.toLowerCase() ?? '', desc = session?.deviceInfo?.description ?? '';
    if (session?.schema !== 'doppler.scoped-session/v1' || !session.loaded || session.closed
      || session.modelId !== BASE_MODEL_ID || session.manifestHash.replace(/^sha256:/, '') !== BASE_MODEL_IDENTITY.slice(7)
      || !session.supports('lora') || !session.supports('generationContext') || session.activeLoRA !== null
      || geom?.vocabSize !== BASE_VOCAB_SIZE || typeof device?.queue?.onSubmittedWorkDone !== 'function'
      || !['amd', 'apple'].includes(vendor) || /swiftshader|llvmpipe/i.test(desc)) {
      throw new SwitchTestError('open_failed', 'Opened session failed Inkling identity, vocabSize (200058), queue, capability, or physical GPU checks.');
    }
  } catch (openErr) {
    clearInterval(monitor);
    deviceLossTracker?.markClosing?.();
    const cleanupErrors = [];
    if (session) { try { await session.close(); } catch (e) { cleanupErrors.push(`session.close: ${e?.message || e}`); } }
    try { await gpu.close(); } catch (e) { cleanupErrors.push(`gpu.close: ${e?.message || e}`); }
    globalThis.fetch = origFetch;
    if (cleanupErrors.length > 0) {
      throw new SwitchTestError(
        openErr instanceof SwitchTestError ? openErr.status : 'open_failed',
        `${openErr?.message || openErr}; cleanup also failed: ${cleanupErrors.join('; ')}`,
        { openError: String(openErr?.message || openErr), cleanupErrors }
      );
    }
    throw openErr;
  }

  return {
    session, device, adapterA: validatedAdapters[0], adapterB: validatedAdapters[1],
    dopplerInfo: { version: doppler.DOPPLER_VERSION, source: 'installed-dopplerx', integrity: pin.integrity },
    badManifest: {
      id: 'inkling-incompatible-target-probe', name: 'inkling-incompatible-target-probe', baseModel: BASE_MODEL_ID,
      rank: 1, alpha: 1, targetModules: ['up_proj'],
      tensors: [
        { name: 'layers.0.up_proj.lora_a', shape: [4, 1], dtype: 'f32', data: [1, 0, 0, 0] },
        { name: 'layers.0.up_proj.lora_b', shape: [1, 4], dtype: 'f32', data: [1, 0, 0, 0] },
      ],
    },
    openWallMs: roundMs(performance.now() - openStart), verifiedFiles, hardware: session.deviceInfo,
    inspectGpuMemory: () => {
      const s = memory.inspectDeviceMemory();
      return s ? { maxBytes: s.maxBytes, liveBytes: s.liveBytes, peakBytes: s.peakBytes, allocations: s.allocations, rejected: s.rejected, categories: s.categories } : null;
    },
    // Wait directly on device.queue.onSubmittedWorkDone() so queue errors stop the run (never access.settle()).
    settleGpu: async () => {
      await device.queue.onSubmittedWorkDone();
      ctl.signal.throwIfAborted();
    },
    checkGpuOom: () => { const oom = access.outOfMemory(); if (oom.count > 0) throw new SwitchTestError('gpu_oom', `GPU OOM: ${oom.message}`, oom); },
    close: async () => {
      clearInterval(monitor);
      const errors = [];
      try { await session.close(); } catch (e) { errors.push(e); }
      try { await gpu.close(); } catch (e) { errors.push(e); }
      globalThis.fetch = origFetch;
      if (errors.length === 1) throw errors[0];
      if (errors.length > 1) throw new AggregateError(errors, `Close failed: ${errors.map(e => e?.message || e).join('; ')}`);
    },
  };
}

export async function runSwitchingTest({
  mode = 'dry-run', outDir, reploidDir = process.env.REPLOID_DIR || '', dopplerDir = process.env.DOPPLER_DIR || '',
  modelDir = '', adapterDirs = null, fault = process.env.SWITCH_PLANTED_FAULT || '',
  timeoutMs = DEFAULT_TIMEOUT_MS, stepDelayMs = 0, closeDelayMs = 0, dryRunHooks = null,
}) {
  if (!['dry-run', 'real'].includes(mode)) throw new SwitchTestError('config_error', `Invalid mode: ${mode}`);
  if (!ALLOWED_FAULTS.has(fault)) throw new SwitchTestError('config_error', `Unknown fault: ${fault}`);
  if (mode === 'real' && fault) throw new SwitchTestError('config_error', 'Fault injection is dry-run only.');
  if (mode === 'real' && dryRunHooks) throw new SwitchTestError('config_error', 'dryRunHooks are dry-run only.');
  if (!outDir) throw new SwitchTestError('config_error', '--out <NEW_DIR> is required.');
  if (!Number.isSafeInteger(timeoutMs) || timeoutMs <= 0 || timeoutMs > DEFAULT_TIMEOUT_MS) throw new SwitchTestError('config_error', `timeoutMs must be an integer in [1, ${DEFAULT_TIMEOUT_MS}].`);

  const resolvedOut = path.resolve(outDir);
  if (fsSync.existsSync(resolvedOut)) throw new SwitchTestError('output_exists', `Output folder exists (no overwrite, no retry): ${resolvedOut}`);
  const resolvedReploid = mode === 'real'
    ? resolveCheckout('REPLOID_DIR', reploidDir, 'shared/config/chat-models.json')
    : (reploidDir && fsSync.existsSync(path.join(reploidDir, 'shared/config/chat-models.json')) ? path.resolve(reploidDir) : '');
  const { root: dopplerRoot, source: dopplerSource } = resolveDopplerRoot({ mode, reploidDir: resolvedReploid, dopplerDir });

  // Verify pinned .sha256 file lists before creating --out or opening anything.
  const dopplerxList = await verifySha256List({
    listFile: DOPPLERX_FILES_LIST_FILE,
    expectedListSha256: DOPPLERX_FILES_LIST_SHA256,
    rootDir: dopplerRoot,
    requireAllMatch: mode === 'real',
  });
  const reploidList = await verifySha256List({
    listFile: REPLOID_FILES_LIST_FILE,
    expectedListSha256: REPLOID_FILES_LIST_SHA256,
    rootDir: resolvedReploid || null,
    requireAllMatch: mode === 'real',
  });

  let validatedReal = null;
  if (mode === 'real') {
    if (!modelDir) throw new SwitchTestError('config_error', '--model-directory is required for --real.');
    validatedReal = await validatePinnedInklingInputs({ reploidDir: resolvedReploid, dopplerRoot, adapterDirs });
  }

  await fs.mkdir(resolvedOut, { mode: 0o700 });
  const t0 = performance.now();
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(new SwitchTestError('timeout', `Hard time limit reached (${timeoutMs} ms).`)), timeoutMs);
  timer.unref?.();

  const deviceLossTracker = createDeviceLossTracker(t0);
  const progress = createInitialProgress();
  const summary = createInitialSummary();
  let env = null;
  let submitCounter = null;
  const report = {
    schema: SCHEMA, mode, host: os.hostname(), startedAt: new Date().toISOString(), checkpointedAt: null, checkpointsWritten: 0,
    timeoutMs, switchLimitMs: SWITCH_LIMIT_MS, fault: fault || null,
    executionMode: { requestedDisableCommandBatching: true, scopeNote: 'Tests switching in one session with disableCommandBatching=true throughout (plain, A, and B); leaves open whether short prompts are safe with Reploid\'s own setting.' },
    executionPlan: null,
    fileHashLists: { dopplerx: dopplerxList, reploid: reploidList },
    doppler: { source: dopplerSource, version: null, matchesPinnedPackageList: dopplerxList.allMatched },
    baseModel: mode === 'real' ? { id: BASE_MODEL_ID, identity: BASE_MODEL_IDENTITY, vocabSize: BASE_VOCAB_SIZE } : { id: 'tiny-switch-dryrun-v1', vocabSize: 6 },
    adapters: validatedReal ? validatedReal.adapters.map(a => ({
      label: a.label, id: a.id, sizeBytes: a.sizeBytes, weightsSha256: a.weightsSha256,
      configSha256: a.configSha256, executionIdentity: a.executionIdentity, rank: a.rank, targetModules: a.targetModules,
    })) : null,
    passed: false, status: 'running', error: null, deviceLoss: null, otherDeviceLosses: [], detail: null, progress, summary, wallMs: null,
  };

  const checkpoint = async () => {
    report.wallMs = roundMs(performance.now() - t0);
    report.checkpointedAt = new Date().toISOString();
    report.checkpointsWritten += 1;
    report.otherDeviceLosses = deviceLossTracker.getOtherDeviceLosses();
    await atomicWriteReport(resolvedOut, report);
    if (mode === 'dry-run' && typeof dryRunHooks?.onCheckpoint === 'function') {
      await dryRunHooks.onCheckpoint({ progress, summary, report });
    }
  };

  let caughtRawErrorName = null;
  let caughtRawError = null;
  const checkDeviceLost = () => {
    const lost = deviceLossTracker.getLoss();
    if (lost) {
      throw new SwitchTestError('device_lost', formatDeviceLossError(lost, null, progress), { deviceLoss: lost });
    }
  };
  const UPGRADE_TO_DEVICE_LOST = new Set([
    'passed',
    'error',
    'close_failed',
    'scoring_error',
    'non_finite_logits',
    'missing_stats',
    'open_failed',
  ]);

  try {
    progress.step = 'open_model';
    await checkpoint();
    if (mode === 'real') {
      env = await openRealInklingEnvironment({
        reploidDir: resolvedReploid, dopplerRoot, modelDir, validatedAdapters: validatedReal.adapters,
        baseModel: validatedReal.baseModel, ctl, deviceLossTracker,
      });
      report.doppler = { ...env.dopplerInfo, matchesPinnedPackageList: dopplerxList.allMatched };
      report.hardware = env.hardware;
      report.openWallMs = env.openWallMs;
      report.verifiedBaseFiles = env.verifiedFiles;
    } else {
      const { DOPPLER_VERSION } = await imp(dopplerRoot, 'src/version.js');
      report.doppler = { source: dopplerSource, version: DOPPLER_VERSION, matchesPinnedPackageList: dopplerxList.allMatched };
      deviceLossTracker.installOnNavigatorGpu();
      if (typeof dryRunHooks?.onOpen === 'function') {
        await dryRunHooks.onOpen({ dopplerRoot, deviceLossTracker });
      }
      const { createTinyDryRunEnvironment } = await import('./tiny_fixture.mjs');
      env = await createTinyDryRunEnvironment({ dopplerRoot, fault, stepDelayMs, closeDelayMs });
    }
    if (env?.device) {
      deviceLossTracker.setSessionDevice(env.device);
      submitCounter = installQueueSubmitCounter(env.device);
    }
    await Promise.resolve();
    checkDeviceLost();
    progress.completedSteps.push('open_model');
    await checkpoint();

    const res = await runSwitchingProtocol({
      session: env.session, adapterA: env.adapterA, adapterB: env.adapterB, badManifest: env.badManifest,
      inspectGpuMemory: env.inspectGpuMemory, settleGpu: env.settleGpu ?? null, checkGpuOom: env.checkGpuOom ?? null,
      checkDeviceLost,
      getQueueSubmitCounts: submitCounter ? () => submitCounter.getCounts() : null,
      onExecutionPlan: (plan) => { report.executionPlan = plan; },
      checkpoint,
      fault, signal: ctl.signal, progress, summary, runStartMs: t0,
    });
    ctl.signal.throwIfAborted();
    await Promise.resolve();
    checkDeviceLost();
    report.passed = res.passed;
    report.status = res.status;
    report.summary = res.summary;
  } catch (err) {
    const timedOut = ctl.signal.aborted;
    const cause = timedOut ? ctl.signal.reason : err;
    caughtRawErrorName = cause?.name || null;
    caughtRawError = String(cause?.message || cause);
    const preserveOwnStatus = cause instanceof SwitchTestError
      && (cause.status === 'gpu_oom' || cause.status === 'output_invalid');
    const mayBeDeviceLoss = !timedOut && (
      !(cause instanceof SwitchTestError)
      || ['scoring_error', 'non_finite_logits', 'missing_stats', 'open_failed', 'error'].includes(cause.status)
    );
    let lost = deviceLossTracker.getLoss();
    if (!lost && mayBeDeviceLoss) {
      lost = await deviceLossTracker.waitForLoss(50);
    }
    if (!lost && !timedOut && !preserveOwnStatus) {
      lost = deviceLossTracker.recordFromError(cause) || deviceLossTracker.recordFromError(err);
    }
    report.passed = false;
    report.deviceLoss = lost;
    report.otherDeviceLosses = deviceLossTracker.getOtherDeviceLosses();
    if (lost && !timedOut && !preserveOwnStatus) {
      report.status = 'device_lost';
      const rawCause = cause instanceof SwitchTestError && cause.status === 'device_lost' ? null : cause;
      report.error = formatDeviceLossError(lost, rawCause, progress);
      report.detail = {
        deviceLoss: lost,
        ...(rawCause ? { rawErrorName: rawCause?.name || null, rawError: String(rawCause?.message || rawCause) } : {}),
        ...(cause instanceof SwitchTestError && cause.status !== 'device_lost' && cause.detail ? { causeDetail: cause.detail } : {}),
      };
    } else {
      report.status = cause instanceof SwitchTestError ? cause.status : (timedOut ? 'timeout' : 'error');
      report.error = String(cause?.message || cause);
      report.detail = cause instanceof SwitchTestError ? cause.detail : null;
    }
  } finally {
    // Keep the inner timeout clock running THROUGH close(); stop it only after close completes.
    const passedBeforeClose = report.passed === true;
    if (passedBeforeClose) progress.step = 'closing';
    deviceLossTracker.markClosing();
    submitCounter?.restore();
    let closeErr = null;
    try {
      if (env) {
        try { await env.close(); } catch (e) { closeErr = e; }
      }
    } finally {
      clearTimeout(timer);
      deviceLossTracker.restoreNavigatorGpu();
    }
    // Allow any device.lost resolution that landed during cleanup to settle; for bare errors,
    // wait a short bounded window in case device.lost resolves right after a fast close().
    await Promise.resolve();
    if (!deviceLossTracker.getLoss() && report.status === 'error' && !ctl.signal.aborted) {
      await deviceLossTracker.waitForLoss(150);
    }
    const finalLost = deviceLossTracker.getLoss() || (closeErr ? deviceLossTracker.recordFromError(closeErr) : null);
    if (finalLost && !report.deviceLoss) {
      report.deviceLoss = finalLost;
    }
    report.otherDeviceLosses = deviceLossTracker.getOtherDeviceLosses();
    const wallAfterCloseMs = performance.now() - t0;
    if ((ctl.signal.aborted || wallAfterCloseMs >= timeoutMs) && report.passed) {
      report.passed = false;
      report.status = 'timeout';
      report.error = String(ctl.signal.reason?.message || ctl.signal.reason || `Hard time limit reached (${timeoutMs} ms; elapsed ${roundMs(wallAfterCloseMs)} ms including close).`);
    }
    if (closeErr) {
      report.closeError = String(closeErr?.message || closeErr);
    }
    // Reconcile any unexpected device loss (anything other than our own closing "destroyed")
    // against the verdict, even when close() did not throw. Keep gpu_oom and timeout intact
    // with report.deviceLoss recorded beside them.
    if (finalLost && UPGRADE_TO_DEVICE_LOST.has(report.status)) {
      const priorStatus = report.status;
      const priorRawError = priorStatus === 'error' ? (caughtRawError || report.error) : null;
      const priorRawName = priorStatus === 'error' ? caughtRawErrorName : null;
      report.passed = false;
      report.status = 'device_lost';
      report.error = formatDeviceLossError(finalLost, priorRawError || closeErr, progress);
      if (closeErr && !report.error.includes(report.closeError)) {
        report.error = `${report.error}; close also failed: ${report.closeError}`;
      }
      report.detail = {
        deviceLoss: finalLost,
        ...(priorRawError ? { rawErrorName: priorRawName, rawError: priorRawError } : {}),
        ...(closeErr ? { closeError: report.closeError } : {}),
      };
    } else if (closeErr) {
      if (report.passed) {
        report.passed = false;
        report.status = 'close_failed';
        report.error = `Close failed after checks passed: ${report.closeError}`;
      } else {
        report.error = `${report.error}; close also failed: ${report.closeError}`;
      }
    }
    if (passedBeforeClose && report.passed) {
      progress.step = 'completed';
    }
    report.wallMs = roundMs(wallAfterCloseMs);
    report.checkpointedAt = new Date().toISOString();
    report.checkpointsWritten += 1;
    await atomicWriteReport(resolvedOut, report);
  }
  return report;
}

function parsePositiveIntOption(raw, name, max) {
  if (raw === undefined) return null;
  if (typeof raw !== 'string' || !/^[1-9]\d*$/.test(raw)) {
    throw new SwitchTestError('config_error', `Option --${name} must be a positive integer, got ${JSON.stringify(raw)}.`);
  }
  const n = Number(raw);
  if (!Number.isSafeInteger(n) || n <= 0 || n > max) {
    throw new SwitchTestError('config_error', `Option --${name} must be an integer in [1, ${max}], got ${raw}.`);
  }
  return n;
}

async function main() {
  let values;
  try {
    ({ values } = parseArgs({
      options: {
        'check-adapters': { type: 'boolean', default: false },
        'dry-run': { type: 'boolean', default: false },
        real: { type: 'boolean', default: false },
        out: { type: 'string' },
        'model-directory': { type: 'string' },
        'adapter-a': { type: 'string' },
        'adapter-b': { type: 'string' },
        'timeout-ms': { type: 'string' },
        fault: { type: 'string' },
      },
      strict: true,
      allowPositionals: false,
    }));
  } catch (err) {
    throw new SwitchTestError('config_error', `Invalid CLI option: ${err?.message || err}`);
  }
  if (Number(values['check-adapters']) + Number(values['dry-run']) + Number(values.real) !== 1) {
    console.error('usage: node switch_real.mjs (--check-adapters | --dry-run | --real) [--out NEW_DIR] [--model-directory DIR] [--adapter-a DIR --adapter-b DIR] [--timeout-ms N]');
    process.exitCode = 2;
    return;
  }
  const hasA = values['adapter-a'] !== undefined, hasB = values['adapter-b'] !== undefined;
  if (hasA !== hasB) throw new SwitchTestError('config_error', 'Pass both --adapter-a and --adapter-b, or neither.');
  const adapterDirs = hasA ? [values['adapter-a'], values['adapter-b']] : null;

  if (values['check-adapters']) {
    for (const bad of ['fault', 'out', 'model-directory', 'timeout-ms']) {
      if (values[bad] !== undefined) throw new SwitchTestError('config_error', `--${bad} is not valid with --check-adapters.`);
    }
    const reploidDir = resolveCheckout('REPLOID_DIR', '', 'shared/config/chat-models.json');
    const { root: dopplerRoot, source: dopplerSource } = resolveDopplerRoot({ mode: 'dry-run', reploidDir, dopplerDir: process.env.DOPPLER_DIR || '' });
    const dopplerxList = await verifySha256List({ listFile: DOPPLERX_FILES_LIST_FILE, expectedListSha256: DOPPLERX_FILES_LIST_SHA256, rootDir: dopplerRoot, requireAllMatch: false });
    const reploidList = await verifySha256List({ listFile: REPLOID_FILES_LIST_FILE, expectedListSha256: REPLOID_FILES_LIST_SHA256, rootDir: reploidDir, requireAllMatch: false });
    const { DOPPLER_VERSION } = await imp(dopplerRoot, 'src/version.js');
    const { adapters } = await validatePinnedInklingInputs({ reploidDir, dopplerRoot, adapterDirs });
    console.log(JSON.stringify({
      ok: true,
      fileHashLists: { dopplerx: dopplerxList, reploid: reploidList },
      doppler: { source: dopplerSource, version: DOPPLER_VERSION, matchesPinnedPackageList: dopplerxList.allMatched },
      baseModel: { id: BASE_MODEL_ID, identity: BASE_MODEL_IDENTITY, repo: BASE_HF_REPO, revision: BASE_HF_REVISION, vocabSize: BASE_VOCAB_SIZE },
      adapters: adapters.map(a => ({ label: a.label, id: a.id, sizeBytes: a.sizeBytes, weightsSha256: a.weightsSha256, configSha256: a.configSha256, executionIdentity: a.executionIdentity, rank: a.rank, targetModules: a.targetModules })),
    }, null, 2));
    return;
  }

  const parsedTimeout = parsePositiveIntOption(values['timeout-ms'], 'timeout-ms', DEFAULT_TIMEOUT_MS);
  const report = await runSwitchingTest({
    mode: values.real ? 'real' : 'dry-run', outDir: values.out, modelDir: values['model-directory'] || '', adapterDirs,
    fault: values.fault ?? (process.env.SWITCH_PLANTED_FAULT || ''),
    timeoutMs: parsedTimeout ?? DEFAULT_TIMEOUT_MS,
  });
  console.log(JSON.stringify({
    passed: report.passed,
    status: report.status,
    wallMs: report.wallMs,
    completedCalls: report.progress?.completedCalls ?? 0,
    step: report.progress?.step ?? null,
    totalGpuSubmits: report.summary?.gpuSubmissions?.totalSubmits ?? 0,
    outDir: path.resolve(values.out),
    ...(report.error ? { error: report.error } : {}),
  }, null, 2));
  if (!report.passed) process.exitCode = report.status === 'chip_not_repeatable' ? 2 : 1;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(err => {
    console.error(JSON.stringify({ passed: false, status: err?.status || 'error', error: String(err?.message || err) }, null, 2));
    process.exitCode = err?.status === 'chip_not_repeatable' ? 2 : 1;
  });
}
