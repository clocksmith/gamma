// Proves the scorer's guards can fail: type checking is separate from
// behaviour, and generated code cannot read the caller's secrets.
import { strict as assert } from 'node:assert';
import { readFileSync, readdirSync } from 'node:fs';
import { Evaluator } from '../evaluator/evaluator.js';

const evaluator = new Evaluator({}, null);
const tests = [{ test: "console.assert(add(2, 3) === 5, 'adds');" }];

// Behaviour right, types wrong.
const illTyped = 'export function add(a: number, b: number): string { return (a + b) as any as number; }';
const illTypedResult = evaluator.evaluateTypeCheck(illTyped, 'typescript');
assert.equal(illTypedResult.checked, true, illTypedResult.reason);
assert.equal(illTypedResult.pass, false);
assert.equal((await evaluator.evaluateTestCases(illTyped, tests, 'typescript')).accuracy, 1);

// Types right, behaviour wrong.
const wellTypedWrong = 'export function add(a: number, b: number): number { return a - b; }';
assert.equal(evaluator.evaluateTypeCheck(wellTypedWrong, 'typescript').pass, true);
assert.equal((await evaluator.evaluateTestCases(wellTypedWrong, tests, 'typescript')).accuracy, 0);

// JSDoc is checked; plain JavaScript is not applicable.
const badJsDoc = '/** @param {number} a @param {number} b @returns {string} */\nexport function add(a, b) { return a + b; }';
assert.equal(evaluator.evaluateTypeCheck(badJsDoc, 'javascript-jsdoc').pass, false);
assert.equal(evaluator.evaluateTypeCheck('export function add(a, b) { return a + b; }', 'javascript').applicable, false);

// Every reference solution type checks, so the gate is not failing everything.
for (const file of readdirSync(new URL('./reference/', import.meta.url)).filter((name) => name.endsWith('.ts'))) {
  const result = evaluator.evaluateTypeCheck(readFileSync(new URL(`./reference/${file}`, import.meta.url), 'utf8'), 'typescript');
  assert.equal(result.pass, true, `${file}: ${(result.errors || []).join(' | ')}`);
}

// Secrets in the caller's environment are not visible to generated code.
process.env.SCORER_GUARD_SECRET = 'do-not-leak';
const leak = await evaluator.evaluateTestCases(
  'export const seen = process.env.SCORER_GUARD_SECRET;',
  [{ test: "console.assert(seen === undefined, 'secret leaked: ' + seen);" }],
  'javascript',
);
assert.equal(leak.accuracy, 1, JSON.stringify(leak));

console.log('scorer guards: all passed');
