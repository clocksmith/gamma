// usage: node test_tab.mjs. No browser, no model.
import assert from 'node:assert';
import { BLOCKS, COUNT, drawn, verdict } from './tab.mjs';

const run = (time, spoil = x => x) => [...BLOCKS.flatMap(([version, asked, throwaway = false], block) => [{ block, version, throwaway, opened_ms: 1 }, ...asked.map(question => spoil({ block, version, throwaway, question, tokens: 20, given: 21, first_ms: 1000, last_ms: 11000, ms: time(version, question), read_gb: 1, peak_gb: 9, same_text: true, load: 2 }))]), { done: true }];
const said = (...x) => verdict(run(...x)).verdict;
assert.equal(said((v, q) => v === 'small' ? 8000 : 10000 + q), 'faster');
assert.equal(said((v, q) => v === 'small' ? 9500 : 10000 + q), 'no difference in speed that shows');
assert.equal(said((v, q) => v === 'small' ? (q < 2 ? 12000 : 7000) : 10000), 'no difference in speed that shows'); // much faster in sum, but on 6 of 8 only
assert.equal(said((v, q) => v === 'small' ? (q < 1 ? 12000 : 7000) : 10000), 'faster');
assert.equal(said((v, q) => v === 'small' ? 12000 : 10000), 'slower');
assert.equal(said((v, q) => v === 'small' && q > 1 ? 12000 : 10000), 'no difference in speed that shows'); // two ties are not slower
assert.equal(said((v, q) => v === 'small' ? 9000 : 10000), 'faster'); assert.equal(said((v, q) => v === 'small' ? 10000 : 9000), 'slower'); // exactly 90%, both ways
assert.match(said((v, q) => v === 'small' ? 7000 : 10000, x => x.version === 'small' && x.question < 2 ? { ...x, same_text: false } : x), /answers differently/);
assert.equal(said((v, q) => v === 'small' ? 7000 : 10000, x => x.version === 'small' && x.question < 1 ? { ...x, same_text: false } : x), 'faster');
const slowThrowaway = verdict(run((v, q) => v === 'small' ? 8000 : 10000, x => x.throwaway ? { ...x, ms: 1e9 } : x)); assert.equal(slowThrowaway.time_share, .8); assert.equal(slowThrowaway.original.tokens_a_second_after_first, 2);
assert.throws(() => verdict(run(() => 1).slice(0, -1))); assert.throws(() => verdict(run(() => 1).filter(r => !(r.question === 6 && r.version === 'small'))));
// every counted block follows one of the other model, and each model has each question once
const counted = BLOCKS.map((b, i) => [b, BLOCKS[i - 1]]).filter(([b]) => !b[2]);
assert(counted.every(([b, before]) => before && before[0] !== b[0]));
for (const v of ['original', 'small']) assert.deepEqual(counted.filter(([b]) => b[0] === v).flatMap(([b]) => b[1]).sort(), [...Array(COUNT).keys()]);
assert.equal(counted.filter(([b, before], i) => b[0] === 'original').length, 2);
const rows = Array.from({ length: 40 }, (_, i) => ({ id: 'q' + i, all_differs: i % 4 === 0, written: 5 + i }));
const d = drawn(rows); assert.equal(d.length, 8); assert(d.every(r => !r.all_differs && r.written >= 15 && r.written <= 40)); assert.deepEqual(drawn([...rows].reverse()), d);
console.log('ok');
