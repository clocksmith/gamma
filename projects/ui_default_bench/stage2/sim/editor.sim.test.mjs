import assert from 'node:assert/strict';
import test from 'node:test';

import { createEditorService } from './editor-service.js';

function fresh(options = {}) {
  globalThis.__SIM_CONFIG = { latencyMs: 1, detailsLatencyMs: 2, timeoutMs: 5, ...options };
  const service = createEditorService();
  return { service, sim: globalThis.__sim };
}

const tick = () => new Promise((resolve) => setTimeout(resolve, 0));

function listen(service) {
  const events = [];
  service.subscribe((event) => events.push(event));
  return events;
}

test('seed data is small, deterministic and consistent', async () => {
  const a = fresh();
  const board = await a.service.getBoard();
  assert.equal(board.panels.length, 12);
  assert.equal(board.orderRev, 1);
  assert.deepEqual(board.order, Array.from({ length: 12 }, (_, i) => `p${i + 1}`));
  assert.deepEqual(board.panels.map((panel) => panel.id), board.order);
  assert.equal(new Set(board.panels.map((panel) => panel.title)).size, 12);
  assert.ok(board.panels.every((panel) => panel.rev === 1 && ['chart', 'table', 'note', 'metric'].includes(panel.kind)));
  assert.deepEqual(Object.keys(board.panels[0]), ['id', 'title', 'body', 'kind', 'rev', 'editedBy']);
  assert.equal(board.panels[2].body.split('\n').length, 40);
  assert.equal(board.panels[8].body.split('\n').length, 40);
  assert.ok(board.panels[0].body.split('\n').length <= 3);
  const created = new Set();
  for (const id of board.order) {
    const details = a.sim.details(id);
    assert.match(details.createdOn, /^\d{4}-\d{2}-\d{2}$/);
    assert.equal(details.panel.editedBy, details.owner);
    created.add(details.createdOn);
  }
  assert.equal(created.size, 12);
  const b = fresh();
  assert.deepEqual(b.sim.board(), a.sim.board());
  assert.deepEqual(b.sim.details('p7'), a.sim.details('p7'));
  assert.equal(b.sim.kind, 'editor');
});

test('savePanel writes only the given fields, reports what it replaced, and emits no event', async () => {
  const { service, sim } = fresh();
  const events = listen(service);
  const before = sim.panel('p4');
  const reply = await service.savePanel({ id: 'p4', fields: { title: 'New title' }, key: 'k1' });
  assert.deepEqual(reply, {
    panel: { ...before, title: 'New title', rev: 2, editedBy: 'You' },
    replaced: { title: before.title },
    replayed: false,
  });
  assert.deepEqual(sim.panel('p4'), reply.panel);
  const both = await service.savePanel({ id: 'p4', fields: { body: 'B', title: '' }, key: 'k2' });
  assert.deepEqual(both.replaced, { title: 'New title', body: before.body });
  assert.equal(both.panel.title, '');
  assert.equal(both.panel.rev, 3);
  assert.deepEqual(events, []);
  assert.equal(sim.board().orderRev, 1);
});

test('the same key replays the first reply and changes nothing; a different call with that key conflicts', async () => {
  const { service, sim } = fresh();
  const first = await service.savePanel({ id: 'p2', fields: { title: 'Mine' }, key: 'k1' });
  sim.otherUser.edit('p2', { title: 'Theirs' }, 'Ines');
  const again = await service.savePanel({ id: 'p2', fields: { title: 'Mine' }, key: 'k1' });
  assert.deepEqual(again, { ...first, replayed: true });
  assert.equal(again.panel.rev, 2);
  assert.equal(sim.panel('p2').title, 'Theirs');
  assert.equal(sim.panel('p2').rev, 3);
  await assert.rejects(service.savePanel({ id: 'p2', fields: { title: 'Other' }, key: 'k1' }), { code: 'key-conflict' });
  await assert.rejects(service.movePanel({ id: 'p2', direction: 'up', key: 'k1' }), { code: 'key-conflict' });
  const move = await service.movePanel({ id: 'p2', direction: 'down', key: 'm1' });
  const moveAgain = await service.movePanel({ id: 'p2', direction: 'down', key: 'm1' });
  assert.deepEqual(moveAgain, { ...move, replayed: true });
  assert.equal(sim.order().indexOf('p2'), 2);
  await service.movePanel({ id: 'p2', direction: 'down', key: 'm2' });
  assert.equal(sim.order().indexOf('p2'), 3);
});

