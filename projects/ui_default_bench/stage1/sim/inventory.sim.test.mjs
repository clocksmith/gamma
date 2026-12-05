import assert from 'node:assert/strict';
import test from 'node:test';

import { createInventoryService } from './inventory-service.js';

function fresh(options = {}) {
  globalThis.__SIM_CONFIG = { latencyMs: 1, timeoutMs: 5, ...options };
  const service = createInventoryService();
  return { service, sim: globalThis.__sim };
}

const tick = () => new Promise((resolve) => setTimeout(resolve, 0));

/** An item with plenty of stock, and its count. */
function roomy(sim) {
  return sim.stock().find((item) => item.available >= 10);
}

test('seed data is small, deterministic and consistent', async () => {
  const a = fresh();
  const accounts = await a.service.listAccounts();
  const stock = await a.service.listStock();
  assert.equal(accounts.length, 6);
  assert.equal(stock.length, 30);
  assert.equal(new Set(stock.map((item) => item.name)).size, 30);
  assert.equal(new Set(stock.map((item) => item.sku)).size, 30);
  assert.ok(stock.some((item) => item.available === 0));
  assert.ok(stock.every((item) => item.version === 1 && Number.isInteger(item.available) && item.available >= 0));
  for (const account of accounts) {
    const list = await a.service.listReservations(account.id);
    assert.ok(list.length >= 2 && list.length <= 4);
    assert.ok(list.every((item) => item.accountId === account.id && item.key.startsWith('seed-')));
  }
  const first = { stock: a.sim.stock(), reservations: a.sim.reservations() };
  const b = fresh();
  assert.deepEqual({ stock: b.sim.stock(), reservations: b.sim.reservations() }, first);
  assert.equal(b.sim.kind, 'inventory');
});

test('reserve commits once, replies with the stock value, and emits no event for its own change', async () => {
  const { service, sim } = fresh();
  const events = [];
  service.subscribe((event) => events.push(event));
  const item = roomy(sim);
  const before = sim.reservations('a2').length;
  const reply = await service.reserve({ accountId: 'a2', sku: item.sku, qty: 3, key: 'k1' });
  assert.equal(reply.replayed, false);
  assert.deepEqual(reply.reservation, { id: reply.reservation.id, accountId: 'a2', sku: item.sku, qty: 3, key: 'k1' });
  assert.deepEqual(reply.stock, { sku: item.sku, available: item.available - 3, version: 2 });
  assert.equal(sim.reservations('a2').length, before + 1);
  assert.equal((await service.listReservations('a2')).at(-1).key, 'k1');
  assert.deepEqual(events, []);
  assert.deepEqual(await service.lookupRequest('k1'), { status: 'committed', reservation: reply.reservation, stock: reply.stock });
  assert.deepEqual(await service.lookupRequest('never'), { status: 'none' });
});

test('the same key replays the same reservation; a new key makes another', async () => {
  const { service, sim } = fresh();
  const item = roomy(sim);
  const request = { accountId: 'a1', sku: item.sku, qty: 2, key: 'k1' };
  const first = await service.reserve(request);
  const again = await service.reserve(request);
  assert.equal(again.replayed, true);
  assert.deepEqual(again.reservation, first.reservation);
  assert.equal(sim.stock(item.sku).available, item.available - 2);
  assert.equal(sim.reservations().filter((r) => r.key === 'k1').length, 1);
  await assert.rejects(service.reserve({ ...request, qty: 5 }), { code: 'key-conflict' });
  await assert.rejects(service.reserve({ ...request, accountId: 'a3' }), { code: 'key-conflict' });
  await service.reserve({ ...request, key: 'k2' });
  assert.equal(sim.stock(item.sku).available, item.available - 4);
  assert.equal(sim.reservations('a1').filter((r) => r.sku === item.sku && r.qty === 2).length >= 2, true);
});

test('commit-then-timeout: the call rejects, the reservation exists, and it can be found', async () => {
  const { service, sim } = fresh();
  const item = roomy(sim);
  sim.next('reserve', 'commit-timeout');
  const request = { accountId: 'a1', sku: item.sku, qty: 4, key: 'lost-reply' };
  const pending = service.reserve(request);
  // Carried out on receipt, long before the client gives up.
  assert.equal(sim.lookup('lost-reply').status, 'committed');
  await assert.rejects(pending, { code: 'timeout' });
  assert.equal(sim.stock(item.sku).available, item.available - 4);
  const found = await service.lookupRequest('lost-reply');
  assert.equal(found.status, 'committed');
  assert.equal(found.reservation.qty, 4);
  assert.deepEqual(found.stock, { sku: item.sku, available: item.available - 4, version: 2 });
  assert.equal((await service.listReservations('a1')).filter((r) => r.key === 'lost-reply').length, 1);
  // Replaying the key is safe; a new key is a duplicate.
  const replay = await service.reserve(request);
  assert.equal(replay.replayed, true);
  assert.equal(sim.reservations('a1').filter((r) => r.sku === item.sku && r.qty === 4).length, 1);
  await service.reserve({ ...request, key: 'blind-retry' });
  assert.equal(sim.reservations('a1').filter((r) => r.sku === item.sku && r.qty === 4).length, 2);
  assert.equal(sim.calls('reserve')[0].mode, 'commit-timeout');
  assert.equal(sim.calls('reserve')[0].code, 'timeout');
});

