/**
 * CPU-only contract preflight for resident adapter switching on Doppler's
 * public session API and Reploid's resident provider.
 *
 * Tested on commits:
 *   - doppler: 46f913f65
 *   - reploid: 976492bbb
 *
 * Required environment variables:
 *   - DOPPLER_DIR: path to a local doppler checkout
 *   - REPLOID_DIR: path to a local reploid checkout
 *
 * Optional fault injection via SWITCH_PLANTED_FAULT:
 *   - leftover_adapter
 *   - stale_cache_accepted
 *   - halfway_switch_failure
 *   - one_bit_left
 *   - direct_switch_leftover
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';

function requireCheckout(envName, expectedFile, testedCommit) {
  const dir = process.env[envName];
  if (!dir || !dir.trim()) {
    throw new Error(
      `Missing ${envName}. Set ${envName} to a local checkout (tested on commit ${testedCommit}).`
    );
  }
  const resolved = path.resolve(dir);
  const probe = path.join(resolved, expectedFile);
  if (!fs.existsSync(probe)) {
    throw new Error(
      `${envName} does not contain ${expectedFile} (tested on commit ${testedCommit}).`
    );
  }
  return resolved;
}

const DOPPLER = requireCheckout('DOPPLER_DIR', 'src/client/runtime/scoped-session.js', '46f913f65');
const REPLOID = requireCheckout('REPLOID_DIR', 'packages/reploid/src/adapters/resident-execution.js', '976492bbb');

const imp = (root, rel) => import(pathToFileURL(path.join(root, rel)).href);

const { InferencePipeline } = await imp(DOPPLER, 'src/inference/pipelines/text.js');
const { scopePipelineShaders } = await imp(DOPPLER, 'src/inference/pipelines/shader-scoped-pipeline.js');
const { createModelHandle } = await imp(DOPPLER, 'src/client/model-host/model-session.js');
const { createScopedModelSession } = await imp(DOPPLER, 'src/client/runtime/scoped-session.js');
const { snapshotRuntimeConfig } = await imp(DOPPLER, 'src/config/runtime.js');

const { createResidentExecution } = await imp(REPLOID, 'packages/reploid/src/adapters/resident-execution.js');
const { openScopedModelProvider } = await imp(REPLOID, 'shared/infrastructure/scoped-model-provider.js');

const FAULT = process.env.SWITCH_PLANTED_FAULT || '';
const ALLOWED_FAULTS = new Set(['', 'leftover_adapter', 'stale_cache_accepted', 'halfway_switch_failure', 'one_bit_left', 'direct_switch_leftover']);
if (!ALLOWED_FAULTS.has(FAULT)) {
  throw new Error(`Unknown SWITCH_PLANTED_FAULT="${FAULT}". Expected one of: leftover_adapter, stale_cache_accepted, halfway_switch_failure, one_bit_left, direct_switch_leftover.`);
}

const MODEL_ID = 'tiny-switch-preflight-v1';
const MODEL_HASH = 'a'.repeat(64);
const MODEL_IDENTITY = `sha256:${MODEL_HASH}`;
const D = 4;
const V = 6;

const EMBED = [
  Float32Array.from([0.5, -0.2, 0.3, 0.1]),
  Float32Array.from([-0.4, 0.6, -0.1, 0.2]),
  Float32Array.from([0.2, 0.3, 0.7, -0.5]),
  Float32Array.from([-0.3, -0.4, 0.2, 0.8]),
  Float32Array.from([0.7, 0.1, -0.6, 0.3]),
  Float32Array.from([-0.1, 0.5, 0.4, -0.6]),
];
const W_Q = Float32Array.from([
  0.6, -0.2, 0.1, 0.3,
  0.1, 0.5, -0.3, 0.2,
  -0.2, 0.4, 0.7, -0.1,
  0.3, -0.1, 0.2, 0.5,
]);
const W_K = Float32Array.from([
  0.4, 0.3, -0.2, 0.1,
  -0.3, 0.6, 0.1, 0.2,
  0.2, -0.1, 0.5, 0.4,
  0.1, 0.2, -0.4, 0.6,
]);
const W_V = Float32Array.from([
  0.5, 0.1, 0.2, -0.3,
  -0.2, 0.4, 0.3, 0.1,
  0.3, -0.2, 0.6, 0.2,
  -0.1, 0.3, -0.2, 0.5,
]);
const W_LM = Float32Array.from([
  0.7, -0.3, 0.2, 0.4,
  -0.4, 0.8, 0.1, -0.2,
  0.2, 0.3, -0.7, 0.5,
  0.5, 0.1, 0.6, -0.3,
  -0.6, 0.2, 0.4, 0.7,
  0.3, -0.5, 0.3, 0.2,
]);

function matvec(mat, rows, cols, x) {
  const out = new Float32Array(rows);
  for (let r = 0; r < rows; r++) {
    let s = 0;
    const off = r * cols;
    for (let c = 0; c < cols; c++) s += mat[off + c] * x[c];
    out[r] = s;
  }
  return out;
}

function applyLoRAQ(baseVec, x, lora) {
  const proj = lora?.layers?.get(0)?.q_proj;
  if (!proj) return baseVec;
  const out = Float32Array.from(baseVec);
  const rank = proj.rank || 1;
  const scale = proj.scale ?? 1;
  // input-major layout (Doppler inline manifest default): lora_a [D, rank], lora_b [rank, D]
  for (let r = 0; r < rank; r++) {
    let h = 0;
    for (let c = 0; c < D; c++) h += proj.a[c * rank + r] * x[c];
    for (let row = 0; row < D; row++) out[row] += scale * proj.b[r * D + row] * h;
  }
  return out;
}

function makeAdapterManifest(id, aData, bData, overrides = {}) {
  return {
    id,
    name: id,
    baseModel: MODEL_ID,
    rank: 1,
    alpha: 2,
    targetModules: ['q_proj'],
    tensors: [
      { name: 'layers.0.q_proj.lora_a', shape: [D, 1], dtype: 'f32', data: aData },
      { name: 'layers.0.q_proj.lora_b', shape: [1, D], dtype: 'f32', data: bData },
    ],
    ...overrides,
  };
}

const MANIFEST_A = makeAdapterManifest('adapter-a', [0.8, -0.5, 0.4, 0.7], [0.9, 0.3, -0.6, 0.5]);
const MANIFEST_B = makeAdapterManifest('adapter-b', [-0.6, 0.9, -0.3, 0.4], [-0.5, 0.8, 0.7, -0.4]);

// The first two tokens spell the prompt's number in base V, so all 32 differ.
const PROMPTS_32 = Array.from({ length: 32 }, (_, idx) => {
  const toks = [Math.floor(idx / V), idx % V];
  for (let j = 0; j < 1 + (idx % 4); j++) toks.push((idx * 5 + j * 3 + 1) % V);
  return toks.join(' ');
});
assert.equal(new Set(PROMPTS_32).size, 32, 'The 32 prompts must differ');

// Scores travel as their raw 32 bits. A decimal text with six digits would hide small differences.
const toBits = logits => Array.from(new Uint32Array(Float32Array.from(logits).buffer), b => b.toString(16)).join(',');
const fromBits = text => new Float32Array(Uint32Array.from(text.split(','), b => parseInt(b, 16)).buffer);

function parseTokens(prompt) {
  return String(prompt).trim().split(/\s+/).filter(Boolean).map(tok => {
    const n = Number(tok);
    return Number.isInteger(n) ? ((n % V) + V) % V : tok.length % V;
  });
}

function equalBitwiseScores(left, right) {
  if (left.length !== right.length) return false;
  for (let i = 0; i < left.length; i++) {
    if (!Object.is(left[i], right[i])) return false;
  }
  return true;
}

function createTinyDopplerFixture({ fault = FAULT } = {}) {
  let leftoverRef = null;
  let bitLeft = false;
  let directLeftover = null;
  const kvCache = {
    keys: [],
    values: [],
    tokens: [],
    clearCalls: 0,
    clear() {
      this.keys.length = 0;
      this.values.length = 0;
      this.tokens.length = 0;
      this.clearCalls += 1;
    },
    size() {
      return this.tokens.length;
    },
  };
  const loopSession = {
    dirty: false,
    resetCalls: 0,
    reset() {
      this.dirty = false;
      this.resetCalls += 1;
    },
  };
  const savedContexts = new WeakMap();

  const raw = {
    isLoaded: true,
    isGenerating: false,
    manifest: { modelId: MODEL_ID },
    modelConfig: { executionSchedule: { kind: 'fixed-loop' } },
    runtimeConfig: snapshotRuntimeConfig(),
    resolvedRuntimeSession: { id: `sha256:${'d'.repeat(64)}` },
    weights: new Map([['layer_0', { qProj: W_Q }]]),
    lora: null,
    currentSeqLen: 0,
    kvCache,
    loopSession,
    supportsGenerationContext: true,
    lastScores: null,
    lastReusedTokens: 0,
    tokenizer: {
      decode(ids) { return ids.join(' '); },
    },
    getStats() {
      return {
        kernelPathId: 'tiny-cpu-preflight',
        kernelPathSource: 'fixture',
        reusedPrefixTokens: this.lastReusedTokens,
        stopReason: 'eos-token',
        prefillTokens: this.currentSeqLen,
        tokensGenerated: 1,
      };
    },
    getKernelCapabilities() {
      return { hasF16: false, hasSubgroups: false, adapterInfo: { vendor: 'cpu-fixture' } };
    },
    setLoRAAdapter(adapter) {
      if (fault === 'leftover_adapter' && adapter === null && this.lora !== null) {
        leftoverRef = this.lora;
      } else if (adapter !== null) {
        leftoverRef = null;
      }
      if (fault === 'direct_switch_leftover') directLeftover = adapter !== null && this.lora !== null && adapter !== this.lora ? this.lora : null;
      if (fault === 'one_bit_left') bitLeft = adapter === null && (bitLeft || this.lora !== null);
      return InferencePipeline.prototype.setLoRAAdapter.call(this, adapter);
    },
    getActiveLoRA() {
      return this.lora;
    },
    resetGenerationState() {
      if (this.isGenerating) {
        throw new Error('InferencePipeline.resetGenerationState: cannot reset while generation is in progress');
      }
      if (fault === 'stale_cache_accepted') {
        this.currentSeqLen = 0;
        return;
      }
      this.kvCache.clear();
      this.loopSession.reset();
      this.currentSeqLen = 0;
    },
    resetToSeqLen(length) {
      if (length !== 0) throw new Error('fixed-loop only supports reset to 0');
      this.resetGenerationState();
    },
    createGenerationContext({ maxBytes }) {
      if (!Number.isSafeInteger(maxBytes) || maxBytes <= 0) throw new Error('invalid maxBytes');
      const state = { tokens: [], keys: [], values: [], adapterDigest: null, closed: false };
      const ctx = Object.freeze({
        getStats: () => Object.freeze({ cachedTokens: state.tokens.length, closed: state.closed }),
        close() {
          state.tokens = [];
          state.keys = [];
          state.values = [];
          state.adapterDigest = null;
          state.closed = true;
        },
      });
      savedContexts.set(ctx, state);
      return ctx;
    },
    _effectiveLoRA() {
      return this.lora ?? (fault === 'leftover_adapter' ? leftoverRef : null);
    },
    _forwardStep(tokens, generationContext = null) {
      const eff = this._effectiveLoRA();
      const activeDigest = this.lora?.identity?.digest ?? null;
      let reused = 0;
      let ctxState = null;

      if (generationContext) {
        ctxState = savedContexts.get(generationContext);
        if (!ctxState || ctxState.closed) throw new Error('Invalid or closed generation context');
        const adapterMatches = ctxState.adapterDigest === activeDigest;
        const allowStale = fault === 'stale_cache_accepted';
        if ((adapterMatches || allowStale)
          && ctxState.tokens.length > 0
          && tokens.length > ctxState.tokens.length
          && ctxState.tokens.every((t, idx) => t === tokens[idx])) {
          this.kvCache.tokens = [...ctxState.tokens];
          this.kvCache.keys = ctxState.keys.map(k => Float32Array.from(k));
          this.kvCache.values = ctxState.values.map(v => Float32Array.from(v));
          this.currentSeqLen = ctxState.tokens.length;
          reused = ctxState.tokens.length;
        } else {
          this.kvCache.clear();
          this.currentSeqLen = 0;
          reused = 0;
        }
      } else if (this.kvCache.tokens.length > 0
        && tokens.length > this.kvCache.tokens.length
        && this.kvCache.tokens.every((t, idx) => t === tokens[idx])) {
        reused = this.kvCache.tokens.length;
      } else {
        this.kvCache.clear();
        this.currentSeqLen = 0;
      }

      this.lastReusedTokens = reused;
      let lastLogits = null;
      for (let pos = reused; pos < tokens.length; pos++) {
        const x = EMBED[tokens[pos]];
        const q = applyLoRAQ(applyLoRAQ(matvec(W_Q, D, D, x), x, eff), x, directLeftover);
        const k = applyLoRAQ(applyLoRAQ(matvec(W_K, D, D, x), x, eff), x, directLeftover);
        const v = applyLoRAQ(applyLoRAQ(matvec(W_V, D, D, x), x, eff), x, directLeftover);
        this.kvCache.tokens.push(tokens[pos]);
        this.kvCache.keys.push(k);
        this.kvCache.values.push(v);
        this.loopSession.dirty = true;

        const n = this.kvCache.keys.length;
        const scores = new Float32Array(n);
        let maxS = -Infinity;
        for (let j = 0; j < n; j++) {
          let dot = 0;
          const kj = this.kvCache.keys[j];
          for (let c = 0; c < D; c++) dot += q[c] * kj[c];
          scores[j] = dot / Math.sqrt(D);
          if (scores[j] > maxS) maxS = scores[j];
        }
        let sumExp = 0;
        const probs = new Float32Array(n);
        for (let j = 0; j < n; j++) {
          probs[j] = Math.exp(scores[j] - maxS);
          sumExp += probs[j];
        }
        const ctxVec = new Float32Array(D);
        for (let j = 0; j < n; j++) {
          const w = probs[j] / sumExp;
          const vj = this.kvCache.values[j];
          for (let c = 0; c < D; c++) ctxVec[c] += w * vj[c];
        }
        const hidden = new Float32Array(D);
        for (let c = 0; c < D; c++) hidden[c] = x[c] + ctxVec[c];
        lastLogits = matvec(W_LM, V, D, hidden);
      }
      this.currentSeqLen = this.kvCache.tokens.length;
      if (ctxState) {
        ctxState.tokens = [...this.kvCache.tokens];
        ctxState.keys = this.kvCache.keys.map(k => Float32Array.from(k));
        ctxState.values = this.kvCache.values.map(v => Float32Array.from(v));
        ctxState.adapterDigest = activeDigest;
      }
      if (bitLeft) {
        // Change one score by one unit in its last place.
        const bits = new Uint32Array(lastLogits.buffer, lastLogits.byteOffset, 1);
        bits[0] += 1;
      }
      this.lastScores = lastLogits;
      let bestId = 0;
      for (let i = 1; i < V; i++) if (lastLogits[i] > lastLogits[bestId]) bestId = i;
      return { bestId, logits: lastLogits, reused };
    },
    async *generate(prompt, options = {}) {
      this.isGenerating = true;
      try {
        const toks = parseTokens(prompt);
        const { bestId, logits } = this._forwardStep(toks, options.generationContext ?? null);
        const scoreTag = toBits(logits);
        yield `${bestId}|${scoreTag}`;
      } finally {
        this.isGenerating = false;
      }
    },
    async generateTokenIds(prompt, options = {}) {
      this.isGenerating = true;
      try {
        const toks = parseTokens(prompt);
        const { bestId } = this._forwardStep(toks, options?.generationContext ?? null);
        await options?.onToken?.(bestId);
        return { tokenIds: [bestId], stats: this.getStats() };
      } finally {
        this.isGenerating = false;
      }
    },
    async unload() {
      this.isLoaded = false;
      this.lora = null;
      this.kvCache.clear();
      this.loopSession.reset();
      this.currentSeqLen = 0;
    },
  };

  const pipeline = scopePipelineShaders(raw, null);
  const handle = createModelHandle(pipeline, { modelId: MODEL_ID, manifestHash: MODEL_IDENTITY });
  const session = createScopedModelSession(handle);
  return { raw, pipeline, handle, session };
}

function createSerializedSwitchController(session, { fault = FAULT } = {}) {
  let busy = false;
  async function exclusive(fn) {
    if (busy) throw new Error('Switch or request already in progress on this session');
    busy = true;
    try {
      return await fn();
    } finally {
      busy = false;
    }
  }
  return {
    get isBusy() { return busy; },
    async switchToPrepared(prepared) {
      return exclusive(async () => {
        const t0 = performance.now();
        session.resetGenerationState();
        if (prepared === null) {
          await session.unloadLoRA();
          session.resetGenerationState();
        } else {
          await session.activatePreparedLoRA(prepared);
        }
        return performance.now() - t0;
      });
    },
    async switchToManifest(manifest, loadOptions = {}) {
      return exclusive(async () => {
        const t0 = performance.now();
        if (fault === 'halfway_switch_failure') {
          await session.unloadLoRA();
          session.resetGenerationState();
          await session.loadLoRA(manifest, loadOptions);
          return performance.now() - t0;
        }
        const prepared = await session.prepareLoRA(manifest, loadOptions);
        try {
          session.resetGenerationState();
          await session.activatePreparedLoRA(prepared);
        } finally {
          prepared.release();
        }
        return performance.now() - t0;
      });
    },
    async scorePrompt(prompt, { generationContext = null, resetBefore = true } = {}) {
      return exclusive(async () => {
        if (resetBefore && !generationContext) session.resetGenerationState();
        let text = '';
        for await (const ev of session.stream(prompt, generationContext ? { generationContext } : {})) {
          if (ev.type === 'text-delta') text += ev.text;
        }
        const [tokStr, scoreStr] = text.split('|');
        const logits = fromBits(scoreStr);
        return { token: Number(tokStr), logits };
      });
    },
  };
}

test('Check 1: 40 prepared switches stay under 1 second each and match exact reference scores after every switch', async () => {
  // Each reference comes from its own new session, so nothing left by one adapter can be in the reference of the other.
  // The sessions carry the planted fault too, as real code with a mistake would.
  const probe = PROMPTS_32[0];
  const referenceFor = async (manifest) => {
    const { session } = createTinyDopplerFixture();
    try {
      const ctl = createSerializedSwitchController(session);
      if (!manifest) return await ctl.scorePrompt(probe);
      const prepared = await session.prepareLoRA(manifest);
      try {
        await ctl.switchToPrepared(prepared);
        return await ctl.scorePrompt(probe);
      } finally {
        prepared.release();
      }
    } finally {
      await session.close();
    }
  };
  const refBase = await referenceFor(null);
  const refA = await referenceFor(MANIFEST_A);
  const refB = await referenceFor(MANIFEST_B);
  assert.ok(!equalBitwiseScores(refBase.logits, refA.logits), 'Reference A must differ from base');
  assert.ok(!equalBitwiseScores(refBase.logits, refB.logits), 'Reference B must differ from base');
  assert.ok(!equalBitwiseScores(refA.logits, refB.logits), 'Reference A must differ from B');

  const { session } = createTinyDopplerFixture();
  const ctl = createSerializedSwitchController(session);
  try {
    const prepA = await session.prepareLoRA(MANIFEST_A);
    const prepB = await session.prepareLoRA(MANIFEST_B);
    // Plain first, then this order again and again: it goes through all six kinds of switch.
    const toA = [prepA, 'adapter-a', refA], toB = [prepB, 'adapter-b', refB], toPlain = [null, null, refBase];
    const order = [toA, toPlain, toB, toA, toB, toPlain];
    const schedule = Array.from({ length: 40 }, (_, i) => order[i % order.length]);
    const timings = [];
    for (let i = 0; i < schedule.length; i++) {
      const [target, expectedName, expectedRef] = schedule[i];
      const ms = await ctl.switchToPrepared(target);
      timings.push(ms);
      assert.equal(session.activeLoRA, expectedName, `Switch ${i}: unexpected activeLoRA`);
      assert.ok(ms < 1000, `Switch ${i} exceeded 1s budget: ${ms.toFixed(3)} ms`);
      const observed = await ctl.scorePrompt(probe);
      assert.ok(
        equalBitwiseScores(observed.logits, expectedRef.logits),
        `Switch ${i} (target=${expectedName ?? 'plain'}): scores did not match reference`
      );
      assert.equal(observed.token, expectedRef.token);
    }
    assert.equal(timings.length, 40);
    prepA.release();
    prepB.release();
  } finally {
    await session.close();
  }
});

test('Check 2: 32 prompts on disabled base match clean base scores bit-for-bit after differing adapters', async () => {
  const { session } = createTinyDopplerFixture();
  const ctl = createSerializedSwitchController(session);
  try {
    const prepA = await session.prepareLoRA(MANIFEST_A);
    const prepB = await session.prepareLoRA(MANIFEST_B);

    const baseBefore = [];
    for (const p of PROMPTS_32) baseBefore.push(await ctl.scorePrompt(p));

    await ctl.switchToPrepared(prepA);
    let diffsA = 0;
    for (let i = 0; i < PROMPTS_32.length; i++) {
      const resA = await ctl.scorePrompt(PROMPTS_32[i]);
      if (!equalBitwiseScores(resA.logits, baseBefore[i].logits)) diffsA += 1;
    }
    assert.equal(diffsA, 32, 'Adapter A must move base scores on all 32 prompts');

    await ctl.switchToPrepared(prepB);
    let diffsB = 0;
    for (let i = 0; i < PROMPTS_32.length; i++) {
      const resB = await ctl.scorePrompt(PROMPTS_32[i]);
      if (!equalBitwiseScores(resB.logits, baseBefore[i].logits)) diffsB += 1;
    }
    assert.equal(diffsB, 32, 'Adapter B must move base scores on all 32 prompts');

    await ctl.switchToPrepared(null);
    assert.equal(session.activeLoRA, null);
    for (let i = 0; i < PROMPTS_32.length; i++) {
      const after = await ctl.scorePrompt(PROMPTS_32[i]);
      assert.ok(
        equalBitwiseScores(after.logits, baseBefore[i].logits),
        `Prompt ${i} disabled-base scores diverged from clean base after unload`
      );
      assert.equal(after.token, baseBefore[i].token);
    }
    prepA.release();
    prepB.release();
  } finally {
    await session.close();
  }
});

test('Check 3: KV cache from adapter A is refused under adapter B and plain base, matching cold replay bit-for-bit', async () => {
  const { raw, session } = createTinyDopplerFixture();
  const ctl = createSerializedSwitchController(session);
  try {
    const prepA = await session.prepareLoRA(MANIFEST_A);
    const prepB = await session.prepareLoRA(MANIFEST_B);
    const turn1 = '0 1 2';
    const turn2 = '0 1 2 3 4';

    const coldFixture = createTinyDopplerFixture({ fault: '' });
    const coldCtl = createSerializedSwitchController(coldFixture.session, { fault: '' });
    const coldPrepB = await coldFixture.session.prepareLoRA(MANIFEST_B);
    const coldBaseTurn2 = await coldCtl.scorePrompt(turn2);
    await coldCtl.switchToPrepared(coldPrepB);
    const coldBTurn2 = await coldCtl.scorePrompt(turn2);
    coldPrepB.release();
    await coldFixture.session.close();

    // Positive control: under the same adapter the saved words are used again.
    const same = session.createGenerationContext({ maxBytes: 4096 });
    await ctl.switchToPrepared(prepA);
    await ctl.scorePrompt(turn1, { generationContext: same });
    await ctl.scorePrompt(turn2, { generationContext: same });
    assert.equal(raw.lastReusedTokens, 3, 'Saved GenerationContext must be reused under the same adapter');
    same.close();

    const ctx = session.createGenerationContext({ maxBytes: 4096 });
    await ctl.switchToPrepared(prepA);
    await ctl.scorePrompt(turn1, { generationContext: ctx });
    assert.equal(raw.currentSeqLen, 3);
    assert.equal(raw.kvCache.size(), 3);

    // Doppler refuses prepared activation while tokens remain in the session.
    await assert.rejects(session.activatePreparedLoRA(prepB), /Reset generation state/);

    // Way in: reset before activating B; A's saved context must not be reused under B.
    await ctl.switchToPrepared(prepB);
    const continuedB = await ctl.scorePrompt(turn2, { generationContext: ctx });
    assert.equal(raw.lastReusedTokens, 0, 'Saved GenerationContext from adapter A must NOT be reused under adapter B');
    assert.ok(
      equalBitwiseScores(continuedB.logits, coldBTurn2.logits),
      'Continued turn under adapter B must match cold replay bit-for-bit'
    );

    // Way out: raw unloadLoRA() alone leaves currentSeqLen=3. Doppler's own generator clears its
    // working memory when an answer begins; this fixture doesn't, so the caller resets here.
    await ctl.switchToPrepared(prepA);
    await ctl.scorePrompt(turn1, { resetBefore: true });
    assert.equal(raw.kvCache.size(), 3);
    await session.unloadLoRA();
    assert.equal(raw.lora, null);
    assert.equal(raw.currentSeqLen, 3, 'Raw unloadLoRA() alone leaves currentSeqLen=3');
    session.resetGenerationState();
    const continuedBase = await ctl.scorePrompt(turn2, { resetBefore: false });
    assert.equal(raw.lastReusedTokens, 0, 'Working KV cache from adapter A must NOT be reused on plain base');
    assert.ok(
      equalBitwiseScores(continuedBase.logits, coldBaseTurn2.logits),
      'Continued turn on plain base must match cold base replay bit-for-bit'
    );

    // Saved context from A passed directly to plain base must not be reused.
    await ctl.switchToPrepared(prepA);
    await ctl.scorePrompt(turn1, { generationContext: ctx });
    await ctl.switchToPrepared(null);
    const ctxOnBase = await ctl.scorePrompt(turn2, { generationContext: ctx });
    assert.equal(raw.lastReusedTokens, 0, 'Saved GenerationContext from adapter A must NOT be reused on plain base');
    assert.ok(
      equalBitwiseScores(ctxOnBase.logits, coldBaseTurn2.logits),
      'GenerationContext replay on plain base must match cold base replay bit-for-bit'
    );

    ctx.close();
    prepA.release();
    prepB.release();
  } finally {
    await session.close();
  }
});

test('Check 4: Two sessions stay isolated, reset+switch blocks concurrent work, and a refused adapter leaves the old one in place', async () => {
  const s1 = createTinyDopplerFixture();
  const s2 = createTinyDopplerFixture();
  const c1 = createSerializedSwitchController(s1.session);
  const c2 = createSerializedSwitchController(s2.session);
  try {
    const p1A = await s1.session.prepareLoRA(MANIFEST_A);
    const p2B = await s2.session.prepareLoRA(MANIFEST_B);
    s1.session.resetGenerationState();
    s2.session.resetGenerationState();
    await assert.rejects(s1.session.activatePreparedLoRA(p2B), /another model owner/);

    await c1.switchToPrepared(p1A);
    await c2.switchToPrepared(p2B);
    const [r1, r2] = await Promise.all([c1.scorePrompt(PROMPTS_32[5]), c2.scorePrompt(PROMPTS_32[5])]);
    assert.equal(s1.session.activeLoRA, 'adapter-a');
    assert.equal(s2.session.activeLoRA, 'adapter-b');
    assert.ok(!equalBitwiseScores(r1.logits, r2.logits), 'Concurrent sessions with A and B must preserve distinct scores');

    const slowPrep = s1.session.prepareLoRA(MANIFEST_B);
    await assert.rejects(s1.session.stream(PROMPTS_32[0]).next(), /in progress/);
    const p1B = await slowPrep;
    const switching = c1.switchToPrepared(p1B);
    assert.equal(c1.isBusy, true);
    await assert.rejects(c1.scorePrompt(PROMPTS_32[0]), /already in progress/);
    await switching;
    await c1.switchToPrepared(p1A);

    const scoresABefore = [];
    for (const p of PROMPTS_32.slice(0, 8)) scoresABefore.push(await c1.scorePrompt(p));
    assert.equal(s1.session.activeLoRA, 'adapter-a');

    const badManifest = makeAdapterManifest('adapter-bad', [1, 0, 0, 0], [1, 0, 0, 0], {
      targetModules: ['up_proj'],
      tensors: [
        { name: 'layers.0.up_proj.lora_a', shape: [D, 1], dtype: 'f32', data: [1, 0, 0, 0] },
        { name: 'layers.0.up_proj.lora_b', shape: [1, D], dtype: 'f32', data: [1, 0, 0, 0] },
      ],
    });
    await assert.rejects(c1.switchToManifest(badManifest), /no compatible weight/);
    assert.equal(s1.session.activeLoRA, 'adapter-a', 'Halfway switch failure must leave old adapter A active');
    for (let i = 0; i < 8; i++) {
      const afterFail = await c1.scorePrompt(PROMPTS_32[i]);
      assert.ok(
        equalBitwiseScores(afterFail.logits, scoresABefore[i].logits),
        `Prompt ${i} lost adapter A scores after halfway switch failure`
      );
    }

    p1A.release();
    p1B.release();
    p2B.release();
  } finally {
    await s1.session.close();
    await s2.session.close();
  }
});

test('Check 5: Reploid serializes requests; after a failed switch it falls back to plain (provider reloads A; resident fails closed)', async () => {
  const idA = `sha256:${'1'.repeat(64)}`;
  const idB = `sha256:${'2'.repeat(64)}`;
  const makeEntry = (id, identity) => ({
    id,
    name: id,
    identity,
    baseModelIdentity: MODEL_IDENTITY,
    publication: { id },
    manifest: { id, name: id, version: '0.1.0', baseModel: MODEL_ID, weightsPath: `https://example.test/${id}.safetensors` },
  });
  const entryA = makeEntry('adapter-a', idA);
  const entryB = makeEntry('adapter-b', idB);
  const model = { id: MODEL_ID, identity: MODEL_IDENTITY, provider: 'doppler', availableAdapters: [entryA, entryB] };

  function makeMockHarness() {
    let activeLoRA = null;
    let maxInFlight = 0;
    let inFlight = 0;
    let failLoadB = false;
    let loadACount = 0;
    const session = {
      loaded: true,
      modelId: MODEL_ID,
      manifestHash: MODEL_HASH,
      deviceInfo: { vendor: 'cpu', architecture: 'fixture', device: 'fixture' },
      get activeLoRA() { return activeLoRA; },
      supports: feat => feat === 'generationContext',
      createGenerationContext: () => ({ close() {}, getStats: () => ({ allocatedBytes: 0, cachedTokens: 0 }) }),
      async resetGenerationState() {},
      async loadLoRA(manifest) {
        if (manifest.id === 'adapter-b' && failLoadB) throw new Error('simulated halfway load failure for B');
        if (manifest.id === 'adapter-a') loadACount += 1;
        activeLoRA = manifest.id;
      },
      async unloadLoRA() { activeLoRA = null; },
      async generate(messages) {
        inFlight += 1;
        maxInFlight = Math.max(maxInFlight, inFlight);
        try {
          await new Promise(resolve => setImmediate(resolve)); // leave room for an overlap to show
          const digest = activeLoRA === 'adapter-a' ? idA : activeLoRA === 'adapter-b' ? idB : null;
          return {
            outputText: `ok:${digest ?? 'base'}:${messages.at(-1)?.content ?? ''}`,
            evidence: {
              runtimeProfile: { model: { modelId: MODEL_ID, manifestHash: MODEL_HASH, activeAdapterDigest: digest } },
              stats: { generatedTokenCount: 1, stopReason: 'eos-token' },
            },
          };
        } finally {
          inFlight -= 1;
        }
      },
      async *stream(messages) {
        const out = `ok:base:${messages.at(-1)?.content ?? ''}`;
        yield { schema: 'doppler.generation-event/v1', type: 'text-delta', text: out };
        yield { schema: 'doppler.generation-event/v1', type: 'complete', outputText: out, generatedTokenCount: 1, stopReason: 'eos-token' };
      },
    };
    const service = { open: async () => session, close: async () => {} };
    const resolveAdapter = async sel => ({ manifest: structuredClone(sel.manifest), options: { weightsLayout: 'peft' } });
    const providerPolicy = {
      contextCache: { maxEntries: 4, maxBytes: 1024 * 1024, maxEntryBytes: 262144, idleMs: 60000 },
      adapterQualification: { messages: [{ role: 'user', content: 'qual' }], generation: { maxTokens: 4 } },
    };
    return {
      session,
      service,
      resolveAdapter,
      providerPolicy,
      get maxInFlight() { return maxInFlight; },
      get loadACount() { return loadACount; },
      set failLoadB(v) { failLoadB = v; },
    };
  }

  // 5a. Direct openScopedModelProvider: after a failed switch from retained A to B,
  // provider loses A and falls back to plain (activeAdapterIdentity=null), never serves
  // a mix, and the next request for A loads A cleanly again.
  const hProv = makeMockHarness();
  const provAc = new AbortController();
  const provider = await openScopedModelProvider({
    model,
    service: hProv.service,
    scope: 'direct-provider',
    signal: provAc.signal,
    generation: { maxTokens: 16, useChatTemplate: false },
    maxOutcomeCharacters: 4096,
    resolveAdapter: hProv.resolveAdapter,
    retainGovernedAdapter: true,
    providerPolicy: hProv.providerPolicy,
  });
  await provider.generate([{ role: 'user', content: 'retain-a' }], () => {}, { signal: provAc.signal, adapters: [entryA] });
  assert.equal(hProv.session.activeLoRA, 'adapter-a');
  assert.equal(provider.getActiveAdapterIdentity(), idA);
  const loadsBeforeFail = hProv.loadACount;

  hProv.failLoadB = true;
  await assert.rejects(
    provider.generate([{ role: 'user', content: 'try-b' }], () => {}, { signal: provAc.signal, adapters: [entryB] }),
    /simulated halfway load failure for B/
  );
  assert.equal(hProv.session.activeLoRA, null);
  assert.equal(provider.getActiveAdapterIdentity(), null);
  assert.equal(provider.isReady(), true);

  const plainRes = await provider.generate([{ role: 'user', content: 'plain-after-fail' }], () => {}, { signal: provAc.signal, adapters: [] });
  assert.deepEqual(plainRes.adapterIdentities, []);
  const reloadedA = await provider.generate([{ role: 'user', content: 'after-fail-a' }], () => {}, { signal: provAc.signal, adapters: [entryA] });
  assert.deepEqual(reloadedA.adapterIdentities, [idA]);
  assert.equal(reloadedA.content, `ok:${idA}:after-fail-a`);
  assert.equal(hProv.loadACount, loadsBeforeFail + 1);
  provider.close();

  // 5b. Wrapped in createResidentExecution: concurrent requests serialize (maxInFlight=1),
  // and an unrecovered loadLoRA failure drops A and retires the session (fails closed).
  const hRes = makeMockHarness();
  const resident = createResidentExecution({
    service: hRes.service,
    model: { ...model, adapters: [entryA, entryB] },
    generation: { maxTokens: 16, useChatTemplate: false },
    maxOutcomeCharacters: 4096,
    acquireStorage: async () => async () => {},
    openProvider: opts => openScopedModelProvider({
      ...opts,
      model,
      resolveAdapter: hRes.resolveAdapter,
      retainGovernedAdapter: true,
      providerPolicy: hRes.providerPolicy,
    }),
  });
  await resident.prepare();
  const ac = new AbortController();
  const [resA, resBase] = await Promise.all([
    resident.generate([{ role: 'user', content: 'm1' }], () => {}, { signal: ac.signal, adapters: [entryA] }),
    resident.generate([{ role: 'user', content: 'm2' }], () => {}, { signal: ac.signal, adapters: [] }),
  ]);
  assert.equal(hRes.maxInFlight, 1);
  assert.deepEqual(resA.adapterIdentities, [idA]);
  assert.deepEqual(resBase.adapterIdentities, []);

  await resident.generate([{ role: 'user', content: 'retain-a' }], () => {}, { signal: ac.signal, adapters: [entryA] });
  assert.equal(hRes.session.activeLoRA, 'adapter-a');
  hRes.failLoadB = true;
  await assert.rejects(
    resident.generate([{ role: 'user', content: 'try-b' }], () => {}, { signal: ac.signal, adapters: [entryB] }),
    /simulated halfway load failure for B/
  );
  assert.equal(hRes.session.activeLoRA, null);
  assert.equal(resident.getState().activeAdapterIdentity, null);
  assert.equal(resident.getState().ready, false);
  await resident.close();
});
