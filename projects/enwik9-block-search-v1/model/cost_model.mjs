import crypto from 'node:crypto';
import {
  ALL_FEATURE_NAMES,
  STATIC_FEATURE_NAMES,
  featureSchemaIdentity,
  featureVector,
  sha256Buffer,
} from './features.mjs';

export const COST_MODEL_SCHEMA = 'enwik9.cost-model.v1';

// Locked corpus partition offsets from PLAN.md (informational metadata only;
// this module NEVER reads any corpus file directly).
export const LOCKED_PARTITION = Object.freeze({
  C0_calibration_10m: Object.freeze({ start: 0, end: 3_000_000 }),
  RESERVED_independent_vocab_10m: Object.freeze({ start: 3_000_000, end: 10_000_000 }),
  M2_train_100m: Object.freeze([
    Object.freeze({ start: 10_485_760, end: 16_777_216 }),
    Object.freeze({ start: 22_020_096, end: 28_311_552 }),
  ]),
  M2_cal_100m: Object.freeze({ start: 28_311_552, end: 33_554_432 }),
  H1_sealed_100m: Object.freeze({ start: 16_777_216, end: 21_777_216 }),
  H2_sealed_100m: Object.freeze({ start: 33_554_432, end: 41_943_040 }),
  H3_sealed_100m: Object.freeze({ start: 67_108_864, end: 83_886_080 }),
});

export function assertIndependentBlockMode(descriptor) {
  if (!descriptor || typeof descriptor !== 'object') {
    throw new Error('fail-closed: missing strategy descriptor');
  }
  const mode = descriptor.stream_mode;
  if (mode !== 'independent_block') {
    throw new Error(
      `fail-closed: cost model & block memoization require stream_mode="independent_block", got "${String(mode)}"`,
    );
  }
  if (descriptor.independent_block_only === false) {
    throw new Error('fail-closed: independent_block_only=false cannot use block cost model');
  }
}

export function candidateKey(candidate) {
  if (!candidate || typeof candidate !== 'object') {
    throw new Error('invalid candidate object');
  }
  const { backend, transform, token_count, word_count, min_word } = candidate;
  const levels = { zlib: [6, 9], bz2: [9], lzma: [6, 99] };
  if (Object.keys(candidate).sort().join() !== 'backend,min_word,token_count,transform,word_count' ||
      !backend || Object.keys(backend).sort().join() !== 'kind,level' ||
      !Object.hasOwn(levels, backend.kind) || !levels[backend.kind].includes(backend.level) ||
      !['raw', 'tokens', 'field_demux'].includes(transform) || word_count !== 0 || min_word !== 5 ||
      !(transform === 'tokens' ? [16, 32, 48, 64].includes(token_count) : token_count === 0)) {
    throw new Error('candidate outside the frozen E1b pool');
  }
  const bkey = backend.kind + backend.level;
  if (transform === 'tokens') return 'tok' + token_count + ':' + bkey;
  return `${transform}:${bkey}`;
}

