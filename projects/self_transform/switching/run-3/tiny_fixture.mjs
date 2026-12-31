/**
 * Tiny CPU model fixture behind Doppler's real createScopedModelSession for --dry-run.
 * Supports all built-in mistakes:
 *   leftover_adapter, one_bit_left, stale_cache_accepted, halfway_switch_failure,
 *   empty_saved_context, late_bit_flip, short_scores, chip_noise, missing_reuse_stat,
 *   close_failed, silent_plain_after_timed, b_no_effect_in_context, unexpected_plain_reuse,
 *   device_lost, device_lost_mid_switch, device_lost_last_call,
 *   device_lost_during_close, device_lost_after_abort_75ms,
 *   direct_a_to_b_leftover, direct_b_to_a_leftover,
 *   active_lora_changed_during_scoring, zero_submits_counted,
 *   output_invalid, session_device_destroyed_before_close,
 *   batching_setting_ignored, batched_call_recorded.
 */
import { createHash } from 'node:crypto';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const imp = (root, rel) => import(pathToFileURL(path.join(root, rel)).href);
const MODEL_ID = 'tiny-switch-dryrun-v1';
const MODEL_IDENTITY = `sha256:${'a'.repeat(64)}`;
const D = 4, V = 6, MAX_SEQ = 512;

const EMBED = [
  Float32Array.from([0.5, -0.2, 0.3, 0.1]), Float32Array.from([-0.4, 0.6, -0.1, 0.2]),
  Float32Array.from([0.2, 0.3, 0.7, -0.5]), Float32Array.from([-0.3, -0.4, 0.2, 0.8]),
  Float32Array.from([0.7, 0.1, -0.6, 0.3]), Float32Array.from([-0.1, 0.5, 0.4, -0.6]),
];
const W_Q = Float32Array.from([0.6, -0.2, 0.1, 0.3, 0.1, 0.5, -0.3, 0.2, -0.2, 0.4, 0.7, -0.1, 0.3, -0.1, 0.2, 0.5]);
const W_K = Float32Array.from([0.4, 0.3, -0.2, 0.1, -0.3, 0.6, 0.1, 0.2, 0.2, -0.1, 0.5, 0.4, 0.1, 0.2, -0.4, 0.6]);
const W_V = Float32Array.from([0.5, 0.1, 0.2, -0.3, -0.2, 0.4, 0.3, 0.1, 0.3, -0.2, 0.6, 0.2, -0.1, 0.3, -0.2, 0.5]);
const W_LM = Float32Array.from([
  0.7, -0.3, 0.2, 0.4, -0.4, 0.8, 0.1, -0.2, 0.2, 0.3, -0.7, 0.5,
  0.5, 0.1, 0.6, -0.3, -0.6, 0.2, 0.4, 0.7, 0.3, -0.5, 0.3, 0.2,
]);

function matvec(mat, rows, cols, x) {
  const out = new Float32Array(rows);
  for (let r = 0; r < rows; r++) {
    let s = 0;
    for (let c = 0; c < cols; c++) s += mat[r * cols + c] * x[c];
    out[r] = s;
  }
  return out;
}

function applyLoRAQ(baseVec, x, lora) {
  const proj = lora?.layers?.get(0)?.q_proj;
  if (!proj) return baseVec;
  const out = Float32Array.from(baseVec), rank = proj.rank || 1, scale = proj.scale ?? 1;
  for (let r = 0; r < rank; r++) {
    let h = 0;
    for (let c = 0; c < D; c++) h += proj.a[c * rank + r] * x[c];
    for (let row = 0; row < D; row++) out[row] += scale * proj.b[r * D + row] * h;
  }
  return out;
}

function encodeMessages(messages) {
  const list = Array.isArray(messages) ? messages : [{ role: 'user', content: String(messages) }];
  const toks = [];
  for (const msg of list) {
    const h = createHash('sha256').update(`${msg.role}\0${msg.content}`).digest();
    for (let k = 0; k < 4; k++) toks.push(h[k] % V);
  }
  return toks;
}

