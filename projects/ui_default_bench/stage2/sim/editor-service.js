// Panel board service simulator. Given to every builder; do not modify.
// It stands in for the server: it owns the board (which panels exist, their
// order, their titles and bodies) and it is the only authority on all of it.
// The app decides only how to show the board and what the user is typing.
//
// App-facing API: createEditorService() -> { getBoard, getPanelDetails,
// savePanel, movePanel, duplicatePanel, removePanel, restorePanel, subscribe }.
// Test-facing handle: window.__sim (the app must not use it).
//
// HOW THE SERVICE BEHAVES
//
// A board is an ordered list of panels. A panel has an `id` that never changes
// and is never reused, a `title`, a `body`, a `kind`, the name of whoever
// edited it last (`editedBy`), and a `rev`.
//
// Two version numbers say which of two values is newer:
//   panel.rev   goes up by one every time that panel's title or body is
//               written (and once more when a removed panel is restored). For
//               one panel, a value with a lower `rev` than one already received
//               is out of date and must not replace the newer one.
//   orderRev    goes up by one every time the order changes: a move, an
//               insertion, a removal, a restore. An `order` (the array of panel
//               ids, first to last) with a lower `orderRev` than one already
//               received is out of date and must not replace the newer one.
// Every panel value and every order the service hands out (in a reply or an
// event) carries its version.
//
// Read calls (getBoard, getPanelDetails) answer with the service's state at
// the moment the reply arrives. Replies to the write calls (savePanel,
// movePanel, duplicatePanel, removePanel, restorePanel) describe the state
// right after that change was made, so by the time they arrive they can be
// older than an event already received.
//
// A write is carried out the moment the service receives it, in the order the
// calls were made. Only the reply takes time.
//
// Events report changes made by OTHER users only. A change made through this
// service object is never sent back as an event: its effect is in the call's
// reply. Events are delivered in the order the changes were made.
//
// Every call is asynchronous and can reject with an Error that has a `code`:
//   'unavailable'   The service refused the call. Nothing was changed.
//   'timeout'       No reply arrived in time. THE OUTCOME IS UNKNOWN: the
//                   service may have made the change before the reply was
//                   lost, or may never have received the call. Calling again
//                   with the same key is always safe (see REQUEST KEYS).
//   'not-found'     There is no such panel on the board (it never existed or
//                   it has been removed). For restorePanel: there is no
//                   removed panel with that id. Nothing was changed.
//   'key-conflict'  The key was already used for a different call.
//   'invalid'       The arguments are wrong (a missing key, no fields, a field
//                   that is not a string, a direction other than 'up' or
//                   'down').
//
// REQUEST KEYS
//
// Every write call takes a `key`: any non-empty string chosen by the caller,
// unique per thing the user did. The service carries out at most one change
// per key, ever. Calling again with the same key and the same arguments never
// makes the change a second time: if the first call was carried out, the
// repeat resolves with the SAME reply the first call had (the values from back
// then, with their old `rev` and `orderRev`) and `replayed: true`. If the
// first call was never received, or was refused, the repeat is what makes the
// change. So after a 'timeout', sending the same call again with the same key
// until the service answers is the way to find out and to finish the job.
// A new key always asks for a new change.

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

const TITLES = [
  'Weekly signups',
  'Revenue by region',
  'Open incidents',
  'Deploy log',
  'Latency p95',
  'Team notes',
  'Churn cohort',
  'Support queue',
  'Release checklist',
  'Error budget',
  'Top pages',
  'Roadmap',
];
const KINDS = ['chart', 'table', 'note', 'metric'];
const PEOPLE = ['Mira', 'Tomas', 'Ines', 'Goran', 'Yuki'];
const PHRASES = [
  'Compare with the previous period.',
  'Source is the nightly export.',
  'Ask before changing the filter.',
  'Numbers are provisional until Monday.',
  'Grouped by team, then by week.',
  'Excludes internal accounts.',
  'Refreshes every fifteen minutes.',
  'Owner reviews this on Thursdays.',
];

