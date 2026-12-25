// What a developer with one small test sees of an answer: whether it compiles, and whether it passes that test. The other tests stay unseen here.
// usage: node check.mjs OUT.jsonl ANSWERS.jsonl   writes id, passes and, for a failure, the answer and the message for Inkling
//        node check.mjs --known                   how many of the known wrong shaders the one test catches, and the longest message
import { readFileSync, writeFileSync } from 'fs';
import { pathToFileURL, fileURLToPath } from 'url';
import { load, mark, extract } from '../programs/run.mjs';

const MOST = 96, FEW = 4, SHOWN = 16; // the most input numbers in the test, the fewest output numbers it should check, and how many of them the message lists
const size = (t, n) => t.buffers.reduce((s, b) => s + t.made[n][b.binding].length, 0), outs = (t, n) => Object.values(t.want[n]).reduce((s, x) => s + x.length, 0);
// The test is the largest case that still fits into a message, or else the smallest that checks enough numbers. It is picked from the task alone.
export function seen(t) {
  const all = t.made.map((_, n) => n), told = all.filter(n => outs(t, n) >= FEW), fit = told.filter(n => size(t, n) <= MOST);
  return fit.length ? fit.reduce((a, b) => size(t, b) > size(t, a) ? b : a) : (told.length ? told : all).reduce((a, b) => size(t, b) < size(t, a) ? b : a);
}
const only = (t, n) => ({ ...t, made: [t.made[n]], want: [t.want[n]] });
const name = (t, binding) => t.interface.match(new RegExp(`@binding\\(${binding}\\)\\s*var\\s*(?:<[^>]*>)?\\s*(\\w+)`))?.[1] ?? `binding ${binding}`;
const said = v => String(Number.isInteger(v) ? v : +v.toPrecision(7)), list = x => '[' + x.map(said).join(', ') + ']'; // whole numbers in full: a packed word loses its low bits otherwise

async function complaint(code) { // the compiler's own words about the shader as it was written
  const device = globalThis.gradeKeep.device; device.pushErrorScope('validation');
  const e = (await device.createShaderModule({ code }).getCompilationInfo()).messages.find(m => m.type === 'error'); await device.popErrorScope();
  return e && `${e.message.split('\n')[0]}` + (e.lineNum ? `\nIt points at line ${e.lineNum}: \`${(code.split('\n')[e.lineNum - 1] ?? '').trim()}\`` : '');
}

export async function look(t, answer) { // null if it passes, or the message
  const n = seen(t), code = extract(answer), r = await mark(only(t, n), code);
  if (r.right) return null;
  if (!r.compiled) return `Your shader does not compile. The error:\n\n${(await complaint(code)) ?? r.why}`;
  const small = size(t, n) <= MOST;
  const test = small ? `The test's buffers hold these numbers before the run, in the order they are stored:\n${t.buffers.map(b => `\`${name(t, b.binding)}\` = ${list(t.made[n][b.binding])}`).join('\n')}\n\n` : '';
  if (r.why === 'a loop did not end') return `Your shader compiles, but on a small test one of its loops does not end.\n\n${test}`.trim();
  const [, binding, at, got, want] = r.why.match(/binding (\d+), element (\d+): (\S+) for (\S+)/), whole = t.want[n][binding], from = Math.max(0, +at - 3);
  return `Your shader compiles, but it gives a wrong result on a small test.\n\n${test}The first wrong number is \`${name(t, binding)}\` at index ${at}: it is ${said(+got)} and should be ${said(+want)}. `
    + `From index ${from}, \`${name(t, binding)}\` should hold ${list(whole.slice(from, from + SHOWN))}${from + SHOWN < whole.length ? ' and so on' : ''}.`;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const tasks = await load(fileURLToPath(new URL('../programs/draw.mjs', import.meta.url)));
  if (process.argv[2] === '--known') {
    let caught = 0, of = 0, longest = 0; const failed = [];
    for (const t of tasks) {
      if (await look(t, '```wgsl\n' + t.good + '\n```') !== null) failed.push(t.name);
      for (const b of t.bad) { const m = await look(t, '```wgsl\n' + b.code + '\n```'); of++; if (m) { caught++; longest = Math.max(longest, m.length); } }
    }
    console.log(`${caught} of ${of} known wrong shaders are caught, ${failed.length} good ones are blamed, the longest message has ${longest} characters`);
    process.exit(failed.length ? 1 : 0);
  }
  const by = new Map(tasks.map(t => [t.name, t])), out = [];
  for (const r of readFileSync(process.argv[3], 'utf8').trim().split('\n').map(x => JSON.parse(x))) {
    const message = await look(by.get(r.id), r.answer);
    out.push(message === null ? { id: r.id, passes: true } : { id: r.id, passes: false, answer: r.answer, message });
  }
  writeFileSync(process.argv[2], out.map(x => JSON.stringify(x) + '\n').join('')); console.log(out.filter(x => x.passes).length, 'of', out.length, 'pass the check');
  process.exit(0);
}
