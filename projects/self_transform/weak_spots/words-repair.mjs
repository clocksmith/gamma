// JavaScript functions with a real bug and the report of a user. The corrected function runs in the box on hidden inputs.
import { fence, runs } from './words-lib.mjs';

const kind = 'repair', js = s => fence(s.trim(), 'js');
const swap = (source, pairs) => pairs.reduce((t, [a, b]) => { if (t.split(a).length !== 2) throw Error(`"${a}" does not stand there exactly once`); return t.replace(a, () => b); }, source);
const task = (name, level, { before, source, after, fix, bad, check }) => ({
  name, kind, level, ask: `${before}\n\n${js(source)}\n\n${after}\n\nThe code runs in Node.js 22 without any packages. Please correct the function. Reply with the whole corrected function in one code block, with the same name and the same parameters.`,
  check, good: js(swap(source, fix)), bad: bad.map(([why, pairs]) => ({ why, reply: js(typeof pairs === 'string' ? pairs : swap(source, pairs)) })),
});

const blocks = String.raw`
function busyBlocks(bookings) {
  const toMinutes = time => {
    const [hours, minutes] = time.split(':').map(Number);
    return hours * 60 + minutes;
  };
  const sorted = [...bookings].sort((a, b) => a.from.localeCompare(b.from));
  const blocks = [];
  for (const booking of sorted) {
    const last = blocks[blocks.length - 1];
    if (last && toMinutes(booking.from) <= toMinutes(last.to)) {
      last.to = booking.to;
      if (!last.teams.includes(booking.team)) {
        last.teams.push(booking.team);
      }
    } else {
      blocks.push({ from: booking.from, to: booking.to, teams: [booking.team] });
    }
  }
  return blocks;
}`;
const b = (from, to, team) => ({ from, to, team }), block = (from, to, ...teams) => ({ from, to, teams });
const byMinutes = ['a.from.localeCompare(b.from)', 'toMinutes(a.from) - toMinutes(b.from)'], latest = ['last.to = booking.to;', 'if (toMinutes(booking.to) > toMinutes(last.to)) {\n        last.to = booking.to;\n      }'];

const pool = String.raw`
async function runJobs(jobs, limit) {
  const results = [];
  const running = new Set();
  for (const job of jobs) {
    const entry = job()
      .then(value => ({ ok: true, value }))
      .catch(error => ({ ok: false, message: error.message }))
      .then(result => {
        results.push(result);
        running.delete(entry);
      });
    running.add(entry);
    if (running.size > limit) {
      await Promise.race(running);
    }
  }
  await Promise.all(running);
  return results;
}`;
// The jobs end by a clock of our own, one after the other, so that no run depends on the speed of the machine.
const poolCall = `async (f, [list, limit]) => {
  let now = 0, open = 0, most = 0, alive = true; const waiting = [], events = [];
  const jobs = list.map((x, i) => () => { open++; most = Math.max(most, open); events.push('start ' + (i + 1)); return new Promise((yes, no) => waiting.push({ at: now + x.ms, i, go() { open--; events.push('end ' + (i + 1)); if ('fail' in x) no(new Error(x.fail)); else yes(x.value); } })); });
  const clock = (async () => { while (alive) { await new Promise(r => setTimeout(r, 8)); waiting.sort((a, b) => a.at - b.at || a.i - b.i); const w = waiting.shift(); if (w) { now = w.at; w.go(); } } })();
  try { return { results: await f(jobs, limit), most_at_once: most, events: events.join(', ') }; } finally { alive = false; await clock; }
}`;
const inOrder = ['for (const job of jobs) {\n    const entry = job()', 'for (const [index, job] of jobs.entries()) {\n    const entry = job()'], byIndex = ['results.push(result);', 'results[index] = result;'], atLimit = ['running.size > limit', 'running.size >= limit'];
const yes = value => ({ ok: true, value }), no = message => ({ ok: false, message });

