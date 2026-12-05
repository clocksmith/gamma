// Inventory desk service simulator. Given to every builder; do not modify.
// It stands in for the server: it owns the accounts, the stock counts and the
// reservations, and it is the only authority on all three. The app decides
// only how to show them.
//
// App-facing API: createInventoryService() -> { listAccounts, listStock,
// listReservations, reserve, lookupRequest, release, subscribe }.
// Test-facing handle: window.__sim (the app must not use it).
//
// HOW THE SERVICE BEHAVES
//
// Stock is shared by every account. Each item has one `available` count and a
// `version` that goes up by one every time that item's count changes. Any
// stock value the service hands out (in a list, a reply, an error or an event)
// carries its version. For one item, a value with a lower version than one
// already received is out of date and must not replace the newer one.
//
// Read calls (listAccounts, listStock, listReservations, lookupRequest) answer
// with the service's state at the moment the reply arrives. Replies to
// `reserve` and `release` describe the state right after that change was made,
// so by the time they arrive they can be older than an event already received.
//
// Events report stock changes made by OTHER clerks only. A change made through
// this service object (`reserve`, `release`) is never sent back as an event:
// its effect on stock is in the call's reply, and afterwards in `listStock`
// and `lookupRequest`.
//
// Every call is asynchronous and can reject with an Error that has a `code`:
//   'insufficient'  reserve only. Not enough stock; nothing was reserved.
//                   `error.available` is the count that was there and
//                   `error.stock` is that item's current stock value.
//   'unavailable'   The service refused the call. Nothing was changed.
//   'timeout'       No reply arrived in time. THE OUTCOME IS UNKNOWN: the
//                   service may have made the change before the reply was
//                   lost, or may never have received the call. Once a call has
//                   rejected with 'timeout' the service will not act on it
//                   later, so what `lookupRequest` or a list says afterwards
//                   is final for that call.
//   'key-conflict'  reserve only. The key was already used with a different
//                   account, item or quantity.
//   'gone'          reserve only. The key's reservation was made and has
//                   since been released.
//   'not-found'     release only. No reservation ever had that id.
//   'invalid'       The arguments are wrong (unknown account or item, a
//                   quantity that is not a whole number of at least 1, a
//                   missing key).
//
// REQUEST KEYS
//
// `reserve` takes a `key`: any non-empty string chosen by the caller, unique
// per thing the clerk asked for. The service makes at most one reservation
// per key, ever. The reservation records its key, so it can be recognised in
// `listReservations`, and `lookupRequest(key)` says what the service did with
// it. Calling `reserve` again with the same key and the same arguments never
// makes a second reservation: if the first call was recorded it resolves with
// the same reservation and `replayed: true`. Note that if the first call was
// never received, the repeat is what makes the reservation. Calling `reserve`
// with a new key always asks for a new reservation.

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

const ACCOUNT_NAMES = [
  'Alder Hardware',
  'Birch Outfitters',
  'Cedar Supply',
  'Dune Cycles',
  'Elm Street Marine',
  'Fjord Tooling',
  'Gorse Electrical',
  'Hazel Plumbing',
];
const ITEMS = ['Bracket', 'Hinge', 'Gasket', 'Valve', 'Sensor', 'Cable', 'Panel', 'Filter', 'Motor', 'Switch'];
const SIZES = ['S', 'M', 'L', 'XL'];

