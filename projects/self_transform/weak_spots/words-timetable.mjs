// Plans under conditions. Each check tests the conditions, not one solution.
import { fence, isObject, json, minutes } from './words-lib.mjs';

const kind = 'timetable', reply = x => fence(JSON.stringify(x, null, 1), 'json');
const pick = (x, list) => typeof x === 'string' ? list.find(y => y.toLowerCase() === x.trim().toLowerCase()) : undefined;
const count = (list, x) => list.filter(y => y === x).length, clock = m => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
const task = (name, level, ask, judge, good, bad) => ({
  name, kind, level, ask, check: async r => { const got = json(r); return got === undefined ? 'the reply is not JSON' : judge(got); },
  good: reply(good), bad: bad.map(([why, plan]) => ({ why, reply: reply(plan) })),
});
// The first broken condition of [broken?, sentence] pairs.
const first = pairs => pairs.find(p => p[0])?.[1] ?? null;

// ---- 1 ----
const stallTimes = ['10:00', '11:00', '12:00', '13:00', '14:00', '15:00'], stallPeople = ['Abel', 'Bela', 'Cleo', 'Dora', 'Emil', 'Fina'];
const stall = names => Object.fromEntries(stallTimes.map((t, i) => [t, names.split(' ')[i]]));
// ---- 2 ----
const slots = ['09:00', '10:00', '11:00', '13:00', '14:00'], talks = { Soil: ['Ngozi', 90], Seeds: ['Ngozi', 30], Water: ['Piet', 100], Compost: ['Piet', 25], Law: ['Ines', 70], Money: ['Ines', 20], Roofs: ['Hugo', 40], Kids: ['Hugo', 30], Bees: ['Marta', 35] };
const rooms = (hall, studio) => { const room = t => Object.fromEntries(t.split(' ').map((x, i) => [slots[i], x === '-' ? null : x])); return { Hall: room(hall), Studio: room(studio) }; };
// ---- 3 ----
const jobs = ['dishes', 'bins', 'bathroom'], flat = ['Mo', 'Nia', 'Olek'], weeks = (...w) => Object.fromEntries(w.map((x, i) => [i + 1, Object.fromEntries(x.split(' ').map((p, j) => [jobs[j], p]))]));
// ---- 4 ----
const halves = ['Mon morning', 'Mon afternoon', 'Tue morning', 'Tue afternoon'], exams = ['Algebra', 'Biology', 'Chemistry', 'Drawing', 'English', 'French', 'Geography'];
const sittings = (...h) => Object.fromEntries(h.map((x, i) => [halves[i], x.split(' ')]));
// ---- 5 ----
const bakes = { 'rye bread': 60, focaccia: 45, 'cheese tart': 45, rolls: 30, croissants: 30, sponge: 30 }, oven = (...o) => Object.keys(bakes).map((bake, i) => ({ bake, oven: o[i][0], start: clock(o[i][1]) }));
// ---- 6 ----
const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], ward = ['Ava', 'Ben', 'Chi', 'Dev', 'Eli'], rota = (d, n) => Object.fromEntries(days.map((x, i) => [x, { day: d.split(' ')[i], night: n.split(' ')[i] }]));
// ---- 7 ----
const clubs = ['Chess', 'Choir', 'Dance', 'Drama', 'Judo', 'Yarn'], places = (...p) => Object.fromEntries(clubs.map((c, i) => [c, { evening: p[i].split(' ')[0], room: p[i].split(' ')[1] }]));
// ---- 8 ----
const work = { lift: 180, boiler: 120, alarm: 60, door: 60, pump: 120, heater: 90, lamp: 30, gate: 120 }, crew = ['Ana', 'Bo', 'Cy'], tours = (...t) => Object.keys(work).map((job, i) => ({ job, who: t[i].split(' ')[0], start: t[i].split(' ')[1] }));

