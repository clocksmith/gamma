#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { evaluateProviderBudget } from './metrics.mjs';
import { assignments, commandOptions, matchingIdentity, receiptAt, SHA } from './receipts.mjs';
import { sampleStatus, summarizeMeasurements, timingPlan } from './measure-all.mjs';

const number = (x) => typeof x === 'number' && Number.isFinite(x) && x >= 0;
const round = (x) => Math.round(x * 1e6) / 1e6;
const type = (x) => {
  if (x === 'harness-fault') return x;
  if (x === 'infrastructure-failure') return x;
  if (x === 'candidate-failure') return x;
  return null;
};
const median = (values) => {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  return (sorted[Math.floor((sorted.length - 1) / 2)] + sorted[Math.ceil((sorted.length - 1) / 2)]) / 2;
};
// A median alone hides how far the values behind it are apart, so each one is reported with them.
const lowest = (values) => (values.length ? Math.min(...values) : null);
const highest = (values) => (values.length ? Math.max(...values) : null);

function walkRun(config, root, run, issues, ledgerRecords) {
  const steps = [];
  let priorPassed = true;
  for (const link of config.links) {
    const score = receiptAt(root, run, 'score.' + link);
    const submitted = receiptAt(root, run, link);
    const ledger = receiptAt(root, run, link + '.ledger');
    const expectedProvider = config.agents[run.agentId].provider;
    const label = run.runId + '/' + link;
    for (const [receiptType, record] of [['score', score], ['submission', submitted], ['ledger', ledger]]) {
      if (record.error) issues.push({ step: label, problem: 'malformed ' + receiptType });
    }
    const rec = submitted.value;
    const bill = ledger.value;
    const validLedger = !!bill && bill.id === label && bill.provider === expectedProvider &&
      (bill.state === 'launched' || bill.state === 'done') && number(bill.capUsd);
    if (validLedger) ledgerRecords.push(bill);
    if (bill && !validLedger) issues.push({ step: label, problem: 'ledger does not match the assignment' });
    const known = validLedger && bill.state === 'done' && number(bill.costUsd);
    const hadActivity = !!(bill || rec || score.value || ledger.error || score.error || submitted.error);
    const meteredUsd = known ? bill.costUsd : 0;
    const spendKnown = known || !hadActivity;
    const reservedUsd = spendKnown ? 0 : validLedger && number(bill.capUsd) ? bill.capUsd :
      number(config.assignmentCapsUsd?.[link]) ? config.assignmentCapsUsd[link] : null;
    const status = score.value;
    const recordMatches = !!rec && matchingIdentity(run, rec, link) &&
      (rec.provider === undefined || rec.provider === expectedProvider) &&
      (rec.model === undefined || rec.model === config.agents[run.agentId].model) &&
      (rec.cli === undefined || rec.cli === config.agents[run.agentId].cli);
    let outcome = priorPassed ? 'missing' : 'not-reached';
    let reason = null;
    if (!priorPassed && hadActivity) {
      outcome = 'harness-fault'; reason = 'receipt exists after a nonpassing step';
    } else if (score.error || submitted.error || (rec && !recordMatches)) {
      outcome = 'harness-fault'; reason = 'malformed or mismatched receipt';
    } else if (status) {
      if (!matchingIdentity(run, status, link)) {
        outcome = 'harness-fault'; reason = 'score identity does not match assignment';
      } else if (status.pass === true) {
        if (recordMatches && SHA.test(rec.submitted ?? '') && status.scoredCommit === rec.submitted &&
            (status.outcome === undefined || status.outcome === 'completed')) outcome = 'completed';
        else {
          outcome = 'harness-fault'; reason = 'passing score is not bound to the exact submitted commit';
        }
      } else if (status.pass === false && type(status.outcome)) outcome = status.outcome;
      else {
        outcome = 'harness-fault'; reason = 'unrecognized score outcome';
      }
    } else if (recordMatches && type(rec.agent?.ended) === 'infrastructure-failure') outcome = 'infrastructure-failure';
    else if (hadActivity) outcome = 'incomplete';
    if (reason) issues.push({ step: label, problem: reason });
    steps.push({ link, outcome, submitted: rec?.submitted ?? null,
      meteredUsd: round(meteredUsd), spendKnown, reservedUsd,
      wallSeconds: number(rec?.agent?.wallSeconds) ? rec.agent.wallSeconds : null,
      outputTokens: number(rec?.agent?.tokens?.output) ? rec.agent.tokens.output : null,
      gzipJsBytes: number(status?.shipped?.js?.gzipBytes) ? status.shipped.js.gzipBytes : null,
      gzipTotalBytes: number(status?.shipped?.total?.gzipBytes) ? status.shipped.total.gzipBytes : null,
      churn: status?.churn?.buckets ?? null });
    priorPassed &&= outcome === 'completed';
  }
  const first = steps.find((x) => x.outcome !== 'completed');
  const spendKnown = steps.every((x) => x.spendKnown);
  return { ...run, provider: config.agents[run.agentId].provider, model: config.agents[run.agentId].model,
    cli: config.agents[run.agentId].cli, effort: config.agents[run.agentId].effort,
    outcome: first?.outcome ?? 'completed', brokeAt: first?.link ?? null, spendKnown,
    meteredUsd: round(steps.reduce((acc, x) => acc + x.meteredUsd, 0)),
    reservedUsd: steps.some((x) => x.reservedUsd === null) ? null : round(steps.reduce((acc, x) => acc + x.reservedUsd, 0)),
    steps };
}

