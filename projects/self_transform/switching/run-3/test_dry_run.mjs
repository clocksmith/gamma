/**
 * Dry-run verification suite for switch_real.mjs v7 (no real Inkling model, no GPU, no lease).
 *
 * Covers all v3 + v4 + v5 + v6 checks plus every v7 requirement:
 *   1. Pinned on-disk Inkling adapters + both .sha256 lists (--check-adapters) +
 *      real Doppler decodeLoop merge check against Inkling's pinned manifest.
 *   2. Clean end-to-end --dry-run: 152 calls, independent B reference (plain -> B),
 *      all six directed switch transitions covered in the 40 timed switches (40th is A),
 *      pre-call executionPlan verification, per-call wallMs/prefillRecordOps/prefillRecordPasses/gpuSubmits,
 *      step-by-step checkpoints, teardown device.lost(reason="destroyed") ignored.
 *   3. All 10 v3 built-in mistakes + partial progress/results preserved.
 *   4. v5/v6 batching, switch-direction, activeLoRA, submission-evidence & device-loss checks.
 *   5. Incremental report.json persistence under real SIGKILL.
 *   6. Noise (exit 2), missing stats, failed close, slow close past timeoutMs, strict CLI rejection.
 *   7. v7 per-device loss tracking (with Doppler's real detectUnifiedMemory() + made-up navigator.gpu),
 *      session pre-close reason="destroyed", and DOPPLER_GENERATION_OUTPUT_INVALID -> output_invalid at call 17.
 */
import assert from 'node:assert/strict';
import { execFile, spawn } from 'node:child_process';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { promisify } from 'node:util';
import {
  BASE_MODEL_ID,
  BASE_MODEL_IDENTITY,
  BASE_VOCAB_SIZE,
  DEFAULT_REAL_ADAPTERS,
  DOPPLERX_FILES_LIST_SHA256,
  EXPECTED_CLEAN_CALLS,
  REPLOID_FILES_LIST_SHA256,
  SCHEMA,
  SCORE_MAX_SEQ_LEN,
  SWITCH_LIMIT_MS,
  createSerializedSwitchController,
  resolveDopplerRoot,
  runSwitchingTest,
  validatePinnedInklingInputs,
} from './switch_real.mjs';

const execFileAsync = promisify(execFile);
const HERE = path.dirname(fileURLToPath(import.meta.url));
const SCRIPT = path.join(HERE, 'switch_real.mjs');
const DOPPLER_DIR = process.env.DOPPLER_DIR;
const REPLOID_DIR = process.env.REPLOID_DIR;
assert.ok(DOPPLER_DIR && REPLOID_DIR, 'Set DOPPLER_DIR and REPLOID_DIR to local folders.');

async function withTempDir(fn) {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'switch-real-v7-dryrun-'));
  try { return await fn(dir); } finally { await fs.rm(dir, { recursive: true, force: true }); }
}

async function withFakeNavigatorGpu({ deferDestroy = false } = {}, fn) {
  const origDesc = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
  const createdDevices = [];
  const gpu = {
    async requestAdapter() {
      return {
        info: {
          vendor: 'amd',
          architecture: 'rdna-3',
          device: 'radeon-8060s-graphics-radv-strix-halo-',
          description: 'radv: Mesa 26.0.3-1ubuntu1',
        },
        limits: {
          maxBufferSize: 4 * 1024 * 1024 * 1024,
          maxStorageBufferBindingSize: 4 * 1024 * 1024 * 1024,
        },
        async requestDevice() {
          let resolveLost;
          let lostResolved = false;
          const lost = new Promise((resolve) => { resolveLost = resolve; });
          const triggerLost = (reason = 'destroyed', message = 'device was destroyed') => {
            if (lostResolved) return;
            lostResolved = true;
            resolveLost({ reason, message });
          };
          const device = {
            limits: {
              maxBufferSize: 4 * 1024 * 1024 * 1024,
              maxStorageBufferBindingSize: 4 * 1024 * 1024 * 1024,
            },
            lost,
            destroyCalled: false,
            destroy() {
              device.destroyCalled = true;
              if (!deferDestroy) triggerLost('destroyed', 'device was destroyed');
            },
            triggerLost,
          };
          createdDevices.push(device);
          return device;
        },
      };
    },
  };
  Object.defineProperty(globalThis, 'navigator', {
    configurable: true,
    value: { gpu, platform: 'Linux', userAgent: 'node-test' },
  });
  try {
    return await fn({ gpu, createdDevices });
  } finally {
    if (origDesc) Object.defineProperty(globalThis, 'navigator', origDesc);
    else delete globalThis.navigator;
  }
}

function parseTrailingJson(text) {
  const idx = text.lastIndexOf('\n{');
  return JSON.parse(idx >= 0 ? text.slice(idx + 1) : text.trim());
}

function sumCounts(counts) {
  return Object.values(counts).reduce((a, b) => a + b, 0);
}