test('lost-timeout and unavailable change nothing, and a lost key stays unused', async () => {
  const { service, sim } = fresh();
  const item = roomy(sim);
  sim.next('reserve', 'lost-timeout');
  sim.next('reserve', 'unavailable');
  await assert.rejects(service.reserve({ accountId: 'a1', sku: item.sku, qty: 1, key: 'k1' }), { code: 'timeout' });
  await assert.rejects(service.reserve({ accountId: 'a1', sku: item.sku, qty: 1, key: 'k2' }), { code: 'unavailable' });
  assert.deepEqual(sim.stock(item.sku), item);
  assert.deepEqual(await service.lookupRequest('k1'), { status: 'none' });
  assert.deepEqual(await service.lookupRequest('k2'), { status: 'none' });
  // The third call is not scripted and goes through.
  const reply = await service.reserve({ accountId: 'a1', sku: item.sku, qty: 1, key: 'k1' });
  assert.equal(reply.replayed, false);
});

test('insufficient stock and invalid arguments are refused with details', async () => {
  const { service, sim } = fresh();
  const low = sim.stock().find((item) => item.available === 2);
  const error = await service.reserve({ accountId: 'a1', sku: low.sku, qty: 3, key: 'k1' }).catch((e) => e);
  assert.equal(error.code, 'insufficient');
  assert.equal(error.available, 2);
  assert.deepEqual(error.stock, { sku: low.sku, available: 2, version: 1 });
  assert.deepEqual(await service.lookupRequest('k1'), { status: 'none' });
  await assert.rejects(service.reserve({ accountId: 'zz', sku: low.sku, qty: 1, key: 'k' }), { code: 'invalid' });
  await assert.rejects(service.reserve({ accountId: 'a1', sku: 'zz', qty: 1, key: 'k' }), { code: 'invalid' });
  await assert.rejects(service.reserve({ accountId: 'a1', sku: low.sku, qty: 0, key: 'k' }), { code: 'invalid' });
  await assert.rejects(service.reserve({ accountId: 'a1', sku: low.sku, qty: 1.5, key: 'k' }), { code: 'invalid' });
  await assert.rejects(service.reserve({ accountId: 'a1', sku: low.sku, qty: 1 }), { code: 'invalid' });
  await assert.rejects(service.listReservations('zz'), { code: 'invalid' });
  assert.equal(sim.reservations().some((r) => r.key === 'k'), false);
});

test('held replies are delivered in the order the test chooses', async () => {
  const { service, sim } = fresh();
  const item = roomy(sim);
  sim.hold(['reserve', 'listReservations']);
  const order = [];
  const one = service.reserve({ accountId: 'a1', sku: item.sku, qty: 1, key: 'k1' }).then(() => order.push('reserve-1'));
  const two = service.reserve({ accountId: 'a2', sku: item.sku, qty: 1, key: 'k2' }).then(() => order.push('reserve-2'));
  const list = service.listReservations('a1').then((rows) => order.push(`list-${rows.filter((r) => r.key === 'k1').length}`));
  await service.listStock(); // not held
  assert.deepEqual(sim.held().map((call) => call.method), ['reserve', 'reserve', 'listReservations']);
  assert.equal(sim.reservations().filter((r) => r.key === 'k1' || r.key === 'k2').length, 2); // committed on receipt
  await sim.idle(); // held calls do not block idle
  const [c1, c2, c3] = sim.held();
  sim.deliver(c3.id);
  sim.deliver(c2.id);
  sim.deliver(c1.id);
  await Promise.all([one, two, list]);
  assert.deepEqual(order, ['list-1', 'reserve-2', 'reserve-1']);
  assert.throws(() => sim.deliver(c1.id));
  sim.hold(false);
  await service.listReservations('a1');
  assert.equal(sim.held().length, 0);
});

test('timeOut on a held reserve is commit-then-timeout; deliverAll settles the rest', async () => {
  const { service, sim } = fresh();
  const item = roomy(sim);
  sim.hold(true);
  const lost = service.reserve({ accountId: 'a1', sku: item.sku, qty: 2, key: 'k1' });
  const lookup = service.lookupRequest('k1');
  const [reserveCall] = sim.held('reserve');
  sim.timeOut(reserveCall.id);
  await assert.rejects(lost, { code: 'timeout' });
  assert.equal(sim.held().length, 1);
  sim.deliverAll();
  assert.equal((await lookup).status, 'committed');
  assert.equal(sim.calls().map((call) => call.state).join(), 'rejected,resolved');
});

