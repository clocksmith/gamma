import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { test } from 'node:test';
import { startWorkerHistory } from './worker-history.mjs';

test('scored workers keep only the current source as a fresh Git baseline', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'stage3-history-fixture-'));
  try {
    const git = (...args) => {
      const p = spawnSync('git', args, { cwd: root, encoding: 'utf8' });
      assert.equal(p.status, 0, p.stderr);
      return p.stdout.trim();
    };
    const commit = (label) => git('-c', 'user.email=test@example.invalid', '-c', 'user.name=Synthetic fixture',
      'commit', '-qm', label);
    git('init', '-q');
    fs.writeFileSync(path.join(root, 'counter.txt'), 'old synthetic value\n');
    fs.writeFileSync(path.join(root, '.gitignore'), 'keep.txt\n');
    fs.writeFileSync(path.join(root, 'keep.txt'), 'tracked, despite ignore rule\n');
    git('add', '.');
    git('add', '-f', 'keep.txt');
    commit('previous fixture commit');
    const old = git('rev-parse', 'HEAD');

    fs.writeFileSync(path.join(root, 'counter.txt'), 'current synthetic value\n');
    fs.writeFileSync(path.join(root, 'CHANGE.md'), 'current visible requirement\n');
    startWorkerHistory(root);
    git('add', '-A');
    commit('current worker baseline');

    assert.equal(git('rev-list', '--count', 'HEAD'), '1');
    assert.equal(git('remote'), '');
    assert.notEqual(spawnSync('git', ['cat-file', '-e', old + '^{commit}'], { cwd: root }).status, 0);
    assert.equal(git('show', 'HEAD:counter.txt'), 'current synthetic value');
    assert.equal(git('show', 'HEAD:keep.txt'), 'tracked, despite ignore rule');
    assert.equal(git('show', 'HEAD:CHANGE.md'), 'current visible requirement');
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
