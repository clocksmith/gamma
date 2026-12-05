// Spreadsheet review service simulator. Given to every builder; do not modify.
// It stands in for the server: it owns the sheet, accepts saves, and delivers
// edits made by another reviewer. The app decides only how to show them.
//
// App-facing API: createSheetService() -> { loadSheet, saveCell, subscribe }.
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

const ITEMS = ['Bracket', 'Hinge', 'Gasket', 'Valve', 'Sensor', 'Cable', 'Panel', 'Filter', 'Motor', 'Switch'];
const SIZES = ['S', 'M', 'L', 'XL'];

/**
 * Columns, in display order. `total` is derived and read-only:
 * total = qty × price × (1 − discount / 100), shown with two decimals.
 */
export const COLUMNS = [
  { key: 'item', label: 'Item', type: 'text', editable: true },
  { key: 'qty', label: 'Qty', type: 'number', editable: true },
  { key: 'price', label: 'Unit price', type: 'number', editable: true },
  { key: 'discount', label: 'Discount %', type: 'number', editable: true },
  { key: 'total', label: 'Total', type: 'derived', editable: false },
  { key: 'notes', label: 'Notes', type: 'text', editable: true },
];

/** The one definition of a row total. Returns a number rounded to cents. */
export function rowTotal(row) {
  return Math.round(row.qty * row.price * (1 - row.discount / 100) * 100) / 100;
}

function buildRows(seed, count) {
  const random = createRandom(seed);
  const rows = [];
  for (let r = 0; r < count; r += 1) {
    rows.push({
      id: `r${r + 1}`,
      item: `${ITEMS[Math.floor(random() * ITEMS.length)]} ${SIZES[Math.floor(random() * SIZES.length)]}`,
      qty: 1 + Math.floor(random() * 40),
      price: Math.round((1 + random() * 200) * 100) / 100,
      discount: [0, 0, 5, 10, 15][Math.floor(random() * 5)],
      notes: random() < 0.3 ? 'check supplier' : '',
    });
  }
  return rows;
}

/**
 * @typedef {{id:string, item:string, qty:number, price:number, discount:number, notes:string}} Row
 * @typedef {{type:'remote-edit', rowId:string, key:'item'|'qty'|'price'|'discount'|'notes', value:string|number}} SheetEvent
 */

export function createSheetService() {
  const config = { seed: 9191, rows: 100, saveDelayMs: 30, ...(globalThis.__SIM_CONFIG || {}) };
  const rows = buildRows(config.seed, config.rows);
  const listeners = new Set();
  const saved = [];
  let pendingSaves = 0;
  let burst = null;
  let idleWaiters = [];

  function settleIdle() {
    if (pendingSaves > 0 || burst !== null) return;
    const waiters = idleWaiters;
    idleWaiters = [];
    for (const resolve of waiters) resolve();
  }

  function apply(rowId, key, value) {
    const row = rows.find((item) => item.id === rowId);
    if (!row) throw new Error(`Unknown row ${rowId}`);
    const column = COLUMNS.find((item) => item.key === key);
    if (!column || !column.editable) throw new Error(`Column ${key} is not editable`);
    if (column.type === 'number' && (typeof value !== 'number' || !Number.isFinite(value))) {
      throw new Error(`Column ${key} needs a finite number`);
    }
    row[key] = value;
  }

  const service = {
    /** @returns {Promise<{columns: typeof COLUMNS, rows: Row[]}>} */
    async loadSheet() {
      return { columns: structuredClone(COLUMNS), rows: structuredClone(rows) };
    },
    /**
     * Save one cell. Number columns take a finite number, text columns a string.
     * Resolves after the simulated network delay.
     * @returns {Promise<void>}
     */
    saveCell(rowId, key, value) {
      apply(rowId, key, value);
      pendingSaves += 1;
      return new Promise((resolve) => {
        setTimeout(() => {
          saved.push({ rowId, key, value });
          pendingSaves -= 1;
          resolve();
          settleIdle();
        }, config.saveDelayMs);
      });
    },
    /** Edits made by another reviewer. @param {(event: SheetEvent) => void} listener */
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };

  // Test-facing handle. The app must not read or call this.
  globalThis.__sim = {
    kind: 'sheet',
    configure(options) {
      Object.assign(config, options);
    },
    /** Deliver `count` edits from another reviewer, one every `cadenceMs`. */
    remoteEdits(count, cadenceMs = 10, seed = 77) {
      if (burst !== null) throw new Error('A burst is already running');
      const random = createRandom(seed);
      const startedAt = performance.now();
      const state = { next: 0, timer: null };
      burst = state;
      const keys = ['qty', 'price', 'discount'];
      const pump = () => {
        const due = Math.min(count, Math.floor((performance.now() - startedAt) / cadenceMs) + 1);
        while (state.next < due) {
          state.next += 1;
          const row = rows[Math.floor(random() * rows.length)];
          const key = keys[Math.floor(random() * keys.length)];
          const value =
            key === 'qty'
              ? 1 + Math.floor(random() * 40)
              : key === 'price'
                ? Math.round((1 + random() * 200) * 100) / 100
                : [0, 5, 10, 15, 20][Math.floor(random() * 5)];
          row[key] = value;
          for (const listener of [...listeners]) listener({ type: 'remote-edit', rowId: row.id, key, value });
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
    saved: () => saved.slice(),
    rows: () => structuredClone(rows),
    grandTotal: () => Math.round(rows.reduce((sum, row) => sum + rowTotal(row), 0) * 100) / 100,
    listenerCount: () => listeners.size,
    idle() {
      if (pendingSaves === 0 && burst === null) return Promise.resolve();
      return new Promise((resolve) => idleWaiters.push(resolve));
    },
  };

  return service;
}