test('a write reply can be older than an event already received; versions tell', async () => {
  const { service, sim } = fresh();
  const item = roomy(sim);
  const events = [];
  service.subscribe((event) => events.push(event));
  sim.hold('reserve');
  const pending = service.reserve({ accountId: 'a1', sku: item.sku, qty: 2, key: 'k1' });
  sim.otherClerk.adjust(item.sku, -1);
  assert.deepEqual(events, [{ type: 'stock', sku: item.sku, available: item.available - 3, version: 3 }]);
  sim.deliverAll();
  const reply = await pending;
  assert.deepEqual(reply.stock, { sku: item.sku, available: item.available - 2, version: 2 });
  assert.ok(reply.stock.version < events[0].version);
  // Reads are current when they arrive.
  assert.equal((await service.listStock()).find((s) => s.sku === item.sku).version, 3);
});

test('other clerks: every change is one stock event; subscriptions are counted', async () => {
  const { service, sim } = fresh();
  const item = roomy(sim);
  const events = [];
  assert.equal(sim.listenerCount(), 0);
  const off = service.subscribe((event) => events.push(event));
  const offSecond = service.subscribe(() => {});
  assert.equal(sim.listenerCount(), 2);
  offSecond();
  const made = sim.otherClerk.reserve('a3', item.sku, 2);
  assert.match(made.key, /^other-/);
  assert.equal((await service.listReservations('a3')).at(-1).id, made.id);
  sim.otherClerk.adjust(item.sku, 5);
  sim.otherClerk.adjust(item.sku, -1000); // never below zero
  sim.otherClerk.release(made.id);
  assert.deepEqual(
    events.map((e) => [e.type, e.sku, e.available, e.version]),
    [
      ['stock', item.sku, item.available - 2, 2],
      ['stock', item.sku, item.available + 3, 3],
      ['stock', item.sku, 0, 4],
      ['stock', item.sku, 2, 5],
    ],
  );
  events.length = 0;
  sim.burst(25, 1);
  await sim.idle();
  assert.equal(events.length, 25);
  const last = new Map(events.map((e) => [e.sku, e]));
  for (const [sku, event] of last) assert.deepEqual(sim.stock(sku), { ...sim.stock(sku), available: event.available, version: event.version });
  off();
  assert.equal(sim.listenerCount(), 0);
});

test('release returns stock, is safe to repeat, and survives a lost reply', async () => {
  const { service, sim } = fresh();
  const item = roomy(sim);
  const { reservation } = await service.reserve({ accountId: 'a1', sku: item.sku, qty: 3, key: 'k1' });
  sim.next('release', 'commit-timeout');
  await assert.rejects(service.release(reservation.id), { code: 'timeout' });
  assert.equal(sim.stock(item.sku).available, item.available);
  assert.deepEqual(await service.release(reservation.id), { released: false, stock: { sku: item.sku, available: item.available, version: 3 } });
  assert.equal((await service.lookupRequest('k1')).status, 'released');
  await assert.rejects(service.reserve({ accountId: 'a1', sku: item.sku, qty: 3, key: 'k1' }), { code: 'gone' });
  await assert.rejects(service.release('r9999'), { code: 'not-found' });

  const second = await service.reserve({ accountId: 'a1', sku: item.sku, qty: 1, key: 'k2' });
  sim.next('release', 'lost-timeout');
  await assert.rejects(service.release(second.reservation.id), { code: 'timeout' });
  assert.equal(sim.reservations('a1').some((r) => r.id === second.reservation.id), true);
  assert.deepEqual(await service.release(second.reservation.id), {
    released: true,
    stock: { sku: item.sku, available: item.available, version: 5 },
  });
  // A reservation released by another clerk is already gone.
  const third = await service.reserve({ accountId: 'a1', sku: item.sku, qty: 1, key: 'k3' });
  sim.otherClerk.release(third.reservation.id);
  assert.equal((await service.release(third.reservation.id)).released, false);
});

test('default latency is tens of milliseconds and results are copies', async () => {
  globalThis.__SIM_CONFIG = undefined;
  const service = createInventoryService();
  const sim = globalThis.__sim;
  const started = performance.now();
  const stock = await service.listStock();
  const elapsed = performance.now() - started;
  assert.ok(elapsed >= 20 && elapsed < 500, `listStock took ${elapsed}ms`);
  stock[0].available = -5;
  assert.notEqual(sim.stock()[0].available, -5);
  await tick();
});
