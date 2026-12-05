// The shared event source. It stands in for the network and the model: it
// decides what arrives and when. An arm decides only how to show it.
//
// The feed records the time each event was handed to the arm. The harness
// compares those times with the time the matching text was painted, so an arm
// cannot look smooth by showing fewer updates or by finishing later.

import { makeTokens } from './workspace.js';

/**
 * @typedef {{type:'token', threadId:string, messageId:string, index:number, text:string}} TokenEvent
 * @typedef {{type:'done', threadId:string, messageId:string, tokens:number}} DoneEvent
 */

/**
 * @param {{
 *   seed:number,
 *   streams:Array<{threadId:string, messageId:string, tokens:number, cadenceMs:number}>,
 *   now?:() => number,
 *   setTimer?:(fn:() => void, ms:number) => unknown,
 *   clearTimer?:(handle:unknown) => void,
 * }} options
 */
export function createFeed({
  seed,
  streams,
  now = () => performance.now(),
  setTimer = (fn, ms) => setTimeout(fn, ms),
  clearTimer = (handle) => clearTimeout(handle),
}) {
  const listeners = new Set();
  const emitted = [];
  const plans = streams.map((stream, order) => ({
    ...stream,
    tokensList: makeTokens(seed + order * 7919, stream.tokens),
    next: 0,
    timer: null,
    startedAt: 0,
  }));
  let running = false;
  let remaining = plans.length;
  let resolveDone;
  const done = new Promise((resolve) => {
    resolveDone = resolve;
  });

  function emit(event) {
    for (const listener of listeners) listener(event);
  }

  // Deadlines are measured from the stream's start, so a slow arm does not
  // slow the feed down. Late timers deliver every token that is already due.
  function pump(plan) {
    plan.timer = null;
    if (!running) return;
    const elapsed = now() - plan.startedAt;
    const due = Math.min(plan.tokensList.length, Math.floor(elapsed / plan.cadenceMs) + 1);
    while (plan.next < due) {
      const index = plan.next;
      plan.next += 1;
      emitted.push({ threadId: plan.threadId, messageId: plan.messageId, index, at: now() });
      emit({
        type: 'token',
        threadId: plan.threadId,
        messageId: plan.messageId,
        index,
        text: plan.tokensList[index],
      });
    }
    if (plan.next >= plan.tokensList.length) {
      emit({
        type: 'done',
        threadId: plan.threadId,
        messageId: plan.messageId,
        tokens: plan.tokensList.length,
      });
      remaining -= 1;
      if (remaining === 0) {
        running = false;
        resolveDone({ emitted: emitted.length, finishedAt: now() });
      }
      return;
    }
    const nextDeadline = plan.startedAt + plan.next * plan.cadenceMs;
    plan.timer = setTimer(() => pump(plan), Math.max(0, nextDeadline - now()));
  }

  return {
    /** Register the arm's handler. Returns an unsubscribe function. */
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    start() {
      if (running) return done;
      running = true;
      const startedAt = now();
      for (const plan of plans) {
        plan.startedAt = startedAt;
        pump(plan);
      }
      return done;
    },
    stop() {
      running = false;
      for (const plan of plans) {
        if (plan.timer !== null) clearTimer(plan.timer);
        plan.timer = null;
      }
    },
    /** Emission log for the harness: one entry per token, in order. */
    emitted() {
      return emitted.slice();
    },
    /** The full text each stream must end with, keyed by message id. */
    expectedText() {
      const out = {};
      for (const plan of plans) out[plan.messageId] = plan.tokensList.join('');
      return out;
    },
    done,
  };
}
