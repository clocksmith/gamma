// Mark tool calls against the key with Reploid's own parser. No model.
// usage: node grade.mjs PARSER.js KEY.jsonl ANSWERS.jsonl > MARKS.json
// A key row is {id, accept: [[{name, args}, ...], ...]}: every list of calls that does what was asked, in order.
import { createHash } from 'crypto';
import { readFileSync } from 'fs';
import { pathToFileURL } from 'url';

const PARSER = '586909f1b08ffbb775e8d1945edb2345e51b8ef00336148b2288a0a97c2522f0'; // packages/reploid/src/agent/response-parser.js at the commit in tools.json
const { tools } = JSON.parse(readFileSync(new URL('tools.json', import.meta.url)));
const quiet = { debug() {}, info() {}, warn() {}, error() {} };

export async function parser(file) {
  const got = createHash('sha256').update(readFileSync(file)).digest('hex');
  if (got !== PARSER) throw Error('parser ' + got);
  const made = (await import(pathToFileURL(file))).default.factory({ Utils: { logger: quiet, sanitizeLlmJsonRespPure: json => ({ json, method: 'none' }) } });
  return (made.api ?? made).parseToolCalls;
}

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const plain = x => Array.isArray(x) ? x.map(plain) : x && typeof x === 'object' ? Object.fromEntries(Object.keys(x).sort().map(k => [k, plain(x[k])])) : x;

const plainObject = x => x && typeof x === 'object' && !Array.isArray(x);

// EditFile's own reading of its edits: a count that is not a number means one, and zero or less means all.
function edits(list, find, replace) {
  if (!Array.isArray(list) || !list.every(e => plainObject(e) && typeof e[find] === 'string' && e[find] && typeof (e[replace] ?? '') === 'string')) return null;
  return list.map(e => ({ find: e[find], replace: e[replace] ?? '', count: typeof e.count === 'number' ? Math.max(0, e.count) : 1 }));
}

// What a tool's code refuses even when every argument has the right type.
const NEEDS = {
  AwaitWorkers: a => a.all === true || a.workerIds?.length > 0,
  EditFile: a => a.content !== undefined || a.patch?.length > 0,
  Git: a => ['status', 'log', 'diff', 'add', 'commit'].includes(a.command) && (a.command !== 'add' || a.path) && (a.command !== 'commit' || a.message),
  DopplerOptimize: a => ['status', 'list', 'cancel', 'prepare-promotion'].includes(a.action) && (a.action !== 'prepare-promotion' || a.runId),
};

// One call in one spelling: the main name of each argument, no argument that repeats its default, one form for paths and edits.
export function settle(call) {
  const table = Object.hasOwn(tools, call.name) ? tools[call.name] : null, out = {};
  if (!table) return { error: 'no such tool: ' + call.name };
  if (call.error) return { error: call.error };
  const given = Object.fromEntries(Object.entries(call.args ?? {}).filter(([, v]) => v !== null && v !== undefined));
  if (call.name === 'EditFile') {
    for (const [name, find, replace] of [['patch', 'find', 'replace'], ['operations', 'match', 'replacement']]) if (given[name] !== undefined && !(given[name] = edits(given[name], find, replace))) return { error: 'faulty ' + name };
    if (given.operations?.length) given.patch = given.operations;
    delete given.operations;
  }
  for (const [key, spec] of Object.entries(table)) {
    const names = [key, ...spec.also], name = names.find(k => given[k] !== undefined && given[k] !== '');
    if (name) out[key] = given[name];
    for (const k of names) delete given[k];
    if (out[key] === undefined) { if (spec.required) return { error: 'missing ' + key }; continue; }
    let v = out[key];
    if (spec.kind === 'number' && typeof v === 'string' && v.trim() && Number.isFinite(+v)) v = +v;
    if (key === 'content') v = (typeof v === 'object' ? JSON.stringify(v, null, 2) : String(v)).replace(/\n+$/, '');
    if (key === 'pattern' && typeof v === 'number') v = String(v);
    const want = { number: 'number', text: 'string', 'true/false': 'boolean' }[spec.kind];
    if (want ? typeof v !== want : !Array.isArray(v)) return { error: 'wrong type for ' + key };
    if (key === 'workerIds') v = v.map(String).sort();
    if (spec.path) {
      // Only the tools that have a store to choose read the vfs: and opfs: marks, and a mark wins over the argument.
      const mark = table.backend && v.match(/^(vfs|opfs):/);
      if (mark) { given.backend = mark[1]; v = v.slice(mark[0].length); }
      v = '/' + v.trim().replace(/^\/+/, '').replace(/\/+$/, '');
    }
    out[key] = v;
  }
  const extra = Object.keys(given);
  if (extra.length) return { error: 'unknown argument ' + extra.join(', ') };
  if (NEEDS[call.name] && !NEEDS[call.name](out)) return { error: 'the tool refuses this' };
  if (call.name === 'ReadFile' && out.binary !== undefined) { if (out.binary && out.backend === 'opfs' && out.mode === undefined) out.mode = 'binary'; delete out.binary; }
  for (const [key, spec] of Object.entries(table)) if (out[key] !== undefined && same(out[key], spec.default)) delete out[key];
  return { name: call.name, args: plain(out) };
}

export function mark(parse, accept, text) {
  let calls;
  try { calls = parse(text); } catch (e) { return { right: false, why: 'does not parse: ' + e.message }; }
  if (!calls.length) return { right: false, why: 'no call' };
  const got = calls.map(settle), bad = got.find(c => c.error);
  if (bad) return { right: false, why: bad.error };
  if (accept.some(want => same(want.map(settle), got))) return { right: true, why: null };
  const names = got.map(c => c.name).join(' '), some = accept.some(want => want.map(c => c.name).join(' ') === names);
  return { right: false, why: some ? 'right tools, wrong arguments' : 'wrong tools: ' + names };
}

const lines = file => readFileSync(file, 'utf8').trim().split('\n').map(x => JSON.parse(x));

export function key(rows) {
  const out = {};
  for (const { id, accept } of rows) {
    if (out[id] || !accept?.length || accept.some(a => !a.length)) throw Error('key ' + id);
    for (const call of accept.flat()) { const s = settle(call); if (s.error) throw Error(`key ${id}: ${s.error}`); }
    out[id] = accept;
  }
  return out;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [file, keys, answers] = process.argv.slice(2);
  const parse = await parser(file), want = key(lines(keys)), rows = lines(answers);
  if (rows.length !== Object.keys(want).length || new Set(rows.map(r => r.id)).size !== rows.length || rows.some(r => !want[r.id])) throw Error('answers and key differ');
  console.log(JSON.stringify(Object.fromEntries(rows.map(r => [r.id, mark(parse, want[r.id], r.answer)])), null, 1));
}
