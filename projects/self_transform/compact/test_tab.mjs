// usage: node test_tab.mjs. No browser, no model.
import assert from 'node:assert';
import { BLOCKS, COUNT, MODELS, PRACTICE, drawn, verdict } from './tab.mjs';

const run = (time, spoil = x => x) => [...BLOCKS.flatMap(([version, asked, throwaway = false], block) => [{ block, version, throwaway, opened_ms: 1, served_gb: .0004 }, ...asked.map(question => spoil({ block, version, throwaway, question, tokens: 20, given: 21, first_ms: 1000, last_ms: 11000, ms: time(version, question, block), read_gb: 1, served_gb: 0, peak_gb: 10, asked_again: 0, same_text: true, load: 2 }))]), { done: true }];
const said = (...x) => verdict(run(...x)).verdict, small = (fast, slow = 10000) => v => v === 'small' ? fast : slow;
assert.equal(said(small(8000)), 'faster'); assert.equal(said(small(9500)), 'no difference in speed that shows'); assert.equal(said(small(12000)), 'slower');
assert.equal(said(small(9000)), 'faster'); assert.equal(said(small(10000, 9000)), 'slower'); // exactly 90%, both ways
assert.equal(said((v, q) => v === 'small' ? (q < 2 ? 12000 : 7000) : 10000), 'no difference in speed that shows'); // much faster in sum, but on 6 of 8 only
assert.equal(said((v, q) => v === 'small' ? (q < 1 ? 12000 : 7000) : 10000), 'faster');
assert.equal(said((v, q) => v === 'small' && q > 1 ? 12000 : 10000), 'no difference in speed that shows'); // two ties are not slower
assert.equal(said((v, q, b) => v === 'small' ? (b > 4 ? 9900 : 5000) : 10000), 'faster'); // the two runs of a question are added up
assert.equal(said((v, q, b) => v === 'small' ? (b > 4 ? 11000 : 5000) : 10000), 'no difference in speed that shows'); assert.equal(said((v, q, b) => v === 'small' ? (b > 4 ? 9000 : 20000) : 10000), 'no difference in speed that shows'); // the rounds point in opposite directions
assert.deepEqual(verdict(run((v, q, b) => v === 'small' ? (b > 4 ? 11000 : 5000) : 10000)).time_share_by_round, [.5, 1.1]);
const wrong = (n, v) => { let left = n; return x => x.version === v && !x.throwaway && x.question !== undefined && left-- > 0 ? { ...x, same_text: false } : x; };
for (const v of ['original', 'small']) { assert.match(said(small(7000), wrong(4, v)), /not the recorded ones/); assert.equal(said(small(7000), wrong(3, v)), 'faster'); }
for (const v of ['original', 'small']) assert.match(said(small(7000), x => x.version === v && x.question === 2 ? { ...x, served_gb: .02 } : x), /from the server/);
{ const rows = run(small(7000)); rows.find(r => r.block === 3).served_gb = 1; assert.match(verdict(rows).verdict, /from the server/); rows.find(r => r.block === 3).served_gb = 0; rows[0].served_gb = 1; assert.equal(verdict(rows).verdict, 'faster'); } // opening counts too, but not the throwaway block
const peak = gb => x => x.version === 'small' && x.question === 5 ? { ...x, peak_gb: gb } : x;
assert.match(said(small(7000), peak(10.3)), /not a fair run/); assert.equal(said(small(7000), peak(10.2)), 'faster');
const odd = verdict(run(small(8000), x => x.throwaway ? { ...x, ms: 1e9, load: 99, asked_again: 0 } : { ...x, asked_again: x.block === 3 ? 2 : 0 }));
assert.equal(odd.time_share, .8); assert.equal(odd.most_load, 2); assert.equal(odd.asked_again, 2); assert.equal(odd.original.tokens_a_second_after_first, 2); assert.equal(odd.small.of, 16);
assert.throws(() => verdict(run(() => 1).slice(0, -1))); assert.throws(() => verdict(run(() => 1).filter(r => !(r.question === 6 && r.version === 'small' && r.block === 3)))); assert.throws(() => verdict([...run(() => 1).slice(0, 5), ...run(() => 1)]));
// each version has each question twice, goes first once for each half of the questions, and follows itself once
const counted = BLOCKS.filter(b => !b[2]); assert(BLOCKS[0][2] && counted.length === 8);
for (const v of ['original', 'small']) assert.deepEqual(counted.filter(b => b[0] === v).flatMap(b => b[1]).sort(), [...Array(COUNT).keys()].flatMap(q => [q, q]));
for (const half of [0, 4]) assert.deepEqual(counted.filter(b => b[1][0] === half).map(b => b[0]).filter((_, i) => i % 2 === 0).sort(), ['original', 'small']);
for (const v of ['original', 'small']) assert.equal(BLOCKS.filter((b, i) => i && !BLOCKS[i - 1][2] && b[0] === v && BLOCKS[i - 1][0] === v).length, 1);
assert([...PRACTICE, BLOCKS[0]].every(b => b[1].every(q => q >= COUNT))); assert.equal(MODELS.small.cacheBytes - MODELS.original.cacheBytes, 1.5 * 2 ** 30);
const rows = Array.from({ length: 40 }, (_, i) => ({ id: 'q' + i, all_differs: i % 4 === 0, written: 5 + i }));
const d = drawn(rows); assert.equal(d.length, 8); assert(d.every(r => !r.all_differs && r.written >= 15 && r.written <= 40)); assert.deepEqual(drawn([...rows].reverse()), d); assert.deepEqual(drawn(rows, 12).slice(0, 8), d);
console.log('ok');