function stepSummary(runs, link) {
  const steps = runs.flatMap((r) => r.steps.filter((x) => x.link === link));
  const count = (what) => steps.filter((x) => x.outcome === what).length;
  const complete = steps.filter((x) => x.outcome === 'completed');
  return {
    assigned: steps.length, entered: steps.length - count('not-reached') - count('missing'),
    completed: complete.length, candidateFailures: count('candidate-failure'), harnessFaults: count('harness-fault'),
    infrastructureFailures: count('infrastructure-failure'), incomplete: count('incomplete'),
    missing: count('missing'), notReached: count('not-reached'),
    meteredUsd: round(steps.reduce((acc, x) => acc + x.meteredUsd, 0)),
    unknownSpendCount: steps.filter((x) => !x.spendKnown).length,
    completedMedians: Object.fromEntries(['wallSeconds', 'outputTokens', 'gzipJsBytes', 'gzipTotalBytes'].map((metric) => {
      const values = complete.map((x) => x[metric]).filter(number);
      return [metric, { count: values.length, median: median(values), min: lowest(values), max: highest(values) }];
    })),
  };
}

function timingTotals(raw) {
  const good = raw.filter((r) => r.status === 'valid');
  const names = ['coldReadyMs', 'inputToPaintP75Ms', 'inputToPaintP95Ms', 'peakHeapBytes', 'postGcHeapDeltaBytes'];
  return Object.fromEntries(names.map((name) => {
    const values = good.map((x) => x.metrics[name]).filter((v) => Number.isFinite(v) &&
      (name === 'postGcHeapDeltaBytes' || v >= 0));
    return [name, { samples: values.length, median: median(values), min: lowest(values), max: highest(values) }];
  }));
}

