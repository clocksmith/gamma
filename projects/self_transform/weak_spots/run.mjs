// usage: node run.mjs --check TASKS.mjs...          every good reply must pass and every bad one must fail
//        node run.mjs MARKS.json ANSWERS.jsonl TASKS.mjs...
import { readFileSync, writeFileSync } from 'fs';
import { pathToFileURL } from 'url';

const load = async files => { const all = (await Promise.all(files.map(f => import(pathToFileURL(f))))).flatMap(m => m.tasks); if (new Set(all.map(t => t.name)).size !== all.length) throw Error('two tasks with one name'); return all; };
const once = async (task, reply) => { try { return await task.check(reply); } catch (e) { return 'the check itself failed: ' + e.message; } };
// Requests ask for one code block. If there are several, such as a program and then an example of its use, the last counts, and then the first. No other block does.
const judge = async (task, reply) => {
  const said = await once(task, reply), blocks = [...(reply + '\n').matchAll(/^[ \t]*```[^\n`]*\n[\s\S]*?^[ \t]*```[ \t]*$/gm)].map(m => m[0]);
  return said !== null && blocks.length > 1 && await once(task, blocks[0]) === null ? null : said;
};
const [first, ...rest] = process.argv.slice(2);
if (first === '--check') {
  let faults = 0;
  for (const t of await load(rest)) {
    const say = x => { faults++; console.log(`${t.kind} ${t.name}: ${x}`); };
    if (!/^[a-z0-9_]+$/.test(t.name) || !t.kind || t.ask.includes('<|') || (t.bad ?? []).length < 3) say('its fields');
    const good = await judge(t, t.good); if (good !== null) say('the good reply fails: ' + good);
    if (await judge(t, t.good) !== good) say('two checks of one reply differ');
    for (const b of t.bad) { const said = await judge(t, b.reply); if (said === null) say('a bad reply passes: ' + b.why); else if (typeof said !== 'string' || said.startsWith('the check itself')) say('a check broke on a bad reply: ' + said); }
    if (await judge(t, t.good + '\n\nFor example:\n\n```\nsomething else\n```') !== null && /^[ \t]*```/m.test(t.good)) say('a good reply with a second block fails');
    if (!['easy', 'medium', 'hard'].includes(t.level ?? 'easy')) say('its level');
    if (await judge(t, '') === null || await judge(t, 'I am not sure.') === null) say('an empty reply passes');
  }
  console.log(faults ? faults + ' faults' : 'all good replies pass and all bad ones fail'); process.exitCode = faults ? 1 : 0;
} else {
  const tasks = new Map((await load(rest.slice(1))).map(t => [t.name, t])), marks = {};
  for (const r of readFileSync(rest[0], 'utf8').trim().split('\n').map(x => JSON.parse(x))) { const said = await judge(tasks.get(r.id), r.answer); marks[r.id] = { kind: tasks.get(r.id).kind, right: said === null, said, cut: !r.ended || r.think.started && !r.think.closed }; }
  writeFileSync(first, JSON.stringify(marks, null, 1));
  const kinds = {}; for (const m of Object.values(marks)) { const k = kinds[m.kind] ??= { right: 0, of: 0, wrong_and_cut: 0 }; k.of++; k.right += m.right; k.wrong_and_cut += !m.right && m.cut; } console.table(kinds);
}