function buildData(config) {
  const random = createRandom(config.seed);
  const accounts = [];
  for (let a = 0; a < config.accounts; a += 1) {
    const base = ACCOUNT_NAMES[a % ACCOUNT_NAMES.length];
    const round = Math.floor(a / ACCOUNT_NAMES.length);
    accounts.push({ id: `a${a + 1}`, name: round === 0 ? base : `${base} ${round + 1}` });
  }
  const stock = [];
  for (let s = 0; s < config.skus; s += 1) {
    const item = ITEMS[s % ITEMS.length];
    const size = SIZES[Math.floor(s / ITEMS.length) % SIZES.length];
    const round = Math.floor(s / (ITEMS.length * SIZES.length));
    let available = 8 + Math.floor(random() * 50);
    if (s % 10 === 7) available = 0; // some items start out of stock
    if (s % 10 === 3) available = 2; // and some nearly so
    stock.push({
      sku: `SKU-${1001 + s}`,
      name: round === 0 ? `${item} ${size}` : `${item} ${size} ${round + 1}`,
      available,
      version: 1,
    });
  }
  const reservations = [];
  let next = 0;
  for (const account of accounts) {
    const count = 2 + Math.floor(random() * 3);
    for (let i = 0; i < count; i += 1) {
      next += 1;
      reservations.push({
        id: `r${next}`,
        accountId: account.id,
        sku: stock[Math.floor(random() * stock.length)].sku,
        qty: 1 + Math.floor(random() * 5),
        key: `seed-${next}`,
      });
    }
  }
  return { accounts, stock, reservations, nextReservation: next };
}

function fail(code, message, extra) {
  return Object.assign(new Error(message), { code }, extra);
}

/**
 * @typedef {{id:string, name:string}} Account
 * @typedef {{sku:string, name:string, available:number, version:number}} StockItem
 *   `sku` is the item's code and identity; `name` is unique too.
 * @typedef {{sku:string, available:number, version:number}} StockValue
 * @typedef {{id:string, accountId:string, sku:string, qty:number, key:string}} Reservation
 *   `key` is the request key that made it. Reservations made by other clerks
 *   have keys of their own.
 * @typedef {{type:'stock', sku:string, available:number, version:number}} InventoryEvent
 */