test('1. Pinned adapters, hash lists, and real Doppler decodeLoop field-by-field merge against Inkling manifest', async () => {
  const { stdout } = await execFileAsync(process.execPath, [SCRIPT, '--check-adapters'], {
    env: { ...process.env, DOPPLER_DIR, REPLOID_DIR },
  });
  const parsed = JSON.parse(stdout);
  assert.equal(parsed.ok, true);
  assert.equal(parsed.baseModel.vocabSize, BASE_VOCAB_SIZE);
  assert.equal(parsed.fileHashLists.dopplerx.listSha256, `sha256:${DOPPLERX_FILES_LIST_SHA256}`);
  assert.equal(parsed.fileHashLists.dopplerx.totalFiles, 2141);
  assert.equal(parsed.fileHashLists.reploid.listSha256, `sha256:${REPLOID_FILES_LIST_SHA256}`);
  assert.equal(parsed.fileHashLists.reploid.totalFiles, 11);
  assert.equal(parsed.fileHashLists.reploid.missingCount, 0);
  assert.equal(parsed.adapters.length, 2);
  for (let i = 0; i < 2; i++) {
    assert.equal(parsed.adapters[i].id, DEFAULT_REAL_ADAPTERS[i].id);
    assert.equal(parsed.adapters[i].sizeBytes, DEFAULT_REAL_ADAPTERS[i].expectedBytes);
    assert.equal(parsed.adapters[i].weightsSha256, `sha256:${DEFAULT_REAL_ADAPTERS[i].expectedWeightsSha256}`);
    assert.equal(parsed.adapters[i].configSha256, `sha256:${DEFAULT_REAL_ADAPTERS[i].expectedConfigSha256}`);
    assert.equal(parsed.adapters[i].executionIdentity, DEFAULT_REAL_ADAPTERS[i].expectedIdentity);
  }

  // Verify against real Doppler code (no GPU) that partial decodeLoop: { disableCommandBatching: true }
  // merges field-by-field with all seven other fields of Inkling's pinned manifest.
  const { root: dopplerRoot } = resolveDopplerRoot({ mode: 'dry-run', reploidDir: REPLOID_DIR, dopplerDir: DOPPLER_DIR });
  const imp = rel => import(pathToFileURL(path.join(dopplerRoot, rel)).href);
  const { resolveRuntimeConfig } = await imp('src/config/runtime.js');
  const { settleSpeedSettings } = await imp('src/inference/pipelines/text/loading/speed-settings.js');
  const { applyModelBatchingRuntimeDefaults } = await imp('src/inference/pipelines/text/loading/decode-session-config.js');
  const { compileExecutionPlanState } = await imp('src/inference/pipelines/text/execution/execution-plan.js');

  const manifest = JSON.parse(await fs.readFile(path.join(REPLOID_DIR, `shared/config/model-manifests/${BASE_MODEL_IDENTITY.slice(7)}.json`), 'utf8'));
  const catalog = JSON.parse(await fs.readFile(path.join(REPLOID_DIR, 'shared/config/chat-models.json'), 'utf8'));
  const baseModel = catalog.find(m => m.id === BASE_MODEL_ID && m.identity === BASE_MODEL_IDENTITY);
  const overrides = structuredClone(baseModel.loadOptions.runtimeConfig);
  overrides.inference.kvcache.maxSeqLen = SCORE_MAX_SEQ_LEN;
  overrides.inference.session.kvcache.maxSeqLen = SCORE_MAX_SEQ_LEN;
  overrides.inference.session.decodeLoop = { disableCommandBatching: true };

  const resolved = resolveRuntimeConfig(overrides);
  const settled = settleSpeedSettings(resolved, overrides, manifest, { adapterInfo: { vendor: 'amd', architecture: 'rdna-3' }, hasF16: true, hasSubgroups: true });
  const afterBatch = applyModelBatchingRuntimeDefaults(settled.runtimeConfig, settled.manifest, {}, settled.runtimeOverrides);
  afterBatch.inference.compute.activationDtype = 'f32';
  const planState = compileExecutionPlanState({ manifest: settled.manifest, runtimeConfig: afterBatch, resolvedKernelPath: null, kernelPathSource: 'none' });

  const dl = afterBatch.inference.session.decodeLoop;
  assert.equal(dl.disableCommandBatching, true);
  assert.equal(dl.batchSize, 1);
  assert.equal(dl.stopCheckMode, 'batch');
  assert.equal(dl.readbackInterval, 1);
  assert.equal(dl.readbackMode, 'sequential');
  assert.equal(dl.ringTokens, 1);
  assert.equal(dl.ringStop, 1);
  assert.equal(dl.ringStaging, 1);
  assert.equal(planState.primaryPlan.defaultDisableCommandBatching, true);
  assert.equal(planState.primaryPlan.defaultStopCheckMode, 'batch');
  assert.equal(planState.primaryPlan.readbackMode, 'sequential');

  // Tampered/duplicate adapters stop before opening.
  const dirA = path.join(REPLOID_DIR, DEFAULT_REAL_ADAPTERS[0].relDir);
  const dirB = path.join(REPLOID_DIR, DEFAULT_REAL_ADAPTERS[1].relDir);
  await assert.rejects(validatePinnedInklingInputs({ reploidDir: REPLOID_DIR, dopplerRoot, adapterDirs: [dirA, dirA] }), e => e?.status === 'adapters_invalid');
  await assert.rejects(validatePinnedInklingInputs({ reploidDir: REPLOID_DIR, dopplerRoot, adapterDirs: [dirA] }), e => e?.status === 'adapters_invalid');
  await withTempDir(async tmp => {
    const badB = path.join(tmp, 'tampered-b');
    await fs.mkdir(badB);
    const bytes = Buffer.from(await fs.readFile(path.join(dirB, 'adapter_model.safetensors')));
    bytes[bytes.length - 1] ^= 1;
    await fs.writeFile(path.join(badB, 'adapter_model.safetensors'), bytes);
    await fs.copyFile(path.join(dirB, 'adapter_config.json'), path.join(badB, 'adapter_config.json'));
    await assert.rejects(validatePinnedInklingInputs({ reploidDir: REPLOID_DIR, dopplerRoot, adapterDirs: [dirA, badB] }), e => e?.status === 'adapters_invalid');
  });
  assert.throws(() => resolveDopplerRoot({ mode: 'real', reploidDir: REPLOID_DIR, dopplerDir: DOPPLER_DIR }), e => e?.status === 'config_error');
});