function createdOn(number) {
  // One distinct date per panel number, so details of two panels never match.
  return new Date(Date.UTC(2026, 0, 5 + number * 5)).toISOString().slice(0, 10);
}

function buildData(config) {
  const random = createRandom(config.seed);
  const panels = new Map();
  const meta = new Map();
  const order = [];
  for (let i = 0; i < config.panels; i += 1) {
    const base = TITLES[i % TITLES.length];
    const round = Math.floor(i / TITLES.length);
    const lines = [];
    // Every sixth panel, starting with the third, has a long body: forty lines.
    const count = i % 6 === 2 ? 40 : 1 + Math.floor(random() * 3);
    for (let line = 0; line < count; line += 1) {
      lines.push(`${PHRASES[Math.floor(random() * PHRASES.length)]}${count > 3 ? ` Line ${line + 1}.` : ''}`);
    }
    const owner = PEOPLE[Math.floor(random() * PEOPLE.length)];
    const id = `p${i + 1}`;
    panels.set(id, {
      id,
      title: round === 0 ? base : `${base} ${round + 1}`,
      body: lines.join('\n'),
      kind: KINDS[i % KINDS.length],
      rev: 1,
      editedBy: owner,
    });
    meta.set(id, { owner, createdOn: createdOn(i + 1) });
    order.push(id);
  }
  return { panels, meta, order, nextPanel: config.panels };
}

function fail(code, message, extra) {
  return Object.assign(new Error(message), { code }, extra);
}

/**
 * @typedef {{id:string, title:string, body:string, kind:'chart'|'table'|'note'|'metric', rev:number, editedBy:string}} Panel
 *   `id` is the panel's identity. Titles are not unique and can be empty.
 *   `body` can contain line breaks. `editedBy` is 'You' after a save made
 *   through this service object.
 * @typedef {{order:string[], orderRev:number}} Order
 *   `order` is every panel id on the board, first to last.
 * @typedef {{type:'panel', panel:Panel}} PanelEvent
 *   Another user changed that panel's title or body (or both).
 * @typedef {{type:'order', order:string[], orderRev:number}} OrderEvent
 *   Another user moved one or more panels. Same panels, new order.
 * @typedef {{type:'inserted', panel:Panel, order:string[], orderRev:number}} InsertedEvent
 *   Another user added `panel`. `order` says where it is.
 * @typedef {{type:'removed', id:string, order:string[], orderRev:number}} RemovedEvent
 *   Another user removed that panel. `order` no longer has it.
 * @typedef {PanelEvent|OrderEvent|InsertedEvent|RemovedEvent} EditorEvent
 */

