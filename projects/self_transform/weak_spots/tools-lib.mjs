// The checks that the tools-*.mjs files share. Each one returns a `check(reply)` as CONTRACT.md describes it.
import { box, code } from './box.mjs';

export const fence = (text, lang = '') => '```' + lang + '\n' + text + '\n```';
const show = x => { const s = typeof x === 'string' ? x : JSON.stringify(x); return s.length > 500 ? s.slice(0, 500) + '…' : s; };
const sorted = v => Array.isArray(v) ? v.map(sorted) : v && typeof v === 'object' ? Object.fromEntries(Object.keys(v).sort().map(k => [k, sorted(v[k])])) : v;
const same = (a, b) => JSON.stringify(sorted(a)) === JSON.stringify(sorted(b));
const lines = text => text.replace(/\n$/, '').split('\n').map(x => x.replace(/ +$/, '')); // spaces at the end of a line don't count, but tabs and empty lines do

// cases: [text of the input, expected value]; the order of keys in objects is not compared.
export const jqCheck = (cases, args = ['-c']) => reply => box({}, async b => {
  for (const [input, want] of cases) {
    const r = await b.jq(code(reply), input, args), about = `for the input ${show(input.trim())} `;
    if (r.late) return about + 'jq does not end within 5 seconds';
    if (r.code) return about + 'jq stops with an error: ' + show(r.err.trim());
    let got; try { got = JSON.parse(r.out); } catch { return about + 'the output is not one JSON value: ' + show(r.out); }
    if (!same(got, want)) return about + `it gives ${show(got)} instead of ${show(want)}`;
  }
  return null;
});

// cases: [text of the file, expected lines]; the program runs as awk 'PROGRAM' FILE.
export const awkCheck = cases => reply => box(Object.fromEntries(cases.map(([text], i) => [`file${i}.txt`, text])), async b => {
  for (const [i, [text, want]] of cases.entries()) {
    const r = await b.run('/usr/bin/awk', [code(reply), `file${i}.txt`]), about = `for a file with the text ${show(JSON.stringify(text))} `;
    if (r.late) return about + 'awk does not end within 5 seconds';
    if (r.code) return about + 'awk stops with an error: ' + show(r.err.trim());
    const nothing = !want.join(''), got = nothing ? r.out : lines(r.out).join('\n');
    if (got !== want.map(x => x.replace(/ +$/, '')).join('\n')) return about + `it prints ${show(JSON.stringify(got))} instead of ${show(JSON.stringify(want.join('\n')))}`;
  }
  return null;
});