const shorten = String.raw`
function shorten(text, max) {
  const clean = text.trim().replace(/\s+/g, ' ');
  if (clean.length < max) {
    return clean;
  }
  let result = '';
  for (const word of clean.split(' ')) {
    const next = result === '' ? word : result + ' ' + word;
    if (next.length + 1 > max) {
      break;
    }
    result = next;
  }
  if (result === '') {
    return clean.slice(0, max - 1) + '…';
  }
  return result + '…';
}`;

const bill = String.raw`
function splitBill(totalCents, guests) {
  const allParts = guests.reduce((sum, guest) => sum + guest.parts, 0);
  if (allParts === 0) {
    return [];
  }
  const shares = guests.map(guest => {
    const exact = (totalCents * guest.parts) / allParts;
    const cents = Math.floor(exact);
    return { name: guest.name, cents, rest: exact - cents };
  });
  let open = totalCents;
  for (const share of shares) {
    open -= share.cents;
  }
  shares.sort((a, b) => b.rest - a.rest);
  for (let i = 0; i < open; i++) {
    shares[i].cents += 1;
    open -= 1;
  }
  return shares.map(({ name, cents }) => ({ name, cents }));
}`;
const guests = (...parts) => parts.map((p, i) => ({ name: ['Ada', 'Ben', 'Cem', 'Dee', 'Eva'][i], parts: p })), shares = (...cents) => cents.map((c, i) => ({ name: ['Ada', 'Ben', 'Cem', 'Dee', 'Eva'][i], cents: c }));
const copy = ['shares.sort((a, b) => b.rest - a.rest);', 'const byRest = [...shares].sort((a, b) => b.rest - a.rest);'], give = ['shares[i].cents += 1;\n    open -= 1;', 'byRest[i].cents += 1;'];

const hours = String.raw`
function weekHours(shifts) {
  const weeks = new Map();
  const toMinutes = time => {
    const [hours, minutes] = time.split(':').map(Number);
    return hours * 60 + minutes;
  };
  for (const shift of shifts) {
    const day = new Date(shift.date + 'T00:00:00Z');
    const monday = new Date(day);
    monday.setUTCDate(day.getUTCDate() - day.getUTCDay() + 1);
    const key = monday.toISOString().slice(0, 10);
    const length = toMinutes(shift.to) - toMinutes(shift.from);
    weeks.set(key, (weeks.get(key) || 0) + length);
  }
  return [...weeks.keys()].sort().map(key => ({ monday: key, hours: weeks.get(key) / 60 }));
}`;
const shift = (date, from, to) => ({ date, from, to }), week = (monday, h) => ({ monday, hours: h });
const sunday = ['day.getUTCDay() + 1', '(day.getUTCDay() + 6) % 7'], night = ['const length = toMinutes(shift.to) - toMinutes(shift.from);', 'let length = toMinutes(shift.to) - toMinutes(shift.from);\n    if (length < 0) {\n      length += 24 * 60;\n    }'];

const editor = String.raw`
function replay(events, limit) {
  let text = '';
  const undoSteps = [];
  const redoSteps = [];
  const exchange = (at, oldPart, newPart) => {
    text = text.slice(0, at) + newPart + text.slice(at + oldPart.length);
  };
  for (const event of events) {
    if (event.type === 'edit') {
      const removed = text.slice(event.at, event.at + event.remove);
      const step = { at: event.at, removed, inserted: event.insert };
      exchange(step.at, step.removed, step.inserted);
      undoSteps.push(step);
      if (undoSteps.length > limit) {
        undoSteps.pop();
      }
    } else if (event.type === 'undo' && undoSteps.length > 0) {
      const step = undoSteps.pop();
      exchange(step.at, step.inserted, step.removed);
      redoSteps.push(step);
    } else if (event.type === 'redo' && redoSteps.length > 0) {
      const step = redoSteps.pop();
      exchange(step.at, step.removed, step.inserted);
      undoSteps.push(step);
    }
  }
  return text;
}`;
const edit = (at, insert, remove = 0) => ({ type: 'edit', at, remove, insert }), undo = { type: 'undo' }, redo = { type: 'redo' }, four = [edit(0, 'one '), edit(4, 'two '), edit(8, 'three '), edit(14, 'four ')];
const oldest = ['        undoSteps.pop();\n', '        undoSteps.shift();\n'], forget = ['      undoSteps.push(step);\n      if (', '      undoSteps.push(step);\n      redoSteps.length = 0;\n      if ('];