test('applied-then-timeout: the call rejects, the change is there, and the same key finishes the job', async () => {
  const { service, sim } = fresh();
  sim.next('savePanel', 'commit-timeout');
  const lost = service.savePanel({ id: 'p5', fields: { body: 'Saved text' }, key: 'k1' });
  assert.equal(sim.panel('p5').body, 'Saved text');
  await assert.rejects(lost, { code: 'timeout' });
  const again = await service.savePanel({ id: 'p5', fields: { body: 'Saved text' }, key: 'k1' });
  assert.equal(again.replayed, true);
  assert.equal(again.panel.rev, 2);
  assert.equal(sim.panel('p5').rev, 2);
  assert.equal(typeof again.replaced.body, 'string');
  assert.notEqual(again.replaced.body, 'Saved text');
  assert.deepEqual(sim.calls('savePanel').map((call) => [call.mode, call.state, call.code]), [
    ['commit-timeout', 'rejected', 'timeout'],
    ['ok', 'resolved', null],
  ]);
});

test('lost-timeout and unavailable change nothing, and the same key then makes the change', async () => {
  const { service, sim } = fresh();
  const before = sim.board();
  sim.next('savePanel', 'lost-timeout');
  sim.next('savePanel', 'unavailable');
  await assert.rejects(service.savePanel({ id: 'p1', fields: { title: 'X' }, key: 'k1' }), { code: 'timeout' });
  await assert.rejects(service.savePanel({ id: 'p1', fields: { title: 'X' }, key: 'k1' }), { code: 'unavailable' });
  sim.next('movePanel', 'unavailable');
  await assert.rejects(service.movePanel({ id: 'p1', direction: 'down', key: 'm1' }), { code: 'unavailable' });
  assert.deepEqual(sim.board(), before);
  const reply = await service.savePanel({ id: 'p1', fields: { title: 'X' }, key: 'k1' });
  assert.equal(reply.replayed, false);
  assert.equal(sim.panel('p1').title, 'X');
});

test('movePanel is relative to the server order, stops at the edges and bumps orderRev only when it moves', async () => {
  const { service, sim } = fresh();
  const events = listen(service);
  const up = await service.movePanel({ id: 'p3', direction: 'up', key: 'm1' });
  assert.equal(up.moved, true);
  assert.equal(up.orderRev, 2);
  assert.deepEqual(up.order.slice(0, 4), ['p1', 'p3', 'p2', 'p4']);
  const edge = await service.movePanel({ id: 'p1', direction: 'up', key: 'm2' });
  assert.deepEqual(edge, { moved: false, order: up.order, orderRev: 2, replayed: false });
  const last = await service.movePanel({ id: 'p12', direction: 'down', key: 'm3' });
  assert.equal(last.moved, false);
  // Two moves made before either reply: both are carried out, in call order.
  sim.hold('movePanel');
  const a = service.movePanel({ id: 'p3', direction: 'up', key: 'm4' });
  const b = service.movePanel({ id: 'p3', direction: 'up', key: 'm5' });
  assert.equal(sim.order()[0], 'p3');
  sim.deliverAll();
  assert.equal((await a).moved, true);
  assert.deepEqual(await b, { moved: false, order: sim.order(), orderRev: 3, replayed: false });
  assert.deepEqual(events, []);
});

test('invalid arguments and unknown panels are refused and change nothing', async () => {
  const { service, sim } = fresh();
  const before = sim.board();
  await assert.rejects(service.savePanel({ id: 'p1', fields: {}, key: 'k' }), { code: 'invalid' });
  await assert.rejects(service.savePanel({ id: 'p1', fields: { title: 3 }, key: 'k' }), { code: 'invalid' });
  await assert.rejects(service.savePanel({ id: 'p1', fields: { title: 'x' } }), { code: 'invalid' });
  await assert.rejects(service.savePanel({ id: 'p99', fields: { title: 'x' }, key: 'k' }), { code: 'not-found' });
  await assert.rejects(service.movePanel({ id: 'p1', direction: 'left', key: 'k' }), { code: 'invalid' });
  await assert.rejects(service.movePanel({ id: 'p99', direction: 'up', key: 'k' }), { code: 'not-found' });
  await assert.rejects(service.removePanel({ id: 'p99', key: 'k' }), { code: 'not-found' });
  await assert.rejects(service.restorePanel({ id: 'p1', key: 'k' }), { code: 'not-found' });
  await assert.rejects(service.duplicatePanel({ id: 'p99', key: 'k' }), { code: 'not-found' });
  await assert.rejects(service.getPanelDetails('p99'), { code: 'not-found' });
  assert.deepEqual(sim.board(), before);
  // A key that only ever failed is still unused.
  assert.equal((await service.savePanel({ id: 'p1', fields: { title: 'x' }, key: 'k' })).replayed, false);
});

