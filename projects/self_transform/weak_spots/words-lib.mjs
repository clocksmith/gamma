// What the checks in words-*.mjs share: reading a reply as text, JSON, CSV, a last line, or a function to run.
import { isDeepStrictEqual } from 'util';
import { box, code } from './box.mjs';

export const show = x => { const s = JSON.stringify(x) ?? String(x); return s.length > 300 ? s.slice(0, 300) + '...' : s; };
export const fence = (s, tag = '') => '```' + tag + '\n' + s + '\n```';

// ---- plain text ----
export const text = reply => {
  let t = code(reply).replace(/\r/g, '').replace(/\*\*/g, '').replace(/[ \t\u00a0]+$/gm, '').trim();
  const q = t.match(/^["“]([^"“”]*)["”]$/); if (q) t = q[1].trim();
  return t;
};
export const lines = t => t.split('\n').map(x => x.trim()).filter(Boolean);
// A word is anything between spaces that contains a letter or a digit.
export const words = t => t.split(/\s+/).filter(w => /[\p{L}\p{N}]/u.test(w));
export const bare = w => w.toLowerCase().replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, '');
// "gluten-free" is one word between spaces, so it doesn't count as "gluten".
export const times = (t, word) => (t.match(new RegExp(`(?<![\\p{L}\\p{N}]|[\\p{L}\\p{N}]-)${word}(?![\\p{L}\\p{N}]|-[\\p{L}\\p{N}])`, 'giu')) ?? []).length;
// Sentences, or null when something after the last full stop is left over.
export const sentences = t => { const s = t.match(/[^.?!]+[.?!]+["”’')]*/g) ?? []; return s.join('').length === t.length ? s.map(x => x.trim()) : null; };

// ---- JSON ----
export const json = reply => {
  const t = code(reply).trim(), a = t.search(/[[{]/), z = Math.max(t.lastIndexOf('}'), t.lastIndexOf(']'));
  for (const x of [t, a < 0 ? '' : t.slice(a, z + 1)]) try { return JSON.parse(x); } catch { /* try the next */ }
  return undefined;
};
const padded = x => x.replace(/(?<![\d:])(\d):(\d\d)(?!\d)/g, '0$1:$2'); // 8:45 is 08:45
const plain = x => typeof x === 'string' ? padded(x.trim().toLowerCase()) : Array.isArray(x) ? x.map(plain) : x && typeof x === 'object' ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k.trim(), plain(v)])) : x;
export const isObject = x => !!x && typeof x === 'object' && !Array.isArray(x);
// `want` holds the exact keys and values. The order of keys never matters; lists named in `sets` may come in any order.
export const facts = (want, sets = []) => async reply => {
  const got = json(reply); if (!isObject(got)) return 'the reply is not one JSON object';
  for (const k of Object.keys(want)) if (!(k in got)) return `the key "${k}" is missing`;
  for (const k of Object.keys(got)) if (!(k in want)) return `the key "${k}" was not asked for`;
  for (const [k, v] of Object.entries(want)) {
    const order = x => sets.includes(k) && Array.isArray(x) ? [...x].sort() : x;
    if (!isDeepStrictEqual(order(plain(got[k])), order(plain(v)))) return `"${k}" is ${show(got[k])} instead of ${show(v)}`;
  }
  return null;
};

// ---- CSV ----
const cells = line => { const out = []; let f = '', q = false; for (let i = 0; i < line.length; i++) { const c = line[i]; if (q) { if (c !== '"') f += c; else if (line[i + 1] === '"') { f += '"'; i++; } else q = false; } else if (c === '"' && !f.trim()) { q = true; f = ''; } else if (c === ',') { out.push(f.trim()); f = ''; } else f += c; } return [...out, f.trim()]; };
// `want` is the right CSV. Cells of the columns in `numbers` are compared as numbers, so 3.5 and 3.50 are the same.
export const table = (want, numbers = []) => async reply => {
  const read = t => lines(t).map(cells), [head, ...rows] = read(want), [gotHead, ...got] = read(code(reply));
  if (!gotHead || !isDeepStrictEqual(gotHead.map(x => x.toLowerCase()), head)) return `the header is "${gotHead?.join(',') ?? ''}" instead of "${head.join(',')}"`;
  const equal = (a, b, col) => numbers.includes(col) && a !== '' && b !== '' ? /^-?\d+(\.\d+)?$/.test(a) && Math.abs(a - b) < 1e-9 : padded(a.toLowerCase()) === padded(b.toLowerCase());
  for (let i = 0; i < Math.max(rows.length, got.length); i++) {
    if (!got[i]) return `row ${i + 1} is missing: ${rows[i].join(',')}`; if (!rows[i]) return `there is a row too many: ${got[i].join(',')}`;
    if (got[i].length !== head.length) return `row ${i + 1} has ${got[i].length} cells instead of ${head.length}: ${got[i].join(',')}`;
    if (!head.every((col, c) => equal(got[i][c], rows[i][c], col))) return `row ${i + 1} is ${got[i].join(',')} instead of ${rows[i].join(',')}`;
  }
  return null;
};

// ---- a last line such as "Delivery: 2027-05-04" ----
export const ending = want => async reply => {
  const l = lines(reply.replace(/^[ \t]*```.*$/gm, '').replace(/[*`]/g, '')).at(-1) ?? '', tidy = x => padded(x.toLowerCase()).replace(/\s+/g, ' ').replace(/\.$/, '').trim();
  return tidy(l) === tidy(want) ? null : `the last line is "${l.slice(0, 200)}" instead of "${want}"`;
};

// ---- times ----
export const minutes = x => { const m = typeof x === 'string' && x.trim().match(/^(\d{1,2}):(\d\d)$/); return m && +m[2] < 60 ? +m[1] * 60 + +m[2] : NaN; };

// ---- a function to run ----
// `call` is the source of a function (f, input) => result, run in the box after the reply's code. Cases are [input, wanted result].
export const runs = (name, cases, call = '(f, input) => f(...input)') => reply => {
  const source = code(reply).replace(/^[ \t]*export[ \t]+(default[ \t]+)?(?=async|function|const|let|var|class)/gm, '').replace(/^[ \t]*export[ \t]+(default|\{).*$/gm, '');
  const main = `${source}\n;(async () => {
  const say = x => process.stdout.write('\\n@@' + JSON.stringify(x) + '\\n'), call = ${call};
  if (typeof ${name} !== 'function') return say({ none: true });
  const results = [];
  for (const input of JSON.parse(require('fs').readFileSync(0, 'utf8'))) { try { results.push({ value: (await call(${name}, input)) ?? null }); } catch (e) { results.push({ error: String(e && e.message || e) }); } }
  say({ results });
})();\n`;
  return box({ 'main.js': main }, async b => {
    const r = await b.node('main.js', JSON.stringify(cases.map(c => c[0])));
    if (r.late) return 'the code does not end, or prints without end';
    const line = r.out.split('\n').filter(l => l.startsWith('@@')).at(-1);
    if (!line) return 'the code does not run: ' + (r.err.match(/^\w*Error.*$/m)?.[0] ?? r.err.slice(0, 200));
    const out = JSON.parse(line.slice(2)); if (out.none) return `there is no function ${name}`;
    for (const [i, [input, want]] of cases.entries()) {
      const got = out.results[i];
      if (got.error !== undefined) return `for ${show(input)} it stops with "${got.error}"`;
      if (!isDeepStrictEqual(got.value, want)) return `for ${show(input)} it gives ${show(got.value)} instead of ${show(want)}`;
    }
    return null;
  });
};
