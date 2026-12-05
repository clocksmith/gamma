import assert from 'node:assert/strict';
import test from 'node:test';

import { createFeed } from './feed.js';
import { makeRows, makeTokens, makeWorkspace } from './workspace.js';

test('the same seed gives the same workspace and a different seed does not', () => {
  const a = makeWorkspace({ seed: 7, threads: 5, turnsPerThread: 3 });
  const b = makeWorkspace({ seed: 7, threads: 5, turnsPerThread: 3 });
  const c = makeWorkspace({ seed: 8, threads: 5, turnsPerThread: 3 });
  assert.deepEqual(a, b);
  assert.notDeepEqual(a, c);
  assert.equal(a.threads.length, 5);
  assert.equal(a.threads[0].messages.length, 6);
  assert.equal(new Set(a.threads.flatMap((t) => t.messages.map((m) => m.id))).size, 30);
});

test('tokens and rows are deterministic', () => {
  assert.deepEqual(makeTokens(3, 50), makeTokens(3, 50));
  assert.deepEqual(makeRows(3, 10), makeRows(3, 10));
  assert.equal(makeRows(3, 10, 100)[0].id, 100);
});

function fakeClock() {
  let time = 0;
  let nextHandle = 1;
  const timers = new Map();
  return {
    now: () => time,
    setTimer(fn, ms) {
      const handle = nextHandle;
      nextHandle += 1;
      timers.set(handle, { fn, at: time + ms });
      return handle;
    },
    clearTimer: (handle) => timers.delete(handle),
    advance(ms) {
      const target = time + ms;
      for (;;) {
        let chosen = null;
        for (const [handle, timer] of timers) {
          if (timer.at <= target && (chosen === null || timer.at < timers.get(chosen).at)) chosen = handle;
        }
        if (chosen === null) break;
        const timer = timers.get(chosen);
        timers.delete(chosen);
        time = timer.at;
        timer.fn();
      }
      time = target;
    },
    jump(ms) {
      time += ms;
    },
    pending: () => timers.size,
  };
}

test('the feed delivers every token in order and reports the expected text', async () => {
  const clock = fakeClock();
  const feed = createFeed({
    seed: 11,
    streams: [
      { threadId: 't0', messageId: 'a', tokens: 20, cadenceMs: 4 },
      { threadId: 't1', messageId: 'b', tokens: 5, cadenceMs: 20 },
    ],
    ...clock,
  });
  const text = { a: '', b: '' };
  const doneEvents = [];
  feed.subscribe((event) => {
    if (event.type === 'token') text[event.messageId] += event.text;
    else doneEvents.push(event.messageId);
  });
  const done = feed.start();
  clock.advance(200);
  const summary = await done;
  assert.equal(summary.emitted, 25);
  assert.deepEqual(text, feed.expectedText());
  assert.deepEqual(doneEvents.sort(), ['a', 'b']);
  const indexes = feed.emitted().filter((e) => e.messageId === 'a').map((e) => e.index);
  assert.deepEqual(indexes, [...Array(20).keys()]);
  assert.equal(clock.pending(), 0);
});

test('a stalled main thread does not slow the feed: overdue tokens arrive together', () => {
  const clock = fakeClock();
  const feed = createFeed({
    seed: 1,
    streams: [{ threadId: 't0', messageId: 'a', tokens: 100, cadenceMs: 4 }],
    ...clock,
  });
  let received = 0;
  feed.subscribe((event) => {
    if (event.type === 'token') received += 1;
  });
  feed.start();
  assert.equal(received, 1);
  clock.jump(200); // the arm blocked for 200 ms; no timer ran
  clock.advance(0);
  assert.equal(received, 51);
});

test('stop cancels pending delivery', () => {
  const clock = fakeClock();
  const feed = createFeed({
    seed: 1,
    streams: [{ threadId: 't0', messageId: 'a', tokens: 100, cadenceMs: 4 }],
    ...clock,
  });
  let received = 0;
  feed.subscribe(() => {
    received += 1;
  });
  feed.start();
  feed.stop();
  clock.advance(1000);
  assert.equal(received, 1);
  assert.equal(clock.pending(), 0);
});
