import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, writeFileSync, symlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { InvestigationStore } from '../../src/client/investigation.js';
import { repositoryEvidence } from '../../src/client/repository.js';
import { sha256Hex } from '../../src/journal.js';
const root = mkdtempSync(join(tmpdir(), 'fawn-investigation-'));
let store;
try {
  store = new InvestigationStore(join(root, 'state'));
  store.create({ id: 'case', goal: 'Investigate a regression' });
  const evidence = store.revise('case', { kind: 'evidence', text: 'Saved code', source: { content: 'return 1;', sha256: sha256Hex('return 1;') } });
  const assumption = store.revise('case', { kind: 'assumption', text: 'Requests are serialized', dependsOn: [evidence.id] });
  const finding = store.revise('case', { kind: 'finding', text: 'No race is possible', dependsOn: [assumption.id] });
  const decision = store.revise('case', { kind: 'decision', text: 'Keep the current flow', dependsOn: [finding.id] });
  const recordBefore = JSON.stringify(store.journal.records);
  store.revise('case', { ...assumption, text: 'Requests can overlap', expectedRevision: 1 });
  const changed = store.get('case');
  assert.equal(changed.artifacts[finding.id].status, 'needs-review');
  assert.equal(changed.artifacts[decision.id].status, 'needs-review');
  assert.equal(changed.artifacts[evidence.id].status, 'current');
  assert.ok(JSON.stringify(store.journal.records).startsWith(recordBefore.slice(0, -1)), 'Derived invalidation must not mutate earlier journal records');
  assert.throws(() => store.revise('case', { ...assumption, expectedRevision: 1 }), /changed/);
  assert.throws(() => store.revise('case', { ...assumption, dependsOn: [decision.id], expectedRevision: 2 }), /cycle/);
  assert.throws(() => store.revise('case', { kind: 'evidence', text: 'invented', source: { content: 'a', sha256: 'bad' } }), /saved source bytes/);
  store.close(); store = new InvestigationStore(join(root, 'state'));
  assert.deepEqual(store.get('case').artifacts, changed.artifacts);
  writeFileSync(join(root, 'source.js'), 'export const value = 1;');
  writeFileSync(join(root, 'outside.txt'), 'not in selected repository');
  const repo = join(root, 'repo');
  const { mkdirSync } = await import('node:fs'); mkdirSync(repo);
  symlinkSync(join(root, 'outside.txt'), join(repo, 'escape'));
  await assert.rejects(repositoryEvidence(repo, 'escape', 1000), /escapes/);
  await assert.rejects(repositoryEvidence(repo, '../source.js', 1000), /escapes/);
  const source = await repositoryEvidence(root, 'source.js', 1000);
  assert.equal(source.sha256, sha256Hex(source.content));
  await assert.rejects(repositoryEvidence(root, 'source.js', 2), /bounded/);
  console.log('ok: investigation revisions, dependent invalidation, replay, source hashes and repository containment');
} finally { store?.close(); rmSync(root, { recursive: true, force: true }); }

// Rejected writes leave a replayable journal. A failed replay releases its lock for inspection.
{
  const directory = mkdtempSync(join(tmpdir(), 'fawn-investigation-replay-'));
  try {
    const writer = new InvestigationStore(directory);
    writer.create({ id: 'case', goal: 'Review' });
    const count = writer.journal.records.length;
    assert.throws(() => writer.run('missing', {}), /Unknown investigation/);
    assert.throws(() => writer.activity('missing', { event: 'note' }), /Unknown investigation/);
    assert.equal(writer.journal.records.length, count);
    writer.activity('case', { event: 'note', projectId: 'missing' });
    writer.revise('case', { id: 'item', text: 'Original', kind: 'finding' });
    writer.getArtifact('case', 'item').text = 'External edit';
    assert.equal(writer.getArtifact('case', 'item').text, 'Original');
    writer.close();
    const reader = new InvestigationStore(directory);
    assert.equal(reader.get('case').activity[0].projectId, 'case');
    reader.journal.append('unknown-record-type', { projectId: 'case' });
    reader.close();
    for (let attempt = 0; attempt < 2; attempt++) assert.throws(() => new InvestigationStore(directory), /Unknown investigation record/);
  } finally { rmSync(directory, { recursive: true, force: true }); }
}