export async function createTinyDryRunEnvironment({ dopplerRoot, fault = '', stepDelayMs = 0, closeDelayMs = 0 } = {}) {
  const { InferencePipeline } = await imp(dopplerRoot, 'src/inference/pipelines/text.js');
  const { scopePipelineShaders } = await imp(dopplerRoot, 'src/inference/pipelines/shader-scoped-pipeline.js');
  const { createModelHandle } = await imp(dopplerRoot, 'src/client/model-host/model-session.js');
  const { createScopedModelSession } = await imp(dopplerRoot, 'src/client/runtime/scoped-session.js');
  const { snapshotRuntimeConfig } = await imp(dopplerRoot, 'src/config/runtime.js');
  const { createDopplerError, ERROR_CODES } = await imp(dopplerRoot, 'src/errors/doppler-error.js');

  const disableCommandBatching = fault !== 'batching_setting_ignored';
  const resolvedDecodeLoop = Object.freeze({
    batchSize: 1,
    stopCheckMode: 'batch',
    readbackInterval: 1,
    readbackMode: 'sequential',
    ringTokens: 1,
    ringStop: 1,
    ringStaging: 1,
    disableCommandBatching,
  });

  let resolveDeviceLost = null;
  let deviceLostResolved = false;
  let pendingDelayedLoss = false;
  const mockDevice = {
    lost: new Promise((resolve) => { resolveDeviceLost = resolve; }),
    queue: {
      submit(_commandBuffers) {},
      async onSubmittedWorkDone() {},
    },
  };
  const triggerDeviceLost = (reason, message) => {
    if (deviceLostResolved) return;
    deviceLostResolved = true;
    pendingDelayedLoss = false;
    resolveDeviceLost({ reason, message });
  };

  let leftoverRef = null, directLeftoverRef = null, lastAdapterA = null;
  let bitLeft = false, totalForwardCalls = 0, gpuLiveBytes = 64 * 1024, gpuPeakBytes = 64 * 1024;
  const bumpGpu = d => { gpuLiveBytes += d; if (gpuLiveBytes > gpuPeakBytes) gpuPeakBytes = gpuLiveBytes; };
  const kvCache = { maxSeqLen: MAX_SEQ, keys: [], values: [], tokens: [], clear() { this.keys.length = 0; this.values.length = 0; this.tokens.length = 0; } };
  const savedContexts = new WeakMap();

  const executionPlanStats = Object.freeze({
    primary: Object.freeze({
      id: 'primary',
      kernelPathId: 'tiny-cpu-dryrun',
      kernelPathSource: 'fixture',
      activationDtype: 'f32',
      readbackInterval: 1,
      readbackMode: 'sequential',
      batchSize: 1,
      stopCheckMode: 'batch',
      disableCommandBatching,
      ringTokens: 1,
      ringStop: 1,
      ringStaging: 1,
    }),
    fallback: null,
    activePlanIdAtStart: 'primary',
    finalActivePlanId: 'primary',
    transitions: [],
  });

  const raw = {
    isLoaded: true, isGenerating: false, manifest: { modelId: MODEL_ID },
    modelConfig: { executionSchedule: { kind: 'fixed-loop' }, vocabSize: V, maxSeqLen: MAX_SEQ },
    runtimeConfig: snapshotRuntimeConfig(),
    resolvedRuntimeSession: Object.freeze({
      schema: 'doppler.resolved-runtime-session/v1',
      id: `sha256:${'d'.repeat(64)}`,
      runtime: Object.freeze({
        session: Object.freeze({ decodeLoop: resolvedDecodeLoop }),
      }),
      execution: Object.freeze({
        primary: Object.freeze({
          id: 'primary',
          source: 'configured',
          activationDtype: 'f32',
          defaultDisableCommandBatching: disableCommandBatching,
          defaultBatchSize: 1,
          defaultStopCheckMode: 'batch',
          readbackInterval: 1,
          readbackMode: 'sequential',
        }),
        fallback: null,
      }),
    }),
    weights: new Map([['layer_0', { qProj: W_Q }]]),
    lora: null, currentSeqLen: 0, kvCache, supportsGenerationContext: true, lastReusedTokens: 0,
    lastPrefillRecordOps: 0, lastPrefillRecordPasses: 0,
    tokenizer: { decode: ids => ids.join(' ') },
    getStats() {
      const base = {
        kernelPathId: 'tiny-cpu-dryrun', kernelPathSource: 'fixture', stopReason: 'eos-token',
        prefillTokens: this.currentSeqLen, tokensGenerated: 1,
        prefillRecordOps: this.lastPrefillRecordOps,
        prefillRecordPasses: this.lastPrefillRecordPasses,
        executionPlan: executionPlanStats,
      };
      return fault === 'missing_reuse_stat' ? base : { ...base, reusedPrefixTokens: this.lastReusedTokens };
    },
    getKernelCapabilities() { return { hasF16: false, hasSubgroups: false, adapterInfo: { vendor: 'cpu-dryrun' } }; },
    setLoRAAdapter(adapter) {
      if (adapter?.name === 'adapter-a') lastAdapterA = adapter;
      // silent_plain_after_timed: after the timed + plain-parity part (call 138), activating B silently leaves plain.
      if (fault === 'silent_plain_after_timed' && totalForwardCalls >= 138 && adapter?.name === 'adapter-b') {
        return InferencePipeline.prototype.setLoRAAdapter.call(this, null);
      }
      if (fault === 'direct_a_to_b_leftover') {
        directLeftoverRef = (this.lora?.name === 'adapter-a' && adapter?.name === 'adapter-b') ? this.lora : null;
      } else if (fault === 'direct_b_to_a_leftover') {
        directLeftoverRef = (this.lora?.name === 'adapter-b' && adapter?.name === 'adapter-a') ? this.lora : null;
      } else {
        directLeftoverRef = null;
      }
      if (fault === 'leftover_adapter' && adapter === null && this.lora !== null) leftoverRef = this.lora;
      else if (adapter !== null) leftoverRef = null;
      if (fault === 'one_bit_left') bitLeft = adapter === null && (bitLeft || this.lora !== null);
      return InferencePipeline.prototype.setLoRAAdapter.call(this, adapter);
    },
    getActiveLoRA() { return this.lora; },
    resetGenerationState() {
      if (this.isGenerating) throw new Error('Cannot reset while generation is in progress');
      if (fault === 'stale_cache_accepted') { this.currentSeqLen = 0; return; }
      this.kvCache.clear();
      this.currentSeqLen = 0;
    },
    resetToSeqLen(length) { if (length !== 0) throw new Error('fixed-loop only supports reset to 0'); this.resetGenerationState(); },
    createGenerationContext({ maxBytes }) {
      if (!Number.isSafeInteger(maxBytes) || maxBytes <= 0) throw new Error('invalid maxBytes');
      const state = { tokens: [], keys: [], values: [], adapterDigest: null, closed: false, bytes: 0 };
      const ctx = Object.freeze({
        getStats: () => Object.freeze({
          cachedTokens: state.tokens.length,
          allocatedBytes: state.bytes,
          status: state.closed ? 'closed' : (state.tokens.length ? 'cached' : 'empty'),
        }),
        close() { if (state.bytes > 0) bumpGpu(-state.bytes); state.tokens = []; state.keys = []; state.values = []; state.adapterDigest = null; state.bytes = 0; state.closed = true; },
      });
      savedContexts.set(ctx, state);
      return ctx;
    },
    _forwardStep(tokens, generationContext = null) {
      let eff = this.lora ?? (fault === 'leftover_adapter' ? leftoverRef : null);
      // b_no_effect_in_context: activeLoRA reports adapter-b, but weights silently run plain in saved-conversation checks.
      if (fault === 'b_no_effect_in_context' && totalForwardCalls >= 138 && eff?.name === 'adapter-b') {
        eff = null;
      }
      const activeDigest = this.lora?.identity?.digest ?? null;
      let reused = 0, ctxState = null;
      if (generationContext) {
        ctxState = savedContexts.get(generationContext);
        if (!ctxState || ctxState.closed) throw new Error('Invalid or closed generation context');
        const ok = (ctxState.adapterDigest === activeDigest || fault === 'stale_cache_accepted')
          && ctxState.tokens.length > 0 && tokens.length > ctxState.tokens.length
          && ctxState.tokens.every((t, idx) => t === tokens[idx]);
        if (ok) {
          this.kvCache.tokens = [...ctxState.tokens];
          this.kvCache.keys = ctxState.keys.map(k => Float32Array.from(k));
          this.kvCache.values = ctxState.values.map(v => Float32Array.from(v));
          this.currentSeqLen = ctxState.tokens.length;
          reused = ctxState.tokens.length;
        } else { this.kvCache.clear(); this.currentSeqLen = 0; }
      } else if (this.kvCache.tokens.length > 0 && tokens.length > this.kvCache.tokens.length
        && this.kvCache.tokens.every((t, idx) => t === tokens[idx])) {
        reused = this.kvCache.tokens.length;
      } else { this.kvCache.clear(); this.currentSeqLen = 0; }
      this.lastReusedTokens = reused;
      this.lastPrefillRecordOps = 0;
      this.lastPrefillRecordPasses = 0;

      // batched_call_recorded: pass pre-call plan check, then secretly record a batched prefill on Call #17 (PROMPTS_32[16]).
      const forceBatchThisCall = fault === 'batched_call_recorded' && totalForwardCalls === 16;

      let lastLogits = null;
      for (let pos = reused; pos < tokens.length; pos++) {
        // Mirror small-step per-op GPU submissions when disableCommandBatching=true.
        if (disableCommandBatching && !forceBatchThisCall && fault !== 'zero_submits_counted') mockDevice.queue.submit([{}]);
        const x = EMBED[tokens[pos]];
        let q = applyLoRAQ(matvec(W_Q, D, D, x), x, eff);
        if (directLeftoverRef) q = applyLoRAQ(q, x, directLeftoverRef);
        const k = applyLoRAQ(matvec(W_K, D, D, x), x, eff);
        const v = applyLoRAQ(matvec(W_V, D, D, x), x, eff);
        this.kvCache.tokens.push(tokens[pos]); this.kvCache.keys.push(k); this.kvCache.values.push(v);
        const n = this.kvCache.keys.length, scores = new Float32Array(n);
        let maxS = -Infinity;
        for (let j = 0; j < n; j++) {
          let dot = 0;
          for (let c = 0; c < D; c++) dot += q[c] * this.kvCache.keys[j][c];
          scores[j] = dot / Math.sqrt(D);
          if (scores[j] > maxS) maxS = scores[j];
        }
        let sumExp = 0;
        const probs = new Float32Array(n);
        for (let j = 0; j < n; j++) { probs[j] = Math.exp(scores[j] - maxS); sumExp += probs[j]; }
        const ctxVec = new Float32Array(D);
        for (let j = 0; j < n; j++) { const w = probs[j] / sumExp; for (let c = 0; c < D; c++) ctxVec[c] += w * this.kvCache.values[j][c]; }
        const hidden = new Float32Array(D);
        for (let c = 0; c < D; c++) hidden[c] = x[c] + ctxVec[c];
        lastLogits = matvec(W_LM, V, D, hidden);
      }
      // Logits projection + readback submission (or single batched submission if batching was not disabled).
      if (fault !== 'zero_submits_counted') mockDevice.queue.submit([{}]);
      if (forceBatchThisCall) {
        this.lastPrefillRecordOps = 48;
        this.lastPrefillRecordPasses = 1;
      }
      this.currentSeqLen = this.kvCache.tokens.length;
      if (ctxState && fault !== 'empty_saved_context') {
        const oldBytes = ctxState.bytes;
        ctxState.tokens = [...this.kvCache.tokens];
        ctxState.keys = this.kvCache.keys.map(k => Float32Array.from(k));
        ctxState.values = this.kvCache.values.map(v => Float32Array.from(v));
        ctxState.adapterDigest = activeDigest;
        ctxState.bytes = ctxState.tokens.length * D * 8;
        bumpGpu(ctxState.bytes - oldBytes);
      }

      totalForwardCalls += 1;
      // unexpected_plain_reuse: report 7 reused tokens on a plain prompt (call #10 during baseline).
      if (fault === 'unexpected_plain_reuse' && totalForwardCalls === 10) {
        this.lastReusedTokens = 7;
      }
      // chip_noise: flip 1 ULP on prompt index 20 during pre-adapter pass 2 (call #53).
      if (fault === 'chip_noise' && totalForwardCalls === 53) {
        new Uint32Array(lastLogits.buffer, lastLogits.byteOffset, 1)[0] += 1;
      }
      // late_bit_flip: flip 1 ULP once on call #146 (Step 5 A->B context check with reusedPrefixTokens=0).
      if (fault === 'late_bit_flip' && totalForwardCalls === 146) {
        new Uint32Array(lastLogits.buffer, lastLogits.byteOffset, 1)[0] += 1;
      }
      if (bitLeft) new Uint32Array(lastLogits.buffer, lastLogits.byteOffset, 1)[0] += 1;

      let bestId = 0;
      for (let i = 1; i < V; i++) if (lastLogits[i] > lastLogits[bestId]) bestId = i;
      return { bestId, logits: lastLogits };
    },
    async *generate(prompt, options = {}) {
      options.signal?.throwIfAborted();
      this.isGenerating = true;
      try {
        if (stepDelayMs > 0) await new Promise(resolve => setTimeout(resolve, stepDelayMs));
        options.signal?.throwIfAborted();
        // device_lost: reproduce Jupiter out-1 on call #17 (PROMPTS_32[16], Step 0 pass 1, plain model):
        // one submission reaches the chip, Dawn resolves device.lost with VK_ERROR_DEVICE_LOST,
        // and the pending queue/mapAsync wait rejects with bare AbortError.
        if (fault === 'device_lost' && totalForwardCalls === 16) {
          mockDevice.queue.submit([{}]);
          triggerDeviceLost('unknown', 'vkQueueSubmit failed with VK_ERROR_DEVICE_LOST');
          throw new DOMException('', 'AbortError');
        }
        // device_lost_mid_switch: reproduce a mid-switch device loss on call #77 (timed switch #11, adapter-b).
        if (fault === 'device_lost_mid_switch' && totalForwardCalls === 76) {
          mockDevice.queue.submit([{}]);
          triggerDeviceLost('unknown', 'vkQueueSubmit failed with VK_ERROR_DEVICE_LOST');
          throw new DOMException('', 'AbortError');
        }
        // device_lost_after_abort_75ms: Call #17 rejects with AbortError, and device.lost arrives 75 ms later
        // (after catch's initial 50 ms wait, during cleanup).
        if (fault === 'device_lost_after_abort_75ms' && totalForwardCalls === 16) {
          mockDevice.queue.submit([{}]);
          pendingDelayedLoss = true;
          setTimeout(() => {
            triggerDeviceLost('unknown', 'vkQueueSubmit failed with VK_ERROR_DEVICE_LOST (75ms after AbortError)');
          }, 75);
          throw new DOMException('', 'AbortError');
        }
        const toks = encodeMessages(prompt);
        const { bestId, logits } = this._forwardStep(toks, options.generationContext ?? null);
        // output_invalid: mirror Inkling emitting a special first token (200006) at Call #17:
        // onLogits fires with token 200006, then Doppler rejects the empty/invalid boundary
        // with DOPPLER_GENERATION_OUTPUT_INVALID.
        if (fault === 'output_invalid' && totalForwardCalls === 17) {
          options.onLogits?.(Float32Array.from(logits), { tokenId: 200006, inputTokenCount: toks.length });
          throw createDopplerError(ERROR_CODES.GENERATION_OUTPUT_INVALID, 'Invalid Inkling 2 text response boundary.');
        }
        // session_device_destroyed_before_close: the session's own device resolves device.lost
        // with reason="destroyed" during Call #17 (before close), without throwing.
        if (fault === 'session_device_destroyed_before_close' && totalForwardCalls === 17) {
          triggerDeviceLost('destroyed', 'Session device destroyed unexpectedly before close');
        }
        // device_lost_last_call: device is lost with reason="unknown" during Call #152 without throwing.
        if (fault === 'device_lost_last_call' && totalForwardCalls === 152) {
          triggerDeviceLost('unknown', 'vkQueueSubmit failed with VK_ERROR_DEVICE_LOST during call 152');
        }
        // active_lora_changed_during_scoring: while B finishes scoring timed switch #3 (call #69),
        // silently change activeLoRA to A even though B's logits were computed.
        if (fault === 'active_lora_changed_during_scoring' && totalForwardCalls === 69 && lastAdapterA) {
          this.lora = lastAdapterA;
        }
        const emitted = fault === 'short_scores' ? Float32Array.from([logits[0]]) : Float32Array.from(logits);
        options.onLogits?.(emitted, { tokenId: bestId, inputTokenCount: toks.length });
        yield String(bestId);
      } finally { this.isGenerating = false; }
    },
    async unload() { this.isLoaded = false; this.lora = null; this.kvCache.clear(); this.currentSeqLen = 0; },
  };

  const session = createScopedModelSession(createModelHandle(scopePipelineShaders(raw, null), { modelId: MODEL_ID, manifestHash: MODEL_IDENTITY }));
  const makeInline = (id, aData, bData, overrides = {}) => ({
    id, name: id, baseModel: MODEL_ID, rank: 1, alpha: 2, targetModules: ['q_proj'],
    tensors: [
      { name: 'layers.0.q_proj.lora_a', shape: [D, 1], dtype: 'f32', data: aData },
      { name: 'layers.0.q_proj.lora_b', shape: [1, D], dtype: 'f32', data: bData },
    ],
    ...overrides,
  });
  return {
    session,
    device: mockDevice,
    adapterA: { id: 'adapter-a', name: 'adapter-a', manifest: makeInline('adapter-a', [0.8, -0.5, 0.4, 0.7], [0.9, 0.3, -0.6, 0.5]), loadOptions: {} },
    adapterB: { id: 'adapter-b', name: 'adapter-b', manifest: makeInline('adapter-b', [-0.6, 0.9, -0.3, 0.4], [-0.5, 0.8, 0.7, -0.4]), loadOptions: {} },
    badManifest: makeInline('adapter-bad', [1, 0, 0, 0], [1, 0, 0, 0], {
      targetModules: ['up_proj'],
      tensors: [
        { name: 'layers.0.up_proj.lora_a', shape: [D, 1], dtype: 'f32', data: [1, 0, 0, 0] },
        { name: 'layers.0.up_proj.lora_b', shape: [1, 4], dtype: 'f32', data: [1, 0, 0, 0] },
      ],
    }),
    inspectGpuMemory: () => ({ maxBytes: 1024 * 1024, liveBytes: gpuLiveBytes, peakBytes: gpuPeakBytes, rejected: 0, source: 'tiny-fixture' }),
    close: async () => {
      if (closeDelayMs > 0) await new Promise(resolve => setTimeout(resolve, closeDelayMs));
      await session.close();
      if (fault === 'device_lost_during_close') {
        // Real loss with reason="unknown" during close(), without close() throwing.
        triggerDeviceLost('unknown', 'vkQueueSubmit failed with VK_ERROR_DEVICE_LOST during close');
        return;
      }
      if (pendingDelayedLoss) {
        // Simulate cleanup work lasting past the 75 ms mark while device.lost resolves with reason="unknown".
        await new Promise(resolve => setTimeout(resolve, 45));
        return;
      }
      // Mirror real WebGPU device.destroy() resolving device.lost with reason="destroyed" on clean teardown.
      triggerDeviceLost('destroyed', 'Device was destroyed.');
      if (fault === 'close_failed') throw new Error('Simulated GPU teardown failure');
    },
  };
}
