// Draws PLAN.md's questions from the two authors' tasks. usage: node draw.mjs OUT
import { createHash } from 'crypto';
import { mkdirSync, writeFileSync } from 'fs';
import { pathToFileURL } from 'url';
import { tasks as numeric } from './numeric.mjs';
import { tasks as structure } from './structure.mjs';

const SEED = 'wgsl-programs-1', ASKED = 16, PRACTICE = 4, SHOWN = 3;
const sha = s => createHash('sha256').update(s).digest('hex'), rank = t => sha(`${SEED} ${t.name}`);
const twice = t => structure.some(s => s.name === t.name); // both authors wrote unpack_delta_blocks. The second one's stays
const drawn = [numeric.filter(t => !twice(t)), structure].map(list => [...list].sort((a, b) => rank(a) < rank(b) ? -1 : 1));
export const asked = drawn.flatMap(l => l.slice(0, ASKED)), left = drawn.flatMap(l => l.slice(ASKED));
export const practice = drawn.flatMap(l => l.slice(ASKED, ASKED + PRACTICE));
export const tasks = [...asked, ...practice]; // what run.mjs marks
const words = t => new Set((t.spec + ' ' + t.interface).toLowerCase().match(/[a-z]{3,}|\d+/g));
const seen = left.map(words), rare = w => Math.log((left.length + 1) / (1 + seen.filter(s => s.has(w)).length));
// The closest tasks among those that are left, by the rare words they share. The lookup doesn't see an answer. The closest stands last, next to the question.
export const closest = t => { const own = words(t); return left.map((x, i) => [x, [...seen[i]].filter(w => own.has(w)).reduce((s, w) => s + rare(w) ** 2, 0) / Math.sqrt([...seen[i]].reduce((s, w) => s + rare(w) ** 2, 0))])
  .filter(([x]) => x.name !== t.name).sort((a, b) => b[1] - a[1] || (a[0].name < b[0].name ? -1 : 1)).slice(0, SHOWN).map(x => x[0]).reverse(); };
const row = t => ({ id: t.name, spec: t.spec, code: t.interface, shown: closest(t).map(x => ({ spec: x.spec, code: x.interface, answer: x.good })) });

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) { // not when run.mjs loads the tasks from here
  mkdirSync(process.argv[2], { recursive: true });
  for (const [name, list] of [['questions.jsonl', asked], ['warmup.jsonl', practice]]) {
    const text = [...list].sort((a, b) => rank(a) < rank(b) ? -1 : 1).map(t => JSON.stringify(row(t)) + '\n').join('');
    writeFileSync(`${process.argv[2]}/${name}`, text); console.log(sha(text) + '  ' + name);
  }
}