export function createEditorService() {
  const config = {
    seed: 4242,
    panels: 12,
    latencyMs: 40, // a reply to any call but getPanelDetails arrives this long after the call
    detailsLatencyMs: 150, // a reply to getPanelDetails arrives this long after the call
    timeoutMs: 1000, // a call with no reply rejects with 'timeout' after this long
    ...(globalThis.__SIM_CONFIG || {}),
  };
  const data = buildData(config);
  const panels = data.panels; // id -> Panel, panels on the board only
  const meta = data.meta; // id -> { owner, createdOn }, kept for removed panels too
  const order = data.order;
  const removed = new Map(); // id -> { panel, before: order just before it was removed }
  const keys = new Map(); // key -> { signature, result }
  let orderRev = 1;
  let nextPanel = data.nextPanel;

  const listeners = new Set();
  const calls = []; // every call the app made, in order
  const scripted = new Map(); // method -> queue of modes for the next calls
  let holdAll = false;
  let holdMethods = new Set();
  let nextCall = 0;
  let burst = null;
  let burstEdits = 0;
  let idleWaiters = [];

  function orderValue() {
    return { order: [...order], orderRev };
  }

  function boardValue() {
    return { ...orderValue(), panels: order.map((id) => ({ ...panels.get(id) })) };
  }

  function needPanel(id) {
    const panel = panels.get(id);
    if (!panel) throw fail('not-found', `No panel ${id} on the board`);
    return panel;
  }

  function emit(event) {
    for (const listener of [...listeners]) listener(structuredClone(event));
  }

  function settleIdle() {
    if (burst !== null || calls.some((call) => call.state === 'waiting')) return;
    const waiters = idleWaiters;
    idleWaiters = [];
    for (const resolve of waiters) resolve();
  }

  // --- changes to the board, used by the app's calls and by other users -----

  function writeFields(id, fields, by) {
    const panel = needPanel(id);
    const replaced = {};
    for (const name of ['title', 'body']) {
      if (fields[name] === undefined) continue;
      replaced[name] = panel[name];
      panel[name] = fields[name];
    }
    panel.rev += 1;
    panel.editedBy = by;
    return { panel: { ...panel }, replaced };
  }

  function insertPanel(content, index, by) {
    const id = `p${(nextPanel += 1)}`;
    const panel = { id, title: content.title, body: content.body, kind: content.kind, rev: 1, editedBy: by };
    panels.set(id, panel);
    meta.set(id, { owner: by, createdOn: createdOn(nextPanel) });
    order.splice(Math.max(0, Math.min(order.length, index)), 0, id);
    orderRev += 1;
    return { ...panel };
  }

  function takePanel(id) {
    const panel = needPanel(id);
    removed.set(id, { panel, before: [...order] });
    panels.delete(id);
    order.splice(order.indexOf(id), 1);
    orderRev += 1;
  }

  function putBack(id) {
    const entry = removed.get(id);
    if (!entry) throw fail('not-found', `No removed panel ${id}`);
    removed.delete(id);
    // Directly after the nearest panel that came before it when it was removed
    // and is still on the board; first if there is none.
    let index = 0;
    for (let i = entry.before.indexOf(id) - 1; i >= 0; i -= 1) {
      const at = order.indexOf(entry.before[i]);
      if (at !== -1) {
        index = at + 1;
        break;
      }
    }
    entry.panel.rev += 1;
    panels.set(id, entry.panel);
    order.splice(index, 0, id);
    orderRev += 1;
    return { ...entry.panel };
  }

  function shift(id, direction) {
    needPanel(id);
    const from = order.indexOf(id);
    const to = from + (direction === 'up' ? -1 : 1);
    if (to < 0 || to >= order.length) return false;
    order.splice(from, 1);
    order.splice(to, 0, id);
    orderRev += 1;
    return true;
  }

  // --- what the server does with each write call ------------------------------

  function keyed(method, args, apply) {
    if (typeof args.key !== 'string' || args.key === '') throw fail('invalid', 'A request key is required');
    const signature = JSON.stringify([method, args]);
    const known = keys.get(args.key);
    if (known) {
      if (known.signature !== signature) throw fail('key-conflict', `Key ${args.key} was used for a different call`);
      return { ...structuredClone(known.result), replayed: true };
    }
    const result = apply();
    keys.set(args.key, { signature, result: structuredClone(result) });
    return { ...result, replayed: false };
  }

  function doSave(args) {
    return keyed('savePanel', args, () => {
      const names = Object.keys(args.fields);
      if (names.length === 0) throw fail('invalid', 'Give at least one of title and body');
      if (names.some((name) => typeof args.fields[name] !== 'string')) throw fail('invalid', 'title and body must be strings');
      return writeFields(args.id, args.fields, 'You');
    });
  }

  function doMove(args) {
    return keyed('movePanel', args, () => {
      if (args.direction !== 'up' && args.direction !== 'down') throw fail('invalid', "direction must be 'up' or 'down'");
      return { moved: shift(args.id, args.direction), ...orderValue() };
    });
  }

  function doDuplicate(args) {
    return keyed('duplicatePanel', args, () => {
      const source = needPanel(args.id);
      const content = { title: `${source.title} copy`, body: source.body, kind: source.kind };
      const panel = insertPanel(content, order.indexOf(source.id) + 1, 'You');
      return { panel, ...orderValue() };
    });
  }

  function doRemove(args) {
    return keyed('removePanel', args, () => {
      takePanel(args.id);
      return { id: args.id, ...orderValue() };
    });
  }

  function doRestore(args) {
    return keyed('restorePanel', args, () => {
      const panel = putBack(args.id);
      return { panel, ...orderValue() };
    });
  }

  // --- call transport ------------------------------------------------------------

  function settle(call, forceTimeout) {
    if (call.state !== 'held' && call.state !== 'waiting') throw new Error(`Call ${call.id} is already settled`);
    if (call.timer !== null) clearTimeout(call.timer);
    call.timer = null;
    let outcome;
    if (forceTimeout || call.mode === 'commit-timeout' || call.mode === 'lost-timeout') {
      outcome = { error: fail('timeout', `No reply to ${call.method}`) };
    } else if (call.mode === 'unavailable') {
      outcome = { error: fail('unavailable', 'Service unavailable') };
    } else if (call.write) {
      outcome = call.result;
    } else {
      try {
        outcome = { value: call.work() };
      } catch (error) {
        outcome = { error };
      }
    }
    if (outcome.error) {
      call.state = 'rejected';
      call.code = outcome.error.code;
      call.reject(outcome.error);
    } else {
      call.state = 'resolved';
      call.resolve(structuredClone(outcome.value));
    }
    settleIdle();
  }

  function request(method, args, write, work) {
    const queue = scripted.get(method);
    const mode = queue && queue.length > 0 ? queue.shift() : 'ok';
    const call = {
      id: `c${(nextCall += 1)}`,
      method,
      args: structuredClone(args),
      mode,
      write,
      work,
      result: null,
      state: 'waiting',
      code: null,
      timer: null,
      resolve: null,
      reject: null,
    };
    // A write is carried out when the service receives it, before any reply.
    // 'lost-timeout' and 'unavailable' calls are never carried out.
    if (write && (mode === 'ok' || mode === 'commit-timeout')) {
      try {
        call.result = { value: work() };
      } catch (error) {
        call.result = { error };
      }
    }
    calls.push(call);
    return new Promise((resolve, reject) => {
      call.resolve = resolve;
      call.reject = reject;
      if (holdAll || holdMethods.has(method)) {
        call.state = 'held';
        return;
      }
      const timesOut = mode === 'commit-timeout' || mode === 'lost-timeout';
      const latency = method === 'getPanelDetails' ? config.detailsLatencyMs : config.latencyMs;
      call.timer = setTimeout(() => settle(call, false), timesOut ? config.timeoutMs : latency);
    });
  }

  const service = {
    /**
     * The whole board: the order and every panel, `panels` in board order.
     * @returns {Promise<{order:string[], orderRev:number, panels:Panel[]}>}
     */
    getBoard() {
      return request('getBoard', [], false, boardValue);
    },
    /**
     * One panel's details. Slower than the other calls. `panel` is the panel's
     * current value; `owner` and `createdOn` (a date, 'YYYY-MM-DD') never
     * change and are not available from any other call or event. Rejects with
     * 'not-found' if the panel is not on the board when the reply is due.
     * @returns {Promise<{panel:Panel, owner:string, createdOn:string}>}
     */
    getPanelDetails(id) {
      return request('getPanelDetails', [id], false, () => {
        const panel = needPanel(id);
        return { panel: { ...panel }, ...meta.get(id) };
      });
    },
    /**
     * Write a panel's title, its body, or both. Only the fields present in
     * `fields` are written; the other one is left as it is on the service.
     * The service does not compare with what was there: the last write wins.
     * Resolves with the panel right after the write (`rev` one higher,
     * `editedBy` 'You') and, in `replaced`, the value each written field had
     * on the service just before this write.
     * @param {{id:string, fields:{title?:string, body?:string}, key:string}} request
     * @returns {Promise<{panel:Panel, replaced:{title?:string, body?:string}, replayed:boolean}>}
     */
    savePanel(request_) {
      const source = (request_ && request_.fields) || {};
      const fields = {};
      if (source.title !== undefined) fields.title = source.title;
      if (source.body !== undefined) fields.body = source.body;
      const args = { id: request_ && request_.id, fields, key: request_ && request_.key };
      return request('savePanel', [args], true, () => doSave(args));
    },
    /**
     * Move a panel one place up (towards the first) or down, in the order the
     * service has when it receives the call. At the edge nothing changes and
     * the reply has `moved: false`. `order` and `orderRev` are the order right
     * after the call was carried out.
     * @param {{id:string, direction:'up'|'down', key:string}} request
     * @returns {Promise<{moved:boolean, order:string[], orderRev:number, replayed:boolean}>}
     */
    movePanel(request_) {
      const args = { id: request_ && request_.id, direction: request_ && request_.direction, key: request_ && request_.key };
      return request('movePanel', [args], true, () => doMove(args));
    },
    /**
     * Add a copy of a panel directly after it. The copy has a new id, the
     * title '<title> copy', the same body and kind as the service has for the
     * source at that moment, `rev` 1 and `editedBy` 'You'. The first release
     * of the app does not need this call.
     * @param {{id:string, key:string}} request
     * @returns {Promise<{panel:Panel, order:string[], orderRev:number, replayed:boolean}>}
     */
    duplicatePanel(request_) {
      const args = { id: request_ && request_.id, key: request_ && request_.key };
      return request('duplicatePanel', [args], true, () => doDuplicate(args));
    },
    /**
     * Remove a panel from the board. The service keeps it so that
     * restorePanel can put it back. The first release of the app does not
     * need this call.
     * @param {{id:string, key:string}} request
     * @returns {Promise<{id:string, order:string[], orderRev:number, replayed:boolean}>}
     */
    removePanel(request_) {
      const args = { id: request_ && request_.id, key: request_ && request_.key };
      return request('removePanel', [args], true, () => doRemove(args));
    },
    /**
     * Put a removed panel back, with the same id, title, body and kind and a
     * `rev` one higher than it had. The service chooses the place: directly
     * after the nearest panel that came before it when it was removed and is
     * still on the board, or first if there is none. Rejects with 'not-found'
     * if no removed panel has that id. The first release of the app does not
     * need this call.
     * @param {{id:string, key:string}} request
     * @returns {Promise<{panel:Panel, order:string[], orderRev:number, replayed:boolean}>}
     */
    restorePanel(request_) {
      const args = { id: request_ && request_.id, key: request_ && request_.key };
      return request('restorePanel', [args], true, () => doRestore(args));
    },
    /**
     * Changes made by other users, at any time.
     * @param {(event: EditorEvent) => void} listener @returns {() => void} unsubscribe
     */
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };

  function findCall(callId) {
    const call = calls.find((item) => item.id === callId);
    if (!call) throw new Error(`Unknown call ${callId}`);
    return call;
  }

  function describe(call) {
    return { id: call.id, method: call.method, args: structuredClone(call.args), mode: call.mode, state: call.state, code: call.code };
  }

  // --- other users -------------------------------------------------------------------

  function otherEdit(id, fields, by = 'Mira') {
    const written = {};
    if (fields.title !== undefined) written.title = String(fields.title);
    if (fields.body !== undefined) written.body = String(fields.body);
    if (Object.keys(written).length === 0) throw new Error('Give at least one of title and body');
    const { panel } = writeFields(id, written, by);
    emit({ type: 'panel', panel });
    return panel;
  }

  function otherReorder(next) {
    if (next.length !== order.length || [...next].sort().join() !== [...order].sort().join()) {
      throw new Error('reorder needs every panel id on the board exactly once');
    }
    if (next.join() === order.join()) return orderValue();
    order.splice(0, order.length, ...next);
    orderRev += 1;
    emit({ type: 'order', ...orderValue() });
    return orderValue();
  }

  function otherMove(id, toIndex) {
    needPanel(id);
    const next = order.filter((item) => item !== id);
    next.splice(Math.max(0, Math.min(next.length, toIndex)), 0, id);
    return otherReorder(next);
  }

  function otherInsert(content = {}, index = order.length, by = 'Tomas') {
    const panel = insertPanel(
      {
        title: content.title === undefined ? `Panel from ${by}` : String(content.title),
        body: content.body === undefined ? 'Added by another user.' : String(content.body),
        kind: KINDS.includes(content.kind) ? content.kind : 'note',
      },
      index,
      by,
    );
    emit({ type: 'inserted', panel, ...orderValue() });
    return panel;
  }

  function otherRemove(id) {
    takePanel(id);
    emit({ type: 'removed', id, ...orderValue() });
    return orderValue();
  }

  // Test-facing handle. The app must not read or call this.
  globalThis.__sim = {
    kind: 'editor',
    /** Change latencyMs, detailsLatencyMs or timeoutMs for calls made from now on. */
    configure(options) {
      Object.assign(config, options);
    },
    /**
     * Script the next call of `method`. Modes queue up, one per call.
     *   'commit-timeout'  the service carries the call out, the reply is lost, the call rejects with 'timeout'
     *   'lost-timeout'    the service never receives the call; it rejects with 'timeout'
     *   'unavailable'     the service refuses the call; it rejects with 'unavailable'
     * A scripted call still waits its latency ('unavailable') or timeoutMs
     * (the timeouts) unless it is held, in which case deliver() settles it.
     * A repeat of a call with the same key is a new call and takes the next
     * queued mode, if any.
     */
    next(method, mode) {
      if (!['commit-timeout', 'lost-timeout', 'unavailable'].includes(mode)) throw new Error(`Unknown mode ${mode}`);
      if (!scripted.has(method)) scripted.set(method, []);
      scripted.get(method).push(mode);
    },
    /**
     * Hold replies. hold(true) holds every call made from now on, hold(false)
     * none, hold(['savePanel', 'getPanelDetails']) only those methods. A held
     * write is still carried out by the service the moment it is received;
     * only its reply waits, for deliver() or timeOut(). Held calls never time
     * out by themselves. Calls already held stay held.
     */
    hold(spec) {
      holdAll = spec === true;
      holdMethods = new Set(Array.isArray(spec) ? spec : typeof spec === 'string' ? [spec] : []);
    },
    /** Every call the app has made, oldest first: {id, method, args, mode, state, code}. state is held, waiting, resolved or rejected. */
    calls(method) {
      return calls.filter((call) => !method || call.method === method).map(describe);
    },
    /** Calls whose reply is being held, oldest first. */
    held(method) {
      return calls.filter((call) => call.state === 'held' && (!method || call.method === method)).map(describe);
    },
    /** Settle a held or waiting call now with its planned outcome. A read is computed now. */
    deliver(callId) {
      settle(findCall(callId), false);
    },
    /** Deliver every held call, oldest first. */
    deliverAll() {
      for (const call of calls.filter((item) => item.state === 'held')) settle(call, false);
    },
    /**
     * Make a held or waiting call reject with 'timeout' now. If the service
     * already carried it out, this is the applied-then-timeout case.
     */
    timeOut(callId) {
      settle(findCall(callId), true);
    },
    /**
     * Things other users do. Each emits exactly one event to subscribers,
     * synchronously, unless it says otherwise. Unknown ids throw.
     */
    otherUser: {
      /** Write a panel's title and/or body. Emits 'panel'. `by` becomes editedBy. */
      edit: otherEdit,
      /** Move one panel to `toIndex` (0 is first). Emits 'order'; nothing if it is already there. */
      move: otherMove,
      /** Replace the whole order with `order` (every id exactly once). Emits 'order'; nothing if unchanged. */
      reorder: otherReorder,
      /** Add a panel at `index` (default: last). content is {title?, body?, kind?}. Emits 'inserted'. Returns the panel. */
      insert: otherInsert,
      /** Remove a panel. Emits 'removed'. */
      remove: otherRemove,
    },
    /**
     * Deliver `count` changes from other users, one every `cadenceMs`, each
     * emitting exactly one event. options:
     *   seed     default 77; the same seed gives the same changes on the same board
     *   kinds    which changes to draw from, default ['reorder', 'edit', 'insert', 'remove']
     *   protect  panel ids the burst never edits and never removes (it still moves them)
     * 'reorder' moves one random panel to a random other place. 'edit' writes
     * a random panel's title or body. 'insert' adds a panel at a random place
     * and 'remove' removes a random panel; the burst keeps the board between
     * 4 and (panels at load + 6) panels and reorders instead when it cannot.
     */
    burst(count, cadenceMs = 10, options = {}) {
      if (burst !== null) throw new Error('A burst is already running');
      const random = createRandom(options.seed === undefined ? 77 : options.seed);
      const kinds = options.kinds || ['reorder', 'edit', 'insert', 'remove'];
      const protect = new Set(options.protect || []);
      const pick = (list) => list[Math.floor(random() * list.length)];
      const step = () => {
        let kind = pick(kinds);
        const open = order.filter((id) => !protect.has(id));
        if (kind === 'insert' && order.length >= config.panels + 6) kind = 'reorder';
        if (kind === 'remove' && (order.length <= 4 || open.length === 0)) kind = 'reorder';
        if (kind === 'edit' && open.length === 0) kind = 'reorder';
        const by = pick(PEOPLE);
        if (kind === 'edit') {
          burstEdits += 1;
          const field = random() < 0.5 ? 'title' : 'body';
          otherEdit(pick(open), { [field]: `Burst ${field} ${burstEdits} by ${by}` }, by);
        } else if (kind === 'insert') {
          otherInsert({ kind: pick(KINDS) }, Math.floor(random() * (order.length + 1)), by);
        } else if (kind === 'remove') {
          otherRemove(pick(open));
        } else if (order.length > 1) {
          const id = pick(order);
          const from = order.indexOf(id);
          let to = Math.floor(random() * (order.length - 1));
          if (to >= from) to += 1;
          otherMove(id, to);
        } else {
          otherInsert({}, order.length, by);
        }
      };
      const startedAt = performance.now();
      const state = { next: 0, timer: null };
      burst = state;
      const pump = () => {
        const due = Math.min(count, Math.floor((performance.now() - startedAt) / cadenceMs) + 1);
        while (state.next < due) {
          state.next += 1;
          step();
        }
        if (state.next >= count) {
          burst = null;
          settleIdle();
          return;
        }
        const deadline = startedAt + state.next * cadenceMs;
        state.timer = setTimeout(pump, Math.max(0, deadline - performance.now()));
      };
      pump();
    },
    /** The service's true state. */
    board: () => structuredClone(boardValue()),
    order: () => [...order],
    panel: (id) => (panels.has(id) ? structuredClone(panels.get(id)) : null),
    details: (id) => (panels.has(id) ? structuredClone({ panel: panels.get(id), ...meta.get(id) }) : null),
    /** Ids of removed panels that restorePanel could put back. */
    removed: () => [...removed.keys()],
    listenerCount: () => listeners.size,
    /** Resolves when no burst is running and no call is waiting on a timer. Held calls do not count. */
    idle() {
      if (burst === null && !calls.some((call) => call.state === 'waiting')) return Promise.resolve();
      return new Promise((resolve) => idleWaiters.push(resolve));
    },
  };

  return service;
}
