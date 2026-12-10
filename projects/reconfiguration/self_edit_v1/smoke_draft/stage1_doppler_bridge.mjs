#!/usr/bin/env node
/**
 * stage1_doppler_bridge.mjs
 * Resident JSONL stdio worker for clocksmith/doppler (Node 20+ with WebGPU).
 *
 * Keeps ONE resident Doppler Run/session alive per process so Gate 3 can detect
 * cross-request Gated DeltaNet recurrent state bleed and seqLen shrink bugs,
 * while Gate 4 spawns a separate OS process with an isolated --cache-dir to
 * verify fresh-process patch reload parity.
 */

import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';
import { pathToFileURL } from 'node:url';

function parseArgs(argv) {
  const args = { modelDir: null, cacheDir: null, dopplerEntry: process.env.DOPPLER_ENTRY || 'doppler-gpu' };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--model-dir') args.modelDir = argv[++i];
    else if (k === '--cache-dir') args.cacheDir = argv[++i];
    else if (k === '--doppler-entry') args.dopplerEntry = argv[++i];
  }
  if (!args.modelDir || !args.cacheDir) {
    throw new Error('Usage: node stage1_doppler_bridge.mjs --model-dir <dir> --cache-dir <dir> [--doppler-entry <path|pkg>]');
  }
  return args;
}

async function loadDopplerBindings(entry) {
  const specifier = (entry.startsWith('.') || entry.startsWith('/'))
    ? pathToFileURL(path.resolve(entry)).href
    : entry;
  const mod = await import(specifier);

  // Optional direct import for target-sequence-scoring when running against a local doppler checkout.
  let scoringMod = null;
  if (entry.startsWith('.') || entry.startsWith('/')) {
    const baseDir = path.dirname(path.resolve(entry));
    const candidate = path.join(baseDir, 'inference', 'target-sequence-scoring.js');
    if (fs.existsSync(candidate)) {
      scoringMod = await import(pathToFileURL(candidate).href);
    }
  }
  return { mod, scoringMod };
}

class ResidentDopplerSession {
  constructor(modelDir, cacheDir, bindings) {
    this.modelDir = path.resolve(modelDir);
    this.cacheDir = path.resolve(cacheDir);
    this.mod = bindings.mod;
    this.scoringMod = bindings.scoringMod;
    this.session = null;
  }

  async init() {
    fs.mkdirSync(this.cacheDir, { recursive: true });
    // Adapter boundary for clocksmith/doppler 0.7.x Rig/Run or createSession entrypoints.
    // Fails closed if neither surface is exported so benchmark runs never fall back to mocks.
    if (typeof this.mod.createSession === 'function') {
      this.session = await this.mod.createSession({
        modelPath: this.modelDir,
        cacheDir: this.cacheDir,
        dtypePolicy: 'checkpoint-exact', // Preserve BF16 weights + F32 A_log / dt_bias
      });
      return;
    }
    if (this.mod.Rig && this.mod.Run) {
      const capsule = await this.mod.Rig.prepare({
        modelPath: this.modelDir,
        cacheDir: this.cacheDir,
        preserveFp32Gates: true,
      });
      this.session = await this.mod.Run.open(capsule);
      return;
    }
    throw new Error(
      `Unsupported Doppler entrypoint exports (${Object.keys(this.mod).join(', ')}). ` +
      'Expose createSession() or { Rig, Run } from DOPPLER_ENTRY.'
    );
  }