export function canonicalJson(value) {
  if (value === null || typeof value !== 'object') {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map((v) => canonicalJson(v)).join(',')}]`;
  }
  const keys = Object.keys(value).sort();
  return `{${keys.map((k) => `${JSON.stringify(k)}:${canonicalJson(value[k])}`).join(',')}}`;
}

// Exact dense linear solver via Gaussian elimination with partial pivoting (float64).
function solveLinearSystem(A, b) {
  const n = b.length;
  const M = Array.from({ length: n }, (_, i) => {
    const row = new Float64Array(n + 1);
    for (let j = 0; j < n; j++) row[j] = A[i][j];
    row[n] = b[i];
    return row;
  });

  for (let col = 0; col < n; col++) {
    let pivotRow = col;
    let pivotVal = Math.abs(M[col][col]);
    for (let r = col + 1; r < n; r++) {
      const v = Math.abs(M[r][col]);
      if (v > pivotVal) {
        pivotVal = v;
        pivotRow = r;
      }
    }
    if (pivotVal < 1e-12) {
      throw new Error(`singular ridge matrix at col ${col}`);
    }
    if (pivotRow !== col) {
      const tmp = M[col];
      M[col] = M[pivotRow];
      M[pivotRow] = tmp;
    }
    const diag = M[col][col];
    for (let r = col + 1; r < n; r++) {
      const factor = M[r][col] / diag;
      if (factor === 0) continue;
      for (let j = col; j <= n; j++) {
        M[r][j] -= factor * M[col][j];
      }
    }
  }

  const x = new Array(n).fill(0);
  for (let r = n - 1; r >= 0; r--) {
    let sum = M[r][n];
    for (let j = r + 1; j < n; j++) {
      sum -= M[r][j] * x[j];
    }
    x[r] = sum / M[r][r];
  }
  return x;
}

// Fits Ridge regression with unpenalized intercept (index 0) on standardized features X.
function fitRidge(X, y, lambda) {
  const n = X.length;
  const d = X[0].length;
  const p = d + 1;
  const XtX = Array.from({ length: p }, () => new Float64Array(p));
  const Xty = new Float64Array(p);

  for (let i = 0; i < n; i++) {
    const xi = X[i];
    const yi = y[i];
    XtX[0][0] += 1;
    Xty[0] += yi;
    for (let j = 0; j < d; j++) {
      const xj = xi[j];
      XtX[0][j + 1] += xj;
      XtX[j + 1][0] += xj;
      Xty[j + 1] += xj * yi;
      for (let k = j; k < d; k++) {
        XtX[j + 1][k + 1] += xj * xi[k];
      }
    }
  }
  for (let j = 1; j < p; j++) {
    for (let k = 0; k < j; k++) {
      XtX[j][k] = XtX[k][j];
    }
    XtX[j][j] += lambda;
  }
  // Tiny intercept jitter only if degenerate
  XtX[0][0] += 1e-9;

  const w = solveLinearSystem(XtX, Xty);
  return {
    intercept: w[0],
    weights: w.slice(1),
  };
}

function predictDot(model, z) {
  let out = model.intercept;
  const w = model.weights;
  for (let j = 0; j < w.length; j++) {
    out += w[j] * z[j];
  }
  return out;
}

function computeStandardizer(vectors) {
  const n = vectors.length;
  const d = vectors[0].length;
  const mean = new Array(d).fill(0);
  const std = new Array(d).fill(0);

  for (let i = 0; i < n; i++) {
    const v = vectors[i];
    for (let j = 0; j < d; j++) {
      mean[j] += v[j];
    }
  }
  for (let j = 0; j < d; j++) {
    mean[j] /= n;
  }
  for (let i = 0; i < n; i++) {
    const v = vectors[i];
    for (let j = 0; j < d; j++) {
      const diff = v[j] - mean[j];
      std[j] += diff * diff;
    }
  }
  for (let j = 0; j < d; j++) {
    const s = Math.sqrt(std[j] / Math.max(1, n));
    std[j] = s > 1e-9 ? s : 1.0;
  }
  return { mean, std };
}

function standardize(vec, stdz) {
  const out = new Array(vec.length);
  for (let j = 0; j < vec.length; j++) {
    out[j] = (vec[j] - stdz.mean[j]) / stdz.std[j];
  }
  return out;
}

// Exact finite-sample split-conformal quantile: ceil((n + 1) * (1 - alpha))-th order statistic.
// Fail-closed: if rank > n (i.e. n < ceil((1 - alpha) / alpha)), finite-sample coverage is
// mathematically unachievable and we return null so the arm stays uncalibrated (never pruned).
export function conformalQuantile(values, alpha) {
  if (!Array.isArray(values) || values.length === 0) {
    return null;
  }
  const n = values.length;
  const rank = Math.ceil((n + 1) * (1 - alpha));
  if (rank > n) {
    return null;
  }
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.max(1, rank) - 1];
}

export function minConformalCalSamples(alpha) {
  if (!(alpha > 0 && alpha < 0.5)) {
    throw new Error(`alpha must be in (0, 0.5), got ${alpha}`);
  }
  return Math.ceil((1 - alpha) / alpha);
}

function validateRow(row) {
  if (!row || typeof row !== 'object') {
    throw new Error('row must be an object');
  }
  if (typeof row.block_sha256 !== 'string' || !/^[0-9a-f]{64}$/.test(row.block_sha256)) {
    throw new Error('row missing valid block_sha256');
  }
  if (!Number.isSafeInteger(row.block_bytes) || row.block_bytes <= 0) {
    throw new Error(`row has invalid block_bytes: ${row.block_bytes}`);
  }
  if (!Number.isSafeInteger(row.payload_bytes) || row.payload_bytes < 0) {
    throw new Error(`row has invalid payload_bytes: ${row.payload_bytes}`);
  }
  if (!row.candidate) {
    throw new Error('row missing candidate');
  }
}

function getFeatureRecord(featuresByBlock, blockSha) {
  const rec = featuresByBlock instanceof Map
    ? featuresByBlock.get(blockSha)
    : featuresByBlock[blockSha];
  if (!rec || rec.block_sha256 !== blockSha) {
    throw new Error(`missing feature record for block_sha256=${blockSha}`);
  }
  return rec;
}

export function fitCostModel({
  trainRows,
  calRows,
  featuresByBlock,
  portfolioBinding = null,
  config = {},
}) {
  if (!Array.isArray(trainRows) || trainRows.length === 0) {
    throw new Error('trainRows must be non-empty');
  }
  if (!Array.isArray(calRows) || calRows.length === 0) {
    throw new Error('calRows must be non-empty');
  }

  const includeProbe = config.includeProbe !== false;
  const featureNames = includeProbe ? [...ALL_FEATURE_NAMES] : [...STATIC_FEATURE_NAMES];
  const alpha = config.alpha ?? 0.02; // 98% one-sided lower coverage nominal
  const safetyMargin = config.safetyMargin ?? 0.0; // >= 0: conservative margin on LCB pruning
  const lambda = config.lambda ?? 1.0;
  const minTrainSamples = config.minTrainSamples ?? 12;
  const minCalSamples = config.minCalSamples ?? 8;
  const minEvalArms = config.minEvalArms ?? 1;
  const auditRate = config.auditRate ?? 0.10;
  const auditSeed = String(config.auditSeed ?? 'enwik9-m2-audit-v1');

  if (!(alpha > 0 && alpha < 0.5)) {
    throw new Error(`alpha must be in (0, 0.5), got ${alpha}`);
  }
  if (!(safetyMargin >= 0 && safetyMargin < 1)) {
    throw new Error(`safetyMargin must be in [0, 1) (conservative), got ${safetyMargin}`);
  }
  if (!Number.isSafeInteger(minEvalArms) || minEvalArms < 1) throw new Error('invalid anchor count');
  if (!(auditRate >= 0 && auditRate <= 1)) {
    throw new Error(`auditRate must be in [0, 1], got ${auditRate}`);
  }

  // Enforce strict block disjointness between trainRows and calRows (zero conformal leakage!)
  // and reject duplicate (block_sha256, candidate_key) rows within either split.
  const trainBlocks = new Set();
  const trainPairs = new Set();
  for (const r of trainRows) {
    validateRow(r);
    const pairKey = `${r.block_sha256}:${candidateKey(r.candidate)}`;
    if (trainPairs.has(pairKey)) {
      throw new Error(`duplicate train row for ${pairKey}`);
    }
    trainPairs.add(pairKey);
    trainBlocks.add(r.block_sha256);
  }
  const calBlocks = new Set();
  const calPairs = new Set();
  for (const r of calRows) {
    validateRow(r);
    if (trainBlocks.has(r.block_sha256)) {
      throw new Error(`leakage violation: block_sha256=${r.block_sha256} appears in both trainRows and calRows`);
    }
    const pairKey = `${r.block_sha256}:${candidateKey(r.candidate)}`;
    if (calPairs.has(pairKey)) {
      throw new Error(`duplicate cal row for ${pairKey}`);
    }
    calPairs.add(pairKey);
    calBlocks.add(r.block_sha256);
  }

  // Fit feature standardizer strictly on unique train blocks (zero calibration leakage)
  const uniqueTrainVecs = [];
  for (const sha of trainBlocks) {
    uniqueTrainVecs.push(featureVector(getFeatureRecord(featuresByBlock, sha), featureNames));
  }
  const standardizer = computeStandardizer(uniqueTrainVecs);

  // Also record calibration-set feature distribution (for blind shift diagnostic, zero label use)
  const uniqueCalVecs = [];
  for (const sha of calBlocks) {
    uniqueCalVecs.push(featureVector(getFeatureRecord(featuresByBlock, sha), featureNames));
  }
  const calDistribution = computeStandardizer(uniqueCalVecs);

  const trainByArm = new Map();
  for (const r of trainRows) {
    const key = candidateKey(r.candidate);
    if (!trainByArm.has(key)) trainByArm.set(key, []);
    trainByArm.get(key).push(r);
  }
  const calByArm = new Map();
  for (const r of calRows) {
    const key = candidateKey(r.candidate);
    if (!calByArm.has(key)) calByArm.set(key, []);
    calByArm.get(key).push(r);
  }

  const allArmKeys = [...new Set([...trainByArm.keys(), ...calByArm.keys()])].sort();
  const requiredCalForAlpha = minConformalCalSamples(alpha);
  const effectiveMinCal = Math.max(minCalSamples, requiredCalForAlpha);
  const arms = {};

  for (const key of allArmKeys) {
    const tRows = trainByArm.get(key) || [];
    const cRows = calByArm.get(key) || [];
    const conformalRank = Math.ceil((cRows.length + 1) * (1 - alpha));
    if (tRows.length < minTrainSamples || cRows.length < effectiveMinCal || conformalRank > cRows.length) {
      arms[key] = {
        calibrated: false,
        reason: `insufficient samples for finite-sample calibration (train=${tRows.length}/${minTrainSamples}, cal=${cRows.length}/${effectiveMinCal}, rank=${conformalRank})`,
        n_train: tRows.length,
        n_cal: cRows.length,
        required_cal_for_alpha: requiredCalForAlpha,
      };
      continue;
    }

    const Xtr = tRows.map((r) =>
      standardize(featureVector(getFeatureRecord(featuresByBlock, r.block_sha256), featureNames), standardizer),
    );
    const yBpb = tRows.map((r) => (r.payload_bytes * 8) / r.block_bytes);
    const yLogWall = tRows.map((r) => Math.log1p(Math.max(0, Number(r.wall_ns ?? 0)) / r.block_bytes));

    const bpbModel = fitRidge(Xtr, yBpb, lambda);
    const wallModel = fitRidge(Xtr, yLogWall, lambda);

    // Compute train residual scale (RMSE with safe floor)
    let sqErr = 0;
    for (let i = 0; i < Xtr.length; i++) {
      const err = predictDot(bpbModel, Xtr[i]) - yBpb[i];
      sqErr += err * err;
    }
    const scaleBpb = Math.max(1e-3, Math.sqrt(sqErr / Xtr.length));

    // Split-conformal calibration strictly on disjoint calRows:
    // One-sided lower residual: r = (y_hat - y_true) / scaleBpb.
    // When r > 0, y_hat over-predicted y_true (risk of false pruning).
    // Quantile q_lower ensures P(y_true >= y_hat - q_lower * scaleBpb) >= 1 - alpha under exchangeability.
    const oneSidedResiduals = [];
    const absResiduals = [];
    let calAbsErrSum = 0;
    for (const r of cRows) {
      const z = standardize(featureVector(getFeatureRecord(featuresByBlock, r.block_sha256), featureNames), standardizer);
      const yHat = predictDot(bpbModel, z);
      const yTrue = (r.payload_bytes * 8) / r.block_bytes;
      const diff = yHat - yTrue;
      oneSidedResiduals.push(diff / scaleBpb);
      absResiduals.push(Math.abs(diff) / scaleBpb);
      calAbsErrSum += Math.abs(diff);
    }

    const qLowerRaw = conformalQuantile(oneSidedResiduals, alpha);
    const qTwoSidedRaw = conformalQuantile(absResiduals, alpha);
    if (qLowerRaw === null || qTwoSidedRaw === null) {
      arms[key] = {
        calibrated: false,
        reason: `conformal quantile undefined (rank=${conformalRank} > n_cal=${cRows.length})`,
        n_train: tRows.length,
        n_cal: cRows.length,
        required_cal_for_alpha: requiredCalForAlpha,
      };
      continue;
    }
    const qLower = Math.max(0, qLowerRaw);
    const qTwoSided = Math.max(0, qTwoSidedRaw);

    arms[key] = {
      calibrated: true,
      n_train: tRows.length,
      n_cal: cRows.length,
      conformal_rank: conformalRank,
      bpb_model: bpbModel,
      wall_ns_per_byte_log_model: wallModel,
      scale_bpb: scaleBpb,
      q_lower: qLower,
      q_two_sided: qTwoSided,
      cal_mae_bpb: calAbsErrSum / cRows.length,
    };
  }

  const schemaInfo = featureSchemaIdentity({ includeProbe });
  if (portfolioBinding !== null && !/^[0-9a-f]{64}$/.test(portfolioBinding)) {
    throw new Error('invalid codec and recipe digest');
  }
  const body = {
    schema: COST_MODEL_SCHEMA,
    portfolio_binding: portfolioBinding,
    stream_mode: 'independent_block',
    independent_block_only: true,
    feature_schema: schemaInfo,
    feature_names: featureNames,
    config: {
      includeProbe,
      alpha,
      safetyMargin,
      lambda,
      minTrainSamples,
      minCalSamples,
      requiredCalForAlpha,
      effectiveMinCal,
      minEvalArms,
      auditRate,
      auditSeed,
    },
    standardizer,
    cal_distribution: calDistribution,
    train_unique_blocks: trainBlocks.size,
    cal_unique_blocks: calBlocks.size,
    train_block_sha256s: [...trainBlocks].sort(),
    cal_block_sha256s: [...calBlocks].sort(),
    arms,
  };
  const modelSha256 = sha256Buffer(Buffer.from(canonicalJson(body), 'utf8'));
  return { ...body, model_sha256: modelSha256 };
}

export function serializeCostModel(model) {
  return `${JSON.stringify(model, null, 2)}\n`;
}

export function deserializeCostModel(jsonText) {
  const parsed = JSON.parse(jsonText);
  if (parsed.schema !== COST_MODEL_SCHEMA) {
    throw new Error(`unexpected cost model schema: ${parsed.schema}`);
  }
  assertIndependentBlockMode(parsed);
  const expectedSha = parsed.model_sha256;
  const copy = { ...parsed };
  delete copy.model_sha256;
  const actualSha = sha256Buffer(Buffer.from(canonicalJson(copy), 'utf8'));
  if (actualSha !== expectedSha) {
    throw new Error(`cost model digest mismatch: expected ${expectedSha}, got ${actualSha}`);
  }
  if (parsed.feature_schema?.feature_schema_sha256 !==
      featureSchemaIdentity({ includeProbe: parsed.config.includeProbe }).feature_schema_sha256) {
    throw new Error('feature implementation changed since training');
  }
  return parsed;
}

export function predictArmForBlock(model, featureRecord, candidate) {
  assertIndependentBlockMode(model);
  const key = candidateKey(candidate);
  const blockBytes = Number(featureRecord.block_bytes);
  const arm = model.arms[key];

  if (!arm || !arm.calibrated) {
    // Fail-closed: uncalibrated / unseen arm is NEVER pruned (lower_bytes = 0)
    return {
      candidate_key: key,
      calibrated: false,
      pred_bytes: blockBytes,
      lower_bytes: 0,
      upper_bytes: blockBytes,
      pred_wall_ns: 0,
      pred_bpb: 8.0,
    };
  }

  const vec = featureVector(featureRecord, model.feature_names);
  const z = standardize(vec, model.standardizer);

  // Lower floor 0.0 only (no artificial upper clamp — small partial tail blocks with codec
  // framing can legitimately exceed 8.5 bpb).
  const predBpb = Math.max(0.0, predictDot(arm.bpb_model, z));
  const lowerBpb = Math.max(0.0, predBpb - arm.q_lower * arm.scale_bpb);
  const upperBpb = Math.max(predBpb, predBpb + arm.q_two_sided * arm.scale_bpb);

  const logWallPerByte = Math.max(0.0, predictDot(arm.wall_ns_per_byte_log_model, z));
  const predWallNs = Math.max(0, Math.round(Math.expm1(logWallPerByte) * blockBytes));

  return {
    candidate_key: key,
    calibrated: true,
    pred_bytes: Math.max(0, Math.round((predBpb * blockBytes) / 8)),
    lower_bytes: Math.max(0, Math.floor((lowerBpb * blockBytes) / 8)),
    upper_bytes: Math.ceil((upperBpb * blockBytes) / 8),
    pred_wall_ns: predWallNs,
    pred_bpb: predBpb,
    lower_bpb: lowerBpb,
    upper_bpb: upperBpb,
  };
}

export function computeFeatureShiftZ(model, featureRecords) {
  if (!featureRecords.length) return { max_abs_z: 0, mean_abs_z: 0 };
  const names = model.feature_names;
  const dist = model.cal_distribution || model.standardizer;
  let maxZ = 0;
  let sumZ = 0;
  let count = 0;
  for (const rec of featureRecords) {
    const v = featureVector(rec, names);
    for (let j = 0; j < v.length; j++) {
      const z = Math.abs((v[j] - dist.mean[j]) / dist.std[j]);
      if (z > maxZ) maxZ = z;
      sumZ += z;
      count++;
    }
  }
  return {
    max_abs_z: maxZ,
    mean_abs_z: count > 0 ? sumZ / count : 0,
  };
}

export const compareText = (a, b) => a < b ? -1 : a > b ? 1 : 0;

export function auditCount(n, rate) {
  if (!Number.isSafeInteger(n) || n < 0 || !Number.isFinite(rate) || rate < 0 || rate > 1)
    throw new Error('invalid audit sample');
  // Avoid rounding an exact multiple of ten up to an extra sample.
  return rate === 0.1 ? Math.ceil(n / 10) : Math.ceil(n * rate);
}

// Draw a reproducible rank in [0, 1) for discarded-arm auditing.
export function deterministicAuditDraw(auditSeed, blockSha256, candKey) {
  const h = crypto
    .createHash('sha256')
    .update(`${auditSeed}:${blockSha256}:${candKey}`)
    .digest();
  // Top 53 bits -> exact IEEE-754 uniform in [0, 1)
  const hi = h.readUInt32BE(0);
  const lo = h.readUInt32BE(4) >>> 11; // 21 bits
  const int53 = hi * 2097152 + lo; // 2^21 = 2097152
  return int53 / 9007199254740992; // 2^53
}

/**
 * A calibrated lower bound can miss on new data.
 * Prune arm c ONLY when:
 *   arm.calibrated === true AND lower_bytes(b, c) > best_exact_bytes * (1 + safetyMargin)
 * where safetyMargin >= 0 (default 0.0 => strict LCB elimination).
 */
export function shouldPruneArm(prediction, bestExactBytes, safetyMargin = 0.0) {
  if (!(safetyMargin >= 0)) {
    throw new Error(`safetyMargin must be >= 0 for lower-bound pruning, got ${safetyMargin}`);
  }
  if (!prediction.calibrated) {
    return false;
  }
  if (!Number.isFinite(bestExactBytes)) {
    return false;
  }
  return prediction.lower_bytes > bestExactBytes * (1 + safetyMargin);
}

/**
 * Runs LCB-pruned candidate selection for a single independent block, with
 * deterministic sampled discarded-arm auditing and exact MCS1 tie-breaking (payload_bytes, arm_idx).
 *
 * `evaluateCandidate(candidate, armIdx)` must return `{ payload_bytes, wall_ns, cpu_ns }`.
 */
export function runPrunedBlockSearch({
  model,
  featureRecord,
  candidates,
  evaluateCandidate,
  streamMode = 'independent_block',
  overrideConfig = {},
}) {
  assertIndependentBlockMode({ stream_mode: streamMode, independent_block_only: true });
  const safetyMargin = overrideConfig.safetyMargin ?? model.config.safetyMargin ?? 0.0;
  const minEvalArms = Math.max(1, overrideConfig.minEvalArms ?? model.config.minEvalArms ?? 1);
  const auditRate = overrideConfig.auditRate ?? model.config.auditRate ?? 0.10;
  if (!(auditRate >= 0 && auditRate <= 1)) throw new Error('invalid audit rate');
  const auditSeed = String(overrideConfig.auditSeed ?? model.config.auditSeed ?? 'enwik9-m2-audit-v1');

  const inferWall0 = process.hrtime.bigint();
  const inferCpu0 = process.cpuUsage();

  if (!Number.isSafeInteger(minEvalArms)) throw new Error("invalid anchor count");
  const ranked = candidates.map((candidate, armIdx) => {
    const pred = predictArmForBlock(model, featureRecord, candidate);
    return { candidate, armIdx, pred };
  });

  // Order arms so predicted winner runs first (tightening bestExactBytes immediately),
  // breaking ties by faster predicted wall time, then armIdx.
  ranked.sort((a, b) => {
    if (a.pred.pred_bytes !== b.pred.pred_bytes) return a.pred.pred_bytes - b.pred.pred_bytes;
    if (a.pred.pred_wall_ns !== b.pred.pred_wall_ns) return a.pred.pred_wall_ns - b.pred.pred_wall_ns;
    return a.armIdx - b.armIdx;
  });

  const inferCpuDelta = process.cpuUsage(inferCpu0);
  const inferWallNs = Number(process.hrtime.bigint() - inferWall0);
  const inferCpuNs = (inferCpuDelta.user + inferCpuDelta.system) * 1000;

  let bestExactBytes = Infinity;
  // Match live.mjs. Only measurements from the first batch set the cutoff.
  let anchorBytes = Infinity;
  let bestArmIdx = -1;
  let bestKey = null;
  let evaluatedCount = 0;

  const evaluated = [];
  const pruned = [];
  const audited = [];

  for (let i = 0; i < ranked.length; i++) {
    const item = ranked[i];
    if (i === minEvalArms) anchorBytes = bestExactBytes;
    const mustEval = i < minEvalArms || !shouldPruneArm(item.pred, anchorBytes, safetyMargin);

    if (mustEval) {
      const res = evaluateCandidate(item.candidate, item.armIdx);
      evaluatedCount++;
      evaluated.push({
        arm_idx: item.armIdx,
        candidate_key: item.pred.candidate_key,
        pred: item.pred,
        payload_bytes: res.payload_bytes,
        wall_ns: Number(res.wall_ns ?? 0),
        cpu_ns: Number(res.cpu_ns ?? 0),
      });
      if (
        res.payload_bytes < bestExactBytes ||
        (res.payload_bytes === bestExactBytes && item.armIdx < bestArmIdx)
      ) {
        bestExactBytes = res.payload_bytes;
        bestArmIdx = item.armIdx;
        bestKey = item.pred.candidate_key;
      }
    } else {
      const u = deterministicAuditDraw(auditSeed, featureRecord.block_sha256, item.pred.candidate_key);
      pruned.push({
        arm_idx: item.armIdx,
        candidate: item.candidate,
        candidate_key: item.pred.candidate_key,
        pred: item.pred,
        pruned_against_best_bytes: anchorBytes,
        audit_draw: u,
        audited: false,
      });
    }
  }

  // Exact-ceil deterministic audit selection on this block when auditRate > 0:
  // guarantees audited.length === auditCount(pruned.length, auditRate) deterministically.
  if (auditRate > 0 && pruned.length > 0) {
    const targetAuditCount = auditCount(pruned.length, auditRate);
    const orderedForAudit = [...pruned].sort((a, b) => {
      if (a.audit_draw !== b.audit_draw) return a.audit_draw - b.audit_draw;
      return compareText(a.candidate_key, b.candidate_key);
    });
    for (let j = 0; j < targetAuditCount; j++) {
      const rec = orderedForAudit[j];
      const res = evaluateCandidate(rec.candidate, rec.arm_idx);
      rec.audited = true;
      rec.audit_payload_bytes = res.payload_bytes;
      rec.audit_wall_ns = Number(res.wall_ns ?? 0);
      rec.audit_cpu_ns = Number(res.cpu_ns ?? 0);
      // NOTE: Do NOT retroactively swap audited arm into bestExactBytes — keep pruned winner honest!
      rec.audit_missed_win =
        res.payload_bytes < bestExactBytes ||
        (res.payload_bytes === bestExactBytes && rec.arm_idx < bestArmIdx);
      rec.audit_regret_bytes = Math.max(0, bestExactBytes - res.payload_bytes);
      audited.push(rec);
    }
  }

  return {
    block_sha256: featureRecord.block_sha256,
    block_bytes: featureRecord.block_bytes,
    winner_arm_idx: bestArmIdx,
    winner_candidate_key: bestKey,
    winner_payload_bytes: bestExactBytes,
    evaluated_count: evaluatedCount,
    pruned_count: pruned.length,
    audited_count: audited.length,
    infer_wall_ns: inferWallNs,
    infer_cpu_ns: inferCpuNs,
    evaluated,
    pruned,
    audited,
  };
}

/**
 * Offline / held-out benchmark comparing M2 pruned search against M1 exact-memoized exhaustive search.
 * All rows in `evalRows` are unique `(block_sha256, candidate)` exact measurements from M1.
 * Enforces strict holdout separation (rejects any eval block present in train or cal) and exact
 * `ceil(auditRate * total_pruned)` deterministic discarded-arm auditing across the slice.
 */
export function evaluatePrunedVsExhaustive({
  model,
  evalRows,
  featuresByBlock,
  candidates,
  overrideConfig = {},
}) {
  assertIndependentBlockMode(model);
  const auditRate = overrideConfig.auditRate ?? model.config.auditRate ?? 0.10;
  if (!(auditRate >= 0 && auditRate <= 1)) throw new Error('invalid audit rate');
  const auditSeed = String(overrideConfig.auditSeed ?? model.config.auditSeed ?? 'enwik9-m2-audit-v1');

  const seenTrainOrCal = new Set([
    ...(model.train_block_sha256s || []),
    ...(model.cal_block_sha256s || []),
  ]);

  const byBlock = new Map();
  for (const r of evalRows) {
    validateRow(r);
    if (seenTrainOrCal.has(r.block_sha256)) {
      throw new Error(`holdout leakage violation: eval block_sha256=${r.block_sha256} appeared in train/cal`);
    }
    if (!byBlock.has(r.block_sha256)) byBlock.set(r.block_sha256, new Map());
    const armMap = byBlock.get(r.block_sha256);
    const k = candidateKey(r.candidate);
    if (armMap.has(k)) {
      throw new Error(`duplicate eval row for block=${r.block_sha256} candidate=${k}`);
    }
    armMap.set(k, r);
  }

  let totalBlocks = 0;
  let winnerMatches = 0;
  let payloadOptimalMatches = 0;
  let exhaustivePayloadBytes = 0;
  let prunedPayloadBytes = 0;
  let exhaustiveWallNs = 0;
  let exhaustiveCpuNs = 0;
  let prunedEvalWallNs = 0;
  let prunedEvalCpuNs = 0;
  let featureWallNs = 0;
  let featureCpuNs = 0;
  let inferWallNs = 0;
  let inferCpuNs = 0;
  let auditWallNs = 0;
  let auditCpuNs = 0;
  let exhaustiveEvals = 0;
  let prunedEvals = 0;
  let prunedSkipped = 0;
  let auditedCount = 0;
  let auditMissedWins = 0;
  let auditMaxRegretBytes = 0;

  let calibratedTotal = 0;
  let lowerCovered = 0;
  let twoSidedCovered = 0;
  const evalFeatureRecords = [];
  const allPrunedAcrossSlice = [];

  for (const [blockSha, armMap] of byBlock.entries()) {
    const feat = getFeatureRecord(featuresByBlock, blockSha);
    evalFeatureRecords.push(feat);
    totalBlocks++;

    // Exact exhaustive baseline on this block (MCS1 tie-break: payload_bytes, arm_idx)
    let exBestBytes = Infinity;
    let exBestIdx = -1;
    for (let idx = 0; idx < candidates.length; idx++) {
      const k = candidateKey(candidates[idx]);
      const row = armMap.get(k);
      if (!row) {
        throw new Error(`missing evalRow for block=${blockSha} candidate=${k}`);
      }
      exhaustiveEvals++;
      exhaustiveWallNs += Number(row.wall_ns ?? 0);
      exhaustiveCpuNs += Number(row.cpu_ns ?? 0);
      if (row.payload_bytes < exBestBytes || (row.payload_bytes === exBestBytes && idx < exBestIdx)) {
        exBestBytes = row.payload_bytes;
        exBestIdx = idx;
      }

      // Check empirical calibration coverage across every (block, calibrated arm)
      const pred = predictArmForBlock(model, feat, candidates[idx]);
      if (pred.calibrated) {
        calibratedTotal++;
        if (row.payload_bytes >= pred.lower_bytes) lowerCovered++;
        if (row.payload_bytes >= pred.lower_bytes && row.payload_bytes <= pred.upper_bytes) {
          twoSidedCovered++;
        }
      }
    }

    // Run block pruning with auditRate=0 here so we select exact ceil(auditRate * total_pruned)
    // deterministically across the full slice below.
    const res = runPrunedBlockSearch({
      model,
      featureRecord: feat,
      candidates,
      overrideConfig: { ...overrideConfig, auditRate: 0, auditSeed },
      evaluateCandidate: (cand) => {
        const row = armMap.get(candidateKey(cand));
        return {
          payload_bytes: row.payload_bytes,
          wall_ns: row.wall_ns,
          cpu_ns: row.cpu_ns,
        };
      },
    });

    exhaustivePayloadBytes += exBestBytes;
    prunedPayloadBytes += res.winner_payload_bytes;
    if (res.winner_arm_idx === exBestIdx) {
      winnerMatches++;
    }
    if (res.winner_payload_bytes === exBestBytes) {
      payloadOptimalMatches++;
    }
    prunedEvals += res.evaluated_count;
    prunedSkipped += res.pruned_count;
    inferWallNs += res.infer_wall_ns;
    inferCpuNs += res.infer_cpu_ns;
    featureWallNs += Number(feat.total_feature_wall_ns ?? feat.extract_wall_ns ?? 0);
    featureCpuNs += Number(feat.total_feature_cpu_ns ?? feat.extract_cpu_ns ?? 0);

    for (const e of res.evaluated) {
      prunedEvalWallNs += e.wall_ns;
      prunedEvalCpuNs += e.cpu_ns;
    }
    for (const p of res.pruned) {
      allPrunedAcrossSlice.push({
        block_sha256: blockSha,
        arm_idx: p.arm_idx,
        candidate_key: p.candidate_key,
        audit_draw: p.audit_draw,
        winner_payload_bytes: res.winner_payload_bytes,
        winner_arm_idx: res.winner_arm_idx,
        row: armMap.get(p.candidate_key),
      });
    }
  }

  // Exact slice-level deterministic discarded-arm audit: ceil(pruned_total * auditRate)
  const expectedAuditCount = auditRate > 0 ? auditCount(allPrunedAcrossSlice.length, auditRate) : 0;
  allPrunedAcrossSlice.sort((a, b) => {
    if (a.audit_draw !== b.audit_draw) return a.audit_draw - b.audit_draw;
    if (a.block_sha256 !== b.block_sha256) return compareText(a.block_sha256, b.block_sha256);
    return compareText(a.candidate_key, b.candidate_key);
  });
  for (let i = 0; i < expectedAuditCount; i++) {
    const item = allPrunedAcrossSlice[i];
    auditedCount++;
    auditWallNs += Number(item.row.wall_ns ?? 0);
    auditCpuNs += Number(item.row.cpu_ns ?? 0);
    // Compares against FINAL block winner among non-pruned arms (never interim best)
    const missedWin =
      item.row.payload_bytes < item.winner_payload_bytes ||
      (item.row.payload_bytes === item.winner_payload_bytes && item.arm_idx < item.winner_arm_idx);
    if (missedWin) {
      auditMissedWins++;
      const reg = Math.max(0, item.winner_payload_bytes - item.row.payload_bytes);
      if (reg > auditMaxRegretBytes) auditMaxRegretBytes = reg;
    }
  }

  const netPrunedWallNs = prunedEvalWallNs + featureWallNs + inferWallNs + auditWallNs;
  const netPrunedCpuNs = prunedEvalCpuNs + featureCpuNs + inferCpuNs + auditCpuNs;
  const regretBytes = prunedPayloadBytes - exhaustivePayloadBytes;
  const regretPct = exhaustivePayloadBytes > 0 ? (regretBytes / exhaustivePayloadBytes) * 100 : 0;

  return {
    accounting_scope: 'payload_sum_only_excludes_mcs1_framing',
    timing_basis: 'offline_trace_sum_estimate',
    blocks: totalBlocks,
    candidates_per_block: candidates.length,
    exhaustive_evals: exhaustiveEvals,
    pruned_evals: prunedEvals,
    pruned_skipped: prunedSkipped,
    audited_count: auditedCount,
    expected_audit_count: expectedAuditCount,
    eval_reduction_ratio: (prunedEvals + auditedCount) > 0 ? exhaustiveEvals / (prunedEvals + auditedCount) : 0,
    winner_matches: winnerMatches,
    winner_recall: totalBlocks > 0 ? winnerMatches / totalBlocks : 0,
    payload_optimal_matches: payloadOptimalMatches,
    payload_optimal_recall: totalBlocks > 0 ? payloadOptimalMatches / totalBlocks : 0,
    exhaustive_payload_bytes: exhaustivePayloadBytes,
    pruned_payload_bytes: prunedPayloadBytes,
    payload_regret_bytes: regretBytes,
    payload_regret_pct: regretPct,
    estimated_exhaustive_wall_ns: exhaustiveWallNs,
    estimated_net_pruned_wall_ns: netPrunedWallNs,
    estimated_net_wall_speedup: netPrunedWallNs > 0 ? exhaustiveWallNs / netPrunedWallNs : 0,
    estimated_exhaustive_cpu_ns: exhaustiveCpuNs,
    estimated_net_pruned_cpu_ns: netPrunedCpuNs,
    estimated_net_cpu_speedup: netPrunedCpuNs > 0 ? exhaustiveCpuNs / netPrunedCpuNs : 0,
    estimated_overhead_breakdown_wall_ns: {
      eval: prunedEvalWallNs,
      features_and_probe: featureWallNs,
      inference: inferWallNs,
      discarded_arm_audit: auditWallNs,
    },
    calibration_diagnostics: {
      calibrated_pairs: calibratedTotal,
      nominal_lower_coverage: 1 - model.config.alpha,
      empirical_one_sided_lower_coverage: calibratedTotal > 0 ? lowerCovered / calibratedTotal : 0,
      empirical_two_sided_coverage: calibratedTotal > 0 ? twoSidedCovered / calibratedTotal : 0,
    },
    audit_diagnostics: {
      pruned_total: prunedSkipped,
      sampled_count: auditedCount,
      expected_ceil_count: expectedAuditCount,
      missed_wins: auditMissedWins,
      max_regret_bytes: auditMaxRegretBytes,
    },
    feature_shift_vs_cal: computeFeatureShiftZ(model, evalFeatureRecords),
  };
}
