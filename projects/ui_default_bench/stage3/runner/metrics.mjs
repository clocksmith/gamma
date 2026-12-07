// Deterministic metrics, churn classification, timing receipt validation,
// spend/cap enforcement, and reliability/cost aggregation for Stage 3.
// Zero LLM judges.
import { spawnSync } from 'node:child_process';

const EXCLUDED_CHURN_RE = [
  /(^|\/)package-lock\.json$/,
  /(^|\/)pnpm-lock\.yaml$/,
  /(^|\/)yarn\.lock$/,
  /(^|\/)dist\//,
  /(^|\/)\.vite\//,
  /\.tsbuildinfo$/,
  /(^|\/)node_modules\//,
];

export function isExcludedFromSourceChurn(filePath) {
  return EXCLUDED_CHURN_RE.some((re) => re.test(filePath));
}

export function classifyFileBucket(filePath) {
  if (filePath.startsWith('example/src/')) return 'app';
  if (filePath.startsWith('example/test/')) return 'test';
  if (filePath.startsWith('packages/')) return 'starter';
  if (filePath.startsWith('tool/')) return 'tooling';
  return 'other';
}

/**
 * Parses `git diff --numstat` output into separated source-churn buckets,
 * excluding generated build output and lockfiles.
 */
export function parseNumstatChurn(numstatText) {
  const empty = () => ({ files: 0, added: 0, removed: 0 });
  const buckets = { app: empty(), test: empty(), starter: empty(), tooling: empty(), other: empty() };
  const excludedFiles = [];

  for (const rawLine of String(numstatText || '').split('\n')) {
    const line = rawLine.trim();
    if (!line) continue;
    const parts = line.split('\t');
    if (parts.length < 3) continue;
    const [addStr, remStr, filePath] = parts;
    if (isExcludedFromSourceChurn(filePath)) {
      excludedFiles.push(filePath);
      continue;
    }
    const added = addStr === '-' ? 0 : Number(addStr) || 0;
    const removed = remStr === '-' ? 0 : Number(remStr) || 0;
    const bucket = buckets[classifyFileBucket(filePath)];
    bucket.files += 1;
    bucket.added += added;
    bucket.removed += removed;
  }

  const totalSource = {
    files: buckets.app.files + buckets.test.files + buckets.starter.files + buckets.tooling.files + buckets.other.files,
    added: buckets.app.added + buckets.test.added + buckets.starter.added + buckets.tooling.added + buckets.other.added,
    removed: buckets.app.removed + buckets.test.removed + buckets.starter.removed + buckets.tooling.removed + buckets.other.removed,
  };
  return { buckets, totalSource, excludedFiles };
}

/**
 * Computes source churn from `baseSha` to `headSha` inside `repoDir`.
 */
export function measureRepoChurn(repoDir, baseSha, headSha = 'HEAD') {
  const res = spawnSync('git', ['diff', '--numstat', `${baseSha}..${headSha}`], {
    cwd: repoDir,
    encoding: 'utf8',
    maxBuffer: 16 * 1024 * 1024,
  });
  if (res.status !== 0) {
    throw new Error(`git diff --numstat failed in ${repoDir}: ${(res.stderr || '').trim()}`);
  }
  return parseNumstatChurn(res.stdout);
}

/**
 * Strictly validates a browser timing sample (Rule 4).
 * Rejects any sample with non-positive timings, non-integer or non-exact
 * delivered keystrokes, wrong final text, or diverged views.
 */
export function validateTimingSample(sample, contract = {}) {
  const requiredKeystrokes = contract.requiredKeystrokes ?? 60;
  const reasons = [];
  if (!sample || typeof sample !== 'object') {
    return { valid: false, reasons: ['missing-sample'] };
  }
  if (!(typeof sample.coldReadyMs === 'number' && Number.isFinite(sample.coldReadyMs) && sample.coldReadyMs > 0)) {
    reasons.push('non-positive-coldReadyMs');
  }
  if (!(typeof sample.inputToPaintP75Ms === 'number' && Number.isFinite(sample.inputToPaintP75Ms) && sample.inputToPaintP75Ms > 0)) {
    reasons.push('non-positive-inputToPaintP75Ms');
  }
  if (!(typeof sample.inputToPaintP95Ms === 'number' && Number.isFinite(sample.inputToPaintP95Ms) && sample.inputToPaintP95Ms > 0)) {
    reasons.push('non-positive-inputToPaintP95Ms');
  }
  if (!Number.isInteger(sample.deliveredKeystrokes) || sample.deliveredKeystrokes !== requiredKeystrokes) {
    reasons.push(`invalid-keystrokes:${String(sample.deliveredKeystrokes)}/${requiredKeystrokes}`);
  }
  if (sample.finalTextMatches !== true) {
    reasons.push('wrong-final-text');
  }
  if (sample.viewsConverged !== true) {
    reasons.push('diverged-views');
  }
  return { valid: reasons.length === 0, reasons };
}