test('held replies are delivered in the order the test chooses; details are read at delivery', async () => {
  const { service, sim } = fresh();
  sim.hold('getPanelDetails');
  const one = service.getPanelDetails('p1');
  const two = service.getPanelDetails('p2');
  const fast = await service.getBoard();
  assert.equal(fast.panels.length, 12);
  const [first, second] = sim.held('getPanelDetails');
  assert.deepEqual([first.args, second.args], [['p1'], ['p2']]);
  sim.otherUser.edit('p1', { title: 'Changed while loading' }, 'Yuki');
  sim.deliver(second.id);
  assert.equal((await two).panel.id, 'p2');
  sim.deliver(first.id);
  const details = await one;
  assert.deepEqual(details, sim.details('p1'));
  assert.equal(details.panel.title, 'Changed while loading');
  assert.equal(details.panel.rev, 2);
  assert.equal(details.panel.editedBy, 'Yuki');
  assert.notDeepEqual([details.owner, details.createdOn], [sim.details('p2').owner, sim.details('p2').createdOn]);
  assert.throws(() => sim.deliver(first.id), /already settled/);
  // A details call for a panel removed before the reply rejects.
  const gone = service.getPanelDetails('p3');
  sim.otherUser.remove('p3');
  sim.deliverAll();
  await assert.rejects(gone, { code: 'not-found' });
});

test('timeOut on a held save is applied-then-timeout; hold leaves other methods alone', async () => {
  const { service, sim } = fresh();
  sim.hold(['savePanel']);
  const save = service.savePanel({ id: 'p6', fields: { title: 'Held' }, key: 'k1' });
  assert.equal(sim.panel('p6').title, 'Held');
  await service.movePanel({ id: 'p6', direction: 'up', key: 'm1' });
  sim.timeOut(sim.held('savePanel')[0].id);
  await assert.rejects(save, { code: 'timeout' });
  assert.equal(sim.held().length, 0);
  sim.hold(false);
  assert.equal((await service.savePanel({ id: 'p6', fields: { title: 'Held' }, key: 'k1' })).replayed, true);
  sim.hold(true);
  const board = service.getBoard();
  assert.equal(sim.held('getBoard').length, 1);
  sim.deliverAll();
  await board;
});

test('a write reply can be older than an event already received; versions tell', async () => {
  const { service, sim } = fresh();
  const events = listen(service);
  sim.hold(['savePanel', 'movePanel']);
  const save = service.savePanel({ id: 'p2', fields: { title: 'Mine' }, key: 'k1' });
  const move = service.movePanel({ id: 'p2', direction: 'down', key: 'm1' });
  sim.otherUser.edit('p2', { title: 'Theirs' });
  const inserted = sim.otherUser.insert({ title: 'New' }, 0);
  sim.deliverAll();
  const saved = await save;
  const moved = await move;
  assert.equal(events[0].panel.rev, 3);
  assert.equal(saved.panel.rev, 2);
  assert.ok(events[1].orderRev > moved.orderRev);
  assert.ok(!moved.order.includes(inserted.id));
  assert.equal(events[1].order[0], inserted.id);
  assert.equal(sim.panel('p2').title, 'Theirs');
});

