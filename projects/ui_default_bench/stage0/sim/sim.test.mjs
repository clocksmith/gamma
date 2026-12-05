import assert from 'node:assert/strict';
import test from 'node:test';

test('inbox: a reply streams the customer response in full, and cancel stops it', async () => {
  globalThis.__SIM_CONFIG = { tokens: 12, cadenceMs: 1 };
  const { createInboxService } = await import('./inbox-service.js');
  const service = createInboxService();
  const sim = globalThis.__sim;
  const threads = await service.listThreads();
  assert.equal(threads.length, 40);
  const events = [];
  const off = service.subscribe((event) => events.push(event));
  const message = await service.sendReply('t3', 'hello');
  assert.equal(message.author, 'agent');
  await assert.rejects(async () => {
    await Promise.resolve();
    await service.sendReply('t3', 'again');
  });
  await sim.idle();
  const start = events.find((e) => e.type === 'message-start');
  const text = events.filter((e) => e.type === 'token').map((e) => e.text).join('');
  assert.equal(text, sim.expectedText(start.messageId));
  assert.equal(events.at(-1).cancelled, false);

  events.length = 0;
  const id = sim.incoming('t5', { tokens: 1000, cadenceMs: 5 });
  service.cancelStream('t5');
  await sim.idle();
  assert.equal(events.at(-1).type, 'message-end');
  assert.equal(events.at(-1).cancelled, true);
  assert.ok(sim.deliveredText(id).length < sim.expectedText(id).length);
  off();
  assert.equal(sim.listenerCount(), 0);
});

test('sheet: saves apply, remote edits arrive, and the grand total follows', async () => {
  globalThis.__SIM_CONFIG = { saveDelayMs: 1 };
  const { createSheetService, rowTotal } = await import('./sheet-service.js');
  const service = createSheetService();
  const sim = globalThis.__sim;
  const sheet = await service.loadSheet();
  assert.equal(sheet.rows.length, 100);
  assert.equal(sheet.columns.length, 6);
  const before = sim.grandTotal();
  const row = sheet.rows[0];
  await service.saveCell(row.id, 'qty', row.qty + 1);
  const expected = Math.round((before - rowTotal(row) + rowTotal({ ...row, qty: row.qty + 1 })) * 100) / 100;
  assert.equal(sim.grandTotal(), expected);
  assert.throws(() => service.saveCell(row.id, 'qty', 'x'));
  assert.throws(() => service.saveCell(row.id, 'total', 1));
  const events = [];
  service.subscribe((event) => events.push(event));
  sim.remoteEdits(25, 1);
  await sim.idle();
  assert.equal(events.length, 25);
  assert.deepEqual(sim.saved(), [{ rowId: row.id, key: 'qty', value: row.qty + 1 }]);
});

test('inbox: subjects and tokens are whole words', async () => {
  const sim = globalThis.__sim.kind === 'inbox' ? globalThis.__sim : null;
  const { createInboxService } = await import('./inbox-service.js?words');
  const service = createInboxService();
  const threads = await service.listThreads();
  assert.match(threads[0].subject, /^[A-Z][a-z]+ [a-z]+ [a-z]+ #1000$/);
  assert.ok(threads[0].messages[0].text.split(' ').every((word) => word.length > 2));
  void sim;
});