  /**
   * Teacher-forced prefill scoring on exact token IDs.
   * Writes full [T, V] float32 logits to outLogitsPath when requested (Gate 2 & Gate 4),
   * and returns per-token target log-probabilities (Gate 3).
   */
  async scoreTokens({ tokenIds, outLogitsPath, applyTempOverlayPath = null }) {
    if (!Array.isArray(tokenIds) || tokenIds.length < 2) {
      throw new Error('scoreTokens requires tokenIds array of length >= 2');
    }

    if (applyTempOverlayPath) {
      if (typeof this.session.applyOverlay !== 'function') {
        throw new Error('Session does not expose applyOverlay() for in-session overlay reset check');
      }
      await this.session.applyOverlay(applyTempOverlayPath);
    }

    let result;
    try {
      const scoreFn = this.session.scoreTargetSequence
        || (this.scoringMod && this.scoringMod.scoreTargetSequence);
      if (typeof scoreFn !== 'function') {
        throw new Error('scoreTargetSequence not found on resident session or target-sequence-scoring.js');
      }
      result = await scoreFn.call(this.session, {
        session: this.session,
        tokenIds,
        returnFullLogits: Boolean(outLogitsPath),
      });
    } finally {
      if (applyTempOverlayPath && typeof this.session.clearOverlay === 'function') {
        await this.session.clearOverlay();
      }
    }

    const targetLogprobs = Array.from(result.tokenLogprobs || result.targetLogprobs || []);
    if (targetLogprobs.length !== tokenIds.length - 1) {
      throw new Error(
        `Expected ${tokenIds.length - 1} target token logprobs, got ${targetLogprobs.length}`
      );
    }

    let vocabSize = result.vocabSize || 0;
    if (outLogitsPath) {
      if (!(result.logitsF32 instanceof Float32Array)) {
        throw new Error('returnFullLogits=true must return result.logitsF32 as Float32Array');
      }
      vocabSize = result.vocabSize || (result.logitsF32.length / (tokenIds.length - 1));
      const byteView = Buffer.from(
        result.logitsF32.buffer,
        result.logitsF32.byteOffset,
        result.logitsF32.byteLength
      );
      fs.writeFileSync(outLogitsPath, byteView);
    }

    return {
      seqLen: tokenIds.length,
      vocabSize,
      targetLogprobs,
    };
  }

  /**
   * Single-sequence autoregressive generation returning exact token IDs and EOS termination status.
   */
  async generate({ promptTokenIds, maxNewTokens, temperature, topP, seed, eosTokenIds }) {
    if (typeof this.session.generateTokens !== 'function' && typeof this.session.generate !== 'function') {
      throw new Error('Resident session must expose generateTokens() or generate()');
    }
    const genFn = this.session.generateTokens || this.session.generate;
    const t0 = performance.now();
    const out = await genFn.call(this.session, {
      promptTokenIds,
      maxNewTokens,
      temperature,
      topP,
      seed,
      eosTokenIds,
      stopOnEos: true,
    });
    const elapsedMs = performance.now() - t0;

    const outputTokenIds = Array.from(out.outputTokenIds || out.tokenIds || []);
    const eosSet = new Set(eosTokenIds || []);
    const lastTok = outputTokenIds.length > 0 ? outputTokenIds[outputTokenIds.length - 1] : null;
    const hitEos = Boolean(out.hitEos ?? (lastTok !== null && eosSet.has(lastTok)));

    return {
      outputTokenIds,
      hitEos,
      elapsedMs,
      peakVramBytes: out.peakVramBytes ?? null,
    };
  }

  async close() {
    if (this.session && typeof this.session.close === 'function') {
      await this.session.close();
    }
  }
}

async function main() {
  const args = parseArgs(process.argv);
  const bindings = await loadDopplerBindings(args.dopplerEntry);
  const runner = new ResidentDopplerSession(args.modelDir, args.cacheDir, bindings);
  await runner.init();

  const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  const send = (obj) => process.stdout.write(`${JSON.stringify(obj)}\n`);

  send({ ready: true, pid: process.pid, modelDir: runner.modelDir, cacheDir: runner.cacheDir });

  for await (const line of rl) {
    if (!line.trim()) continue;
    let req;
    try {
      req = JSON.parse(line);
    } catch (err) {
      send({ id: null, ok: false, error: `Invalid JSON: ${err.message}` });
      continue;
    }

    try {
      if (req.cmd === 'ping') {
        send({ id: req.id, ok: true, pid: process.pid });
      } else if (req.cmd === 'score_tokens') {
        const data = await runner.scoreTokens(req.params);
        send({ id: req.id, ok: true, data });
      } else if (req.cmd === 'generate') {
        const data = await runner.generate(req.params);
        send({ id: req.id, ok: true, data });
      } else if (req.cmd === 'shutdown') {
        await runner.close();
        send({ id: req.id, ok: true });
        process.exit(0);
      } else {
        throw new Error(`Unknown command: ${req.cmd}`);
      }
    } catch (err) {
      send({ id: req.id, ok: false, error: err.stack || err.message });
    }
  }
}

main().catch((err) => {
  process.stderr.write(`stage1_doppler_bridge fatal: ${err.stack || err.message}\n`);
  process.exit(1);
});

