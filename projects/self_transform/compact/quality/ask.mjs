// PLAN.md's test: the original and the 4-bit copy answer the same new questions in Chrome, and a program marks them.
// usage: WORK=… WEIGHTS=… node ask.mjs OUT.jsonl      asks all. PRACTICE=NAME asks 16 others, of the original only. See ../browser.mjs for WORK and WEIGHTS.
//        node ask.mjs --read OUT.jsonl                marks the answers again and prints the result
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { browser } from '../browser.mjs'; import { PROGRAMS } from './programs.mjs'; import { KINDS, checkFacts, checkSum, programOf, questions } from './questions.mjs';

export const LIMIT = 800, GROUP = 16, TIERS = [32, 64, 128], STOP = { 32: 6, 64: 8 }, PASS = 3; // PLAN.md says why
// Every group of 16 is asked of both versions, one after the other. They take turns in going first, evenly within each tier.
export const FIRST = ['original', 'small', 'small', 'original', 'original', 'small', 'small', 'original'];

// A program is tried in a process of its own, which may not touch files or start others and gets 10 seconds.
export function tryProgram(text, [name, what, right, inputs, banned]) {
  if (banned?.test(programOf(text))) return false;
  const f = name.slice(0, name.indexOf('(')), want = inputs.map(x => JSON.stringify(right(...structuredClone(x))));
  const code = `${programOf(text)}\n;const __in = ${JSON.stringify(inputs)}, __copy = JSON.stringify(__in); const __f = ${f}; const __out = __in.map(x => JSON.stringify(__f(...x)) ?? 'undefined'); process.stdout.write('\\u0001' + JSON.stringify([__out, JSON.stringify(__in) === __copy]));`;
  const r = spawnSync(process.execPath, ['--permission', '--no-warnings', '--max-old-space-size=256', '--input-type=commonjs', '-e', code], { timeout: 10000, encoding: 'utf8', env: {}, maxBuffer: 1 << 22 });
  if (r.status !== 0 || !r.stdout.includes('\u0001')) return false;
  const [out, kept] = JSON.parse(r.stdout.slice(r.stdout.lastIndexOf('\u0001') + 1)); return (kept || !what.includes('must not change its input')) && out.every((x, i) => equal(x, want[i]));
}
const sorted = x => Array.isArray(x) ? x.map(sorted) : x && typeof x === 'object' ? Object.fromEntries(Object.keys(x).sort().map(k => [k, sorted(x[k])])) : x; // the order of an object's keys doesn't matter
const equal = (a, b) => { try { return JSON.stringify(sorted(JSON.parse(a))) === JSON.stringify(sorted(JSON.parse(b))); } catch { return false; } };
export const mark = (q, text) => q.kind === 'sums' ? checkSum(text, q.right) : q.kind === 'facts' ? checkFacts(text, q.right) : q.kind === 'rules' ? q.check(text) : tryProgram(text, PROGRAMS.find(p => p[0] === q.name));

// The rule. rows hold { version, id, right } for the first n questions of both.
export function step(rows, n) {
  const right = v => rows.filter(r => r.version === v && r.right).length, behind = right('original') - right('small');
  if (rows.length !== 2 * n) throw Error('not a whole tier');
  return { asked: n, original: right('original'), small: right('small'), behind, said: STOP[n] !== undefined ? behind >= STOP[n] ? 'worse' : 'go on' : behind <= PASS ? 'as good' : behind >= 10 ? 'worse' : 'open' };
}

export function summary(all) {
  const rows = all.filter(r => r.id), of = v => rows.filter(r => r.version === v), sum = (x, k) => x.reduce((t, r) => t + r[k], 0), pairs = of('original').map(o => [o, of('small').find(s => s.id === o.id)]).filter(p => p[1]);
  const one = v => { const x = of(v), served = all.filter(r => r.version === v && r.served_gb !== undefined); return { right: x.filter(r => r.right).length, of: x.length, by_kind: Object.fromEntries(KINDS.map(k => [k, x.filter(r => r.id.startsWith(k) && r.right).length])), cut: x.filter(r => !r.ended).length, tokens: sum(x, 'tokens'), minutes: +(sum(x, 'ms') / 6e4).toFixed(1), read_gb: +sum(x, 'read_gb').toFixed(0), peak_gb: +Math.max(...x.map(r => r.peak_gb)).toFixed(2), most_served_gb: Math.max(...served.map(r => r.served_gb)) }; };
  return { original: one('original'), small: one('small'), only_original_right: pairs.filter(([o, s]) => o.right && !s.right).length, only_small_right: pairs.filter(([o, s]) => !o.right && s.right).length, steps: all.filter(r => r.said) };
}

async function main(out) {
  const practice = process.env.PRACTICE ?? '', qs = questions(practice), tabs = await browser(path.resolve(process.env.WORK), path.resolve(process.env.WEIGHTS)), rows = []; if (fs.existsSync(out)) throw Error('a new file');
  const note = x => { fs.appendFileSync(out, JSON.stringify(x) + '\n'); return x; };
  try { for (let g = 0; g * GROUP < qs.length; g++) {
    for (const version of practice ? ['original'] : FIRST[g] === 'original' ? ['original', 'small'] : ['small', 'original']) {
      const tab = await tabs.open(version); note({ group: g, version, ...tab.facts });
      try { for (const q of qs.slice(g * GROUP, g * GROUP + GROUP)) {
        const r = await tab.ask({ messages: [{ role: 'user', content: q.ask }] }, LIMIT), right = mark(q, r.text);
        rows.push(note({ group: g, version, id: q.id, right, ended: r.ended, ...r.row, load: os.loadavg()[0], answer: r.text })); console.log(`${new Date().toTimeString().slice(0, 8)} ${version} ${rows.length}${practice ? ` ${q.id} ${right} ${r.row.tokens} tokens ${r.row.ms} ms` : ''}`);
      } } finally { await tab.close(); }
    }
    const n = (g + 1) * GROUP; if (!practice && TIERS.includes(n)) { const s = note(step(rows, n)); if (s.said === 'worse' && n < 128) break; }
  } note({ done: true }); } finally { tabs.close(); }
}

if (process.argv[1] && fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (process.argv[2] === '--read') {
    const all = fs.readFileSync(process.argv[3], 'utf8').trim().split('\n').map(x => JSON.parse(x)), qs = new Map(questions(process.env.PRACTICE).map(q => [q.id, q]));
    if (!all.at(-1).done) throw Error('not a whole run'); for (const r of all) if (r.id && mark(qs.get(r.id), r.answer) !== r.right) throw Error('marked differently now: ' + r.id); console.log(JSON.stringify(summary(all), null, 1));
  } else await main(process.argv[2]);
}
