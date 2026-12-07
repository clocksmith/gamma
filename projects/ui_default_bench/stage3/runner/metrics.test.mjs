import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { buildCliInvocation, estimateCostUsd, parseCliEvents } from './adapters.mjs';
import { parseNumstatChurn, summarizeReliabilityAndCost, validateTimingSample } from './metrics.mjs';

describe('Stage 3 CLI adapters', () => {
  it('builds headless invocations for claude, agy, and codex', () => {
    const c = buildCliInvocation({ cli: 'claude', model: 'claude-opus-5-5', effort: 'medium' }, 'hi', { capUsd: 4 });
    assert.equal(c.command, 'claude');
    assert.ok(c.args.includes('--effort') && c.args.includes('medium'));
    assert.ok(c.args.includes('--max-budget-usd'));

    const a = buildCliInvocation({ cli: 'agy', model: 'gemini-4-neon-medium', effort: 'medium' }, 'hi', { timeoutMinutes: 15 });
    assert.equal(a.command, 'agy');
    assert.ok(a.args.includes('--print-timeout') && a.args.includes('15m'));

    const x = buildCliInvocation({ cli: 'codex', model: 'gpt-6.1-sol', effort: 'medium' }, 'hi', { cwd: '/tmp/work' });
    assert.equal(x.command, 'codex');
    assert.ok(x.args.includes('exec') && x.args.includes('--ephemeral'));
  });

  it('parses claude, agy, and codex JSON output deterministically', () => {
    const pricing = { inputPerM: 10, cacheReadPerM: 1, cacheWritePerM: 12.5, outputPerM: 30 };

    const claudeRaw = JSON.stringify({
      type: 'result',
      subtype: 'success',
      num_turns: 4,
      total_cost_usd: 0.42,
      usage: { input_tokens: 100, cache_read_input_tokens: 500, cache_creation_input_tokens: 200, output_tokens: 50 },
    });
    const claude = parseCliEvents('claude', claudeRaw, pricing);
    assert.equal(claude.ended, 'success');
    assert.equal(claude.costUsd, 0.42);
    assert.equal(claude.costSource, 'cli-reported');

    const agyRaw = JSON.stringify({
      event: 'result',
      result: {
        status: 'SUCCESS',
        num_turns: 3,
        usage: { input_tokens: 10000, output_tokens: 1000, thinking_tokens: 500, cache_read_tokens: 2000 },
      },
    });
    const agy = parseCliEvents('agy', agyRaw, pricing);
    assert.equal(agy.ended, 'success');
    assert.equal(agy.turns, 3);
    assert.equal(agy.costSource, 'price-table');
    assert.equal(agy.costUsd, estimateCostUsd(agy.tokens, pricing));

    const codexRaw = [
      JSON.stringify({ type: 'turn.completed', usage: { input_tokens: 5000, cached_input_tokens: 1000, output_tokens: 200, reasoning_output_tokens: 100 } }),
      JSON.stringify({ type: 'turn.completed', usage: { input_tokens: 6000, cached_input_tokens: 2000, output_tokens: 300, reasoning_output_tokens: 50 } }),
    ].join('\n');
    const codex = parseCliEvents('codex', codexRaw, pricing);
    assert.equal(codex.ended, 'success');
    assert.equal(codex.turns, 2);
    assert.equal(codex.tokens.input, 11000);
    assert.equal(codex.tokens.thinking, 150);
    assert.equal(codex.costSource, 'price-table');
  });
});

describe('Stage 3 deterministic metrics', () => {
  it('separates app, test, starter, and tooling churn and excludes lockfiles and generated output', () => {
    const numstat = [
      '120\t10\texample/src/app/Board.mjs',
      '45\t5\texample/test/board.test.mjs',
      '3\t1\tpackages/ui/src/choices.mjs',
      '2\t0\ttool/check.sh',
      '8000\t4000\tpackage-lock.json',
      '900\t0\texample/dist/web/assets/index.js',
      '50\t20\texample/dist/tsconfig.tsbuildinfo',
    ].join('\n');
    const churn = parseNumstatChurn(numstat);
    assert.deepEqual(churn.buckets.app, { files: 1, added: 120, removed: 10 });
    assert.deepEqual(churn.buckets.test, { files: 1, added: 45, removed: 5 });
    assert.deepEqual(churn.buckets.starter, { files: 1, added: 3, removed: 1 });
    assert.deepEqual(churn.buckets.tooling, { files: 1, added: 2, removed: 0 });
    assert.equal(churn.totalSource.added, 170);
    assert.equal(churn.excludedFiles.length, 3);
  });

  it('rejects timing samples with zero timings, missing keystrokes, wrong text, or diverged views', () => {
    const good = validateTimingSample({
      coldReadyMs: 85.4,
      inputToPaintP75Ms: 24.1,
      inputToPaintP95Ms: 31.2,
      deliveredKeystrokes: 60,
      finalTextMatches: true,
      viewsConverged: true,
    });
    assert.equal(good.valid, true);
    assert.deepEqual(good.reasons, []);

    const bad = validateTimingSample({
      coldReadyMs: 0,
      inputToPaintP75Ms: 12,
      inputToPaintP95Ms: 15,
      deliveredKeystrokes: 58,
      finalTextMatches: false,
      viewsConverged: false,
    });
    assert.equal(bad.valid, false);
    assert.deepEqual(bad.reasons, [
      'non-positive-coldReadyMs',
      'missing-keystrokes:58/60',
      'wrong-final-text',
      'diverged-views',
    ]);
  });

  it('reports spend and zero completions (null ratio) when no chains survive, and separates fault classes', () => {
    const none = summarizeReliabilityAndCost([
      { outcome: 'candidate-failure', spendUsd: 1.5 },
      { outcome: 'harness-fault', spendUsd: 0.4 },
      { outcome: 'infrastructure-failure', spendUsd: 0.2 },
    ]);
    assert.equal(none.assigned, 3);
    assert.equal(none.completed, 0);
    assert.equal(none.candidateFailures, 1);
    assert.equal(none.harnessFaults, 1);
    assert.equal(none.infrastructureFailures, 1);
    assert.equal(none.totalSpendUsd, 2.1);
    assert.equal(none.costPerCompletedUsd, null);

    const some = summarizeReliabilityAndCost([
      { outcome: 'completed', spendUsd: 2.0 },
      { outcome: 'candidate-failure', spendUsd: 1.0 },
    ]);
    assert.equal(some.completed, 1);
    assert.equal(some.totalSpendUsd, 3.0);
    assert.equal(some.costPerCompletedUsd, 3.0);
  });
});
