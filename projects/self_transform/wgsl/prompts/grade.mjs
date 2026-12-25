// Runs every answer on the inputs that ../logic_bank/build.mjs checked its helper with. The functions that draw, run and compare are build.mjs's own.
// usage: node grade.mjs --check | node grade.mjs MARKS.json QUESTIONS.jsonl ARM=ANSWERS.jsonl...
import { readFileSync, writeFileSync } from 'fs';
import { bank } from '../logic_bank/bank.mjs';

const at = new URL('../logic_bank/', import.meta.url);
const source = readFileSync(new URL('build.mjs', at), 'utf8').split('const plain = ')[0]
  // An answer that uses up its loop steps is wrong, whatever it had by then. Its bits are turned over, so they cannot be the right ones.
  .replace("`).join(' ');\n  const source", "`).join(' ') + ` if (fuel > ${FUEL}u) { for (var j = 0u; j < ${w}u; j++) { grade_out[g.x * ${w}u + j] = ~grade_out[g.x * ${w}u + j]; } }`;\n  const source")
  .replace(/from '(\.[^']+)'/g, (_, p) => `from '${new URL(p, at).href}'`).replace('createRequire(', `createRequire('${at.href}') && createRequire(`);
if (!source.includes('~grade_out')) throw Error('build.mjs changed');
const { run, inputs, misses, bits, base } = await import('data:text/javascript,' + encodeURIComponent(source + '\nexport { run, inputs, misses, bits, base };'));

// In the bank's order, because the inputs come from one stream of random numbers.
const cases = new Map(bank.map(h => {
  const list = inputs(h), data = Uint32Array.from(list.flatMap(a => a.flatMap((x, i) => [x].flat().map(y => bits(base(h.params[i]), y)))));
  return [h.name, { h, n: list.length, data, want: list.map(a => [h.js(...a)].flat()) }];
}));
function extract(text) {  // the last code block, as in ../grade.mjs, and tolerant about what stands behind the opening fence
  const blocks = [...text.matchAll(/```[^\n`]*\r?\n([\s\S]*?)(?:```|$)/g)].map(m => m[1]);
  return (blocks.length ? blocks.at(-1) : text).trim();
}
// build.mjs counts the steps of loops written as in the bank. Comments go, and every other spelling of a loop becomes that one.
function plain(code) {
  let out = '', depth = 0;
  for (let i = 0; i < code.length; i++) {
    const two = code.slice(i, i + 2);
    if (two === '/*') { depth++; i++; } else if (two === '*/' && depth) { depth--; i++; out += ' '; } else if (depth) continue;
    else if (two === '//') { while (i < code.length && code[i] !== '\n') i++; out += '\n'; } else out += code[i];
  }
  return out.replace(/\bfor\s*\(/g, 'for (').replace(/\bloop\s*\{/g, 'loop {').replace(/\bwhile\b\s*([^{]*?)\s*\{/g, 'while ($1) {');
}
async function mark(name, code) {
  const { h, n, data, want } = cases.get(name), r = await run(h, plain(code), data, n);
  if (r.error) return { right: false, compiled: false, why: r.error.split('\n')[0] };
  const wrong = misses(h, want, r.got, 1).length;
  return { right: !wrong, compiled: true, why: wrong ? `${wrong} of ${n} inputs` : null };
}
const lines = p => readFileSync(p, 'utf8').trim().split('\n').map(x => JSON.parse(x)), count = (a, f) => a.filter(f).length;
if (process.argv[2] === '--check') {
  let good = 0, bad = 0;
  for (const h of bank) {
    good += (await mark(h.name, extract('Here it is.\n```wgsl\n' + h.good + '\n```'))).right;
    for (const b of h.bad) bad += !(await mark(h.name, b.code)).right;
  }
  const probe = async (name, code, want) => { if ((await mark(name, extract(code))).right !== want) throw Error('the grader misjudges: ' + code); };
  const one = bank.find(h => /\bwhile \(/.test(h.good)), some = bank[0];
  await probe(some.name, '```wgsl  \r\n// for (every loop {\n/* while (a /* b */ { */' + some.good + '\n```', true);
  await probe(one.name, '```\n' + one.good.replace(/\bwhile \(([^{]*)\) \{/g, 'while $1 {') + '\n```', true);
  const last = some.good.lastIndexOf('return ');
  for (const spin of ['loop{ }', 'while true { }', 'while(true){ }', 'for(;;){ }', 'for (var z = 0u; z < 1u; z += 0u) { }', 'loop { /* } */ }'])
    await probe(some.name, '```wgsl\n' + some.good.slice(0, last) + spin + '\n' + some.good.slice(last) + '\n```', false);
  console.log(`${good} of ${bank.length} correct helpers pass, ${bad} of ${bank.reduce((s, h) => s + h.bad.length, 0)} broken ones fail`);
} else {
  const [out, questions, ...arms] = process.argv.slice(2), ids = lines(questions).map(r => r.id), report = {};
  for (const [arm, file] of arms.map(x => x.split('='))) {
    const said = new Map(lines(file).map(r => [r.id, r.answer]));
    if (said.size !== ids.length || ids.some(i => !said.has(i))) throw Error('answers and questions differ: ' + arm);
    report[arm] = {};
    for (const i of ids) report[arm][i] = await mark(i.slice(0, i.lastIndexOf('-')), extract(said.get(i)));
    const all = Object.values(report[arm]);
    console.log(arm, 'right', count(all, m => m.right), 'compiled', count(all, m => m.compiled), 'of', all.length);
  }
  writeFileSync(out, JSON.stringify(report, null, 1) + '\n');
}
process.exit(0);
