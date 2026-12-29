import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

export const digest = bytes => createHash('sha256').update(bytes).digest('hex');

// MCS1 uses ASCII names, decimal integers and Python's sorted compact JSON.
export function canonical(value) {
  return JSON.stringify(value, (_, object) => {
    if (object && typeof object === 'object' && !Array.isArray(object))
      return Object.fromEntries(Object.keys(object).sort().map(k => [k, object[k]]));
    return object;
  });
}

export function uvar(n) {
  assert(Number.isSafeInteger(n) && n >= 0);
  const bytes = [];
  while (n >= 128) {
    bytes.push(n % 128 + 128);
    n = Math.floor(n / 128);
  }
  return Buffer.from([...bytes, n]);
}

function checkRecipe(recipe) {
  assert.deepEqual(Object.keys(recipe).sort(), ['block_size', 'candidates']);
  assert(Number.isSafeInteger(recipe.block_size) && recipe.block_size > 0);
  assert(Array.isArray(recipe.candidates) && recipe.candidates.length);
  for (const arm of recipe.candidates) {
    assert.deepEqual(Object.keys(arm).sort(),
      ['backend', 'min_word', 'token_count', 'transform', 'word_count']);
    assert.deepEqual(Object.keys(arm.backend).sort(), ['kind', 'level']);
    assert(['raw', 'tokens', 'wordmap', 'field_demux'].includes(arm.transform));
    const levels = new Map([['zlib', [6, 9]], ['bz2', [9]], ['lzma', [6, 99]]]);
    assert(levels.get(arm.backend.kind)?.includes(arm.backend.level));
    assert([0, 16, 32, 48, 64].includes(arm.token_count));
    assert([0, 24, 48, 96].includes(arm.word_count));
    assert([5, 7, 9].includes(arm.min_word));
  }
}

// Only the pinned MCS1 candidates reset all their state at each block.
export function plan(data, { mode, recipes }, runtime) {
  assert.equal(mode, 'independent_block');
  assert(recipes.length > 0);
  const unique = new Map();
  const intervals = new Map();
  let calls = 0;
  const trials = recipes.map(recipe => {
    checkRecipe(recipe);
    const blocks = [];
    for (let start = 0; start < data.length; start += recipe.block_size) {
      const end = Math.min(data.length, start + recipe.block_size);
      const interval = [start, end].join('/');
      if (!intervals.has(interval)) intervals.set(interval, digest(data.subarray(start, end)));
      const block = { block_sha256: intervals.get(interval), block_bytes: end - start };
      blocks.push(recipe.candidates.map(candidate => {
        const key = digest(canonical({ mode, ...block, candidate, runtime }));
        if (!unique.has(key)) unique.set(key, { key, ...block, offset: start, candidate });
        calls++;
        return key;
      }));
    }
    return { recipe, blocks };
  });
  return { jobs: [...unique.values()], calls, trials };
}

export function loadCells(jobs, rows, bytes) {
  assert.equal(rows.length, jobs.length);
  const cells = new Map();
  let offset = 0;
  for (const [i, row] of rows.entries()) {
    assert.equal(row.key, jobs[i].key);
    assert(!cells.has(row.key));
    assert(Number.isSafeInteger(row.payload_bytes) && row.payload_bytes > 0);
    const payload = bytes.subarray(offset, offset + row.payload_bytes);
    assert.equal(payload.length, row.payload_bytes);
    assert.equal(digest(payload), row.payload_sha256, 'corrupt memo payload');
    cells.set(row.key, payload);
    offset += payload.length;
  }
  assert.equal(offset, bytes.length);
  return cells;
}

function label({ transform, backend, token_count, word_count, min_word }) {
  let name = transform;
  if (transform === 'tokens') name = 'tok' + token_count;
  if (transform === 'wordmap') name = 'word' + word_count + 'm' + min_word;
  return name + ':' + backend.kind + backend.level;
}

// Evaluate all portfolios from integer payload sizes. Only selected payloads
// enter the archive. An earlier index wins a tie, even across 127/128.
export function compose(rawSize, { recipe, blocks }, cells) {
  const spec = Buffer.from(canonical(recipe));
  const header = Buffer.concat([Buffer.from('MCS1'), uvar(rawSize), uvar(spec.length), spec]);
  const parts = [header];
  const choices = [];
  const stats = {
    blocks: blocks.length, recipe_header_bytes: header.length,
    choice_counts: {}, choice_payload_bytes: {},
  };
  let size = header.length;
  for (const block of blocks) {
    let idx = 0;
    for (const [i, key] of block.entries()) {
      assert(cells.has(key), 'missing exact payload');
      if (cells.get(key).length < cells.get(block[idx]).length) idx = i;
    }
    const payload = cells.get(block[idx]);
    const index = uvar(idx);
    const length = uvar(payload.length);
    size += index.length + length.length + payload.length;
    parts.push(index, length, payload);
    choices.push(idx);
    const name = label(recipe.candidates[idx]);
    stats.choice_counts[name] = (stats.choice_counts[name] ?? 0) + 1;
    stats.choice_payload_bytes[name] = (stats.choice_payload_bytes[name] ?? 0) + payload.length;
  }
  const wire = Buffer.concat(parts);
  assert.equal(wire.length, size);
  return { wire, stats, choices, archive_bytes: size };
}