export const tasks = [task('timetable_market_stall', 'medium', `Six of us look after our stall at the Saturday market, one person at a time. There are six shifts of one hour each. The first begins at 10:00, the last at 15:00. Everybody takes exactly one shift.

- Abel can't be there before 12:00.
- Dora has to leave at 13:00 at the latest.
- Bela and Cleo share a car, so their shifts have to be directly one after the other. Which of them comes first doesn't matter.
- Emil's shift is later than Fina's.
- Fina doesn't want the first or the last shift.
- Cleo can't take the shift that begins at 14:00.

Please make a plan that fits all of this. If there are several, any one will do. Reply with JSON only, one key for each beginning of a shift and the name of the person as its value:

{"10:00": "...", "11:00": "...", "12:00": "...", "13:00": "...", "14:00": "...", "15:00": "..."}`,
p => {
  if (!isObject(p)) return 'the reply is not a JSON object';
  const names = stallTimes.map(t => pick(p[t], stallPeople)), hole = names.findIndex(x => !x); if (hole >= 0) return `the shift at ${stallTimes[hole]} has no person of the six`;
  const twice = names.find((x, i) => names.indexOf(x) !== i); if (twice) return `${twice} has two shifts`;
  const at = x => 10 + names.indexOf(x);
  return first([[at('Abel') < 12, 'Abel begins before 12:00'], [at('Dora') > 12, 'Dora has to stay after 13:00'], [Math.abs(at('Bela') - at('Cleo')) !== 1, 'the shifts of Bela and Cleo are not next to each other'], [at('Emil') < at('Fina'), 'Emil comes before Fina'], [at('Fina') === 10 || at('Fina') === 15, 'Fina has the first or the last shift'], [at('Cleo') === 14, 'Cleo has the shift at 14:00']]);
}, stall('Dora Cleo Bela Fina Abel Emil'), [
  ['Bela and Cleo are apart', stall('Cleo Dora Fina Abel Emil Bela')],
  ['Cleo works at 14:00', stall('Dora Fina Emil Abel Cleo Bela')],
  ['Dora would have to stay until 14:00', stall('Cleo Bela Abel Dora Fina Emil')],
  ['Emil before Fina', stall('Dora Emil Fina Cleo Bela Abel')],
]),
task('timetable_garden_congress', 'hard', `I'm planning the talks of a one-day garden congress. There are two rooms: the Hall with 120 seats and the Studio with 40. In each room a talk can begin at 09:00, 10:00, 11:00, 13:00 and 14:00, and each talk lasts 50 minutes. These are the nine talks, with speaker and expected guests:

Soil (Ngozi, 90), Seeds (Ngozi, 30), Water (Piet, 100), Compost (Piet, 25), Law (Ines, 70), Money (Ines, 20), Roofs (Hugo, 40), Kids (Hugo, 30), Bees (Marta, 35)

- Every talk takes place exactly once, and all expected guests of a talk have a seat.
- Soil opens the day at 09:00.
- Nobody gives two talks at the same time or in two neighbouring slots. 11:00 and 13:00 don't count as neighbours, because lunch is in between.
- The Studio stays empty at 11:00.
- Law comes earlier than Money.
- Marta only arrives at noon.
- Kids is in the Studio, but not at 14:00.
- Water and Roofs are not at the same time, because the same people want to hear both.

Any plan that fits all of this is fine. Reply with JSON only, in this form, with the name of the talk for each beginning and null where a room is empty:

{"Hall": {"09:00": "...", "10:00": "...", "11:00": "...", "13:00": "...", "14:00": "..."}, "Studio": {"09:00": "...", "10:00": "...", "11:00": null, "13:00": "...", "14:00": "..."}}`,
p => {
  if (!isObject(p) || !isObject(p.Hall) || !isObject(p.Studio)) return 'the reply is not an object with "Hall" and "Studio"';
  const at = {};
  for (const room of ['Hall', 'Studio']) for (const [i, s] of slots.entries()) {
    const x = p[room][s]; if (x === null || x === undefined || x === '') continue;
    const t = pick(x, Object.keys(talks)); if (!t) return `"${x}" is not one of the talks`; if (at[t]) return `${t} takes place twice`; at[t] = { room, i };
  }
  const gone = Object.keys(talks).find(t => !at[t]); if (gone) return `${gone} is missing`;
  const full = Object.keys(talks).find(t => talks[t][1] > 40 && at[t].room === 'Studio'); if (full) return `${full} has more guests than the Studio has seats`;
  for (const [a, b] of [['Soil', 'Seeds'], ['Water', 'Compost'], ['Law', 'Money'], ['Roofs', 'Kids']]) { const [x, y] = [at[a].i, at[b].i].sort(); if (x === y || (y === x + 1 && x !== 2)) return `${talks[a][0]} gives ${a} and ${b} at the same time or in neighbouring slots`; }
  return first([[at.Soil.i !== 0, 'Soil is not at 09:00'], [Object.values(at).some(x => x.room === 'Studio' && x.i === 2), 'the Studio is not empty at 11:00'], [at.Law.i >= at.Money.i, 'Law does not come before Money'], [at.Bees.i < 3, 'Bees is before noon'], [at.Kids.room !== 'Studio' || at.Kids.i === 4, 'Kids is not in the Studio, or is at 14:00'], [at.Water.i === at.Roofs.i, 'Water and Roofs are at the same time']]);
}, rooms('Soil Law Roofs Seeds Water', 'Kids Compost - Money Bees'), [
  ['Hugo speaks at 10:00 and at 11:00', rooms('Soil Law Roofs Seeds Water', 'Compost Kids - Money Bees')],
  ['Law needs the Hall', rooms('Soil Water Seeds Roofs Bees', 'Kids Law - Compost Money')],
  ['Water and Roofs at the same time', rooms('Soil Law Seeds Bees Water', 'Compost Kids - Money Roofs')],
  ['Bees in the morning', rooms('Soil Law Water Seeds Money', 'Bees Roofs - Kids Compost')],
  ['Law after Money', rooms('Soil Water Seeds Compost Law', 'Kids Money - Roofs Bees')],
]),
task('timetable_flat_chores', 'easy', `Mo, Nia and Olek share a flat and have three jobs every week: dishes, bins and bathroom. Please plan the next four weeks for them.

- In each week, each of the three does exactly one of the jobs, and all three jobs are done.
- Nobody does the same job in two weeks in a row.
- Over the four weeks, everybody does each of the three jobs at least once.
- Mo doesn't do the bathroom in week 1.
- Olek does the bins in week 2.

If several plans fit, any one is fine. Reply with JSON only, with the weeks "1" to "4" as keys, in this form:

{"1": {"dishes": "...", "bins": "...", "bathroom": "..."}, "2": {...}, "3": {...}, "4": {...}}`,
p => {
  if (!isObject(p)) return 'the reply is not a JSON object';
  const w = [1, 2, 3, 4].map(k => jobs.map(j => pick(p[k]?.[j], flat)));
  for (const [i, x] of w.entries()) if (new Set(x).size !== 3 || x.includes(undefined)) return `in week ${i + 1} the three jobs are not shared among the three people`;
  for (let i = 1; i < 4; i++) for (let j = 0; j < 3; j++) if (w[i][j] === w[i - 1][j]) return `${w[i][j]} does the ${jobs[j]} in week ${i} and in week ${i + 1}`;
  for (const who of flat) for (let j = 0; j < 3; j++) if (!w.some(x => x[j] === who)) return `${who} never does the ${jobs[j]}`;
  return first([[w[0][2] === 'Mo', 'Mo does the bathroom in week 1'], [w[1][1] !== 'Olek', 'Olek does not do the bins in week 2']]);
}, weeks('Nia Mo Olek', 'Mo Olek Nia', 'Olek Nia Mo', 'Mo Olek Nia'), [
  ['Mo never does the bathroom', weeks('Nia Mo Olek', 'Mo Olek Nia', 'Nia Mo Olek', 'Mo Olek Nia')],
  ['Nia has the bathroom two weeks in a row', weeks('Nia Mo Olek', 'Mo Olek Nia', 'Olek Mo Nia', 'Olek Nia Mo')],
  ['Olek has the bins in week 3 instead of week 2', weeks('Mo Olek Nia', 'Nia Mo Olek', 'Mo Olek Nia', 'Olek Nia Mo')],
]),
task('timetable_school_exams', 'medium', `Our school has to fit seven exams into two days: Algebra, Biology, Chemistry, Drawing, English, French and Geography. There are four sittings: Monday morning, Monday afternoon, Tuesday morning and Tuesday afternoon. Each exam is held once.

- We only have two rooms, so at most two exams take place in one sitting.
- Lior takes Algebra, Biology and English. Sana takes Algebra, Chemistry and French. Nobody can take two exams in the same sitting.
- Timo takes Drawing and Geography and must not have both on the same day.
- English is so long that it has to be in a morning.
- Biology can't be on Tuesday afternoon.
- The drawing room is only free on Monday.
- French comes in a later sitting than Chemistry.

Any plan that fits all of this will do. Reply with JSON only, in this form, with a list of exams for each sitting:

{"Mon morning": ["...", "..."], "Mon afternoon": [...], "Tue morning": [...], "Tue afternoon": [...]}`,
p => {
  if (!isObject(p)) return 'the reply is not a JSON object';
  const at = {};
  for (const [i, h] of halves.entries()) {
    const l = p[h]; if (!Array.isArray(l)) return `"${h}" is not a list`; if (l.length > 2) return `${h} has ${l.length} exams`;
    for (const x of l) { const e = pick(x, exams); if (!e) return `"${x}" is not one of the exams`; if (e in at) return `${e} is held twice`; at[e] = i; }
  }
  const gone = exams.find(e => !(e in at)); if (gone) return `${gone} is missing`;
  for (const [who, l] of [['Lior', ['Algebra', 'Biology', 'English']], ['Sana', ['Algebra', 'Chemistry', 'French']]]) if (new Set(l.map(e => at[e])).size < 3) return `${who} has two exams in the same sitting`;
  return first([[at.Drawing >> 1 === at.Geography >> 1, 'Timo has Drawing and Geography on the same day'], [at.English % 2 === 1, 'English is in an afternoon'], [at.Biology === 3, 'Biology is on Tuesday afternoon'], [at.Drawing > 1, 'Drawing is on Tuesday'], [at.French <= at.Chemistry, 'French does not come after Chemistry']]);
}, sittings('Chemistry Drawing', 'Biology', 'English French', 'Algebra Geography'), [
  ['three exams on Tuesday morning', sittings('Drawing', 'Biology Chemistry', 'English French Geography', 'Algebra')],
  ['Drawing and Geography both on Monday', sittings('Drawing English', 'Chemistry Geography', 'Biology French', 'Algebra')],
  ['Sana has Algebra and Chemistry together', sittings('Algebra Chemistry', 'Biology Drawing', 'English Geography', 'French')],
  ['French before Chemistry', sittings('Biology French', 'Algebra Drawing', 'Chemistry English', 'Geography')],
]),
task('timetable_bakery_ovens', 'medium', `My bakery has two ovens. One oven takes one bake at a time, and the next bake can go in at the very minute the last one comes out. Six bakes are planned for Friday, with these baking times:

rye bread 60 minutes, focaccia 45, cheese tart 45, rolls 30, croissants 30, sponge 30

- The ovens are hot from 05:00. Every bake begins on a full quarter of an hour, such as 05:00, 05:15 or 05:30.
- Everything has to be out of the oven by 07:30.
- Rye bread and focaccia only turn out well in oven 1.
- The rye dough isn't ready before 05:30.
- The rolls have to be out by 06:30.
- The croissants must come out at 06:15 or 06:30.
- Cheese tart and sponge must not go into the same oven on this day, because of the smell.
- I work alone, so two bakes can never begin at the same time.

Any plan that fits all of this is fine. Reply with JSON only: a list of six objects in any order, each in this form, with the oven as the number 1 or 2:

{"bake": "...", "oven": 1, "start": "HH:MM"}`,
p => {
  if (!Array.isArray(p) || p.length !== 6) return 'the reply is not a list of six bakes';
  const at = {};
  for (const x of p) {
    const b = pick(x?.bake, Object.keys(bakes)), s = minutes(x?.start), o = Number(x?.oven); if (!b) return `"${x?.bake}" is not one of the bakes`; if (at[b]) return `${b} is there twice`;
    if (o !== 1 && o !== 2) return `${b} is in oven "${x.oven}"`; if (!(s >= 300) || s % 15) return `${b} begins at "${x.start}"`; at[b] = { o, s, e: s + bakes[b] };
  }
  const all = Object.entries(at), late = all.find(([, x]) => x.e > 450); if (late) return `${late[0]} comes out after 07:30`;
  for (const [a, x] of all) for (const [b, y] of all) if (a < b) { if (x.s === y.s) return `${a} and ${b} begin at the same time`; if (x.o === y.o && x.s < y.e && y.s < x.e) return `${a} and ${b} are in oven ${x.o} at the same time`; }
  return first([[at['rye bread'].o !== 1 || at.focaccia.o !== 1, 'rye bread or focaccia is in oven 2'], [at['rye bread'].s < 330, 'the rye bread begins before 05:30'], [at.rolls.e > 390, 'the rolls come out after 06:30'], [at.croissants.e < 375 || at.croissants.e > 390, 'the croissants do not come out at 06:15 or 06:30'], [at['cheese tart'].o === at.sponge.o, 'cheese tart and sponge share an oven']]);
}, oven([1, 360], [1, 315], [2, 405], [2, 300], [2, 345], [1, 420]), [
  ['the rye bread goes in at 05:00', oven([1, 300], [1, 405], [1, 360], [2, 315], [2, 345], [2, 375])],
  ['rolls and focaccia both begin at 05:00', oven([1, 345], [1, 300], [2, 405], [2, 300], [2, 360], [1, 420])],
  ['cheese tart and sponge in one oven', oven([1, 345], [1, 405], [2, 300], [1, 315], [2, 360], [2, 420])],
  ['the rolls come out at 07:30', oven([1, 345], [1, 405], [1, 300], [2, 420], [2, 360], [2, 315])],
  ['focaccia goes in while the rye bread is still baking', oven([1, 360], [1, 405], [2, 405], [2, 300], [2, 345], [1, 315])],
]),
task('timetable_ward_rota', 'hard', `I need next week's rota for a small ward, Monday to Sunday. Every day has a day shift and a night shift, and each shift has exactly one nurse. The nurses are Ava, Ben, Chi, Dev and Eli.

- Nobody works the day shift and the night shift of the same day.
- After a night shift, nobody works the day shift of the following day.
- Everybody has two or three shifts in the week, and at most two of them are night shifts.
- Ben doesn't work any night shifts.
- Ava is away on Saturday and Sunday.
- Dev is away on Wednesday.
- Chi and Dev have the same number of night shifts.
- Whoever has the day shift on Saturday also has the day shift on Sunday.

The night from Sunday to Monday before this week doesn't matter. Several rotas are possible, and any of them will do. Reply with JSON only, with the days "Mon", "Tue", "Wed", "Thu", "Fri", "Sat" and "Sun" as keys, each in this form:

{"Mon": {"day": "...", "night": "..."}, "Tue": {"day": "...", "night": "..."}, ...}`,
p => {
  if (!isObject(p)) return 'the reply is not a JSON object';
  const w = days.map(d => [pick(p[d]?.day, ward), pick(p[d]?.night, ward)]), night = w.map(x => x[1]);
  for (const [i, x] of w.entries()) { if (!x[0] || !x[1]) return `${days[i]} has a shift without one of the five nurses`; if (x[0] === x[1]) return `${x[0]} works day and night on ${days[i]}`; if (i && x[0] === w[i - 1][1]) return `${x[0]} works the day shift on ${days[i]} after a night shift`; }
  for (const x of ward) { const n = count(w.flat(), x); if (n < 2 || n > 3) return `${x} has ${n} shifts`; if (count(night, x) > 2) return `${x} has ${count(night, x)} night shifts`; }
  return first([[night.includes('Ben'), 'Ben has a night shift'], [[...w[5], ...w[6]].includes('Ava'), 'Ava works on the weekend'], [w[2].includes('Dev'), 'Dev works on Wednesday'], [count(night, 'Chi') !== count(night, 'Dev'), 'Chi and Dev have different numbers of night shifts'], [w[5][0] !== w[6][0], 'the day shifts on Saturday and Sunday have different nurses']]);
}, rota('Dev Eli Chi Ava Eli Ben Ben', 'Ava Ava Eli Dev Chi Dev Chi'), [
  ['Eli works on Wednesday after the night shift on Tuesday', rota('Dev Chi Eli Ava Eli Ben Ben', 'Ava Eli Ava Dev Chi Dev Chi')],
  ['Dev works on Wednesday', rota('Dev Eli Chi Ben Ava Ben Ben', 'Ava Ava Dev Chi Eli Dev Chi')],
  ['Dev has one night shift more than Chi', rota('Ben Ava Chi Ben Ben Dev Dev', 'Dev Eli Ava Ava Chi Eli Chi')],
  ['different nurses on the days of the weekend', rota('Eli Chi Ava Ava Ben Ben Dev', 'Ava Dev Chi Dev Chi Eli Eli')],
  ['Ben has a night shift', rota('Chi Eli Ava Dev Ben Eli Eli', 'Ava Chi Ben Chi Dev Dev Ben')],
]),
task('timetable_club_rooms', 'easy', `Six clubs want to use our community house next week: Chess, Choir, Dance, Drama, Judo and Yarn. We have three rooms, the Attic, the Hall and the Cellar, and two evenings, Tuesday and Thursday. Each club gets one room on one evening, and no room has two clubs on the same evening.

- Dance and Judo need the big floor of the Hall.
- The judo teacher only has time on Thursday.
- Choir and Drama share some members, so they can't be on the same evening.
- Chess needs quiet and can't be on the same evening as Choir.
- Yarn can't use the Attic, the stairs are too steep.

Please find a plan that fits. If there are several, any one is fine. Reply with JSON only. Each club is a key, the evening is "Tue" or "Thu", and the room is "Attic", "Hall" or "Cellar":

{"Chess": {"evening": "...", "room": "..."}, "Choir": {...}, "Dance": {...}, "Drama": {...}, "Judo": {...}, "Yarn": {...}}`,
p => {
  if (!isObject(p)) return 'the reply is not a JSON object';
  const e = {}, r = {}; for (const c of clubs) { e[c] = pick(p[c]?.evening, ['Tue', 'Thu']); r[c] = pick(p[c]?.room, ['Attic', 'Hall', 'Cellar']); if (!e[c] || !r[c]) return `${c} has no valid evening and room`; }
  for (const a of clubs) for (const b of clubs) if (a < b && e[a] === e[b] && r[a] === r[b]) return `${a} and ${b} are both in the ${r[a]} on ${e[a]}`;
  return first([[r.Dance !== 'Hall' || r.Judo !== 'Hall', 'Dance or Judo is not in the Hall'], [e.Judo !== 'Thu', 'Judo is not on Thursday'], [e.Choir === e.Drama, 'Choir and Drama are on the same evening'], [e.Chess === e.Choir, 'Chess and Choir are on the same evening'], [r.Yarn === 'Attic', 'Yarn is in the Attic']]);
}, places('Thu Attic', 'Tue Attic', 'Tue Hall', 'Thu Cellar', 'Thu Hall', 'Tue Cellar'), [
  ['Yarn in the Attic', places('Thu Attic', 'Tue Cellar', 'Tue Hall', 'Thu Cellar', 'Thu Hall', 'Tue Attic')],
  ['Choir and Drama on the same evening', places('Thu Attic', 'Tue Attic', 'Tue Hall', 'Tue Cellar', 'Thu Hall', 'Thu Cellar')],
  ['Dance and Judo both on Thursday in the Hall', places('Tue Attic', 'Thu Attic', 'Thu Hall', 'Tue Cellar', 'Thu Hall', 'Thu Cellar')],
]),
task('timetable_repair_tours', 'medium', `Our repair firm has eight jobs for tomorrow and three technicians, Ana, Bo and Cy. The jobs and how long they take:

lift 3 hours, boiler 2 hours, alarm 1 hour, door 1 hour, pump 2 hours, heater 1.5 hours, lamp 0.5 hours, gate 2 hours

- The working day runs from 08:00 to 14:30. Ana can only begin at 09:00, and Bo has to be finished by 13:00.
- Every job is done by one person in one go and begins on the full or the half hour.
- Between two jobs of the same person there is always a gap of at least 30 minutes.
- Lift, alarm and lamp are electrical work, which Bo isn't allowed to do.
- Boiler and heater are gas work, which Ana isn't allowed to do.
- The boiler has to be begun by 09:00.
- The alarm can't begin before 13:00.
- The door can only begin when the lift is finished.
- Pump and gate are done by the same person.
- Everybody gets at least two jobs.

Any plan that fits all of this is fine. Reply with JSON only: a list of eight objects in any order, each in this form:

{"job": "...", "who": "...", "start": "HH:MM"}`,
p => {
  if (!Array.isArray(p) || p.length !== 8) return 'the reply is not a list of eight jobs';
  const at = {};
  for (const x of p) {
    const j = pick(x?.job, Object.keys(work)), who = pick(x?.who, crew), s = minutes(x?.start); if (!j) return `"${x?.job}" is not one of the jobs`; if (at[j]) return `${j} is there twice`;
    if (!who) return `${j} is given to "${x.who}"`; if (!(s >= 480) || s % 30) return `${j} begins at "${x.start}"`; at[j] = { who, s, e: s + work[j] };
  }
  const all = Object.entries(at), by = w => all.filter(([, x]) => x.who === w), late = all.find(([, x]) => x.e > 870); if (late) return `${late[0]} ends after 14:30`;
  for (const [a, x] of all) for (const [b, y] of all) if (a < b && x.who === y.who && x.s < y.e + 30 && y.s < x.e + 30) return `${x.who} has less than 30 minutes between ${a} and ${b}`;
  const few = crew.find(w => by(w).length < 2);
  return first([[by('Ana').some(([, x]) => x.s < 540), 'Ana begins before 09:00'], [by('Bo').some(([, x]) => x.e > 780), 'Bo is not finished by 13:00'], [['lift', 'alarm', 'lamp'].some(j => at[j].who === 'Bo'), 'Bo does electrical work'], [['boiler', 'heater'].some(j => at[j].who === 'Ana'), 'Ana does gas work'], [at.boiler.s > 540, 'the boiler begins after 09:00'], [at.alarm.s < 780, 'the alarm begins before 13:00'], [at.door.s < at.lift.e, 'the door begins before the lift is finished'], [at.pump.who !== at.gate.who, 'pump and gate are done by two people'], [few, `${few} has fewer than two jobs`]]);
}, tours('Cy 08:00', 'Bo 08:00', 'Cy 13:00', 'Cy 11:30', 'Ana 12:30', 'Bo 10:30', 'Ana 11:30', 'Ana 09:00'), [
  ['Cy goes from the lift to the door without a gap', tours('Cy 08:00', 'Bo 08:00', 'Cy 13:00', 'Cy 11:00', 'Ana 12:30', 'Bo 10:30', 'Ana 11:30', 'Ana 09:00')],
  ['Ana begins at 08:00', tours('Cy 08:00', 'Bo 08:00', 'Cy 13:00', 'Cy 11:30', 'Ana 11:30', 'Bo 10:30', 'Ana 10:30', 'Ana 08:00')],
  ['the lamp ends at 15:00', tours('Cy 08:00', 'Bo 08:00', 'Cy 13:00', 'Cy 11:30', 'Ana 11:30', 'Bo 10:30', 'Ana 14:30', 'Ana 09:00')],
  ['Bo does the pump and Cy the gate', tours('Ana 09:00', 'Bo 08:00', 'Ana 13:00', 'Cy 12:30', 'Bo 10:30', 'Cy 10:30', 'Cy 14:00', 'Cy 08:00')],
  ['the alarm begins at 11:30', tours('Cy 08:00', 'Bo 08:00', 'Cy 11:30', 'Cy 13:00', 'Ana 12:30', 'Bo 10:30', 'Ana 11:30', 'Ana 09:00')],
])];