test('2. Clean --dry-run passes (152 calls, pre-call plan check, per-call GPU submits, checkpoints, teardown guard)', async () => {
  await withTempDir(async tmp => {
    const outDir = path.join(tmp, 'clean-run');
    const { stdout } = await execFileAsync(process.execPath, [SCRIPT, '--dry-run', '--out', outDir], {
      env: { ...process.env, DOPPLER_DIR, REPLOID_DIR, SWITCH_PLANTED_FAULT: '' },
    });
    const cli = parseTrailingJson(stdout);
    assert.equal(cli.passed, true);
    assert.equal(cli.status, 'passed');
    assert.equal(cli.completedCalls, EXPECTED_CLEAN_CALLS);
    assert.equal(cli.step, 'completed');
    assert.ok(cli.totalGpuSubmits > EXPECTED_CLEAN_CALLS);
    assert.deepEqual(await fs.readdir(tmp), ['clean-run']);
    assert.deepEqual(await fs.readdir(outDir), ['report.json']);

    const report = JSON.parse(await fs.readFile(path.join(outDir, 'report.json'), 'utf8'));
    assert.equal(report.schema, SCHEMA);
    assert.equal(report.passed, true);
    assert.equal(report.deviceLoss, null, 'Clean teardown device.lost(reason=destroyed) must not register as device_lost');
    assert.deepEqual(report.otherDeviceLosses, []);
    assert.ok(report.checkpointsWritten > EXPECTED_CLEAN_CALLS, 'Report should be checkpointed across steps and calls');
    assert.equal(report.executionPlan.verifiedBeforeFirstCall, true);
    assert.equal(report.executionPlan.statsPrimaryDisableCommandBatching, true);
    assert.equal(report.executionPlan.resolvedPrimaryDisableCommandBatching, true);
    assert.equal(report.executionPlan.decodeLoop.disableCommandBatching, true);
    assert.equal(report.executionPlan.decodeLoop.stopCheckMode, 'batch');
    assert.equal(report.switchLimitMs, SWITCH_LIMIT_MS);
    assert.equal(report.fileHashLists.dopplerx.listSha256, `sha256:${DOPPLERX_FILES_LIST_SHA256}`);
    assert.equal(report.fileHashLists.reploid.listSha256, `sha256:${REPLOID_FILES_LIST_SHA256}`);
    assert.equal(report.fileHashLists.reploid.totalFiles, 11);
    assert.equal(report.fileHashLists.reploid.missingCount, 0);
    assert.equal(report.doppler.matchesPinnedPackageList, report.fileHashLists.dopplerx.allMatched);

    assert.equal(report.progress.step, 'completed');
    assert.equal(report.progress.completedCalls, EXPECTED_CLEAN_CALLS);
    assert.equal(sumCounts(report.progress.counts), EXPECTED_CLEAN_CALLS);
    assert.equal(report.progress.inFlightCall, null);
    assert.equal(report.progress.inFlightSwitch, null);
    assert.equal(report.progress.adaptersPrepared, true);
    assert.ok(report.progress.completedSteps.includes('verify_plan'));

    assert.equal(report.summary.complete, true);
    assert.equal(report.summary.vocabSize, 6);
    assert.equal(report.summary.totalScoreCalls, EXPECTED_CLEAN_CALLS);
    assert.equal(report.summary.calls.length, EXPECTED_CLEAN_CALLS);
    assert.equal(report.summary.batchingCheck.callsChecked, EXPECTED_CLEAN_CALLS);
    assert.equal(report.summary.batchingCheck.allCallsUnbatched, true);
    assert.equal(report.summary.batchingCheck.activePlanAlwaysUnbatched, true);
    assert.equal(report.summary.batchingCheck.maxPrefillRecordOps, 0);
    assert.equal(report.summary.batchingCheck.maxPrefillRecordPasses, 0);
    assert.deepEqual(report.summary.batchingCheck.activeStatesObserved.sort(), ['adapter-a', 'adapter-b', 'plain']);
    const submitSum = report.summary.calls.reduce((s, r) => s + r.gpuSubmits, 0);
    assert.equal(report.summary.gpuSubmissions.totalCallsMeasured, EXPECTED_CLEAN_CALLS);
    assert.equal(report.summary.gpuSubmissions.totalSubmits, submitSum);
    assert.ok(report.summary.gpuSubmissions.minSubmitsPerCall >= 2, 'Small-step path submits multiple times per call');
    assert.ok(report.summary.calls.every(r => Number.isFinite(r.wallMs) && r.wallMs >= 0 && Number.isSafeInteger(r.gpuSubmits) && r.gpuSubmits >= 2 && r.prefillRecordOps === 0 && r.prefillRecordPasses === 0 && r.disableCommandBatching === true));

    assert.equal(report.summary.noiseCheck32.repeatable, true);
    assert.equal(report.summary.noiseCheck32.promptsChecked, 32);
    assert.equal(report.summary.switches.count, 40);
    assert.equal(report.summary.switches.limitMs, 1000);
    assert.deepEqual(report.summary.switches.transitionsCovered, {
      'plain -> A': 7,
      'A -> plain': 7,
      'plain -> B': 7,
      'B -> A': 7,
      'A -> B': 6,
      'B -> plain': 6,
    });
    assert.equal(report.summary.switches.records[39].target, 'adapter-a', '40th timed switch must end on A');
    assert.ok(report.summary.switches.maxSwitchOnlyMs < 1000);
    assert.ok(report.summary.switches.maxSwitchToFirstScoresMs >= report.summary.switches.maxSwitchOnlyMs);
    assert.ok(report.summary.switches.records.every(r => Number.isSafeInteger(r.gpuSubmits) && r.gpuSubmits >= 2));
    assert.equal(report.summary.baseParity32.count, 32);
    assert.equal(report.summary.generationContextCheck.coldBDiffersFromPlain, true);
    assert.ok(report.summary.generationContextCheck.cachedUnderA > 0);
    assert.ok(report.summary.generationContextCheck.reusedUnderA > 0);
    assert.ok(report.summary.generationContextCheck.AtoB.savedTokensBeforeSwitch > 0);
    assert.equal(report.summary.generationContextCheck.AtoB.reusedPrefixTokens, 0);
    assert.ok(report.summary.generationContextCheck.AtoPlain.savedTokensBeforeSwitch > 0);
    assert.equal(report.summary.generationContextCheck.AtoPlain.reusedPrefixTokens, 0);
    assert.equal(report.summary.badAdapterRollback.rejected, true);
    assert.deepEqual(report.summary.memorySamples.map(m => m.atSwitch), [0, 10, 20, 30, 40]);

    await assert.rejects(
      runSwitchingTest({ mode: 'dry-run', outDir, dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR }),
      e => e?.status === 'output_exists'
    );
  });
});

test('3. All 10 v3 built-in mistakes fail with exact status codes and preserve partial progress & results', async () => {
  const cases = [
    ['leftover_adapter', 'scores_differ_cause_unknown'],
    ['one_bit_left', 'scores_differ_cause_unknown'],
    ['stale_cache_accepted', 'stale_context_reused'],
    ['halfway_switch_failure', 'bad_adapter_not_rolled_back'],
    ['empty_saved_context', 'context_not_cached'],
    ['late_bit_flip', 'scores_differ_cause_unknown'],
    ['short_scores', 'score_length_mismatch'],
    ['silent_plain_after_timed', 'switch_state_mismatch'],
    ['b_no_effect_in_context', 'adapter_no_effect'],
    ['unexpected_plain_reuse', 'unexpected_reuse'],
  ];
  await withTempDir(async tmp => {
    for (const [fault, expectedStatus] of cases) {
      const outDir = path.join(tmp, `fault-${fault}`);
      let exitCode = 0, stdout = '';
      try {
        ({ stdout } = await execFileAsync(process.execPath, [SCRIPT, '--dry-run', '--out', outDir], {
          env: { ...process.env, DOPPLER_DIR, REPLOID_DIR, SWITCH_PLANTED_FAULT: fault },
        }));
      } catch (err) {
        exitCode = err.code;
        stdout = err.stdout || '';
      }
      assert.equal(exitCode, 1, `Fault ${fault} must exit 1`);
      const cli = parseTrailingJson(stdout);
      assert.equal(cli.passed, false);
      assert.equal(cli.status, expectedStatus, `Fault ${fault}: expected ${expectedStatus}, got ${cli.status}`);
      const report = JSON.parse(await fs.readFile(path.join(outDir, 'report.json'), 'utf8'));
      assert.equal(report.passed, false);
      assert.equal(report.status, expectedStatus);
      assert.equal(report.summary.complete, false);
      assert.equal(report.progress.completedCalls, report.summary.totalScoreCalls);
      assert.equal(report.summary.calls.length, report.progress.completedCalls);
      assert.equal(sumCounts(report.progress.counts), report.progress.completedCalls);
      if (fault === 'one_bit_left') {
        assert.equal(report.detail.first.comparison.diffCount, 1);
        assert.equal(report.detail.repeat.kind, 'same_state_repeat');
        assert.equal(report.detail.repeat.vsReference.equal, false);
        assert.equal(report.detail.repeat.vsFirst.equal, true);
        assert.equal(report.summary.noiseCheck32.repeatable, true);
        assert.equal(report.summary.switches.count, 1);
      }
      if (fault === 'late_bit_flip') {
        assert.equal(report.detail.first.reusedPrefixTokens, 0, 'Zero reuse must never be blamed on stale reuse');
        assert.equal(report.detail.first.comparison.diffCount, 1);
        assert.equal(report.detail.repeat.kind, 'cold_repeat');
        assert.equal(report.detail.repeat.label, 'cold repeat');
        assert.ok(report.error.includes('cold repeat'));
        assert.equal(report.detail.repeat.vsReference.equal, true, 'Cold repeat matches cold reference');
        assert.equal(report.progress.completedCalls, 147);
        assert.equal(report.progress.counts.repeatChecks, 1);
        assert.equal(report.summary.noiseCheck32.repeatable, true);
        assert.equal(report.summary.switches.count, 40);
        assert.equal(report.summary.baseParity32.count, 32);
        assert.ok(report.summary.generationContextCheck.reusedUnderA > 0);
      }
      if (fault === 'short_scores') {
        assert.equal(report.detail.expectedVocabSize, 6);
        assert.equal(report.detail.observedLength, 1);
        assert.equal(report.progress.completedCalls, 0);
        assert.equal(report.progress.inFlightCall.callNumber, 1);
      }
      if (fault === 'silent_plain_after_timed') {
        assert.equal(report.detail.expected, 'adapter-b');
        assert.equal(report.detail.actual, null);
        assert.equal(report.summary.switches.count, 40);
        assert.equal(report.summary.baseParity32.count, 32);
      }
      if (fault === 'unexpected_plain_reuse') {
        assert.equal(report.detail.reusedPrefixTokens, 7);
        assert.equal(report.detail.callNumber, 10);
        assert.equal(report.progress.completedCalls, 9);
        assert.equal(report.progress.inFlightCall.callNumber, 10);
        assert.equal(report.progress.inFlightCall.promptIndex, 9);
      }
    }
  });
});

