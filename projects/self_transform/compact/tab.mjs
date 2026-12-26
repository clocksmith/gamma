// FAIR.md's comparison: the original and the 4-bit copy answer the same questions in Chrome, in turns, under one limit for graphics memory. The run used this file as it was at 52b7f5095, before its browser part moved to browser.mjs, and TAB.md's first run the one at 707520a5e.
// usage: node tab.mjs OUT.jsonl QUESTIONS.jsonl      It needs WORK, a folder with doppler/ (the pinned release), chat-models.json and node_modules' playwright, and WEIGHTS. PRACTICE=1 asks four questions that don't count.
// Each version keeps its weights in a browser profile of its own, WORK/profile-*, as the real tab does. FILL=1 fills both and asks nothing.
// Written after Triangle 2's ink128.mjs. OUT holds times, bytes and counts. The answers go to OUT.answers and are not published, because the questions are Spider's.
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import { createHash } from 'node:crypto'; import { MODELS, browser } from './browser.mjs';

export { MODELS };
export const COUNT = 8, SEED = 'compact-tab-1';
// Each block opens the model anew. Every question comes twice for each version, and each version goes first once.
const A = [0, 1, 2, 3], B = [4, 5, 6, 7];
export const BLOCKS = [['small', [8], true], ['original', A], ['small', A], ['small', B], ['original', B], ['small', A], ['original', A], ['original', B], ['small', B]], PRACTICE = [['original', [8, 9, 10, 11]], ['small', [8, 9, 10, 11]]], FILL = [['original', []], ['small', []]];
// Questions that both versions answered with the same 15 to 40 tokens on the processor, by a hash, so that both have the same work.
export const drawn = (rows, count = COUNT) => rows.filter(r => !r.all_differs && r.written >= 15 && r.written <= 40).map(r => [createHash('sha256').update(`${SEED} ${r.id}`).digest('hex'), r]).sort((a, b) => a[0] < b[0] ? -1 : 1).slice(0, count).map(x => x[1]);

async function main(out, questions) {
  const rows = drawn(fs.readFileSync(questions, 'utf8').trim().split('\n').map(x => JSON.parse(x)), COUNT + 4); if (rows.length !== COUNT + 4 || fs.existsSync(out)) throw Error('twelve questions and a new file');
  const tabs = await browser(path.resolve(process.env.WORK), path.resolve(process.env.WEIGHTS)), note = x => { fs.appendFileSync(out, JSON.stringify(x) + '\n'); console.log(JSON.stringify(x)); };
  try { for (const [block, [version, asked, throwaway = false]] of (process.env.FILL ? FILL : process.env.PRACTICE ? PRACTICE : BLOCKS).entries()) {
    const tab = await tabs.open(version); note({ block, version, throwaway, ...tab.facts });
    try { for (const n of asked) {
      const c = rows[n], r = await tab.ask({ ids: c.input_ids }, 300);
      note({ block, version, throwaway, question: n, ...r.row, same_text: r.text.trim() === c.answers[version === 'small' ? 'all' : 'original'].trim(), load: os.loadavg()[0] });
      fs.appendFileSync(out + '.answers', JSON.stringify({ block, version, id: c.id, answer: r.text }) + '\n');
    } } finally { await tab.close(); }
  } note({ done: true }); } finally { tabs.close(); }
}

// The rule. A question's time is the sum of its two runs. For each question the two versions' times stand side by side.
export function verdict(rows) {
  const counted = rows.filter(r => r.question !== undefined && !r.throwaway), of = v => counted.filter(r => r.version === v), sum = (x, k) => x.reduce((t, r) => t + r[k], 0), [o, s] = [of('original'), of('small')];
  const each = x => Array.from({ length: COUNT }, (_, q) => x.filter(r => r.question === q)), [oq, sq] = [each(o), each(s)];
  if (!rows.at(-1)?.done || [oq, sq].some(x => x.some(two => two.length !== 2)) || o.length !== 2 * COUNT || s.length !== 2 * COUNT) throw Error('not a whole run');
  const median = x => { const y = [...x].sort((a, b) => a - b); return (y[(y.length - 1) >> 1] + y[y.length >> 1]) / 2; }, peak = x => Math.max(...x.map(r => r.peak_gb)), same = x => x.filter(r => r.same_text).length;
  const faster = oq.filter((r, i) => sum(sq[i], 'ms') < sum(r, 'ms')).length, slower = oq.filter((r, i) => sum(sq[i], 'ms') > sum(r, 'ms')).length, share = sum(s, 'ms') / sum(o, 'ms');
  const half = n => sum(s.filter(r => (r.block > 4) === n), 'ms') / sum(o.filter(r => (r.block > 4) === n), 'ms'), rounds = [half(false), half(true)], served = Math.max(...rows.filter(r => !r.throwaway && r.served_gb !== undefined).map(r => r.served_gb));
  const said = same(o) < 13 || same(s) < 13 ? 'the answers are not the recorded ones: stop and find out why' : served > .01 ? 'not a fair run: weights came from the server' : peak(s) > peak(o) * 1.02 ? 'not a fair run: the copy used more memory'
    : faster >= 7 && share <= .9 && rounds.every(x => x < 1) ? 'faster' : slower >= 7 && sum(o, 'ms') / sum(s, 'ms') <= .9 && rounds.every(x => x > 1) ? 'slower' : 'no difference in speed that shows';
  const of1 = x => ({ seconds: +(sum(x, 'ms') / 1e3).toFixed(1), median_first_s: +(median(x.map(r => r.first_ms)) / 1e3).toFixed(1), tokens_a_second_after_first: +(median(x.map(r => r.last_ms > r.first_ms ? (r.given - 1) / (r.last_ms - r.first_ms) * 1e3 : 0))).toFixed(2), read_gb: +sum(x, 'read_gb').toFixed(2), peak_gb: +peak(x).toFixed(2), same_text: same(x), of: x.length });
  return { verdict: said, faster_on: faster, slower_on: slower, of: COUNT, time_share: +share.toFixed(3), time_share_by_round: rounds.map(x => +x.toFixed(3)), most_served_gb: served, original: of1(o), small: of1(s), asked_again: sum(Object.values(Object.groupBy(counted, r => r.block)).map(x => x.at(-1)), 'asked_again'), most_load: Math.max(...counted.map(r => r.load)) };
}

if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(new URL(import.meta.url).pathname)) {
  if (process.argv[2] === '--read') console.log(JSON.stringify(verdict(fs.readFileSync(process.argv[3], 'utf8').trim().split('\n').map(x => JSON.parse(x))), null, 1));
  else await main(process.argv[2], process.argv[3]);
}