const pages = String.raw`
function pageLinks(total, perPage, current) {
  const last = Math.floor(total / perPage);
  if (last < 2) {
    return [];
  }
  const shown = new Set([1, last]);
  for (let page = current - 1; page <= current + 1; page++) {
    if (page > 1 && page < last) {
      shown.add(page);
    }
  }
  const links = [];
  let before = 0;
  for (const page of [...shown].sort((a, b) => a - b)) {
    if (page - before > 1) {
      links.push('...');
    }
    links.push(page);
    before = page;
  }
  return links;
}`;

const hits = String.raw`
function markHits(text, query) {
  const terms = query
    .split(' ')
    .filter(term => term !== '');
  if (terms.length === 0) {
    return text;
  }
  const pattern = new RegExp(terms.join('|'), 'gi');
  let result = '';
  let position = 0;
  for (const match of text.matchAll(pattern)) {
    result += text.slice(position, match.index);
    result += '[' + match[0] + ']';
    position = match.index + match[0].length;
  }
  return result + text.slice(position);
}`;
const longest = [".filter(term => term !== '');", ".filter(term => term !== '')\n    .sort((a, b) => b.length - a.length);"], escaped = ["terms.join('|')", String.raw`terms.map(term => term.replace(/[.*+?^$()|[\]{}\\]/g, '\\$&')).join('|')`];