test('4. batching_setting_ignored stops before Call #1; device_lost names lost GPU + submits + partial results', async () => {
  await withTempDir(async tmp => {
    // 4a. Built-in mistake: disableCommandBatching ignored -> stops BEFORE Call #1 as batching_not_disabled.
    const outBatch = path.join(tmp, 'batching-ignored');
    let codeBatch = 0, stdoutBatch = '';
    try {
      ({ stdout: stdoutBatch } = await execFileAsync(process.execPath, [SCRIPT, '--dry-run', '--out', outBatch, '--fault', 'batching_setting_ignored'], {
        env: { ...process.env, DOPPLER_DIR, REPLOID_DIR },
      }));
    } catch (err) {
      codeBatch = err.code;
      stdoutBatch = err.stdout || '';
    }
    assert.equal(codeBatch, 1);
    const cliBatch = parseTrailingJson(stdoutBatch);
    assert.equal(cliBatch.passed, false);
    assert.equal(cliBatch.status, 'batching_not_disabled');
    assert.equal(cliBatch.completedCalls, 0);
    assert.equal(cliBatch.step, 'verify_plan');
    const repBatch = JSON.parse(await fs.readFile(path.join(outBatch, 'report.json'), 'utf8'));
    assert.equal(repBatch.passed, false);
    assert.equal(repBatch.status, 'batching_not_disabled');
    assert.equal(repBatch.executionPlan.verifiedBeforeFirstCall, false);
    assert.equal(repBatch.executionPlan.statsPrimaryDisableCommandBatching, false);
    assert.equal(repBatch.executionPlan.resolvedPrimaryDisableCommandBatching, false);
    assert.equal(repBatch.executionPlan.decodeLoop.disableCommandBatching, false);
    assert.equal(repBatch.progress.step, 'verify_plan');
    assert.equal(repBatch.progress.completedCalls, 0);
    assert.equal(repBatch.summary.totalScoreCalls, 0);
    assert.equal(repBatch.summary.calls.length, 0);

    // 4a-2. Built-in mistake: Call #17 secretly records a batched prefill (prefillRecordOps=48, prefillRecordPasses=1)
    // -> stops immediately before Call #18 as unexpected_batched_call.
    const repBatchedCall = await runSwitchingTest({
      mode: 'dry-run', outDir: path.join(tmp, 'batched-call-recorded'),
      dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, fault: 'batched_call_recorded',
    });
    assert.equal(repBatchedCall.passed, false);
    assert.equal(repBatchedCall.status, 'unexpected_batched_call');
    assert.equal(repBatchedCall.detail.callNumber, 17);
    assert.equal(repBatchedCall.detail.promptIndex, 16);
    assert.equal(repBatchedCall.detail.prefillRecordOps, 48);
    assert.equal(repBatchedCall.detail.prefillRecordPasses, 1);
    assert.equal(repBatchedCall.detail.gpuSubmits, 1);
    assert.equal(repBatchedCall.progress.completedCalls, 16);
    assert.equal(repBatchedCall.progress.inFlightCall.callNumber, 17);
    assert.equal(repBatchedCall.summary.calls.length, 17);
    assert.equal(repBatchedCall.summary.batchingCheck.allCallsUnbatched, false);
    assert.equal(repBatchedCall.summary.batchingCheck.maxPrefillRecordOps, 48);
    assert.equal(repBatchedCall.summary.batchingCheck.maxPrefillRecordPasses, 1);

    // 4b. Jupiter out-1 reproduction: call #17 loses GPU after 1 submit and throws AbortError.
    const outEarly = path.join(tmp, 'device-lost-early');
    let codeEarly = 0, stdoutEarly = '';
    try {
      ({ stdout: stdoutEarly } = await execFileAsync(process.execPath, [SCRIPT, '--dry-run', '--out', outEarly, '--fault', 'device_lost'], {
        env: { ...process.env, DOPPLER_DIR, REPLOID_DIR },
      }));
    } catch (err) {
      codeEarly = err.code;
      stdoutEarly = err.stdout || '';
    }
    assert.equal(codeEarly, 1);
    const cliEarly = parseTrailingJson(stdoutEarly);
    assert.equal(cliEarly.passed, false);
    assert.equal(cliEarly.status, 'device_lost');
    assert.equal(cliEarly.completedCalls, 16);
    assert.equal(cliEarly.step, 'step0_noise_pass1');

    const repEarly = JSON.parse(await fs.readFile(path.join(outEarly, 'report.json'), 'utf8'));
    assert.equal(repEarly.passed, false);
    assert.equal(repEarly.status, 'device_lost');
    assert.ok(repEarly.error.includes('GPU device lost'));
    assert.ok(repEarly.error.includes('VK_ERROR_DEVICE_LOST'));
    assert.ok(repEarly.error.includes('call #17'));
    assert.ok(repEarly.error.includes('gpuSubmits=1'));
    assert.equal(repEarly.deviceLoss.reason, 'unknown');
    assert.equal(repEarly.detail.rawErrorName, 'AbortError');
    assert.equal(repEarly.progress.step, 'step0_noise_pass1');
    assert.equal(repEarly.progress.completedCalls, 16);
    assert.equal(repEarly.progress.adaptersPrepared, false);
    assert.equal(repEarly.progress.activeLoRA, null);
    assert.equal(repEarly.progress.inFlightCall.callNumber, 17);
    assert.equal(repEarly.progress.inFlightCall.promptIndex, 16);
    assert.equal(repEarly.progress.inFlightCall.gpuSubmits, 1);
    assert.equal(repEarly.summary.calls.length, 16);
    assert.equal(repEarly.summary.noiseCheck32.pass1Completed, 16);

    // 4c. Mid-switch device loss on call #77 retains 10 completed switches and memory samples.
    const repMid = await runSwitchingTest({
      mode: 'dry-run', outDir: path.join(tmp, 'device-lost-mid-switch'),
      dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, fault: 'device_lost_mid_switch',
    });
    assert.equal(repMid.passed, false);
    assert.equal(repMid.status, 'device_lost');
    assert.equal(repMid.progress.completedCalls, 76);
    assert.equal(repMid.progress.inFlightCall.callNumber, 77);
    assert.equal(repMid.progress.inFlightCall.gpuSubmits, 1);
    assert.equal(repMid.progress.activeLoRA, 'adapter-b');
    assert.equal(repMid.summary.switches.count, 10);
    assert.equal(repMid.summary.calls.length, 76);
    assert.deepEqual(repMid.summary.memorySamples.map(m => m.atSwitch), [0, 10]);

    // 4d. v6 built-in mistake: loss during Call #152 without throwing -> device_lost (never passed!), 151 completed, inFlight #152.
    const repLast = await runSwitchingTest({
      mode: 'dry-run', outDir: path.join(tmp, 'device-lost-last-call'),
      dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, fault: 'device_lost_last_call',
    });
    assert.equal(repLast.passed, false);
    assert.equal(repLast.status, 'device_lost');
    assert.equal(repLast.deviceLoss.reason, 'unknown');
    assert.ok(repLast.deviceLoss.message.includes('call 152'));
    assert.ok(repLast.error.includes('call #152'));
    assert.equal(repLast.progress.step, 'bad_adapter_rollback');
    assert.equal(repLast.progress.completedCalls, 151);
    assert.equal(repLast.progress.inFlightCall.callNumber, 152);
    assert.equal(repLast.progress.inFlightCall.label, 'bad_adapter_after_probe');
    assert.equal(repLast.summary.complete, false);
    assert.equal(repLast.summary.totalScoreCalls, 151);
    assert.equal(repLast.summary.calls.length, 151);

    // 4e. v6 built-in mistake: loss during close() without close() throwing -> device_lost (never passed!), 152 completed.
    const repCloseLoss = await runSwitchingTest({
      mode: 'dry-run', outDir: path.join(tmp, 'device-lost-during-close'),
      dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, fault: 'device_lost_during_close',
    });
    assert.equal(repCloseLoss.passed, false);
    assert.equal(repCloseLoss.status, 'device_lost');
    assert.equal(repCloseLoss.closeError, undefined, 'close() did not throw, yet loss during close must still fail as device_lost');
    assert.equal(repCloseLoss.deviceLoss.reason, 'unknown');
    assert.ok(repCloseLoss.deviceLoss.message.includes('during close'));
    assert.ok(repCloseLoss.error.includes('GPU device lost'));
    assert.equal(repCloseLoss.progress.step, 'closing');
    assert.equal(repCloseLoss.progress.completedCalls, EXPECTED_CLEAN_CALLS);
    assert.equal(repCloseLoss.progress.inFlightCall, null);
    assert.equal(repCloseLoss.summary.complete, true);
    assert.equal(repCloseLoss.summary.totalScoreCalls, EXPECTED_CLEAN_CALLS);
    assert.equal(repCloseLoss.summary.calls.length, EXPECTED_CLEAN_CALLS);

    // 4f. v6 built-in mistake: Call #17 rejects with AbortError, and device.lost arrives 75 ms later (during cleanup)
    // -> bare error upgraded to device_lost with 16 completed calls and inFlight #17.
    const repLate = await runSwitchingTest({
      mode: 'dry-run', outDir: path.join(tmp, 'device-lost-after-abort-75ms'),
      dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, fault: 'device_lost_after_abort_75ms',
    });
    assert.equal(repLate.passed, false);
    assert.equal(repLate.status, 'device_lost');
    assert.equal(repLate.deviceLoss.reason, 'unknown');
    assert.ok(repLate.deviceLoss.message.includes('75ms after AbortError'));
    assert.equal(repLate.detail.rawErrorName, 'AbortError');
    assert.equal(repLate.detail.rawError, 'AbortError');
    assert.ok(repLate.error.includes('call #17'));
    assert.equal(repLate.progress.step, 'step0_noise_pass1');
    assert.equal(repLate.progress.completedCalls, 16);
    assert.equal(repLate.progress.inFlightCall.callNumber, 17);
    assert.equal(repLate.progress.inFlightCall.promptIndex, 16);
    assert.equal(repLate.progress.inFlightCall.gpuSubmits, 1);
    assert.equal(repLate.summary.complete, false);
    assert.equal(repLate.summary.totalScoreCalls, 16);
    assert.equal(repLate.summary.calls.length, 16);

    // 4g. v6 req 2: timeout keeps status="timeout" with report.deviceLoss preserved beside it.
    const repTimeoutWithLoss = await runSwitchingTest({
      mode: 'dry-run', outDir: path.join(tmp, 'timeout-with-close-loss'),
      dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR,
      fault: 'device_lost_during_close', timeoutMs: 350, closeDelayMs: 450,
    });
    assert.equal(repTimeoutWithLoss.passed, false);
    assert.equal(repTimeoutWithLoss.status, 'timeout');
    assert.equal(repTimeoutWithLoss.deviceLoss.reason, 'unknown');
    assert.equal(repTimeoutWithLoss.progress.completedCalls, EXPECTED_CLEAN_CALLS);

    // 4h. v6 req 3: if a device loss is already recorded, stop BEFORE starting the next call or switch.
    let streamCalled = 0, activateCalled = 0;
    const dummySession = {
      activeLoRA: null,
      resetGenerationState() { activateCalled += 1; },
      async activatePreparedLoRA() { activateCalled += 1; },
      async unloadLoRA() { activateCalled += 1; },
      async *stream() { streamCalled += 1; yield '0'; },
    };
    const lostCtl = createSerializedSwitchController(dummySession, {
      expectedVocabSize: 6,
      checkDeviceLost() { throw Object.assign(new Error('GPU device lost'), { status: 'device_lost' }); },
    });
    await assert.rejects(lostCtl.scorePrompt([{ role: 'user', content: 'hi' }]), e => e?.status === 'device_lost');
    await assert.rejects(lostCtl.switchToPrepared({ name: 'a' }, 'next switch'), e => e?.status === 'device_lost');
    assert.equal(streamCalled, 0, 'Must not start a new call once device loss was seen');
    assert.equal(activateCalled, 0, 'Must not start a new switch once device loss was seen');

    // 4i. v6 1B point 1: direct A -> B leftover is caught on timed switch #5 (proving independent B reference).
    const repABLeftover = await runSwitchingTest({
      mode: 'dry-run', outDir: path.join(tmp, 'direct-a-to-b-leftover'),
      dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, fault: 'direct_a_to_b_leftover',
    });
    assert.equal(repABLeftover.passed, false);
    assert.equal(repABLeftover.status, 'scores_differ_cause_unknown');
    assert.equal(repABLeftover.detail.switchIndex, 5);
    assert.equal(repABLeftover.detail.transition, 'A -> B');
    assert.equal(repABLeftover.summary.switches.count, 4);

    // 4j. v6 1B point 2: direct B -> A leftover is caught on timed switch #4 (proving all six transitions tested).
    const repBALeftover = await runSwitchingTest({
      mode: 'dry-run', outDir: path.join(tmp, 'direct-b-to-a-leftover'),
      dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, fault: 'direct_b_to_a_leftover',
    });
    assert.equal(repBALeftover.passed, false);
    assert.equal(repBALeftover.status, 'scores_differ_cause_unknown');
    assert.equal(repBALeftover.detail.switchIndex, 4);
    assert.equal(repBALeftover.detail.transition, 'B -> A');
    assert.equal(repBALeftover.summary.switches.count, 3);

    // 4k. v6 1B point 3: activeLoRA changing during scoring stops immediately as switch_state_mismatch.
    const repDrift = await runSwitchingTest({
      mode: 'dry-run', outDir: path.join(tmp, 'active-lora-changed-during-scoring'),
      dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, fault: 'active_lora_changed_during_scoring',
    });
    assert.equal(repDrift.passed, false);
    assert.equal(repDrift.status, 'switch_state_mismatch');
    assert.equal(repDrift.detail.expected, 'adapter-b');
    assert.equal(repDrift.detail.actual, 'adapter-a');
    assert.ok(repDrift.detail.where.includes('after scoring'));
    assert.equal(repDrift.progress.completedCalls, 68);
    assert.equal(repDrift.progress.inFlightCall.callNumber, 69);

    // 4l. v6 1B point 4: 0 GPU submissions counted stops immediately on Call #1 as missing_submission_evidence.
    const repZeroSubmits = await runSwitchingTest({
      mode: 'dry-run', outDir: path.join(tmp, 'zero-submits-counted'),
      dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, fault: 'zero_submits_counted',
    });
    assert.equal(repZeroSubmits.passed, false);
    assert.equal(repZeroSubmits.status, 'missing_submission_evidence');
    assert.equal(repZeroSubmits.detail.callNumber, 1);
    assert.equal(repZeroSubmits.detail.gpuSubmits, 0);
    assert.equal(repZeroSubmits.progress.completedCalls, 0);
    assert.equal(repZeroSubmits.progress.inFlightCall.callNumber, 1);
  });
});

