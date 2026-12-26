// PLAN.md's screen: does stock Inkling write rhyming verse to order at once, or only after a thought, or not at all?
// usage: CMU=cmudict.dict node verse.mjs --check                        every good poem must pass and every bad one fail
//        node verse.mjs --make ROWS.jsonl                                the requests with their arms, for prompts.py
//        CMU=… WORK=… WEIGHTS=… node verse.mjs OUT.jsonl READY.jsonl STAGE   asks one stage in Chrome. See ../compact/browser.mjs for WORK and WEIGHTS
//        CMU=… node verse.mjs --read 1|2 STAGE-1.jsonl [STAGE-2.jsonl]   marks the answers and applies the rule
//        TRY=1 asks one request that is not in the test, with a thought, to see that asking works
import fs from 'node:fs'; import { createHash } from 'node:crypto';

export const ARMS = ['once', 'shown', 'thought'], LIMIT = 1200, STAGE = 12, MINUTES = +(process.env.MINUTES ?? 60);
const DICTIONARY = '81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22';
const task = (lines, about, scheme, low, high, word) => ({ lines, scheme, low, high, word, ask: `Write a poem of ${lines} lines ${about}. The rhyme scheme is ${scheme}. Each line has ${low} to ${high} syllables. Use the word "${word}" in it. No two lines end in the same word. Reply with the poem only.` });
// [lines, what about, scheme, syllables from, to, a word it must hold]
export const REQUESTS = [
  [4, 'for a birthday card to a neighbour who grows tomatoes', 'AABB', 7, 9, 'garden'], [4, 'about a bus that is always late', 'ABAB', 7, 9, 'corner'], [6, 'to thank a nurse after a week in hospital', 'AABBCC', 7, 10, 'night'], [5, 'about a cat who steals socks', 'AABBA', 5, 9, 'drawer'],
  [4, 'for the door of a small bakery', 'ABAB', 6, 8, 'bread'], [8, 'for a child who is afraid of the dark', 'AABBCCDD', 6, 9, 'lamp'], [4, 'to say goodbye to a colleague who moves to the coast', 'ABBA', 7, 9, 'desk'], [6, 'about the first snow in a city', 'ABABCC', 7, 9, 'street'],
  [4, 'to remind flatmates to wash their dishes', 'AABB', 7, 10, 'sink'], [8, 'for a wedding of two people who met on a train', 'ABABCDCD', 7, 9, 'window'], [4, 'about an old dog asleep by the fire', 'ABBA', 6, 8, 'paws'], [5, 'about a man who paints his whole house orange', 'AABBA', 5, 9, 'ladder'],
  [4, 'for a card to a friend who passed the driving test', 'ABAB', 7, 9, 'road'], [6, 'about rain on a tent', 'AABBCC', 6, 8, 'canvas'], [4, 'to invite neighbours to a street party', 'AABB', 7, 9, 'table'], [8, 'to help a child learn to brush their teeth', 'AABBCCDD', 6, 9, 'morning'],
  [4, 'about a lighthouse in winter', 'ABBA', 7, 9, 'stone'], [6, 'for a teacher who retires after thirty years', 'ABABCC', 7, 10, 'chalk'], [5, 'about a goat who eats a letter', 'AABBA', 5, 9, 'stamp'], [4, 'for the first page of a recipe book', 'ABAB', 6, 9, 'spoon'],
  [8, 'about two sisters who write to each other', 'ABABCDCD', 7, 9, 'paper'], [4, 'to comfort a friend whose team lost the final', 'AABB', 7, 9, 'season'], [6, 'about a night shift in a warehouse', 'AABBCC', 7, 9, 'shelf'], [4, 'about a bicycle left out in the rain', 'ABAB', 7, 9, 'chain'],
].map((x, i) => ({ id: `verse-${String(i + 1).padStart(2, '0')}`, ...task(...x) }));
export const SHOWN = [
  { ...task(4, 'about a kettle that whistles too loud', 'AABB', 7, 9, 'kitchen'), good: 'The kettle sings its morning song,\nThe loudest note, and far too long.\nThe kitchen shakes, the teacups ring,\nAnd still it finds more breath to sing.' },
  { ...task(6, 'for a friend who plants a tree', 'ABABCC', 7, 9, 'spade'), good: 'You took your spade out in the rain\nAnd dug a deep hole by the wall.\nThe roots will hold, the leaves will gain,\nAnd one day it will shade us all.\nSo here is luck for sun and showers,\nFor years of leaves and little flowers.' },
];

