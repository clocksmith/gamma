import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, it } from 'node:test';
import {
  finalizeAssignmentBudget,
  planChainResume,
  reserveAssignmentBudget,
  scoreDeterministicDiagnosis,
} from './run.mjs';

describe('Stage 3 runner cap enforcement and deterministic diagnosis', () => {
  it('reserves caps atomically, blocks on unknown spend, and blocks when provider cap is exceeded', () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 's3-ledger-test-'));
    const runsDir = path.join(tmp, 'runs');
    try {
      const first = reserveAssignmentBudget({
        runsDir,
        runId: 'sol-v2-1',
        stepId: 'release',
        provider: 'openai',
        providerCapUsd: 10,
        capUsd: 6,
      });
      assert.equal(first.record.state, 'launched');
      assert.equal(first.record.capUsd, 6);

      // Second launch of $6 while $6 is reserved must be blocked ($6 + $6 > $10).
      assert.throws(
        () =>
          reserveAssignmentBudget({
            runsDir,
            runId: 'sol-r2-1',
            stepId: 'release',
            provider: 'openai',
            providerCapUsd: 10,
            capUsd: 6,
          }),
        /cap-exceeded/,
      );

      // Finalizing with unknown spend (costUsd: null) must block ALL further launches even if under cap!
      finalizeAssignmentBudget(first.ledgerFile, { costUsd: null, costSource: null, ended: 'error' });
      assert.throws(
        () =>
          reserveAssignmentBudget({
            runsDir,
            runId: 'sol-r2-1',
            stepId: 'release',
            provider: 'openai',
            providerCapUsd: 50,
            capUsd: 2,
          }),
        /unreconciled-spend/,
      );

      // Reconciling spend unblocks subsequent launches within cap.
      finalizeAssignmentBudget(first.ledgerFile, { costUsd: 1.75, costSource: 'price-table', ended: 'success' });
      // Re-reserving the same runId/stepId must refuse to overwrite the prior charge!
      assert.throws(
        () =>
          reserveAssignmentBudget({
            runsDir,
            runId: 'sol-v2-1',
            stepId: 'release',
            provider: 'openai',
            providerCapUsd: 50,
            capUsd: 6,
          }),
        /Refusing to overwrite existing ledger/,
      );
      const preserved = JSON.parse(fs.readFileSync(first.ledgerFile, 'utf8'));
      assert.equal(preserved.costUsd, 1.75);

      const second = reserveAssignmentBudget({
        runsDir,
        runId: 'sol-r2-1',
        stepId: 'release',
        provider: 'openai',
        providerCapUsd: 50,
        capUsd: 8,
      });
      assert.equal(second.budgetBefore.meteredUsd, 1.75);
      assert.equal(second.budgetBefore.canLaunch, true);
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  });

  it('resumes at the next unfinished link after a load retry and preserves the first release charge', () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 's3-resume-test-'));
    const runDir = path.join(tmp, 'inventory-opus-v2-1');
    fs.mkdirSync(runDir, { recursive: true });
    const links = ['release', 'change1', 'change2'];
    try {
      // Fresh chain starts at release.
      assert.deepEqual(planChainResume(links, runDir), {
        done: false,
        skipped: [],
        nextLink: 'release',
        needRun: true,
        chainOutcome: null,
        brokeAt: null,
      });

      // After release finishes and passes, a retry (e.g. change1 hit load exit 3) must resume at change1.
      fs.writeFileSync(path.join(runDir, 'release.json'), JSON.stringify({ submitted: 'abc123' }));
      fs.writeFileSync(path.join(runDir, 'score.release.json'), JSON.stringify({ pass: true, outcome: 'completed' }));
      fs.writeFileSync(path.join(runDir, 'release.ledger.json'), JSON.stringify({ id: 'inventory-opus-v2-1/release', costUsd: 1.42 }));

      assert.deepEqual(planChainResume(links, runDir), {
        done: false,
        skipped: ['release'],
        nextLink: 'change1',
        needRun: true,
        chainOutcome: null,
        brokeAt: null,
      });

      // If change1 submitted a commit but crashed before scoring, resume at scoring (needRun: false).
      fs.writeFileSync(path.join(runDir, 'change1.json'), JSON.stringify({ submitted: 'def456' }));
      assert.deepEqual(planChainResume(links, runDir), {
        done: false,
        skipped: ['release'],
        nextLink: 'change1',
        needRun: false,
        chainOutcome: null,
        brokeAt: null,
      });

      // If change1 failed scoring, chain is already broken—do not re-run.
      fs.writeFileSync(path.join(runDir, 'score.change1.json'), JSON.stringify({ pass: false, outcome: 'candidate-failure' }));
      assert.deepEqual(planChainResume(links, runDir), {
        done: true,
        skipped: ['release'],
        nextLink: null,
        needRun: false,
        chainOutcome: 'candidate-failure',
        brokeAt: 'change1',
      });

      // First release charge is completely untouched.
      assert.equal(JSON.parse(fs.readFileSync(path.join(runDir, 'release.ledger.json'), 'utf8')).costUsd, 1.42);
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  });

  it('scores diagnosis deterministically: passes only when repro fails on faulted and passes on clean control', () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 's3-diag-test-'));
    const faulted = path.join(tmp, 'faulted');
    const clean = path.join(tmp, 'clean');
    fs.mkdirSync(faulted);
    fs.mkdirSync(clean);
    fs.writeFileSync(path.join(faulted, 'state.json'), JSON.stringify({ buggy: true }));
    fs.writeFileSync(path.join(clean, 'state.json'), JSON.stringify({ buggy: false }));
    try {
      // Good repro: fails when buggy===true, passes when buggy===false.
      const good = scoreDeterministicDiagnosis({
        faultedDir: faulted,
        cleanControlDir: clean,
        reproCommand: process.execPath,
        reproArgs: ['-e', 'if (JSON.parse(require("fs").readFileSync("state.json","utf8")).buggy) process.exit(1);'],
      });
      assert.equal(good.pass, true);
      assert.equal(good.faultedExitCode, 1);
      assert.equal(good.cleanExitCode, 0);

      // Trivial always-fail test must NOT pass diagnosis.
      const alwaysFail = scoreDeterministicDiagnosis({
        faultedDir: faulted,
        cleanControlDir: clean,
        reproCommand: process.execPath,
        reproArgs: ['-e', 'process.exit(1)'],
      });
      assert.equal(alwaysFail.pass, false);
      assert.equal(alwaysFail.reason, 'repro-failed-on-clean-control');

      // Trivial always-pass test must NOT pass diagnosis.
      const alwaysPass = scoreDeterministicDiagnosis({
        faultedDir: faulted,
        cleanControlDir: clean,
        reproCommand: process.execPath,
        reproArgs: ['-e', 'process.exit(0)'],
      });
      assert.equal(alwaysPass.pass, false);
      assert.equal(alwaysPass.reason, 'repro-passed-on-faulted-snapshot');
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  });
});