test('5. Incremental report.json survives real SIGKILL mid-run with counts and submissions intact', async () => {
  await withTempDir(async tmp => {
    const outDir = path.join(tmp, 'sigkill-run');
    const runnerCode = `
      import { runSwitchingTest } from ${JSON.stringify(pathToFileURL(SCRIPT).href)};
      await runSwitchingTest({
        mode: 'dry-run',
        outDir: ${JSON.stringify(outDir)},
        dopplerDir: ${JSON.stringify(DOPPLER_DIR)},
        reploidDir: ${JSON.stringify(REPLOID_DIR)},
        stepDelayMs: 40,
      });
    `;
    const child = spawn(process.execPath, ['--input-type=module', '-e', runnerCode], {
      env: { ...process.env, SWITCH_PLANTED_FAULT: '' },
      stdio: 'ignore',
    });
    const reportPath = path.join(outDir, 'report.json');
    let observedBeforeKill = null;
    const deadline = Date.now() + 10000;
    while (Date.now() < deadline) {
      try {
        const parsed = JSON.parse(await fs.readFile(reportPath, 'utf8'));
        if (parsed.progress?.completedCalls >= 3) {
          observedBeforeKill = parsed;
          break;
        }
      } catch {
        // Not created or mid-startup yet.
      }
      await new Promise(r => setTimeout(r, 25));
    }
    assert.ok(observedBeforeKill, 'Expected report.json to be checkpointed with >= 3 calls before SIGKILL');
    child.kill('SIGKILL');
    const exitSignal = await new Promise((resolve) => child.once('exit', (_code, sig) => resolve(sig)));
    assert.equal(exitSignal, 'SIGKILL');

    const afterKill = JSON.parse(await fs.readFile(reportPath, 'utf8'));
    assert.equal(afterKill.schema, SCHEMA);
    assert.equal(afterKill.status, 'running');
    assert.equal(afterKill.passed, false);
    assert.equal(afterKill.executionPlan.verifiedBeforeFirstCall, true);
    assert.ok(afterKill.checkpointsWritten >= 5);
    assert.ok(afterKill.progress.completedCalls >= 3);
    assert.equal(afterKill.summary.totalScoreCalls, afterKill.progress.completedCalls);
    assert.equal(afterKill.summary.calls.length, afterKill.progress.completedCalls);
    assert.ok(afterKill.summary.calls.every(r => Number.isFinite(r.wallMs) && r.prefillRecordOps === 0 && r.prefillRecordPasses === 0));
    assert.ok(afterKill.summary.gpuSubmissions.totalSubmits > 0);
  });
});