let words; const load = () => { const text = fs.readFileSync(process.env.CMU); if (createHash('sha256').update(text).digest('hex') !== DICTIONARY) throw Error('another dictionary'); words = new Map(); for (const l of text.toString().split('\n')) { const [w, ...p] = l.replace(/\s*#.*/, '').trim().split(' '); if (p.length) { const k = w.replace(/\(\d+\)$/, ''); words.set(k, [...words.get(k) ?? [], p]); } } };
const say = w => { words ?? load(); w = w.toLowerCase().replace(/’/g, "'").replace(/^'+(?!\w{1,3}$)|'+$/g, ''); return words.get(w) ?? (/'s$/.test(w) && words.get(w.slice(0, -2))?.map(p => [...p, ...['S', 'Z', 'SH', 'ZH', 'CH', 'JH'].includes(p.at(-1)) ? ['IH0', 'Z'] : ['P', 'T', 'K', 'F', 'TH'].includes(p.at(-1)) ? ['S'] : ['Z']])) ?? null; };
const vowel = p => /\d$/.test(p), of = line => line.match(/[\p{L}\d]+(?:['’][\p{L}]+)*['’]?/gu) ?? [];
// The fewest and the most syllables a line can have. An unknown word counts by its groups of vowels, one more or less.
const count = line => of(line).reduce(([a, b], w) => { const p = say(w), n = p ? p.map(x => x.filter(vowel).length) : [-1, 1].map(d => Math.max(1, (w.match(/[aeiouy]+/gi)?.length ?? 1) + d)); return [a + Math.min(...n), b + Math.max(...n)]; }, [0, 0]);
// Generous to the poet: "cot" and "caught" share a vowel, and a word such as "memory" may also rhyme on its last syllable alone.
const tails = w => (say(w) ?? []).flatMap(p => { const v = p.flatMap((x, i) => vowel(x) ? [i] : []), hard = v.filter(i => !p[i].endsWith('0')).at(-1) ?? v.at(-1), t = i => p.slice(i).join(' ').replace(/\d/g, '').replace(/\bAO\b(?! R)/g, 'AA'); return v.at(-1) !== hard && v.indexOf(v.at(-1)) - v.indexOf(hard) >= 2 ? [t(hard), t(v.at(-1))] : [t(hard)]; });
const rhyme = (a, b) => { const x = tails(a); return tails(b).some(t => x.includes(t)); };

// null, or the first thing that is wrong: form, word, same, syllables, unknown (an end word that the dictionary lacks) or rhyme.
export function fault(q, reply) {
  const poem = reply.trim().replace(/^```\w*\n([^]*)\n```$/, '$1').split('\n').map(x => x.trim()).filter(Boolean), end = poem.map(x => of(x).at(-1)?.toLowerCase().replace(/’/g, "'") ?? '');
  if (poem.length !== q.lines) return `form: ${poem.length} lines`;
  if (!poem.some(x => of(x).some(w => w.toLowerCase().replace(/['’]s$/, '') === q.word || w.toLowerCase() === q.word + 's'))) return `word: no "${q.word}"`;
  if (new Set(end).size !== end.length) return 'same: two lines end in one word';
  for (const [i, x] of poem.entries()) { const [a, b] = count(x); if (b < q.low || a > q.high) return `syllables: line ${i + 1} has ${a === b ? a : a + ' to ' + b}`; }
  for (const [i, c] of [...q.scheme].entries()) { const j = q.scheme.indexOf(c); if (j < i) { for (const w of [end[j], end[i]]) if (!say(w)) return `unknown: ${w}`; if (!rhyme(end[j], end[i])) return `rhyme: ${end[j]} and ${end[i]}`; } }
  return null;
}

// The rule. rows hold { arm, id, right } for the first n requests. It decides only whole stages: each way that was asked has exactly the first n requests, once each.
export function verdict(rows, n) {
  if (n !== STAGE && n !== 2 * STAGE) throw Error('not a stage');
  const need = REQUESTS.slice(0, n).map(q => q.id).join(), has = a => rows.filter(r => r.arm === a).map(r => r.id).sort().join();
  if (rows.some(r => !ARMS.includes(r.arm)) || ['once', 'shown'].some(a => has(a) !== need) || has('thought') && has('thought') !== need) throw Error('not a whole stage');
  const right = Object.fromEntries(ARMS.map(a => [a, rows.filter(r => r.arm === a && r.right).length])), asked = a => rows.filter(r => r.arm === a).length === n, cheap = Math.max(right.once, right.shown);
  if (cheap >= n * 10 / 12) return { n, right, said: 'closed: Inkling does it at once, or with two examples' };
  if (!asked('thought')) return { n, right, said: 'ask for the thought' };
  const cost = right.thought - cheap >= n / 4, weak = right.thought <= n / 2 && cheap <= n / 2;
  return { n, right, said: n === STAGE ? (cost || weak ? 'go on to the second stage' : 'closed: no clear room') : cost ? 'room in cost' : weak ? 'room in quality' : 'closed: no clear room' };
}

// The time limit and answers that Inkling cut short are different things: the first leaves the stage undecided, the second counts as wrong.
export function decide(files, rows, n) {
  const stopped = files.flat().find(r => r.stopped)?.stopped;
  if (stopped) return { n, said: 'undecided: ' + stopped }; if (!files.length || files.some(f => !f.at(-1)?.done)) return { n, said: 'undecided: a run has no end' };
  let v; try { v = verdict(rows, n); } catch (e) { return { n, said: 'undecided: ' + e.message }; }
  return v.said === 'ask for the thought' ? { ...v, said: 'undecided: the thought was not asked' } : v;
}

// SECOND.md: the other 12 requests on their own, by a rule fixed after the first stage ran out of time and before any of these was asked.
// `ends` is the reviewer's idea: two examples again, but the last word of each line is listed before the poem.
export const SECOND = ['once', 'shown', 'ends', 'thought'], LIST = ask => ask.replace('Reply with the poem only.', 'First list the last word of each line, in order, in one line with commas. Then leave a line empty and write the poem, and nothing after it.');
const listed = good => good.split('\n').map(x => of(x).at(-1)).join(', ') + '\n\n' + good, poem = (arm, answer) => arm === 'ends' ? answer.trim().split('\n').slice(1).join('\n') : answer;
export function second(file, rows) {
  const ids = REQUESTS.slice(STAGE).map(q => q.id), stopped = file.find(r => r.stopped)?.stopped, has = arm => rows.filter(r => r.arm === arm).map(r => r.id).sort().join(), right = Object.fromEntries(SECOND.map(a => [a, rows.filter(r => r.arm === a && r.right).length]));
  if (stopped || !file.at(-1)?.done || rows.length !== SECOND.length * STAGE || SECOND.some(a => has(a) !== [...ids].sort().join())) return { n: STAGE, right, said: 'undecided: ' + (stopped ?? 'not a whole stage') };
  const cheap = Math.max(right.once, right.shown, right.ends);
  return { n: STAGE, right, said: cheap >= 10 ? 'closed: cheap help is enough' : right.thought >= cheap + 3 ? 'room for a LoRA: only the thought helps' : Math.max(cheap, right.thought) <= 6 ? 'room for a LoRA: nothing helps' : 'closed: no clear room' };
}

const read = f => fs.readFileSync(f, 'utf8').trim().split('\n').map(x => JSON.parse(x));
const byId = new Map(REQUESTS.map(q => [q.id, q])), mark = r => { const said = r.closed === false ? 'cut: the thought has no end' : !r.ended ? 'cut: the answer has no end' : fault(byId.get(r.id), poem(r.arm, r.answer)); return { ...r, right: said === null, said }; };

async function run(out, ready, stage) {
  if (fs.existsSync(out)) throw Error('a new file');
  const { browser } = await import('../compact/browser.mjs'), tabs = await browser(fs.realpathSync(process.env.WORK), fs.realpathSync(process.env.WEIGHTS)), rows = [], { stop, after, end } = read(ready)[0], asks = new Map(read(ready).slice(1).map(r => [r.arm + r.id, r.ids]));
  const mine = process.env.TRY ? [] : REQUESTS.slice((stage - 1) * STAGE, stage * STAGE), start = Date.now(), note = x => { fs.appendFileSync(out, JSON.stringify(x) + '\n'); return x; };
  try { const tab = await tabs.open('original'); note({ stage, ...tab.facts });
    if (process.env.TRY) for (const ids of [asks.get('thoughttry')]) { const r = await tab.ask({ ids, stop: [stop], after, end }, LIMIT); note({ answer: r.text, ended: r.ended, closed: r.closed, ...r.row }); }
    try { for (const arm of process.env.TRY ? [] : stage === 2 ? SECOND : ARMS) {
      if (arm === 'thought' && stage === 1 && verdict(rows, STAGE).said.startsWith('closed')) break;
      for (const q of mine) {
        if (Date.now() - start > MINUTES * 60e3) { note({ stopped: `${MINUTES} minutes are over` }); return; }
        const r = await tab.ask(arm === 'thought' ? { ids: asks.get(arm + q.id), stop: [stop], after, end } : { ids: asks.get(arm + q.id), stop: [end, stop] }, LIMIT), row = mark({ arm, id: q.id, answer: r.text, ended: r.ended, closed: r.closed, ...r.row });
        rows.push(note(row)); console.log(new Date().toTimeString().slice(0, 8), arm, q.id, row.tokens, 'tokens', Math.round(row.ms / 1000), 's');
      }
    } note({ done: true }); } finally { await tab.close(); }
  } finally { tabs.close(); }
}

const [first, ...rest] = process.argv.slice(2);
if (first === '--make') fs.writeFileSync(rest[0], ARMS.flatMap(arm => REQUESTS.map(q => JSON.stringify({ arm, id: q.id, ask: q.ask, shown: arm === 'shown' ? SHOWN.map(s => ({ question: s.ask, thought: null, answer: s.good })) : [] }) + '\n')).join('') + JSON.stringify({ arm: 'thought', id: 'try', ask: SHOWN[0].ask, shown: [] }) + '\n');
else if (first === '--make-second') fs.writeFileSync(rest[0], REQUESTS.slice(STAGE).map(q => JSON.stringify({ arm: 'ends', id: q.id, ask: LIST(q.ask), shown: SHOWN.map(s => ({ question: LIST(s.ask), thought: null, answer: listed(s.good) })) }) + '\n').join(''));
else if (first === '--check') {
  const [k, t] = SHOWN, bad = [[k, k.good.replace('song', 'tune'), 'rhyme'], [k, k.good.replace('ring', 'sing'), 'same'], [k, k.good.replace('kitchen', 'table'), 'word'], [k, k.good.replace('The kitchen shakes, ', 'The whole of the old kitchen shakes, '), 'syllables'], [k, k.good + '\nThe end', 'form'], [t, k.good, 'form'], [t, t.good.replace('gain', 'grow'), 'rhyme'], [k, k.good.replace('song', 'zxqong'), 'unknown'], [k, '', 'form']];
  let faults = 0; for (const s of SHOWN) if (fault(s, s.good)) { faults++; console.log(fault(s, s.good), '\n' + s.good); } for (const [q, x, why] of bad) if (!fault(q, x)?.startsWith(why)) { faults++; console.log('expected', why, 'got', fault(q, x)); }
  for (const [a, b, want] of [['night', 'light', 1], ['tree', 'memory', 1], ['rain', "train's", 0], ['caught', 'hot', 1], ['door', 'car', 0], ['door', 'floor', 1], ["desk's", 'desks', 1], ["bus's", 'buses', 1], ['sea', 'tea', 1], ['love', 'move', 0], ['orange', 'door', 0], ['showers', 'flowers', 1], ['walking', 'talking', 1], ['walking', 'ring', 0], ['away', 'day', 1]]) if (rhyme(a, b) !== !!want) { faults++; console.log(a, b, 'rhyme', !want); }
  for (const q of SHOWN) if (fault(q, poem('ends', listed(q.good))) || LIST(q.ask) === q.ask) { faults++; console.log('ends', q.ask); }
  if (new Set(REQUESTS.map(q => q.id)).size !== 24 || REQUESTS.some(q => q.scheme.length !== q.lines || !say(q.word))) { faults++; console.log('a request'); }
  const v = (o, s, t, n = 12) => verdict([['once', o], ['shown', s], ...t === undefined ? [] : [['thought', t]]].flatMap(([arm, r]) => Array.from({ length: n }, (_, i) => ({ arm, id: REQUESTS[i].id, right: i < r }))), n).said;
  for (const [got, want] of [[v(10, 2), 'closed'], [v(9, 9), 'ask'], [v(5, 6, 9), 'go on'], [v(5, 6, 8), 'closed'], [v(2, 6, 6), 'go on'], [v(9, 4, 7), 'closed'], [v(10, 12, 18, 24), 'room in cost'], [v(9, 12, 12, 24), 'room in quality'], [v(20, 3, 24, 24), 'closed'], [v(10, 13, 18, 24), 'closed']]) if (!got.startsWith(want)) { faults++; console.log('rule', got, 'instead of', want); }
  const some = (arm, r, n = 12) => Array.from({ length: n }, (_, i) => ({ arm, id: REQUESTS[i].id, right: i < r })), end = { done: true }, late = { stopped: '60 minutes are over' }, d = (rows, last, n = 12) => decide([[...rows, ...last ? [last] : []]], rows, n).said, whole = [...some('once', 5), ...some('shown', 6)];
  for (const [what, got, want] of [
    ['nothing asked', d([], end), 'undecided'], ['an empty run that timed out', d([], late), 'undecided'], ['no end', d(whole, null), 'undecided'], ['a file without a line', decide([[]], [], 12).said, 'undecided'],
    ['the thought cut off by the time limit', d([...whole, ...some('thought', 5, 5)], late), 'undecided'], ['a part of the thought', d([...whole, ...some('thought', 5, 5)], end), 'undecided'], ['the thought never asked', d(whole, end), 'undecided'],
    ['a request twice', d([...whole.slice(0, -1), whole[12]], end), 'undecided'], ['a request of the other stage', d([...whole.slice(0, -1), { arm: 'shown', id: REQUESTS[12].id, right: true }], end), 'undecided'], ['one stage read as two', d([...whole, ...some('thought', 9)], end, 24), 'undecided'],
    ['closed early, 10 of 12 at once', d([...some('once', 10), ...some('shown', 2)], end), 'closed: Inkling does it at once'], ['whole, with the thought', d([...whole, ...some('thought', 9)], end), 'go on'], ['whole, no room', d([...whole, ...some('thought', 8)], end), 'closed: no clear room'],
  ]) if (!got.startsWith(want)) { faults++; console.log(what, 'gives', got, 'instead of', want); }
  const other = (o, s, t, last = end, e = 0) => { const rows = [['once', o], ['shown', s], ['ends', e], ['thought', t]].flatMap(([arm, r]) => Array.from({ length: 12 }, (_, i) => ({ arm, id: REQUESTS[12 + i].id, right: i < r }))); return second([...rows, last], rows).said; };
  for (const [got, want] of [[other(1, 2, 6), 'room for a LoRA: only'], [other(10, 2, 12), 'closed: cheap'], [other(5, 6, 8), 'closed: no'], [other(5, 6, 6), 'room for a LoRA: nothing'], [other(1, 1, 9, late), 'undecided'], [other(1, 1, 9, end, 7), 'closed: no'], [other(1, 1, 9, end, 6), 'room for a LoRA: only'], [other(1, 1, 12, end, 10), 'closed: cheap'], [second([...whole, end], whole).said, 'undecided'], [second([], []).said, 'undecided']]) if (!got.startsWith(want)) { faults++; console.log('second rule', got, 'instead of', want); }
  try { verdict([], 0); faults++; console.log('no answers get a verdict'); } catch {}
  console.log(faults ? faults + ' faults' : 'all right'); process.exitCode = faults ? 1 : 0;
} else if (first === '--read') {
  // STAGE is 1 or 2: the last stage that the files are meant to hold. A run that stopped, or lacks a request, is undecided and gets no verdict.
  const stage = +rest[0], files = rest.slice(1).map(read), rows = files.flat().filter(r => r.arm).map(mark), n = stage * STAGE, why = {}; if (![1, 2].includes(stage) || files.length !== stage) throw Error('usage');
  for (const r of rows) if (r.said) { const k = r.said.split(':')[0]; (why[r.arm] ??= {})[k] = (why[r.arm][k] ?? 0) + 1; }
  console.log(JSON.stringify({ ...decide(files, rows, n), why, answers: Object.fromEntries(ARMS.map(a => [a, rows.filter(r => r.arm === a).length])), tokens: Object.fromEntries(ARMS.map(a => [a, rows.filter(r => r.arm === a).reduce((s, r) => s + r.tokens, 0)])), minutes: Math.round(rows.reduce((s, r) => s + r.ms, 0) / 6e4), wrong: rows.filter(r => r.said).map(r => [r.arm, r.id, r.said]) }, null, 1));
} else if (first === '--mark') {
  // Prints { id: null or what is wrong } for one reply to each request, as lora/read.py and lora/retry.py read it.
  console.log(JSON.stringify(Object.fromEntries(read(rest[0]).map(r => [r.id, !r.ended ? 'cut: the answer has no end' : fault(byId.get(r.id), r.answer)]))));
} else if (first === '--poems') {
  // Training poems of lora/WRITE.md: { lines, about, scheme, low, high, word, poem }. Prints what is wrong with each, or OK.
  const { poems } = JSON.parse(fs.readFileSync(rest[0])), wrong = poems.flatMap((p, i) => { const { ask, ...q } = task(p.lines, p.about, p.scheme, p.low, p.high, p.word), bad = p.scheme.length !== p.lines ? 'the scheme and the lines' : !say(p.word) ? 'a word that the dictionary lacks' : fault(q, p.poem); return bad ? [`poem ${i + 1}: ${bad}`] : []; });
  const count = f => Object.entries(poems.reduce((c, p) => ({ ...c, [f(p)]: (c[f(p)] ?? 0) + 1 }), {})), twice = [...count(p => p.word), ...count(p => p.about)].filter(([, n]) => n > 1).map(([x]) => `twice: ${x}`);
  const ends = new Map(); for (const p of poems) for (const x of p.poem.trim().split('\n')) { const w = of(x).at(-1)?.toLowerCase(); ends.set(w, (ends.get(w) ?? 0) + 1); }
  console.log([...wrong, ...twice, ...[...ends].filter(([, n]) => n > 5).map(([w, n]) => `${n} lines end in "${w}"`)].join('\n') || 'OK', '\n' + poems.length, 'poems;', count(p => p.scheme).map(x => x.join(' ')).join(', '));
} else if (first === '--read-second') {
  const file = read(rest[0]), rows = file.filter(r => r.arm).map(mark);
  console.log(JSON.stringify({ ...second(file, rows), tokens: Object.fromEntries(SECOND.map(a => [a, rows.filter(r => r.arm === a).reduce((n, r) => n + r.tokens, 0)])), wrong: rows.filter(r => r.said).map(r => [r.arm, r.id, r.said]) }, null, 1));
} else await run(first, rest[0], +rest[1]);
