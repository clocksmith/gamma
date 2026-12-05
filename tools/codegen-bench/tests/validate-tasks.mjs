#!/usr/bin/env node
/**
 * Proves that each task's test cases can both pass and fail.
 *
 * For every in-scope task it scores three submissions with the evaluator's own
 * evaluateTestCases: a correct JavaScript reference, a correct TypeScript
 * reference, and a plausible wrong solution (tests/reference/). It exits
 * non-zero unless both references pass every test and the wrong solution fails
 * at least one.
 *
 * In scope: tasks the Node test runner can run, from the sources listed below.
 * Tasks without testCases, with tests the runner reports as unscored, or with a
 * dependency that is not in this repository are listed as left out.
 */

import { existsSync, readdirSync, readFileSync } from 'fs';
import { dirname, join } from 'path';
import { fileURLToPath } from 'url';
import { Evaluator } from '../evaluator/evaluator.js';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');
const tasksDir = join(root, 'tasks');
const referenceDir = join(here, 'reference');

const foundationsDir = join(tasksDir, '1-foundations');
const taskFiles = [
  ...readdirSync(foundationsDir).filter(f => f.endsWith('.json')).sort().map(f => join(foundationsDir, f)),
  join(tasksDir, '6-full-stack-applications', 'todo-app.json'),
  join(tasksDir, '6-full-stack-applications', 'color-palette-generator.json'),
];

// A library a task's prompt tells the submission to import. If it is not in the
// repository the task cannot be scored here, and it is not invented.
const EXTERNAL_DEPENDENCIES = {
  'color-palette-generator': 'material_color_utils.js',
};

function missingDependency(taskName, taskFile) {
  const dependency = EXTERNAL_DEPENDENCIES[taskName];
  if (!dependency) return null;
  const candidates = [dirname(taskFile), tasksDir, root, join(root, 'utils')];
  return candidates.some(dir => existsSync(join(dir, dependency))) ? null : dependency;
}

function readReference(name) {
  const file = join(referenceDir, name);
  return existsSync(file) ? readFileSync(file, 'utf-8') : null;
}

function cell(result) {
  if (!result) return 'missing';
  if (result.loadError) return `0/${result.total} (load error)`;
  return `${result.passed}/${result.total}`;
}

function describeFailures(label, result, testCases) {
  const lines = [];
  if (result.loadError) lines.push(`    ${label}: did not load: ${result.loadError.split('\n').join(' | ')}`);
  for (const failure of result.failures || []) {
    lines.push(`    ${label}: test ${failure.index + 1} failed: ${failure.message}`);
    lines.push(`      ${testCases[failure.index].test}`);
  }
  return lines;
}

const evaluator = new Evaluator({}, null);
const rows = [];
const leftOut = [];
const problems = [];

for (const taskFile of taskFiles) {
  const task = JSON.parse(readFileSync(taskFile, 'utf-8'));
  const name = task.name;
  const testCases = task.testCases;

  if (!Array.isArray(testCases) || testCases.length === 0) {
    leftOut.push({ name, reason: 'task defines no testCases' });
    continue;
  }
  const dependency = missingDependency(name, taskFile);
  if (dependency) {
    leftOut.push({ name, reason: `prompt requires ${dependency}, which is not in this repository` });
    continue;
  }

  const sources = {
    js: readReference(`${name}.mjs`),
    ts: readReference(`${name}.ts`),
    wrong: readReference(`${name}.wrong.mjs`),
  };

  const results = {};
  // One submission at a time: each run starts its own Node process.
  for (const [kind, variant] of [['js', 'javascript'], ['ts', 'typescript'], ['wrong', 'javascript']]) {
    results[kind] = sources[kind] === null ? null : await evaluator.evaluateTestCases(sources[kind], testCases, variant);
  }

  const unscored = Object.values(results).find(r => r && r.unscored);
  if (unscored) {
    leftOut.push({ name, reason: unscored.unscored });
    continue;
  }

  rows.push({ name, js: cell(results.js), ts: cell(results.ts), wrong: cell(results.wrong) });

  for (const [kind, label] of [['js', 'JS reference'], ['ts', 'TS reference']]) {
    const result = results[kind];
    if (!result) {
      problems.push(`${name}: ${label} is missing from tests/reference/`);
    } else if (result.passed !== result.total) {
      problems.push(`${name}: ${label} passed ${result.passed} of ${result.total}`, ...describeFailures(label, result, testCases));
    }
  }
  if (!results.wrong) {
    problems.push(`${name}: wrong solution is missing from tests/reference/`);
  } else if (results.wrong.loadError) {
    problems.push(`${name}: wrong solution must load and fail on logic, but it did not load`, ...describeFailures('wrong solution', results.wrong, testCases));
  } else if (results.wrong.failed === 0) {
    problems.push(`${name}: wrong solution passed all ${results.wrong.total} tests, so the tests cannot detect its bug`);
  }
}

const width = Math.max(4, ...rows.map(r => r.name.length));
const line = (a, b, c, d) => `${a.padEnd(width)}  ${b.padEnd(12)}  ${c.padEnd(12)}  ${d}`;
console.log(line('task', 'JS reference', 'TS reference', 'wrong solution'));
console.log(line('-'.repeat(width), '-'.repeat(12), '-'.repeat(12), '-'.repeat(14)));
for (const row of rows) console.log(line(row.name, row.js, row.ts, row.wrong));

if (leftOut.length > 0) {
  console.log('\nLeft out of validation:');
  for (const item of leftOut) console.log(`  ${item.name}: ${item.reason}`);
}

if (rows.length === 0) problems.push('no task was validated');

if (problems.length > 0) {
  console.log('\nProblems:');
  for (const problem of problems) console.log(problem.startsWith('    ') ? problem : `  ${problem}`);
  console.log(`\nFAILED: ${rows.length} tasks validated, ${leftOut.length} left out`);
  process.exit(1);
}

console.log(`\nOK: ${rows.length} tasks validated, ${leftOut.length} left out. Every reference passes every test in both languages, and every wrong solution fails at least one.`);