export function createInventoryService() {
  const config = {
    seed: 7310,
    accounts: 6,
    skus: 30,
    latencyMs: 40, // every reply that arrives, arrives this long after the call
    timeoutMs: 1000, // a call with no reply rejects with 'timeout' after this long
    ...(globalThis.__SIM_CONFIG || {}),
  };
  const data = buildData(config);
  const accounts = data.accounts;
  const stock = data.stock;
  const reservations = data.reservations; // live reservations, in the order they were made
  const requests = new Map(); // key -> { reservation, released }
  const releasedIds = new Set();
  for (const reservation of reservations) requests.set(reservation.key, { reservation, released: false });
  let nextReservation = data.nextReservation;
  let nextOtherKey = 0;

  const listeners = new Set();
  const calls = []; // every call the app made, in order
  const scripted = new Map(); // method -> queue of modes for the next calls
  let holdAll = false;
  let holdMethods = new Set();
  let nextCall = 0;
  let burst = null;
  let idleWaiters = [];

  function stockItem(sku) {
    return stock.find((item) => item.sku === sku);
  }

  function stockValue(sku) {
    const item = stockItem(sku);
    return { sku: item.sku, available: item.available, version: item.version };
  }

  function changeStock(sku, delta) {
    const item = stockItem(sku);
    item.available += delta;
    item.version += 1;
    return stockValue(sku);
  }

  function emit(event) {
    for (const listener of [...listeners]) listener({ ...event });
  }

  function settleIdle() {
    if (burst !== null || calls.some((call) => call.state === 'waiting')) return;
    const waiters = idleWaiters;
    idleWaiters = [];
    for (const resolve of waiters) resolve();
  }

  // --- what the server does with each call -------------------------------

  function doReserve(request) {
    const { accountId, sku, qty, key } = request || {};
    if (!accounts.some((account) => account.id === accountId)) throw fail('invalid', `Unknown account ${accountId}`);
    if (!stockItem(sku)) throw fail('invalid', `Unknown item ${sku}`);
    if (!Number.isInteger(qty) || qty < 1) throw fail('invalid', 'Quantity must be a whole number of at least 1');
    if (typeof key !== 'string' || key === '') throw fail('invalid', 'A request key is required');
    const known = requests.get(key);
    if (known) {
      const made = known.reservation;
      if (made.accountId !== accountId || made.sku !== sku || made.qty !== qty) {
        throw fail('key-conflict', `Key ${key} was used for a different request`);
      }
      if (known.released) throw fail('gone', `The reservation made with key ${key} has been released`);
      return { reservation: { ...made }, stock: stockValue(sku), replayed: true };
    }
    const item = stockItem(sku);
    if (qty > item.available) {
      throw fail('insufficient', `Only ${item.available} available`, { available: item.available, stock: stockValue(sku) });
    }
    const reservation = { id: `r${(nextReservation += 1)}`, accountId, sku, qty, key };
    reservations.push(reservation);
    requests.set(key, { reservation, released: false });
    return { reservation: { ...reservation }, stock: changeStock(sku, -qty), replayed: false };
  }

  function doRelease(reservationId) {
    const index = reservations.findIndex((item) => item.id === reservationId);
    if (index === -1) {
      if (!releasedIds.has(reservationId)) throw fail('not-found', `No reservation ${reservationId}`);
      const entry = [...requests.values()].find((item) => item.reservation.id === reservationId);
      return { released: false, stock: stockValue(entry.reservation.sku) };
    }
    const [reservation] = reservations.splice(index, 1);
    releasedIds.add(reservation.id);
    requests.get(reservation.key).released = true;
    return { released: true, stock: changeStock(reservation.sku, reservation.qty) };
  }

  function doLookup(key) {
    const known = requests.get(key);
    if (!known) return { status: 'none' };
    return {
      status: known.released ? 'released' : 'committed',
      reservation: { ...known.reservation },
      stock: stockValue(known.reservation.sku),
    };
  }

  // --- call transport ------------------------------------------------------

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
      call.timer = setTimeout(() => settle(call, false), timesOut ? config.timeoutMs : config.latencyMs);
    });
  }

  const service = {
    /** @returns {Promise<Account[]>} Every account, in display order. */
    listAccounts() {
      return request('listAccounts', [], false, () => accounts);
    },
    /** @returns {Promise<StockItem[]>} Every item, in display order, with its current count and version. */
    listStock() {
      return request('listStock', [], false, () => stock);
    },
    /**
     * The account's current reservations, oldest first, including any made by
     * other clerks and any made by a `reserve` call whose reply has not
     * arrived or was lost. Each one carries the `key` that made it.
     * @returns {Promise<Reservation[]>}
     */
    listReservations(accountId) {
      return request('listReservations', [accountId], false, () => {
        if (!accounts.some((account) => account.id === accountId)) throw fail('invalid', `Unknown account ${accountId}`);
        return reservations.filter((item) => item.accountId === accountId);
      });
    },
    /**
     * Reserve `qty` of an item for an account. Resolves with the reservation
     * and the item's stock value right after it was made. See REQUEST KEYS and
     * the error codes above; a 'timeout' does not say whether it was made.
     * @param {{accountId:string, sku:string, qty:number, key:string}} request
     * @returns {Promise<{reservation:Reservation, stock:StockValue, replayed:boolean}>}
     */
    reserve(request_) {
      const args = { ...(request_ || {}) };
      return request('reserve', [args], true, () => doReserve(args));
    },
    /**
     * What the service did with a request key.
     *   { status: 'committed', reservation, stock }  it made the reservation and still holds it
     *   { status: 'released', reservation, stock }   it made the reservation, which has since been released
     *   { status: 'none' }                           it has made no reservation for this key
     * `stock` is the item's current stock value.
     * @returns {Promise<{status:'committed'|'released'|'none', reservation?:Reservation, stock?:StockValue}>}
     */
    lookupRequest(key) {
      return request('lookupRequest', [key], false, () => doLookup(key));
    },
    /**
     * Release a reservation, returning its quantity to stock. Safe to repeat:
     * releasing a reservation that is already released (by anyone) resolves
     * with `released: false` and changes nothing. `stock` is the item's stock
     * value right after the call was carried out. The first release of the app
     * does not need this call.
     * @returns {Promise<{released:boolean, stock:StockValue}>}
     */
    release(reservationId) {
      return request('release', [reservationId], true, () => doRelease(reservationId));
    },
    /**
     * Stock changes made by other clerks, at any time.
     * @param {(event: InventoryEvent) => void} listener @returns {() => void} unsubscribe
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

  function otherAdjust(sku, delta) {
    const item = stockItem(sku);
    if (!item) throw new Error(`Unknown item ${sku}`);
    const applied = Math.max(-item.available, delta);
    const value = changeStock(sku, applied);
    emit({ type: 'stock', ...value });
    return value;
  }

  // Test-facing handle. The app must not read or call this.
  globalThis.__sim = {
    kind: 'inventory',
    /** Change latencyMs or timeoutMs for calls made from now on. */
    configure(options) {
      Object.assign(config, options);
    },
    /**
     * Script the next call of `method`. Modes queue up, one per call.
     *   'commit-timeout'  the service carries the call out, the reply is lost, the call rejects with 'timeout'
     *   'lost-timeout'    the service never receives the call; it rejects with 'timeout'
     *   'unavailable'     the service refuses the call; it rejects with 'unavailable'
     * A scripted call still waits latencyMs ('unavailable') or timeoutMs (the
     * timeouts) unless it is held, in which case deliver() settles it.
     */
    next(method, mode) {
      if (!['commit-timeout', 'lost-timeout', 'unavailable'].includes(mode)) throw new Error(`Unknown mode ${mode}`);
      if (!scripted.has(method)) scripted.set(method, []);
      scripted.get(method).push(mode);
    },
    /**
     * Hold replies. hold(true) holds every call made from now on, hold(false)
     * none, hold(['reserve', 'listReservations']) only those methods. A held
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
    /** Settle a held or waiting call now with its planned outcome. */
    deliver(callId) {
      settle(findCall(callId), false);
    },
    /** Deliver every held call, oldest first. */
    deliverAll() {
      for (const call of calls.filter((item) => item.state === 'held')) settle(call, false);
    },
    /**
     * Make a held or waiting call reject with 'timeout' now. If the service
     * already carried it out, this is the commit-then-timeout case.
     */
    timeOut(callId) {
      settle(findCall(callId), true);
    },
    /** Things other clerks do. Each emits one 'stock' event to subscribers. */
    otherClerk: {
      /** Add `delta` to an item's count (negative to take stock; never below 0). */
      adjust: otherAdjust,
      /** Reserve for an account. The reservation shows in listReservations. */
      reserve(accountId, sku, qty) {
        const item = stockItem(sku);
        if (!item || !accounts.some((account) => account.id === accountId)) throw new Error('Unknown account or item');
        if (qty > item.available) throw new Error(`Only ${item.available} available`);
        const reservation = { id: `r${(nextReservation += 1)}`, accountId, sku, qty, key: `other-${(nextOtherKey += 1)}` };
        reservations.push(reservation);
        requests.set(reservation.key, { reservation, released: false });
        emit({ type: 'stock', ...changeStock(sku, -qty) });
        return { ...reservation };
      },
      /** Release any reservation, including one the app made. */
      release(reservationId) {
        const result = doRelease(reservationId);
        if (result.released) emit({ type: 'stock', ...result.stock });
        return result;
      },
    },
    /** Deliver `count` stock changes from other clerks, one every `cadenceMs`. */
    burst(count, cadenceMs = 10, seed = 77) {
      if (burst !== null) throw new Error('A burst is already running');
      const random = createRandom(seed);
      const startedAt = performance.now();
      const state = { next: 0, timer: null };
      burst = state;
      const pump = () => {
        const due = Math.min(count, Math.floor((performance.now() - startedAt) / cadenceMs) + 1);
        while (state.next < due) {
          state.next += 1;
          const item = stock[Math.floor(random() * stock.length)];
          otherAdjust(item.sku, Math.floor(random() * 9) - 3);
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
    accounts: () => structuredClone(accounts),
    stock: (sku) => (sku ? structuredClone(stockItem(sku)) : structuredClone(stock)),
    reservations: (accountId) => structuredClone(reservations.filter((item) => !accountId || item.accountId === accountId)),
    lookup: (key) => structuredClone(doLookup(key)),
    listenerCount: () => listeners.size,
    /** Resolves when no burst is running and no call is waiting on a timer. Held calls do not count. */
    idle() {
      if (burst === null && !calls.some((call) => call.state === 'waiting')) return Promise.resolve();
      return new Promise((resolve) => idleWaiters.push(resolve));
    },
  };

  return service;
}