test('6. Noise (exit 2 + partial summary), missing stats, failed close, slow close past timeoutMs, and strict CLI rejection', async () => {
  await withTempDir(async tmp => {
    // 6a. Chip noise on prompt #20 stops BEFORE any adapter as chip_not_repeatable (exit 2), preserving 53 calls.
    const noiseDir = path.join(tmp, 'chip-noise');
    let exitCode = 0;
    try {
      await execFileAsync(process.execPath, [SCRIPT, '--dry-run', '--out', noiseDir, '--fault', 'chip_noise'], {
        env: { ...process.env, DOPPLER_DIR, REPLOID_DIR },
      });
    } catch (err) { exitCode = err.code; }
    assert.equal(exitCode, 2);
    const noiseReport = JSON.parse(await fs.readFile(path.join(noiseDir, 'report.json'), 'utf8'));
    assert.equal(noiseReport.status, 'chip_not_repeatable');
    assert.equal(noiseReport.detail.promptIndex, 20);
    assert.equal(noiseReport.progress.step, 'step0_noise_pass2');
    assert.equal(noiseReport.progress.completedCalls, 53);
    assert.equal(noiseReport.progress.adaptersPrepared, false);
    assert.equal(noiseReport.summary.complete, false);
    assert.equal(noiseReport.summary.totalScoreCalls, 53);
    assert.equal(noiseReport.summary.calls.length, 53);
    assert.equal(noiseReport.summary.noiseCheck32.repeatable, false);
    assert.equal(noiseReport.summary.noiseCheck32.failedPromptIndex, 20);
    assert.equal(noiseReport.summary.preparedAdapters, null);

    // 6b. Missing reusedPrefixTokens fails as missing_stats (never counts as 0).
    const statsReport = await runSwitchingTest({ mode: 'dry-run', outDir: path.join(tmp, 'missing-stats'), dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, fault: 'missing_reuse_stat' });
    assert.equal(statsReport.passed, false);
    assert.equal(statsReport.status, 'missing_stats');
    assert.equal(statsReport.progress.completedCalls, 0);
    assert.equal(statsReport.progress.inFlightCall.callNumber, 1);

    // 6c. Failed close after all checks pass MUST fail the run (passed=false, close_failed), retaining full summary.
    const closeDir = path.join(tmp, 'close-failed');
    let closeCode = 0;
    try {
      await execFileAsync(process.execPath, [SCRIPT, '--dry-run', '--out', closeDir, '--fault', 'close_failed'], {
        env: { ...process.env, DOPPLER_DIR, REPLOID_DIR },
      });
    } catch (err) { closeCode = err.code; }
    assert.equal(closeCode, 1);
    const closeReport = JSON.parse(await fs.readFile(path.join(closeDir, 'report.json'), 'utf8'));
    assert.equal(closeReport.passed, false);
    assert.equal(closeReport.status, 'close_failed');
    assert.equal(closeReport.summary.complete, true);
    assert.equal(closeReport.progress.completedCalls, EXPECTED_CLEAN_CALLS);
    assert.ok(closeReport.closeError.includes('Simulated GPU teardown failure'));

    // 6d. Internal timeout during protocol aborts cleanly with status=timeout and partial progress.
    const toReport = await runSwitchingTest({ mode: 'dry-run', outDir: path.join(tmp, 'timeout-run'), dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, timeoutMs: 30, stepDelayMs: 25 });
    assert.equal(toReport.passed, false);
    assert.equal(toReport.status, 'timeout');
    assert.equal(toReport.summary.complete, false);
    assert.equal(toReport.progress.completedCalls, toReport.summary.totalScoreCalls);

    // 6e. Inner clock stays running THROUGH close(): protocol finishes in time, slow close exceeds timeoutMs -> timeout!
    const slowCloseReport = await runSwitchingTest({ mode: 'dry-run', outDir: path.join(tmp, 'slow-close'), dopplerDir: DOPPLER_DIR, reploidDir: REPLOID_DIR, timeoutMs: 350, closeDelayMs: 450 });
    assert.equal(slowCloseReport.passed, false);
    assert.equal(slowCloseReport.status, 'timeout');
    assert.equal(slowCloseReport.summary.complete, true, 'Protocol finished before slow close pushed elapsed past timeoutMs');
    assert.equal(slowCloseReport.progress.completedCalls, EXPECTED_CLEAN_CALLS);
    assert.ok(slowCloseReport.wallMs >= 350);

    // 6f. Removed --switch-limit-ms, unknown options, positionals, and non-integer --timeout-ms are all refused.
    const badClis = [
      ['--dry-run', '--out', path.join(tmp, 'bad1'), '--switch-limit-ms', 'abc'],
      ['--dry-run', '--out', path.join(tmp, 'bad2'), '--switch-limit-ms', '5000'],
      ['--dry-run', '--out', path.join(tmp, 'bad3'), '--bogus'],
      ['--dry-run', '--out', path.join(tmp, 'bad4'), 'extra-positional'],
      ['--dry-run', '--out', path.join(tmp, 'bad5'), '--timeout-ms', 'abc'],
      ['--dry-run', '--out', path.join(tmp, 'bad6'), '--timeout-ms', '0'],
      ['--dry-run', '--out', path.join(tmp, 'bad7'), '--timeout-ms', ''],
    ];
    for (const args of badClis) {
      let code = 0, stderr = '';
      try {
        await execFileAsync(process.execPath, [SCRIPT, ...args], { env: { ...process.env, DOPPLER_DIR, REPLOID_DIR } });
      } catch (err) { code = err.code; stderr = err.stderr || ''; }
      assert.equal(code, 1, `Expected CLI refusal for ${args.join(' ')}`);
      const parsedErr = parseTrailingJson(stderr);
      assert.equal(parsedErr.status, 'config_error');
    }
  });
});

