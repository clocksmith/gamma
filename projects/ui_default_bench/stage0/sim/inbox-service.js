// Support inbox service simulator. Given to every builder; do not modify.
// It stands in for the server: it owns the threads and decides when streamed
// text arrives. The app decides only how to show it.
//
// App-facing API: createInboxService() -> { listThreads, sendReply,
// cancelStream, subscribe }.
// Test-facing handle: window.__sim (the app must not use it).

function createRandom(seed) {
  let state = seed >>> 0;
  return function next() {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const WORDS = (
  'order refund invoice delivery account password update shipping address payment card ' +
  'renewal upgrade cancel return replace warranty login email phone receipt discount ' +
  'thanks please again still waiting today tomorrow morning support team manager reply'
).split(' ');
const FIRST = ['Ada', 'Bo', 'Cy', 'Dee', 'Eli', 'Fay', 'Gus', 'Hal', 'Ivy', 'Jo'];
const LAST = ['Reyes', 'Okafor', 'Lindqvist', 'Tanaka', 'Moreau', 'Novak', 'Silva', 'Haddad'];
const STATUSES = ['open', 'pending', 'closed'];

function words(random, count) {
  let out = '';
  for (let i = 0; i < count; i += 1) out += `${WORDS[Math.floor(random() * WORDS.length)]} `;
  return out.trimEnd();
}

function capitalize(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function buildThreads(seed, count) {
  const random = createRandom(seed);
  const threads = [];
  for (let t = 0; t < count; t += 1) {
    const customer = `${FIRST[t % FIRST.length]} ${LAST[Math.floor(random() * LAST.length)]}`;
    const messages = [];
    const turns = 3 + Math.floor(random() * 6);
    for (let m = 0; m < turns * 2; m += 1) {
      messages.push({
        id: `t${t}-m${m}`,
        author: m % 2 === 0 ? 'customer' : 'agent',
        text: capitalize(words(random, 20 + Math.floor(random() * 60))) + '.',
      });
    }
    threads.push({
      id: `t${t}`,
      customer,
      subject: `${capitalize(words(random, 3))} #${1000 + t}`,
      status: STATUSES[t % STATUSES.length],
      unread: t % 5 === 0,
      messages,
    });
  }
  return threads;
}

/**
 * @typedef {{id:string, author:'customer'|'agent', text:string}} Message
 * @typedef {{id:string, customer:string, subject:string, status:'open'|'pending'|'closed', unread:boolean, messages:Message[]}} Thread
 * @typedef {{type:'message-start', threadId:string, messageId:string, author:'customer'}
 *   | {type:'token', threadId:string, messageId:string, text:string}
 *   | {type:'message-end', threadId:string, messageId:string, cancelled:boolean}} InboxEvent
 */

export function createInboxService() {
  const config = { seed: 4242, threads: 40, tokens: 60, cadenceMs: 15, ...(globalThis.__SIM_CONFIG || {}) };
  const threads = buildThreads(config.seed, config.threads);
  const listeners = new Set();
  const streams = new Map(); // threadId -> stream
  const texts = new Map(); // messageId -> full expected text
  const delivered = new Map(); // messageId -> text delivered so far
  const sent = [];
  let nextMessage = 0;
  let streamSeed = config.seed + 1;
  let idleWaiters = [];

  function emit(event) {
    for (const listener of [...listeners]) listener(event);
  }

  function settleIdle() {
    if (streams.size > 0) return;
    const waiters = idleWaiters;
    idleWaiters = [];
    for (const resolve of waiters) resolve();
  }

  function startStream(threadId, options = {}) {
    if (streams.has(threadId)) throw new Error(`Thread ${threadId} already has a streaming message`);
    const tokens = options.tokens ?? config.tokens;
    const cadenceMs = options.cadenceMs ?? config.cadenceMs;
    const random = createRandom((streamSeed += 7919));
    const list = [];
    for (let i = 0; i < tokens; i += 1) list.push(`${WORDS[Math.floor(random() * WORDS.length)]} `);
    const messageId = `s${(nextMessage += 1)}`;
    texts.set(messageId, list.join(''));
    delivered.set(messageId, '');
    const stream = { threadId, messageId, list, next: 0, timer: null, startedAt: performance.now(), cadenceMs };
    streams.set(threadId, stream);
    emit({ type: 'message-start', threadId, messageId, author: 'customer' });
    pump(stream);
    return messageId;
  }

  function finish(stream, cancelled) {
    if (stream.timer !== null) clearTimeout(stream.timer);
    streams.delete(stream.threadId);
    emit({ type: 'message-end', threadId: stream.threadId, messageId: stream.messageId, cancelled });
    settleIdle();
  }

  // Deadlines are measured from the stream's start, so a slow app does not
  // slow the service down: overdue tokens arrive together.
  function pump(stream) {
    stream.timer = null;
    if (streams.get(stream.threadId) !== stream) return;
    const elapsed = performance.now() - stream.startedAt;
    const due = Math.min(stream.list.length, Math.floor(elapsed / stream.cadenceMs) + 1);
    while (stream.next < due && streams.get(stream.threadId) === stream) {
      const text = stream.list[stream.next];
      stream.next += 1;
      delivered.set(stream.messageId, delivered.get(stream.messageId) + text);
      emit({ type: 'token', threadId: stream.threadId, messageId: stream.messageId, text });
    }
    if (streams.get(stream.threadId) !== stream) return;
    if (stream.next >= stream.list.length) {
      finish(stream, false);
      return;
    }
    const deadline = stream.startedAt + stream.next * stream.cadenceMs;
    stream.timer = setTimeout(() => pump(stream), Math.max(0, deadline - performance.now()));
  }

  const service = {
    /** @returns {Promise<Thread[]>} A fresh copy of every thread. */
    async listThreads() {
      return structuredClone(threads);
    },
    /**
     * Post the agent's reply. Resolves with the stored message. The customer's
     * response then streams to subscribers as message-start, token and
     * message-end events for the same thread.
     * @returns {Promise<Message>}
     */
    async sendReply(threadId, text) {
      const thread = threads.find((item) => item.id === threadId);
      if (!thread) throw new Error(`Unknown thread ${threadId}`);
      if (streams.has(threadId)) throw new Error(`Thread ${threadId} is still receiving a message`);
      const message = { id: `a${(nextMessage += 1)}`, author: 'agent', text };
      thread.messages.push(message);
      sent.push({ threadId, text });
      queueMicrotask(() => startStream(threadId));
      return { ...message };
    },
    /** Stop the streaming message in a thread, if any. Emits message-end with cancelled: true. */
    cancelStream(threadId) {
      const stream = streams.get(threadId);
      if (stream) finish(stream, true);
    },
    /** @param {(event: InboxEvent) => void} listener @returns {() => void} unsubscribe */
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };

  // Test-facing handle. The app must not read or call this.
  globalThis.__sim = {
    kind: 'inbox',
    configure(options) {
      Object.assign(config, options);
    },
    /** Start a customer message in any thread without a reply being sent. */
    incoming(threadId, options) {
      return startStream(threadId, options);
    },
    expectedText: (messageId) => texts.get(messageId),
    deliveredText: (messageId) => delivered.get(messageId),
    activeStreams: () => [...streams.keys()],
    sent: () => sent.slice(),
    listenerCount: () => listeners.size,
    threads: () => structuredClone(threads),
    idle() {
      if (streams.size === 0) return Promise.resolve();
      return new Promise((resolve) => idleWaiters.push(resolve));
    },
  };

  return service;
}