export function buildScorecard(config, root) {
  const issues = [];
  const ledgers = [];
  const runs = assignments(config).map((r) => walkRun(config, root, r, issues, ledgers));
  const expected = new Set(runs.map((r) => r.runId));
  const runsDir = path.join(root, 'runs');
  if (fs.existsSync(runsDir)) for (const item of fs.readdirSync(runsDir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
    if (item.isDirectory() && !expected.has(item.name)) issues.push({ run: item.name, problem: 'unassigned run present; excluded from matched denominators' });
  }
  const arms = Object.keys(config.arms).sort();
  const plan = timingPlan(config, root);
  const timingRows = plan.rows.flatMap((row) => Array.from({ length: plan.reruns }, (_, i) =>
    sampleStatus(root, { ...row, sample: i + 1 }, config.timingContract)));
  const timing = summarizeMeasurements(timingRows, plan.rejected, config.timingContract);
  const byAgent = {};
  for (const agentId of Object.keys(config.agents).sort()) {
    const selected = runs.filter((r) => r.agentId === agentId);
    const groups = Object.fromEntries(arms.map((armId) => {
      const group = selected.filter((r) => r.armId === armId);
      const count = (what) => group.filter((r) => r.outcome === what).length;
      const spend = round(group.reduce((acc, r) => acc + r.meteredUsd, 0));
      const unknownSpendCount = group.filter((r) => !r.spendKnown).length;
      const completed = count('completed');
      return [armId, { assigned: group.length, completed, candidateFailures: count('candidate-failure'),
        harnessFaults: count('harness-fault'), infrastructureFailures: count('infrastructure-failure'),
        incomplete: count('incomplete'), missing: count('missing'), meteredSpendUsd: spend,
        totalSpendUsd: unknownSpendCount ? null : spend, unknownSpendCount,
        costPerCompletedUsd: completed && !unknownSpendCount ? round(spend / completed) : null,
        steps: Object.fromEntries(config.links.map((link) => [link, stepSummary(group, link)])),
        browserByStep: Object.fromEntries(config.links.filter((link) => link !== 'diagnose').map((link) => {
          const eligible = timing.rows.filter((x) => x.agentId === agentId && x.armId === armId && x.link === link);
          // Report per-build medians first. Pooling samples across builds would overweight
          // any build for which more measurements happened to succeed.
          const buildIds = [...new Set(eligible.map((row) => row.runId))];
          const builds = buildIds.map((runId) => {
            const samples = eligible.filter((row) => row.runId === runId);
            return { runId, validSamples: samples.filter((x) => x.status === 'valid').length, metrics: timingTotals(samples) };
          });
          const completeBuilds = builds.filter((build) => build.validSamples === plan.reruns);
          const names = ['coldReadyMs', 'inputToPaintP75Ms', 'inputToPaintP95Ms', 'peakHeapBytes', 'postGcHeapDeltaBytes'];
          const metrics = Object.fromEntries(names.map((name) => {
            const medians = completeBuilds.map((x) => x.metrics[name]).filter((x) => x.samples === plan.reruns).map((x) => x.median);
            return [name, { completeBuilds: medians.length, medianOfBuildMedians: median(medians),
              minBuildMedian: lowest(medians), maxBuildMedian: highest(medians) }];
          }));
          return [link, { eligibleBuilds: builds.length, completeBuilds: completeBuilds.length, metrics, builds }];
        })),
      }];
    }));
    byAgent[agentId] = { model: config.agents[agentId].model, cli: config.agents[agentId].cli,
      arms: groups, pairs: Array.from({ length: config.chainsPerArmPerAgent }, (_, i) => {
        const rep = i + 1;
        return { rep, outcomes: Object.fromEntries(selected.filter((r) => r.rep === rep).map((r) => [r.armId, r.outcome])) };
      }) };
  }
  const providers = Object.fromEntries(Object.entries(config.providerCapsUsd ?? {}).sort(([a], [b]) => a.localeCompare(b))
    .map(([provider, cap]) => [provider, number(cap) ? evaluateProviderBudget(ledgers, provider, cap) : { provider, providerCapUsd: null, canLaunch: false }]));
  return {
    schema: 'gamma.ui-stage3-scorecard/v1', task: config.task.id, assigned: runs.length, byAgent, providers,
    runs, timing, issues,
  };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const opts = commandOptions(process.argv.slice(2), ['config', 'state']);
    const config = JSON.parse(fs.readFileSync(opts.config, 'utf8'));
    if (config.mode !== 'scored') throw new Error('Scorecard requires an explicit scored config');
    const report = buildScorecard(config, path.resolve(opts.state));
    console.log(JSON.stringify(report, null, 2));
    if (report.issues.length) process.exitCode = 2;
  } catch (error) { console.error(error.message); process.exitCode = 2; }
}
