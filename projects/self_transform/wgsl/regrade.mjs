// After grading: correct two defects the grades exposed. Exploratory; the frozen verdict uses grade.mjs unchanged.
// pack_rgba: exact .5 ties may round either way. rotate_left: the broken code declared s as i32, so both types are accepted.
import { readFileSync, writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { execFileSync } from 'child_process';
const rows = readFileSync(process.argv[2], 'utf8').trim().split('\n').map(JSON.parse);
const source = readFileSync(new URL('./tasks.mjs', import.meta.url), 'utf8');
const answer = rows.find(r => r.id === 'rotate_left').answer;
let fixed = source.replace("[.1, .2, .4, .8]", "[.12, .2, .4, .8]").replace("[.25, .6, .9, .35], [-1, 2, .3, .7]", "[.25, .6, .91, .35], [-1, 2, .31, .71]");
if (/s\s*:\s*i32/.test(answer)) fixed = fixed.replace(/(name: 'rotate_left'[\s\S]*?params: \['u32', )'u32'/, "$1'i32'").replace('[0, 1, 4, 31, 32, 33, 64, 0xffffffff]', '[0, 1, 4, 31, 32, 33, 64]');
const dir = process.env.REGRADE_DIR ?? tmpdir();
writeFileSync(dir + '/tasks.mjs', fixed);
writeFileSync(dir + '/grade.mjs', readFileSync(new URL('./grade.mjs', import.meta.url)));
const out = execFileSync('node', [dir + '/grade.mjs', process.argv[2]], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim().split('\n').map(JSON.parse);
console.log(JSON.stringify({ solved: out.filter(r => r.solved).length, missed: out.filter(r => !r.solved).map(r => r.id) }));
