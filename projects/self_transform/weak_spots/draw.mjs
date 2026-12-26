// usage: node draw.mjs 1|2 QUESTIONS.jsonl [KIND...]     the first or the second four tasks of each kind, or of the kinds named, one of each kind in turn
import { writeFileSync } from 'fs';
import { tasks } from './all.mjs';

const [half, out, ...only] = process.argv.slice(2), kinds = [...new Set(tasks.map(t => t.kind))].filter(k => !only.length || only.includes(k)), of = k => tasks.filter(t => t.kind === k).slice(half === '1' ? 0 : 4, half === '1' ? 4 : 8);
if (!['1', '2'].includes(half) || only.some(k => !kinds.includes(k)) || kinds.some(k => of(k).length !== 4)) throw Error('usage');
const rows = [0, 1, 2, 3].flatMap(i => kinds.map(k => of(k)[i]));
writeFileSync(out, rows.map(t => JSON.stringify({ id: t.name, spec: t.ask, code: '', shown: [{}, {}, {}] }) + '\n').join('')); // the worker expects three solved tasks and doesn't use them here
