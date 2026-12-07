// Deterministic metrics, churn classification, timing receipt validation, and
// reliability/cost aggregation for Stage 3. Zero LLM judges.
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
 * Rejects any sample with non-positive timings, missing keystrokes, wrong final
 * text, or diverged views, returning explicit rejection reasons so rejected and
 * missing samples are always published alongside valid ones.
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
  if ((sample.deliveredKeystrokes ?? 0) < requiredKeystrokes) {
    reasons.push(`missing-keystrokes:${sample.deliveredKeystrokes ?? 0}/${requiredKeystrokes}`);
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
 * Summarizes reliability and cost per arm/agent (Rule 1).
 * Never emits a synthetic cost-per-completed ratio when completed === 0.
 * Keeps candidate failures, harness faults, and infrastructure failures separate.
 */
export function summarizeReliabilityAndCost(chains) {
  const assigned = chains.length;
  let completed = 0;
  let candidateFailures = 0;
  let harnessFaults = 0;
  let infrastructureFailures = 0;
  let totalSpendUsd = 0;

  for (const chain of chains) {
    totalSpendUsd += typeof chain.spendUsd === 'number' && Number.isFinite(chain.spendUsd) ? chain.spendUsd : 0;
    if (chain.outcome === 'completed') completed += 1;
    else if (chain.outcome === 'candidate-failure') candidateFailures += 1;
    else if (chain.outcome === 'harness-fault') harnessFaults += 1;
    else if (chain.outcome === 'infrastructure-failure') infrastructureFailures += 1;
    else throw new Error(`Unknown chain outcome: ${chain.outcome}`);
  }

  const roundedSpend = Math.round(totalSpendUsd * 1e4) / 1e4;
  return {
    assigned,
    completed,
    candidateFailures,
    harnessFaults,
    infrastructureFailures,
    totalSpendUsd: roundedSpend,
    costPerCompletedUsd: completed > 0 ? Math.round((roundedSpend / completed) * 1e4) / 1e4 : null,
  };
}