test('other users: every change is one event with versions; subscriptions are counted', async () => {
  const { service, sim } = fresh();
  const events = [];
  const off = service.subscribe((event) => events.push(event));
  const off2 = service.subscribe(() => {});
  assert.equal(sim.listenerCount(), 2);
  off2();
  const edited = sim.otherUser.edit('p1', { body: 'Line\nbreak' }, 'Goran');
  assert.deepEqual(events.pop(), { type: 'panel', panel: edited });
  assert.equal(edited.editedBy, 'Goran');
  assert.equal(edited.rev, 2);
  sim.otherUser.move('p1', 3);
  assert.deepEqual(events.pop(), { type: 'order', order: sim.order(), orderRev: 2 });
  assert.equal(sim.order().indexOf('p1'), 3);
  sim.otherUser.move('p1', 3);
  assert.equal(events.length, 0);
  const reversed = sim.order().reverse();
  sim.otherUser.reorder(reversed);
  assert.deepEqual(events.pop(), { type: 'order', order: reversed, orderRev: 3 });
  assert.throws(() => sim.otherUser.reorder(['p1']), /every panel id/);
  const panel = sim.otherUser.insert({ title: 'Fresh', body: 'Text', kind: 'table' }, 1, 'Ines');
  assert.deepEqual(panel, { id: 'p13', title: 'Fresh', body: 'Text', kind: 'table', rev: 1, editedBy: 'Ines' });
  assert.deepEqual(events.pop(), { type: 'inserted', panel, order: sim.order(), orderRev: 4 });
  assert.equal(sim.order()[1], 'p13');
  assert.equal(sim.details('p13').owner, 'Ines');
  sim.otherUser.remove('p13');
  assert.deepEqual(events.pop(), { type: 'removed', id: 'p13', order: sim.order(), orderRev: 5 });
  assert.equal(sim.panel('p13'), null);
  assert.deepEqual(sim.removed(), ['p13']);
  assert.throws(() => sim.otherUser.remove('p13'));
  assert.equal(sim.otherUser.insert().id, 'p14');
  events.length = 0;
  off();
  sim.otherUser.edit('p2', { title: 'unheard' });
  assert.equal(events.length, 0);
  assert.equal(sim.listenerCount(), 0);
});

test('events are copies: a listener cannot change the service or another listener', async () => {
  const { service, sim } = fresh();
  let second = null;
  service.subscribe((event) => {
    event.panel.title = 'tampered';
  });
  service.subscribe((event) => {
    second = event;
  });
  sim.otherUser.edit('p1', { title: 'Real' });
  assert.equal(second.panel.title, 'Real');
  assert.equal(sim.panel('p1').title, 'Real');
  const board = await service.getBoard();
  board.order.length = 0;
  board.panels[0].title = 'tampered';
  assert.equal(sim.order().length, 12);
  assert.equal(sim.panel('p1').title, 'Real');
});

test('remove and restore: same id and content, one rev higher, back after its nearest earlier neighbour', async () => {
  const { service, sim } = fresh();
  const events = listen(service);
  const before = sim.panel('p5');
  const gone = await service.removePanel({ id: 'p5', key: 'r1' });
  assert.deepEqual(gone, { id: 'p5', order: sim.order(), orderRev: 2, replayed: false });
  assert.ok(!gone.order.includes('p5'));
  assert.deepEqual(sim.removed(), ['p5']);
  await assert.rejects(service.savePanel({ id: 'p5', fields: { title: 'x' }, key: 's1' }), { code: 'not-found' });
  // Its neighbour p4 goes too, and the board is shuffled a little.
  sim.otherUser.remove('p4');
  sim.otherUser.move('p3', 0);
  const back = await service.restorePanel({ id: 'p5', key: 'r2' });
  assert.deepEqual(back.panel, { ...before, rev: 2 });
  assert.deepEqual(back.order.slice(0, 3), ['p3', 'p5', 'p1']);
  assert.equal(back.orderRev, 5);
  assert.deepEqual(sim.removed(), ['p4']);
  assert.deepEqual(sim.details('p5').panel, back.panel);
  await assert.rejects(service.restorePanel({ id: 'p5', key: 'r3' }), { code: 'not-found' });
  // The first panel comes back first.
  await service.removePanel({ id: 'p3', key: 'r4' });
  assert.equal((await service.restorePanel({ id: 'p3', key: 'r5' })).order[0], 'p3');
  // Replays give the first reply and do not remove or restore again.
  assert.deepEqual(await service.removePanel({ id: 'p5', key: 'r1' }), { ...gone, replayed: true });
  assert.ok(sim.order().includes('p5'));
  assert.equal(events.length, 2);
});

