import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { buildCliInvocation, createSpendMeter, estimateCostUsd, parseCliEvents } from './adapters.mjs';
import {
  evaluateProviderBudget,
  parseNumstatChurn,
  summarizeReliabilityAndCost,
  validateTimingSample,
} from './metrics.mjs';

describe('Stage 3 CLI adapters and token/dollar accounting', () => {
  it('builds headless invocations for claude, agy, and codex', () => {
    const c = buildCliInvocation({ cli: 'claude', model: 'claude-opus-5-5', effort: 'medium' }, 'hi', { capUsd: 4 });
    assert.equal(c.command, 'claude');
    assert.ok(c.args.includes('--effort') && c.args.includes('medium'));
    assert.ok(c.args.includes('--max-budget-usd'));

    const a = buildCliInvocation({ cli: 'agy', model: 'gemini-4-neon-medium', effort: 'medium' }, 'hi', { timeoutMinutes: 15 });
    assert.equal(a.command, 'agy');
    assert.ok(a.args.includes('--print-timeout') && a.args.includes('15m'));

    const x = buildCliInvocation({ cli: 'codex', model: 'gpt-6.2-sol', effort: 'medium' }, 'hi', { cwd: '/tmp/work' });
    assert.equal(x.command, 'codex');
    assert.ok(x.args.includes('exec') && x.args.includes('--ephemeral'));

    const o = buildCliInvocation({ cli: 'openai-api', model: 'gpt-6.2-sol', effort: 'medium' }, 'hi');
    assert.equal(o.command, 'node');
    assert.ok(o.args.includes('--model') && o.args.includes('gpt-6.2-sol'));
    assert.ok(!o.args.includes('--max-usd'));

    // With a cap and a price table the adapter is told both, so it can stop itself.
    const pricing = { inputPerM: 5, cacheReadPerM: 0.5, cacheWritePerM: 0, outputPerM: 20 };
    const capped = buildCliInvocation({ cli: 'openai-api', model: 'gpt-6.2-sol', effort: 'medium', pricing }, 'hi', { capUsd: 0.9 });
    assert.equal(capped.args[capped.args.indexOf('--max-usd') + 1], '0.9');
    assert.deepEqual(JSON.parse(capped.args[capped.args.indexOf('--pricing') + 1]), pricing);
  });

  it('adds up spend while a CLI is still running, for the CLIs that report usage as they go', () => {
    const pricing = { inputPerM: 10, cacheReadPerM: 1, cacheWritePerM: 12.5, outputPerM: 30 };
    assert.equal(createSpendMeter('claude', pricing), null);
    assert.equal(createSpendMeter('agy', null), null);

    const agy = createSpendMeter('agy', pricing);
    const step = (usage) => JSON.stringify({ event: 'step_update', step_update: { step_index: 1, usage } }) + '\n';
    // A line split across two chunks counts once, when it completes.
    const first = step({ input_tokens: 1000, cache_read_tokens: 0, output_tokens: 100 });
    assert.equal(agy.push(first.slice(0, 20)), 0);
    // 1000*10 + 100*30 = 13000 / 1e6
    assert.equal(agy.push(first.slice(20)), 0.013);
    agy.push('not json\n' + JSON.stringify({ event: 'step_update', step_update: { text_delta: 'no usage here' } }) + '\n');
    // + 500*10 + 4000*1 + 200*30 = 15000 / 1e6
    assert.equal(agy.push(step({ input_tokens: 500, cache_read_tokens: 4000, output_tokens: 200 })), 0.028);

    const sol = createSpendMeter('openai-api', pricing);
    const turn = JSON.stringify({ type: 'turn.completed', usage: { input_tokens: 5000, cached_input_tokens: 1000, output_tokens: 200 } }) + '\n';
    // 4000*10 + 1000*1 + 200*30 = 47000 / 1e6
    assert.equal(sol.push(turn), 0.047);
    assert.equal(sol.push(turn), 0.094);
  });

  it('computes exact USD for all three providers without double-counting cached or reasoning tokens', () => {
    const pricing = { inputPerM: 10, cacheReadPerM: 1, cacheWritePerM: 12.5, outputPerM: 30 };

    // 1. Claude: uses cli-reported total_cost_usd when present; falls back to price table without double-counting.
    const claudeReported = parseCliEvents(
      'claude',
      JSON.stringify({
        type: 'result',
        subtype: 'success',
        num_turns: 4,
        total_cost_usd: 0.42,
        usage: { input_tokens: 100, cache_read_input_tokens: 500, cache_creation_input_tokens: 200, output_tokens: 50 },
      }),
      pricing,
    );
    assert.equal(claudeReported.ended, 'success');
    assert.equal(claudeReported.costUsd, 0.42);
    assert.equal(claudeReported.costSource, 'cli-reported');

    const claudeFallback = parseCliEvents(
      'claude',
      JSON.stringify({
        type: 'result',
        subtype: 'success',
        num_turns: 2,
        usage: {
          input_tokens: 1000,
          cache_read_input_tokens: 2000,
          cache_creation_input_tokens: 400,
          output_tokens: 500,
          output_tokens_details: { thinking_tokens: 200 },
        },
      }),
      pricing,
    );
    // 1000*10 + 2000*1 + 400*12.5 + 500*30 = 10000 + 2000 + 5000 + 15000 = 32000 / 1e6 = $0.032
    assert.equal(claudeFallback.costUsd, 0.032);
    assert.equal(claudeFallback.costSource, 'price-table');

    // 2. Gemini / agy: input_tokens is uncached and cache_read_tokens is additive; output_tokens includes thinking_tokens.
    const agy = parseCliEvents(
      'agy',
      JSON.stringify({
        event: 'result',
        result: {
          status: 'SUCCESS',
          num_turns: 3,
          usage: { input_tokens: 10000, cache_read_tokens: 2000, output_tokens: 1000, thinking_tokens: 500 },
        },
      }),
      pricing,
    );
    assert.equal(agy.ended, 'success');
    assert.equal(agy.turns, 3);
    assert.equal(agy.tokens.uncachedInput, 10000);
    assert.equal(agy.tokens.input, 12000);
    // 10000*10 + 2000*1 + 1000*30 = 100000 + 2000 + 30000 = 132000 / 1e6 = $0.132
    assert.equal(agy.costUsd, 0.132);
    assert.equal(agy.costSource, 'price-table');

    // The usage of a real practice-run release (agy 1.1.27): cache reads are 18 times
    // input_tokens, so input_tokens cannot include them, and the uncached input is billed.
    const practice = parseCliEvents(
      'agy',
      JSON.stringify({
        event: 'result',
        result: {
          status: 'SUCCESS',
          num_turns: 1,
          usage: { input_tokens: 154749, output_tokens: 45472, thinking_tokens: 17518, cache_read_tokens: 2783251, total_tokens: 200221 },
        },
      }),
      { inputPerM: 2.5, cacheReadPerM: 0.25, cacheWritePerM: 0, outputPerM: 15 },
    );
    assert.equal(practice.tokens.uncachedInput, 154749);
    // 154749*2.5 + 2783251*0.25 + 45472*15 = 386872.5 + 695812.75 + 682080 = 1764765.25 / 1e6
    assert.equal(practice.costUsd, 1.764765);

    // 3. Codex / OpenAI: input_tokens includes cached_input_tokens; output_tokens includes reasoning_output_tokens.
    const codexRaw = [
      JSON.stringify({ type: 'turn.completed', usage: { input_tokens: 5000, cached_input_tokens: 1000, output_tokens: 200, reasoning_output_tokens: 100 } }),
      JSON.stringify({ type: 'turn.completed', usage: { input_tokens: 6000, cached_input_tokens: 2000, output_tokens: 300, reasoning_output_tokens: 50 } }),
    ].join('\n');
    const codex = parseCliEvents('codex', codexRaw, pricing);
    assert.equal(codex.ended, 'success');
    assert.equal(codex.turns, 2);
    assert.equal(codex.tokens.input, 11000);
    assert.equal(codex.tokens.uncachedInput, 8000);
    assert.equal(codex.tokens.cacheRead, 3000);
    assert.equal(codex.tokens.output, 500);
    assert.equal(codex.tokens.thinking, 150);
    // 8000*10 + 3000*1 + 500*30 = 80000 + 3000 + 15000 = 98000 / 1e6 = $0.0980
    assert.equal(codex.costUsd, 0.098);
    assert.equal(codex.costUsd, estimateCostUsd(codex.tokens, pricing));
    assert.equal(codex.costSource, 'price-table');
  });
});