test('7. v7 per-device loss tracking (real detectUnifiedMemory), pre-close destroyed, and output_invalid at call 17', async () => {
  await withTempDir(async tmp => {
    const callRealDetectUnifiedMemory = async ({ dopplerRoot }) => {
      const { detectUnifiedMemory } = await import(pathToFileURL(path.join(dopplerRoot, 'src/memory/unified-detect.js')).href);
      const info = await detectUnifiedMemory();
      assert.equal(info.isUnified, true, 'Real detectUnifiedMemory() should detect Strix Halo unified memory on made-up navigator.gpu');
      return info;
    };

    // 7a. Call Doppler's real detectUnifiedMemory() during opening -> helper device calls destroy(),
    // recorded as note in report.otherDeviceLosses, and the clean run PASSES.
    await withFakeNavigatorGpu({ deferDestroy: false }, async ({ createdDevices }) => {
      const rep = await runSwitchingTest({
        mode: 'dry-run',
        outDir: path.join(tmp, 'helper-detect-clean'),
        dopplerDir: DOPPLER_DIR,
        reploidDir: REPLOID_DIR,
        dryRunHooks: { onOpen: callRealDetectUnifiedMemory },
      });
      assert.equal(createdDevices.length, 1);
      assert.equal(createdDevices[0].destroyCalled, true);
      assert.equal(rep.passed, true);
      assert.equal(rep.status, 'passed');
      assert.equal(rep.progress.completedCalls, EXPECTED_CLEAN_CALLS);
      assert.equal(rep.deviceLoss, null);
      assert.equal(rep.otherDeviceLosses.length, 1);
      assert.equal(rep.otherDeviceLosses[0].reason, 'destroyed');
      assert.equal(rep.otherDeviceLosses[0].source, 'device.lost');
    });

    // 7b. Same real detectUnifiedMemory() during opening, then the session's own device is really
    // lost at Call #17 -> device_lost, 16 completed, helper note preserved beside it.
    await withFakeNavigatorGpu({ deferDestroy: false }, async ({ createdDevices }) => {
      const rep = await runSwitchingTest({
        mode: 'dry-run',
        outDir: path.join(tmp, 'helper-detect-then-call17-loss'),
        dopplerDir: DOPPLER_DIR,
        reploidDir: REPLOID_DIR,
        fault: 'device_lost',
        dryRunHooks: { onOpen: callRealDetectUnifiedMemory },
      });
      assert.equal(createdDevices.length, 1);
      assert.equal(createdDevices[0].destroyCalled, true);
      assert.equal(rep.passed, false);
      assert.equal(rep.status, 'device_lost');
      assert.equal(rep.progress.completedCalls, 16);
      assert.equal(rep.progress.inFlightCall.callNumber, 17);
      assert.equal(rep.deviceLoss.reason, 'unknown');
      assert.ok(rep.deviceLoss.message.includes('VK_ERROR_DEVICE_LOST'));
      assert.equal(rep.otherDeviceLosses.length, 1);
      assert.equal(rep.otherDeviceLosses[0].reason, 'destroyed');
    });

    // 7c. Helper device from real detectUnifiedMemory() closes LATE in the middle of the timed
    // switches (at switch #20) -> the run must still PASS with the late close recorded as a note.
    await withFakeNavigatorGpu({ deferDestroy: true }, async ({ createdDevices }) => {
      let triggeredAtSwitch = null;
      const rep = await runSwitchingTest({
        mode: 'dry-run',
        outDir: path.join(tmp, 'helper-late-mid-switches'),
        dopplerDir: DOPPLER_DIR,
        reploidDir: REPLOID_DIR,
        dryRunHooks: {
          onOpen: callRealDetectUnifiedMemory,
          async onCheckpoint({ progress, summary }) {
            if (triggeredAtSwitch === null && progress.step === 'timed_switches' && summary.switches?.count === 20) {
              triggeredAtSwitch = 20;
              createdDevices[0].triggerLost('destroyed', 'helper device closed late during timed switches');
              await Promise.resolve();
            }
          },
        },
      });
      assert.equal(triggeredAtSwitch, 20);
      assert.equal(createdDevices.length, 1);
      assert.equal(createdDevices[0].destroyCalled, true);
      assert.equal(rep.passed, true);
      assert.equal(rep.status, 'passed');
      assert.equal(rep.progress.completedCalls, EXPECTED_CLEAN_CALLS);
      assert.equal(rep.deviceLoss, null);
      assert.equal(rep.otherDeviceLosses.length, 1);
      assert.equal(rep.otherDeviceLosses[0].reason, 'destroyed');
      assert.ok(rep.otherDeviceLosses[0].message.includes('late during timed switches'));
    });

    // 7d. Opening fails with an ordinary error AFTER the helper device from detectUnifiedMemory()
    // has closed -> the original open error stays the headline, and the helper loss stands beside it.
    await withFakeNavigatorGpu({ deferDestroy: false }, async ({ createdDevices }) => {
      const rep = await runSwitchingTest({
        mode: 'dry-run',
        outDir: path.join(tmp, 'open-error-after-helper-close'),
        dopplerDir: DOPPLER_DIR,
        reploidDir: REPLOID_DIR,
        dryRunHooks: {
          async onOpen(ctx) {
            await callRealDetectUnifiedMemory(ctx);
            await Promise.resolve();
            throw new Error('Simulated model shard read error during open');
          },
        },
      });
      assert.equal(createdDevices.length, 1);
      assert.equal(rep.passed, false);
      assert.equal(rep.status, 'error', 'Original ordinary open error must stay the headline, not device_lost');
      assert.equal(rep.error, 'Simulated model shard read error during open');
      assert.equal(rep.deviceLoss, null);
      assert.equal(rep.otherDeviceLosses.length, 1);
      assert.equal(rep.otherDeviceLosses[0].reason, 'destroyed');
      assert.equal(rep.progress.step, 'open_model');
      assert.equal(rep.progress.completedCalls, 0);
    });

    // 7e. Opening fails after a non-"destroyed" loss (e.g. reason="unknown") -> still gives device_lost.
    await withFakeNavigatorGpu({ deferDestroy: true }, async ({ createdDevices }) => {
      const rep = await runSwitchingTest({
        mode: 'dry-run',
        outDir: path.join(tmp, 'open-error-after-non-destroyed-loss'),
        dopplerDir: DOPPLER_DIR,
        reploidDir: REPLOID_DIR,
        dryRunHooks: {
          async onOpen(ctx) {
            await callRealDetectUnifiedMemory(ctx);
            createdDevices[0].triggerLost('unknown', 'VK_ERROR_DEVICE_LOST during open');
            await Promise.resolve();
            throw new Error('Simulated open error after real GPU loss');
          },
        },
      });
      assert.equal(rep.passed, false);
      assert.equal(rep.status, 'device_lost');
      assert.equal(rep.deviceLoss.reason, 'unknown');
      assert.equal(rep.detail.rawError, 'Simulated open error after real GPU loss');
    });

    // 7f. 1B requirement: reason="destroyed" on the SESSION'S OWN device BEFORE close() must still
    // count as device_lost (only the device decides, never ignore "destroyed" in general).
    await withFakeNavigatorGpu({ deferDestroy: false }, async () => {
      const rep = await runSwitchingTest({
        mode: 'dry-run',
        outDir: path.join(tmp, 'session-destroyed-before-close'),
        dopplerDir: DOPPLER_DIR,
        reploidDir: REPLOID_DIR,
        fault: 'session_device_destroyed_before_close',
        dryRunHooks: { onOpen: callRealDetectUnifiedMemory },
      });
      assert.equal(rep.passed, false);
      assert.equal(rep.status, 'device_lost');
      assert.equal(rep.deviceLoss.reason, 'destroyed');
      assert.ok(rep.deviceLoss.message.includes('before close'));
      assert.equal(rep.progress.completedCalls, 16);
      assert.equal(rep.progress.inFlightCall.callNumber, 17);
      assert.equal(rep.otherDeviceLosses.length, 1);
      assert.equal(rep.otherDeviceLosses[0].reason, 'destroyed');
      assert.notEqual(rep.deviceLoss.deviceId, rep.otherDeviceLosses[0].deviceId);
    });

    // 7g. 1B/1C addition: DOPPLER_GENERATION_OUTPUT_INVALID after onLogits at Call #17 (token 200006)
    // -> stops with status="output_invalid" (callNumber=17, promptIndex=16, token=200006), never
    // device_lost or a failed switch. Tested via CLI (exit 1) and alongside detectUnifiedMemory().
    const outInvalidDir = path.join(tmp, 'output-invalid-cli');
    let codeInvalid = 0, stdoutInvalid = '';
    try {
      ({ stdout: stdoutInvalid } = await execFileAsync(process.execPath, [SCRIPT, '--dry-run', '--out', outInvalidDir, '--fault', 'output_invalid'], {
        env: { ...process.env, DOPPLER_DIR, REPLOID_DIR },
      }));
    } catch (err) {
      codeInvalid = err.code;
      stdoutInvalid = err.stdout || '';
    }
    assert.equal(codeInvalid, 1);
    const cliInvalid = parseTrailingJson(stdoutInvalid);
    assert.equal(cliInvalid.passed, false);
    assert.equal(cliInvalid.status, 'output_invalid');
    assert.equal(cliInvalid.completedCalls, 16);
    const repInvalid = JSON.parse(await fs.readFile(path.join(outInvalidDir, 'report.json'), 'utf8'));
    assert.equal(repInvalid.passed, false);
    assert.equal(repInvalid.status, 'output_invalid');
    assert.equal(repInvalid.deviceLoss, null);
    assert.equal(repInvalid.detail.callNumber, 17);
    assert.equal(repInvalid.detail.promptIndex, 16);
    assert.equal(repInvalid.detail.token, 200006);
    assert.equal(repInvalid.detail.errorCode, 'DOPPLER_GENERATION_OUTPUT_INVALID');
    assert.equal(repInvalid.progress.completedCalls, 16);
    assert.equal(repInvalid.progress.inFlightCall.callNumber, 17);
    assert.equal(repInvalid.progress.inFlightCall.promptIndex, 16);
    assert.equal(repInvalid.progress.inFlightCall.token, 200006);
    assert.equal(repInvalid.summary.calls.length, 16);
    assert.ok(repInvalid.error.includes('call #17') || repInvalid.error.includes('Call #17'));
    assert.ok(repInvalid.error.includes('200006'));

    await withFakeNavigatorGpu({ deferDestroy: false }, async () => {
      const repInvalidWithHelper = await runSwitchingTest({
        mode: 'dry-run',
        outDir: path.join(tmp, 'output-invalid-with-helper'),
        dopplerDir: DOPPLER_DIR,
        reploidDir: REPLOID_DIR,
        fault: 'output_invalid',
        dryRunHooks: { onOpen: callRealDetectUnifiedMemory },
      });
      assert.equal(repInvalidWithHelper.passed, false);
      assert.equal(repInvalidWithHelper.status, 'output_invalid');
      assert.equal(repInvalidWithHelper.deviceLoss, null);
      assert.equal(repInvalidWithHelper.otherDeviceLosses.length, 1);
      assert.equal(repInvalidWithHelper.detail.callNumber, 17);
      assert.equal(repInvalidWithHelper.detail.promptIndex, 16);
      assert.equal(repInvalidWithHelper.detail.token, 200006);
    });
  });
});
