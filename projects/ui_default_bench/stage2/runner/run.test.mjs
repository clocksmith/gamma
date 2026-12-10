import { readFileSync } from 'node:fs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { evaluateVerdict, validateRep, validateRequiredGatesMap } from './run.mjs';

test('evaluateVerdict accepts complete matching verdicts and rejects partial, duplicate, extra, or failing ones', () => {
  const required = ['render', 'switch-account', 'reserve'];
  const valid = evaluateVerdict(
    {
      pass: true,
      stage: 'change1',
      gate: [
        { id: 'render', pass: true },
        { id: 'switch-account', pass: true },
        { id: 'reserve', pass: true },
      ],
    },
    { link: 'change1', exitCode: 0, timedOut: false, requiredGates: required, previousGateIds: ['render', 'switch-account'] },
  );
  assert.equal(valid.ok, true);
  assert.equal(valid.complete, true);
  assert.deepEqual(valid.errors, []);

  // Omitted required gate must fail even when checked.pass is true.
  const omitted = evaluateVerdict(
    {
      pass: true,
      stage: 'change1',
      gate: [
        { id: 'render', pass: true },
        { id: 'reserve', pass: true },
      ],
    },
    { link: 'change1', exitCode: 0, timedOut: false, requiredGates: required, previousGateIds: ['render', 'switch-account'] },
  );
  assert.equal(omitted.ok, false);
  assert.ok(omitted.errors.includes('missing-required-gate:switch-account'));
  assert.ok(omitted.errors.includes('missing-prior-gate:switch-account'));

  // Duplicate gate ID padding count must fail.
  const duplicate = evaluateVerdict(
    {
      pass: true,
      stage: 'change1',
      gate: [
        { id: 'render', pass: true },
        { id: 'render', pass: true },
        { id: 'switch-account', pass: true },
        { id: 'reserve', pass: true },
      ],
    },
    { link: 'change1', exitCode: 0, timedOut: false, requiredGates: required },
  );
  assert.equal(duplicate.ok, false);
  assert.ok(duplicate.errors.includes('duplicate-gate:render'));

  // Unexpected extra gate ID must fail.
  const extra = evaluateVerdict(
    {
      pass: true,
      stage: 'change1',
      gate: [
        { id: 'render', pass: true },
        { id: 'switch-account', pass: true },
        { id: 'reserve', pass: true },
        { id: 'bogus', pass: true },
      ],
    },
    { link: 'change1', exitCode: 0, timedOut: false, requiredGates: required },
  );
  assert.equal(extra.ok, false);
  assert.ok(extra.errors.includes('unexpected-gate:bogus'));

  // Stage mismatch must fail.
  const wrongStage = evaluateVerdict(
    {
      pass: true,
      stage: 'release',
      gate: required.map((id) => ({ id, pass: true })),
    },
    { link: 'change1', exitCode: 0, timedOut: false, requiredGates: required },
  );
  assert.equal(wrongStage.ok, false);
  assert.ok(wrongStage.errors.includes('stage-mismatch:release'));

  // Overall fail or non-zero exit or timeout must fail.
  assert.equal(
    evaluateVerdict(
      { pass: false, gate: required.map((id) => ({ id, pass: true })) },
      { link: 'release', exitCode: 0, timedOut: false, requiredGates: required },
    ).ok,
    false,
  );
  assert.equal(
    evaluateVerdict(
      { pass: true, gate: required.map((id) => ({ id, pass: true })) },
      { link: 'release', exitCode: 1, timedOut: false, requiredGates: required },
    ).ok,
    false,
  );
  assert.equal(
    evaluateVerdict(
      { pass: true, gate: required.map((id) => ({ id, pass: true })) },
      { link: 'release', exitCode: 0, timedOut: true, requiredGates: required },
    ).ok,
    false,
  );
});

test('validateRequiredGatesMap enforces monotonic unique gate sets across links', () => {
  assert.doesNotThrow(() =>
    validateRequiredGatesMap(
      {
        release: ['a', 'b'],
        change1: ['a', 'b', 'c'],
        change2: ['a', 'b', 'c', 'd'],
      },
      ['release', 'change1', 'change2'],
    ),
  );

  assert.throws(
    () =>
      validateRequiredGatesMap(
        {
          release: ['a', 'b'],
          change1: ['a', 'c'],
          change2: ['a', 'c', 'd'],
        },
        ['release', 'change1', 'change2'],
      ),
    /omit prior-link gate b/,
  );

  assert.throws(
    () => validateRequiredGatesMap({ release: [], change1: ['a'], change2: ['a'] }, ['release', 'change1', 'change2']),
    /non-empty array/,
  );

  assert.throws(
    () => validateRequiredGatesMap({ release: ['a', 'a'], change1: ['a'], change2: ['a'] }, ['release', 'change1', 'change2']),
    /Duplicate required gate id a/,
  );
});

test('validateRep allows integers 1..chainsPerArm and rejects invalid reps', () => {
  // The count comes from the config: the run was pinned again from three chains per arm to four.
  const { chainsPerArm } = JSON.parse(readFileSync(new URL('../stage2.json', import.meta.url), 'utf8'));
  assert.doesNotThrow(() => validateRep(1));
  assert.doesNotThrow(() => validateRep(chainsPerArm));
  for (const bad of [0, -1, 1.5, chainsPerArm + 1, NaN, '1']) {
    assert.throws(() => validateRep(bad), /Invalid rep/);
  }
});