/**
 * Evaluates a provider's spend ledger and decides whether a new assignment
 * costing up to `nextCapUsd` is allowed to launch.
 *
 * Rules:
 * - Unknown / missing spend is NEVER counted as $0: it is reserved at its
 *   assignment `capUsd` and marked unreconciled.
 * - Any unreconciled (finished without known spend) assignment BLOCKS all
 *   further launches for that provider until reconciled.
 * - Launching is blocked if `committedUsd + nextCapUsd > providerCapUsd`.
 */
export function evaluateProviderBudget(records, provider, providerCapUsd, nextCapUsd = 0) {
  let meteredUsd = 0;
  let reservedUsd = 0;
  const unreconciled = [];
  const inFlight = [];

  for (const rec of records) {
    if (rec.provider !== provider) continue;
    const cap = typeof rec.capUsd === 'number' && Number.isFinite(rec.capUsd) && rec.capUsd >= 0 ? rec.capUsd : null;
    const cost = typeof rec.costUsd === 'number' && Number.isFinite(rec.costUsd) && rec.costUsd >= 0 ? rec.costUsd : null;

    if (rec.state === 'launched') {
      if (cap === null) {
        unreconciled.push({ id: rec.id, reason: 'in-flight-missing-cap' });
      } else {
        reservedUsd += cap;
        inFlight.push(rec.id);
      }
      continue;
    }

    if (cost !== null) {
      meteredUsd += cost;
    } else {
      if (cap !== null) reservedUsd += cap;
      unreconciled.push({ id: rec.id, reason: 'unknown-spend', reservedCapUsd: cap });
    }
  }

  const round = (v) => Math.round(v * 1e4) / 1e4;
  const committedUsd = round(meteredUsd + reservedUsd);
  const remainingUsd = round(providerCapUsd - committedUsd);
  const blockReasons = [];

  if (unreconciled.length > 0) {
    blockReasons.push(`unreconciled-spend:${unreconciled.map((u) => u.id).join(',')}`);
  }
  if (committedUsd + nextCapUsd > providerCapUsd + 1e-9) {
    blockReasons.push(`cap-exceeded:${committedUsd}+${nextCapUsd}>${providerCapUsd}`);
  }

  return {
    provider,
    providerCapUsd,
    meteredUsd: round(meteredUsd),
    reservedUsd: round(reservedUsd),
    committedUsd,
    remainingUsd,
    inFlight,
    unreconciled,
    canLaunch: blockReasons.length === 0,
    blockReasons,
  };
}

/**
 * Summarizes reliability and cost per arm/agent (Rule 1).
 * Never counts unknown spend as $0 and never emits a synthetic ratio when
 * completed === 0 or when spend is unreconciled.
 */
export function summarizeReliabilityAndCost(chains) {
  const assigned = chains.length;
  let completed = 0;
  let candidateFailures = 0;
  let harnessFaults = 0;
  let infrastructureFailures = 0;
  let meteredSpendUsd = 0;
  let unknownSpendCount = 0;

  for (const chain of chains) {
    if (typeof chain.spendUsd === 'number' && Number.isFinite(chain.spendUsd) && chain.spendUsd >= 0) {
      meteredSpendUsd += chain.spendUsd;
    } else {
      unknownSpendCount += 1;
    }
    if (chain.outcome === 'completed') completed += 1;
    else if (chain.outcome === 'candidate-failure') candidateFailures += 1;
    else if (chain.outcome === 'harness-fault') harnessFaults += 1;
    else if (chain.outcome === 'infrastructure-failure') infrastructureFailures += 1;
    else throw new Error(`Unknown chain outcome: ${chain.outcome}`);
  }

  const roundedSpend = Math.round(meteredSpendUsd * 1e4) / 1e4;
  const spendComplete = unknownSpendCount === 0;
  return {
    assigned,
    completed,
    candidateFailures,
    harnessFaults,
    infrastructureFailures,
    totalSpendUsd: spendComplete ? roundedSpend : null,
    meteredSpendUsd: roundedSpend,
    unknownSpendCount,
    costPerCompletedUsd: spendComplete && completed > 0 ? Math.round((roundedSpend / completed) * 1e4) / 1e4 : null,
  };
}