describe('Stage 3 deterministic metrics and cap enforcement', () => {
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

  it('requires exactly 60 integer delivered keystrokes and rejects strings, floats, zero timings, wrong text, or diverged views', () => {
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

    const strKeystrokes = validateTimingSample({
      coldReadyMs: 85.4,
      inputToPaintP75Ms: 24.1,
      inputToPaintP95Ms: 31.2,
      deliveredKeystrokes: 'unknown',
      finalTextMatches: true,
      viewsConverged: true,
    });
    assert.equal(strKeystrokes.valid, false);
    assert.deepEqual(strKeystrokes.reasons, ['invalid-keystrokes:unknown/60']);

    const floatKeystrokes = validateTimingSample({
      coldReadyMs: 85.4,
      inputToPaintP75Ms: 24.1,
      inputToPaintP95Ms: 31.2,
      deliveredKeystrokes: 60.5,
      finalTextMatches: true,
      viewsConverged: true,
    });
    assert.equal(floatKeystrokes.valid, false);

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
      'invalid-keystrokes:58/60',
      'wrong-final-text',
      'diverged-views',
    ]);
  });

  it('enforces per-provider hard caps and blocks further launches when spend is unknown/unreconciled', () => {
    const records = [
      { id: 'c1', provider: 'openai', state: 'done', capUsd: 4, costUsd: 1.5 },
      { id: 'c2', provider: 'openai', state: 'done', capUsd: 4, costUsd: null }, // unknown spend!
    ];
    const blockedByUnknown = evaluateProviderBudget(records, 'openai', 50, 4);
    assert.equal(blockedByUnknown.canLaunch, false);
    assert.equal(blockedByUnknown.meteredUsd, 1.5);
    assert.equal(blockedByUnknown.reservedUsd, 4);
    assert.equal(blockedByUnknown.committedUsd, 5.5);
    assert.equal(blockedByUnknown.unreconciled.length, 1);
    assert.ok(blockedByUnknown.blockReasons.some((r) => r.startsWith('unreconciled-spend:')));

    const capHit = evaluateProviderBudget(
      [
        { id: 'a1', provider: 'anthropic', state: 'done', capUsd: 25, costUsd: 24 },
        { id: 'a2', provider: 'anthropic', state: 'launched', capUsd: 24, costUsd: null },
      ],
      'anthropic',
      50,
      4,
    );
    assert.equal(capHit.canLaunch, false);
    assert.equal(capHit.committedUsd, 48);
    assert.equal(capHit.remainingUsd, 2);
    assert.ok(capHit.blockReasons.some((r) => r.startsWith('cap-exceeded:')));

    const allowed = evaluateProviderBudget(
      [{ id: 'g1', provider: 'gemini', state: 'done', capUsd: 4, costUsd: 1.25 }],
      'gemini',
      50,
      4,
    );
    assert.equal(allowed.canLaunch, true);
    assert.equal(allowed.remainingUsd, 48.75);
  });

  it('makes unknown spend visible in reliability summaries and blocks synthetic ratios', () => {
    const unknown = summarizeReliabilityAndCost([
      { outcome: 'completed', spendUsd: 2.0 },
      { outcome: 'candidate-failure', spendUsd: null },
    ]);
    assert.equal(unknown.unknownSpendCount, 1);
    assert.equal(unknown.meteredSpendUsd, 2.0);
    assert.equal(unknown.totalSpendUsd, null);
    assert.equal(unknown.costPerCompletedUsd, null);

    const none = summarizeReliabilityAndCost([
      { outcome: 'candidate-failure', spendUsd: 1.5 },
      { outcome: 'harness-fault', spendUsd: 0.4 },
      { outcome: 'infrastructure-failure', spendUsd: 0.2 },
    ]);
    assert.equal(none.completed, 0);
    assert.equal(none.totalSpendUsd, 2.1);
    assert.equal(none.costPerCompletedUsd, null);
  });
});