// cases: { text, want } with want = true or false for re.test(text), a list for text.matchAll(re) (`pick` turns a match into an item), or { to, want } for text.replace(re, to).
const regexRunner = ([body, flags], how) => `const make = () => new RegExp(${JSON.stringify(body)}, ${JSON.stringify(flags)});
const how = ${JSON.stringify(how)}, pick = m => how.groups ? how.groups.map(g => (/^\\d+$/.test(g) ? m[g] : m.groups?.[g]) ?? null) : m[0];
for (const text of JSON.parse(require('fs').readFileSync(0, 'utf8'))) {
  const re = make(); if (!(re instanceof RegExp)) throw Error('this is not a regular expression');
  let got; if (how.use === 'test') got = re.test(text); else if (how.use === 'replace') got = text.replace(re, how.to); else if (how.use === 'match') { const m = text.match(re); got = m && pick(m); } else got = [...text.matchAll(re)].map(pick);
  console.log(JSON.stringify(got));
}`;
// The body and the flags of one literal, or null. A slash may stand after a backslash or in a class. Nothing of a reply runs as code.
const parts = literal => literal.match(/^\/((?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\[\n])+)\/([a-z]*)$/)?.slice(1) ?? null;
export const regexCheck = (how, cases) => reply => {
  const literal = code(reply).trim().replace(/^(`+)([^]*)\1$/, '$2').trim().replace(/;$/, '');
  if (!parts(literal)) return Promise.resolve('the reply is not one regular expression between slashes');
  return box({ 'run.cjs': regexRunner(parts(literal), how) }, async b => {
    const r = await b.node('run.cjs', JSON.stringify(cases.map(c => c[0]))), got = r.out.trim() ? r.out.trim().split('\n') : [];
    for (const [i, [text, want]] of cases.entries()) {
      const about = `for the text ${show(JSON.stringify(text))} `;
      if (i >= got.length) return r.late ? about + 'the expression takes longer than 5 seconds' : 'the expression cannot be used: ' + show(r.err.match(/^\w*Error.*$/m)?.[0] ?? r.err);
      if (got[i] !== JSON.stringify(want)) return about + `the result is ${show(got[i])} instead of ${show(want)}`;
    }
    return null;
  });
};

// tests: [a line of TypeScript, whether it must compile]. `before` declares what the lines use.
export const SAME = 'type Same_<A, B> = (<T>() => T extends A ? 1 : 2) extends (<T>() => T extends B ? 1 : 2) ? true : false; type Flat_<T> = T extends (...a: any[]) => any ? T : T extends object ? { [K in keyof T]: Flat_<T[K]> } : T;';
export const typesCheck = (before, tests) => reply => {
  if (/@ts-(nocheck|ignore|expect-error)/.test(code(reply))) return Promise.resolve('it switches the type check off');
  const head = 'export {};\n' + code(reply) + '\n' + SAME + '\n' + before + '\n', at = new Map(); let text = head, line = head.split('\n').length;
  for (const [source, ok] of tests) { if (!ok) { text += '// @ts-expect-error\n'; at.set(line++, [source, ok]); } text += source + '\n'; at.set(line++, [source, ok]); }
  return box({ 'reply.ts': text }, async b => {
    const r = await b.types('reply.ts'); if (!r.code) return null;
    if (r.late) return 'the type check does not end within 30 seconds';
    const found = r.out.match(/^reply\.ts\((\d+),\d+\): error TS\d+: (.*)$/m); if (!found) return 'the type check fails: ' + show(r.out + r.err);
    const test = at.get(+found[1]); if (!test) return 'the type does not compile, or not in its use: ' + show(found[2]);
    return test[1] ? `this must compile and does not: ${test[0]} (${show(found[2])})` : `this must be an error and compiles: ${test[0]}`;
  });
};

// `tests` is Rust that stands in a function: t!("what is tried", expression, expected value); the reply's names are in scope.
export const rustCheck = (uses, tests) => reply => box({}, async b => {
  const text = code(reply).replace(/\bfn(\s+)main(\s*)\(/, 'fn$1main_of_the_reply$2(') + `
#[allow(unused_imports, unused_mut, unused_variables, dead_code, unused_macros)]
mod hidden_tests {
  use super::*;
  ${uses}
  macro_rules! t { ($what:expr, $got:expr, $want:expr) => {{ eprintln!("@try {}", $what); let got = $got; let want = $want; if got != want { println!("{}: the result is {:?} instead of {:?}", $what, got, want); std::process::exit(3) } }} }
  pub fn run() {
${tests}
    println!("all right");
  }
}
fn main() { hidden_tests::run() }
`;
  const { made, runs: [r] } = await b.rust(text);
  if (made.code) return made.late ? 'the compiler does not end within 60 seconds' : 'it does not compile with its tests: ' + show(made.err.match(/^error[^]*/m)?.[0] ?? made.err);
  if (r.code === 3) return show(r.out.trim());
  const last = r.err.match(/^@try .*$/gm)?.at(-1)?.slice(5) ?? 'the start';
  if (r.late) return `${last}: it does not end within 5 seconds`;
  return r.code || r.out.trim() !== 'all right' ? `${last}: the program stops: ` + show(r.err.replace(/^@try .*\n?/gm, '').trim()) : null;
});

// The reply's diff is applied to the file `path`. `judge` gets the resulting text and the box, and returns null or a fault. `more` are other files in the box.
export const patchCheck = (path, before, judge, more = {}) => reply => box({ [path]: before, 'change.diff': code(reply) + '\n' }, async b => {
  const r = await b.run('/usr/bin/patch', ['-u', '-p1', '-f', '-i', 'change.diff']);
  if (r.late) return 'patch -p1 does not end within 5 seconds';
  if (r.code) return 'the diff does not apply with patch -p1: ' + show((r.out + r.err).trim());
  const other = b.files().find(x => ![path, path + '.orig', 'change.diff'].includes(x)); if (other) return `the diff also touches ${other}`;
  for (const [name, text] of Object.entries(more)) b.write(name, text); // only now, so that no diff can change them
  const now = await b.run('/bin/cat', [path]); if (now.code) return `after the diff there is no file ${path}`;
  return judge(now.out, b);
});
export const becomes = want => got => {
  if (got === want) return null;
  const a = got.split('\n'), b = want.split('\n'), i = b.findIndex((x, k) => x !== a[k]);
  return i < 0 ? `after the diff, the file has ${a.length} lines instead of ${b.length}` : `after the diff, line ${i + 1} is ${show(JSON.stringify(a[i] ?? '(missing)'))} instead of ${show(JSON.stringify(b[i]))}`;
};
// Runs an .mjs file from the box after the diff; it prints a list of [what was tried, the result, the expected result] as JSON.
export const runs = file => async (_, b) => {
  const r = await b.node(file); if (r.late) return 'after the diff, the code does not end within 5 seconds';
  if (r.code) return 'after the diff, the code stops with an error: ' + show(r.err.match(/^\w*Error.*$/m)?.[0] ?? r.err);
  const wrong = JSON.parse(r.out).find(([, got, want]) => !same(got ?? null, want ?? null));
  return wrong ? `after the diff, ${wrong[0]} gives ${show(wrong[1] ?? null)} instead of ${show(wrong[2] ?? null)}` : null;
};
export const becomesJson = want => got => {
  let value; try { value = JSON.parse(got); } catch (e) { return 'after the diff, the file is not valid JSON: ' + e.message; }
  return same(value, want) ? null : `after the diff, the file holds ${show(value)} instead of ${show(want)}`;
};
