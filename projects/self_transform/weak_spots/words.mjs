// The 48 tasks on words, notes, tables, timetables, dates and repairs.
import { tasks as rules } from './words-rules.mjs';
import { tasks as notes } from './words-notes.mjs';
import { tasks as table } from './words-table.mjs';
import { tasks as timetable } from './words-timetable.mjs';
import { tasks as dates } from './words-dates.mjs';
import { tasks as repair } from './words-repair.mjs';

export const tasks = [...rules, ...notes, ...table, ...timetable, ...dates, ...repair];