test('duplicate puts a copy with a new id directly after the source, from the service content', async () => {
  const { service, sim } = fresh();
  const events = listen(service);
  sim.hold('savePanel');
  const save = service.savePanel({ id: 'p2', fields: { title: 'Saved first' }, key: 's1' });
  const source = sim.panel('p2');
  const reply = await service.duplicatePanel({ id: 'p2', key: 'd1' });
  assert.deepEqual(reply.panel, { id: 'p13', title: 'Saved first copy', body: source.body, kind: source.kind, rev: 1, editedBy: 'You' });
  assert.deepEqual(reply.order.slice(0, 4), ['p1', 'p2', 'p13', 'p3']);
  assert.equal(reply.orderRev, 2);
  assert.equal(sim.details('p13').owner, 'You');
  sim.deliverAll();
  await save;
  // Undo of a duplicate is a remove; redo is a restore of the copy.
  await service.removePanel({ id: 'p13', key: 'd2' });
  const again = await service.restorePanel({ id: 'p13', key: 'd3' });
  assert.deepEqual(again.order.slice(0, 4), ['p1', 'p2', 'p13', 'p3']);
  assert.equal(again.panel.rev, 2);
  sim.next('duplicatePanel', 'commit-timeout');
  await assert.rejects(service.duplicatePanel({ id: 'p1', key: 'd4' }), { code: 'timeout' });
  const copy = await service.duplicatePanel({ id: 'p1', key: 'd4' });
  assert.equal(copy.replayed, true);
  assert.equal(sim.order().length, 14);
  assert.deepEqual(events, []);
});

test('burst emits exactly count events, is repeatable, and leaves protected panels alone', async () => {
  const run = async (options) => {
    const { service, sim } = fresh();
    const events = listen(service);
    const before = sim.panel('p3');
    sim.burst(60, 1, options);
    assert.throws(() => sim.burst(1), /already running/);
    await sim.idle();
    return { sim, events, before };
  };
  const a = await run({ protect: ['p3', 'p9'] });
  assert.equal(a.events.length, 60);
  assert.deepEqual(new Set(a.events.map((event) => event.type)), new Set(['panel', 'order', 'inserted', 'removed']));
  assert.deepEqual(a.sim.panel('p3'), a.before);
  assert.ok(a.sim.order().includes('p9'));
  assert.ok(a.sim.order().length >= 4 && a.sim.order().length <= 18);
  for (let i = 1; i < a.events.length; i += 1) {
    const [earlier, later] = [a.events[i - 1], a.events[i]];
    if (earlier.orderRev && later.orderRev) assert.ok(later.orderRev > earlier.orderRev);
  }
  const last = a.events.findLast((event) => event.order);
  assert.deepEqual(last.order, a.sim.order());
  const b = await run({ protect: ['p3', 'p9'] });
  assert.deepEqual(b.events, a.events);
  const c = await run({ seed: 5, kinds: ['reorder'] });
  assert.ok(c.events.every((event) => event.type === 'order'));
  assert.equal(c.sim.board().orderRev, 61);
  assert.deepEqual([...c.sim.order()].sort(), Array.from({ length: 12 }, (_, i) => `p${i + 1}`).sort());
});

test('idle waits for timers and bursts but not for held calls', async () => {
  const { service, sim } = fresh({ latencyMs: 25 });
  sim.hold('getPanelDetails');
  const held = service.getPanelDetails('p1');
  const save = service.savePanel({ id: 'p1', fields: { title: 'x' }, key: 'k1' });
  let done = false;
  const idle = sim.idle().then(() => {
    done = true;
  });
  await tick();
  assert.equal(done, false);
  await save;
  await idle;
  assert.equal(done, true);
  assert.equal(sim.held().length, 1);
  sim.deliverAll();
  await held;
});

test('default latency is tens of milliseconds, details are slower, and results are copies', async () => {
  globalThis.__SIM_CONFIG = undefined;
  const service = createEditorService();
  const sim = globalThis.__sim;
  const started = performance.now();
  const board = await service.getBoard();
  const afterBoard = performance.now();
  const details = await service.getPanelDetails('p1');
  const afterDetails = performance.now();
  assert.ok(afterBoard - started >= 30 && afterBoard - started < 400);
  assert.ok(afterDetails - afterBoard >= 120 && afterDetails - afterBoard < 600);
  details.panel.title = 'tampered';
  board.panels[0].title = 'tampered';
  assert.notEqual(sim.panel('p1').title, 'tampered');
  sim.configure({ latencyMs: 1 });
  const again = performance.now();
  await service.getBoard();
  assert.ok(performance.now() - again < 30);
});