export const tasks = [task('repair_room_overview', 'medium', {
  before: `This function turns the bookings of our meeting room for one day into the busy blocks that we show on the door:`, source: blocks,
  after: `A booking looks like {from: '9:00', to: '10:30', team: 'Red'}. Times are on the 24-hour clock and have no zero in front before 10:00.

What it should do: bookings that overlap, or where one begins at the very minute another ends, become one block. A block goes from the earliest beginning to the latest end of its bookings. It lists each team once, in the order in which their bookings begin, and bookings with the same beginning keep the order of the list. The blocks come in the order of time. The list that is passed in stays as it is. No bookings give an empty list.

A colleague reports: "On Monday, Red had the room from 9:00 to 12:00 and Blue sat in with them from 10:00 to 10:30. The door said busy from 10:00 to 12:00, with Blue first. I expected 9:00 to 12:00 with Red and then Blue. On Tuesday, Red had it from 13:00 to 17:00 and Blue from 14:00 to 15:00. The door said busy from 13:00 to 15:00, so somebody walked in on Red at four."`,
  fix: [byMinutes, latest],
  check: runs('busyBlocks', [
    [[[b('9:00', '12:00', 'Red'), b('10:00', '10:30', 'Blue')]], [block('9:00', '12:00', 'Red', 'Blue')]],
    [[[b('13:00', '17:00', 'Red'), b('14:00', '15:00', 'Blue')]], [block('13:00', '17:00', 'Red', 'Blue')]],
    [[[]], []],
    [[[b('9:00', '10:00', 'Red'), b('9:15', '9:45', 'Blue')]], [block('9:00', '10:00', 'Red', 'Blue')]],
    [[[b('8:15', '9:00', 'Red')]], [block('8:15', '9:00', 'Red')]],
    [[[b('10:00', '11:00', 'Blue'), b('9:00', '10:00', 'Red')]], [block('9:00', '11:00', 'Red', 'Blue')]],
    [[[b('14:00', '15:00', 'Blue'), b('11:00', '12:30', 'Red'), b('12:31', '13:00', 'Red')]], [block('11:00', '12:30', 'Red'), block('12:31', '13:00', 'Red'), block('14:00', '15:00', 'Blue')]],
    [[[b('9:30', '10:00', 'Green'), b('9:30', '11:00', 'Red'), b('10:15', '10:45', 'Green'), b('11:00', '11:30', 'Blue')]], [block('9:30', '11:30', 'Green', 'Red', 'Blue')]],
    [[[b('8:00', '18:00', 'Red'), b('9:00', '10:00', 'Blue'), b('17:00', '17:30', 'Green'), b('19:00', '20:00', 'Blue')]], [block('8:00', '18:00', 'Red', 'Blue', 'Green'), block('19:00', '20:00', 'Blue')]],
  ], `(f, input) => { const before = JSON.stringify(input), out = f(...input); return JSON.stringify(input) === before ? out : 'the list that was passed in is changed'; }`),
  bad: [
    ['only the end of the block is repaired', [latest]],
    ['only the order of the bookings is repaired', [byMinutes]],
    ['compares the ends as text', [byMinutes, ['last.to = booking.to;', 'if (booking.to > last.to) {\n        last.to = booking.to;\n      }']]],
    ['bookings that only touch are no longer joined', [byMinutes, latest, ['toMinutes(booking.from) <= toMinutes(last.to)', 'toMinutes(booking.from) < toMinutes(last.to)']]],
  ],
}),
task('repair_job_limit', 'hard', {
  before: `We use this function to run many downloads without opening too many connections at once:`, source: pool,
  after: `"jobs" is a list of functions. Each of them starts one job when it is called, and returns a promise. "limit" is a whole number from 1 up, and it can be larger than the number of jobs.

What it should do:

- It starts the jobs in the order of the list. There are never more than "limit" jobs running at the same time.
- As long as jobs are left, the next one starts as soon as a running one has ended, without waiting for the others.
- The promise it returns gives a list with one result for each job, in the order of the jobs: {ok: true, value} with the value of the job, or {ok: false, message} with the message of the error if the job failed. Jobs always fail with an Error.
- A failed job doesn't stop the others.
- An empty list of jobs gives an empty list.

A colleague writes: "I load five pages with a limit of 2. In the log of the server I can see three requests open at the same time, and our partner has already complained about that. Also, the pages come back jumbled. I wanted to put the result of the first job into the first box on the screen, but there I get whichever page was the fastest."`,
  fix: [inOrder, byIndex, atLimit],
  check: runs('runJobs', [
    [[[{ ms: 50, value: 'a' }, { ms: 10, value: 'b' }, { ms: 30, value: 'c' }, { ms: 5, value: 'd' }, { ms: 20, value: 'e' }], 2], { results: ['a', 'b', 'c', 'd', 'e'].map(yes), most_at_once: 2, events: 'start 1, start 2, end 2, start 3, end 3, start 4, end 4, start 5, end 1, end 5' }],
    [[[{ ms: 30, value: 1 }, { ms: 10, value: 2 }, { ms: 20, value: 3 }], 1], { results: [1, 2, 3].map(yes), most_at_once: 1, events: 'start 1, end 1, start 2, end 2, start 3, end 3' }],
    [[[{ ms: 30, value: 1 }, { ms: 10, value: 2 }], 5], { results: [1, 2].map(yes), most_at_once: 2, events: 'start 1, start 2, end 2, end 1' }],
    [[[{ ms: 40, value: 'x' }, { ms: 10, fail: 'no route' }, { ms: 10, value: 'y' }, { ms: 60, fail: 'too late' }], 3], { results: [yes('x'), no('no route'), yes('y'), no('too late')], most_at_once: 3, events: 'start 1, start 2, start 3, end 2, start 4, end 3, end 1, end 4' }],
    [[[], 3], { results: [], most_at_once: 0, events: '' }],
    [[[{ ms: 10, value: 0 }], 1], { results: [yes(0)], most_at_once: 1, events: 'start 1, end 1' }],
  ], poolCall),
  bad: [
    ['only the order of the results is repaired', [inOrder, byIndex]],
    ['only the limit is repaired', [atLimit]],
    ['waits for a whole group before it starts the next one', 'async function runJobs(jobs, limit) {\n  const results = [];\n  for (let i = 0; i < jobs.length; i += limit) {\n    const group = jobs.slice(i, i + limit).map(job => job()\n      .then(value => ({ ok: true, value }))\n      .catch(error => ({ ok: false, message: error.message })));\n    results.push(...await Promise.all(group));\n  }\n  return results;\n}'],
    ['a failed job stops everything', 'async function runJobs(jobs, limit) {\n  const results = new Array(jobs.length);\n  let next = 0;\n  async function worker() {\n    while (next < jobs.length) {\n      const index = next++;\n      results[index] = { ok: true, value: await jobs[index]() };\n    }\n  }\n  await Promise.all(Array.from({ length: Math.min(limit, jobs.length) }, worker));\n  return results;\n}'],
  ],
}),
task('repair_shorten_title', 'easy', {
  before: `This function shortens the titles of our recipes so that they fit on a card:`, source: shorten,
  after: `"text" is the title, "max" the largest number of characters that fit, a whole number from 2 up.

What it should do:

- White space at both ends is removed, and several white spaces in a row become one space.
- If the title now has at most "max" characters, it comes back whole.
- If it is longer, the result is as many whole words from its beginning as fit, with the sign … directly after the last of them. The … counts as one character, and the result with it has at most "max" characters.
- If not even the first word fits together with the …, the word is cut so that the result has exactly "max" characters with the … at its end.

Our cook writes: "There is room for 20 characters on the card. 'Tomato soup with rye' has exactly 20, I counted them twice. But the card says 'Tomato soup with…'. Shorter titles are fine, and longer ones are cut the way I want."`,
  fix: [['clean.length < max', 'clean.length <= max']],
  check: runs('shorten', [
    [['Tomato soup with rye', 20], 'Tomato soup with rye'], [['Pea soup', 20], 'Pea soup'], [['Tomato soup with rye bread', 20], 'Tomato soup with…'], [['Fresh bread and butter', 12], 'Fresh bread…'], [['Fresh bread and butter', 11], 'Fresh…'],
    [['Extraordinary cake', 8], 'Extraor…'], [['Goulash', 7], 'Goulash'], [['Goulash', 6], 'Goula…'], [['  Baked   apples ', 12], 'Baked apples'], [['  Baked   apples ', 11], 'Baked…'], [['', 5], ''], [['   ', 2], ''], [['Tea', 2], 'T…'],
  ]),
  bad: [
    ['the result can be longer than allowed', [['clean.length < max', 'clean.length <= max'], ['next.length + 1 > max', 'next.length > max']]],
    ['lets titles through that are one character too long', [['clean.length < max', 'clean.length <= max + 1']]],
    ['measures the title before it is cleaned', [['clean.length < max', 'text.length <= max']]],
  ],
}),
task('repair_split_bill', 'medium', {
  before: `Our app splits the bill in a restaurant. A guest who pays for two has two parts. All amounts are in whole cents.`, source: bill,
  after: `"guests" is a list like [{name: 'Ada', parts: 1}, {name: 'Ben', parts: 2}]. Parts are whole numbers from 0 up.

What it should do:

- Everybody first gets their exact share, rounded down to whole cents.
- The cents that are left over go to the guests whose shares lost the largest fraction in the rounding, one cent each. If two fractions are the same, the guest who is earlier in the list comes first.
- The result has one entry {name, cents} for each guest, in the order of the list. All the cents together are always the whole bill.
- If nobody has any parts, the result is an empty list.

A user writes: "Dinner was 50.00 euros. I typed in Ada with one part, then Ben, Cem and Dee with two parts each. The app now lists Ben with 14.29, Cem with 14.28, Dee with 14.28 and Ada with 7.14. First, that makes 49.99, so I had to add a cent myself. Second, why is Ada at the bottom? I typed her in first, and the list should stay as I made it."`,
  fix: [copy, give],
  check: runs('splitBill', [
    [[5000, guests(1, 2, 2, 2)], shares(714, 1429, 1429, 1428)], [[10001, guests(1, 1, 1)], shares(3334, 3334, 3333)], [[1000, guests(3, 1)], shares(750, 250)], [[100, guests(1, 2)], shares(33, 67)], [[999, guests(2, 3, 5)], shares(200, 300, 499)],
    [[1003, guests(4, 4, 4, 1, 1)], shares(287, 286, 286, 72, 72)], [[500, guests(1, 0, 2)], shares(167, 0, 333)], [[0, guests(1, 1)], shares(0, 0)], [[250, guests(0, 0)], []], [[250, []], []], [[777, guests(1)], shares(777)],
  ]),
  bad: [
    ['only the missing cent is repaired', [['    open -= 1;\n', '']]],
    ['only the order is repaired', [copy, ['shares[i].cents += 1;', 'byRest[i].cents += 1;']]],
    ['all the cents left over go to the first guest', [['shares.sort((a, b) => b.rest - a.rest);\n  for (let i = 0; i < open; i++) {\n    shares[i].cents += 1;\n    open -= 1;\n  }', 'shares[0].cents += open;']]],
    ['the cents go round from the top of the list', [['  shares.sort((a, b) => b.rest - a.rest);\n', ''], ['    open -= 1;\n', '']]],
  ],
}),
task('repair_week_hours', 'medium', {
  before: `This function adds up the working hours of one person for each week:`, source: hours,
  after: `A shift looks like {date: '2027-05-08', from: '9:00', to: '17:00'}, with times on the 24-hour clock.

What it should do:

- A week goes from Monday to Sunday. The result has one entry {monday, hours} for each week with at least one shift: the date of its Monday as YYYY-MM-DD and the sum of the hours as a number, such as 7.5. The earliest week comes first.
- "date" is the day on which the shift begins. If "to" is earlier than "from", the shift ends on the following day. All its hours count for the week in which it begins. "from" and "to" are never the same.
- No shifts give an empty list.

A nurse writes: "I worked on Saturday 8 May 2027 from 9:00 to 17:00 and on Sunday 9 May from 10:00 to 16:00. That should be 14 hours in the week of 3 May. The sheet gives me 8 hours for that week and 6 hours for the week of 10 May. In June it got even stranger: my only shift in the week of 7 June was the night from Wednesday to Thursday, 22:00 to 6:00, and the sheet says -16 hours. The other weeks look right."`,
  fix: [sunday, night],
  check: runs('weekHours', [
    [[[shift('2027-05-08', '9:00', '17:00'), shift('2027-05-09', '10:00', '16:00')]], [week('2027-05-03', 14)]], [[[shift('2027-06-09', '22:00', '6:00')]], [week('2027-06-07', 8)]],
    [[[shift('2027-05-12', '8:00', '15:30'), shift('2027-05-03', '8:00', '12:00'), shift('2027-05-10', '13:00', '15:15')]], [week('2027-05-03', 4), week('2027-05-10', 9.75)]], [[[]], []],
    [[[shift('2027-05-09', '21:30', '5:00'), shift('2027-05-10', '21:00', '0:00')]], [week('2027-05-03', 7.5), week('2027-05-10', 3)]], [[[shift('2028-01-02', '10:00', '14:00'), shift('2027-12-31', '10:00', '11:00')]], [week('2027-12-27', 5)]],
    [[[shift('2028-03-01', '7:00', '8:00')]], [week('2028-02-28', 1)]], [[[shift('2027-08-01', '0:00', '0:30')]], [week('2027-07-26', 0.5)]],
  ]),
  bad: [
    ['only the Sunday is repaired', [sunday]],
    ['only the night shift is repaired', [night]],
    ['turns -16 hours into 16', [sunday, ['toMinutes(shift.to) - toMinutes(shift.from)', 'Math.abs(toMinutes(shift.to) - toMinutes(shift.from))']]],
    ['every day is counted for the week before', [['day.getUTCDay() + 1', 'day.getUTCDay() - 6'], night]],
  ],
}),
task('repair_editor_history', 'hard', {
  before: `Our small text editor writes down everything that happens in it. This function plays the events back and returns the text at the end:`, source: editor,
  after: `The events are {type: 'edit', at, remove, insert}, {type: 'undo'} and {type: 'redo'}. An edit takes away "remove" characters from the position "at" on (0 is the beginning) and puts the text "insert" there. "at" and "remove" always fit the text.

What it should do:

- The text is empty at the beginning.
- "undo" takes back the latest edit that hasn't been taken back yet. "redo" brings back the edit that was taken back last, and that one can then be undone again.
- Only the latest "limit" edits can be undone, a whole number from 1 up. Older ones stay in the text for good.
- After a new edit, nothing that was taken back before it can be brought back any more.
- An undo or a redo with nothing to do changes nothing.

A tester writes: "I set the limit to 3 and typed 'one ', 'two ', 'three ' and 'four ', each as one edit. Then I pressed undo once. 'four ' should have gone, but 'three ' disappeared and the text was 'one two four '. With only three words it works. Another thing: in an empty text I typed 'red', pressed undo, typed 'blue' and pressed redo by mistake. Nothing should have happened, but suddenly it said 'redblue'."`,
  fix: [oldest, forget],
  check: runs('replay', [
    [[[...four, undo], 3], 'one two three '], [[[edit(0, 'red'), undo, edit(0, 'blue'), redo], 10], 'blue'], [[[...four, undo, undo, undo, undo, undo], 3], 'one '], [[[...four.slice(0, 3), undo], 3], 'one two '],
    [[[...four, undo, undo, redo], 3], 'one two three '], [[[...four, undo, undo, redo, redo, redo], 9], 'one two three four '], [[[edit(0, 'a'), edit(1, 'b'), undo, undo], 1], 'a'], [[[edit(0, 'a'), edit(1, 'b'), undo, redo, undo], 1], 'a'],
    [[[edit(0, 'warm soup'), edit(0, 'cold', 4), edit(4, '', 5), undo, undo], 5], 'warm soup'], [[[edit(0, 'warm soup'), edit(0, 'cold', 4), undo, edit(5, 'milk', 4), redo, undo, undo, redo], 5], 'warm soup'], [[[undo, redo], 2], ''], [[[], 2], ''],
  ]),
  bad: [
    ['only the limit is repaired', [oldest]],
    ['only the redo is repaired', [forget]],
    ['one edit fewer than allowed can be undone', [oldest, forget, ['undoSteps.length > limit', 'undoSteps.length >= limit']]],
    ['a second undo makes the redo of the first one impossible', [oldest, forget, ['redoSteps.push(step);', 'redoSteps.length = 0;\n      redoSteps.push(step);']]],
  ],
}),
task('repair_page_links', 'easy', {
  before: `This function decides which page numbers stand under the list of articles on our site:`, source: pages,
  after: `"total" is the number of articles, "perPage" how many stand on one page, and "current" the page that is open. "current" is always a page that exists, or 1 if there are no articles.

What it should do:

- If all articles fit on one page, or if there are none, it returns an empty list.
- Otherwise it returns the first page, the last page, the current page and the pages directly before and after it, each once and in rising order.
- Wherever one or more pages are left out between two numbers, the text '...' stands between them.

An editor writes: "We have 41 articles with 10 on a page. Under the first page I see 1, 2, ..., 4, and I can't get to our oldest article at all. I expected 1, 2, ..., 5. In the section with 15 articles there are no page numbers, although only 10 of the 15 are shown. In the section with exactly 40 articles everything is right."`,
  fix: [['Math.floor(total / perPage)', 'Math.ceil(total / perPage)']],
  check: runs('pageLinks', [
    [[41, 10, 1], [1, 2, '...', 5]], [[15, 10, 1], [1, 2]], [[40, 10, 2], [1, 2, 3, 4]], [[40, 10, 1], [1, 2, '...', 4]], [[100, 10, 5], [1, '...', 4, 5, 6, '...', 10]], [[0, 10, 1], []], [[10, 10, 1], []], [[11, 10, 2], [1, 2]],
    [[95, 10, 10], [1, '...', 9, 10]], [[7, 1, 3], [1, 2, 3, 4, '...', 7]], [[49, 10, 5], [1, '...', 4, 5]], [[3, 10, 1], []],
  ]),
  bad: [
    ['one page too many when the last page is full', [['Math.floor(total / perPage)', 'Math.floor(total / perPage) + 1']]],
    ['rounds to the nearest number', [['Math.floor(total / perPage)', 'Math.round(total / perPage)']]],
    ['no dots when only one page is left out', [['Math.floor(total / perPage)', 'Math.ceil(total / perPage)'], ['page - before > 1', 'page - before > 2']]],
  ],
}),
task('repair_mark_hits', 'medium', {
  before: `Our shop uses this function to mark what a customer searched for in the name of a product:`, source: hits,
  after: `What it should do:

- "query" holds one or more search terms with spaces between them. Without any term, the text comes back unchanged.
- Every place where a term appears in the text is put in square brackets, also inside a longer word. Capital and small letters make no difference, and the text in the brackets stays as it was written.
- Every character of a term stands for itself.
- The text is read from left to right. If several terms begin at the same place, the longest one counts. After a hit, the search goes on behind its end, so brackets never overlap.

Three complaints from our support: "I searched for '3.5' and in 'Cable 3.5 mm, item 345' the 345 was marked as well." "When I search for 'C++', I get an error page instead of the books." "I searched for 'car carpet'. For 'Blue carpet' the shop shows 'Blue [car]pet', but I expected 'Blue [carpet]'. If I type 'carpet car', it is right."`,
  fix: [longest, escaped],
  check: runs('markHits', [
    [['Cable 3.5 mm, item 345', '3.5'], 'Cable [3.5] mm, item 345'], [['Learning C++ and C', 'c++'], 'Learning [C++] and C'], [['Blue carpet', 'car carpet'], 'Blue [carpet]'], [['Blue carpet', 'carpet car'], 'Blue [carpet]'], [['A carpet for the CAR', 'car carpet'], 'A [carpet] for the [CAR]'],
    [['Tea, green tea, steak', 'tea'], '[Tea], green [tea], s[tea]k'], [['Tea', '  '], 'Tea'], [['Tea', ''], 'Tea'], [['', 'tea'], ''], [['Coffee', 'tea'], 'Coffee'], [['abcd', 'bc  ab cd'], '[ab][cd]'],
    [['Mug (blue) | $5', '$5 (blue) |'], 'Mug [(blue)] [|] [$5]'], [['What? Why*not^here', '? * ^'], 'What[?] Why[*]not[^]here'], [['Path a\\b {x} [y]', '\\b {x}'], 'Path a[\\b] [{x}] [y]'],
  ]),
  bad: [
    ['only the special characters are repaired', [escaped]],
    ['only the order of the terms is repaired', [longest]],
    ['only the point and the plus are treated as plain characters', [longest, ["terms.join('|')", String.raw`terms.map(term => term.replace(/[.+]/g, '\\$&')).join('|')`]]],
    ['finds whole words only', [longest, ["terms.join('|')", String.raw`terms.map(term => '\\b' + term.replace(/[.*+?^$()|[\]{}\\]/g, '\\$&') + '\\b').join('|')`]]],
  ],
})];
