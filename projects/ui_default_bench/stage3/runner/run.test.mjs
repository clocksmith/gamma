import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, it } from 'node:test';
import {
  finalizeAssignmentBudget,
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
