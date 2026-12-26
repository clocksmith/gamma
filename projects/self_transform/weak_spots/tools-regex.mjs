import { fence, regexCheck } from './tools-lib.mjs';

const r = String.raw;
const end = 'It runs in Node 22. Reply with the expression only, as a literal like /abc/g with the flags it needs, in one code block.';

export const tasks = [{
  name: 'regex_step_duration', kind: 'regex', level: 'medium',
  ask: `In our planning tool people type durations like these:

2d 4h 30m
4h 30m
2d 5m
90m

Write one JavaScript regular expression re so that re.test(text) is true exactly for a correct duration.

- A duration has up to three parts: days (d), hours (h) and minutes (m), always in this order. Each part can be missing, but at least one must be there.
- A part is a whole number directly followed by its letter in lower case. The number is 1 or more and has no zeros in front. It can be as large as you like, so 90m and 100h are fine.
- Exactly one space stands between two parts, and there is nothing else in the text, also no space at the start or the end.

${end}`,
  check: regexCheck({ use: 'test' }, [
    ['2d 4h 30m', true], ['4h 30m', true], ['2d 5m', true], ['90m', true], ['100h', true], ['7d', true], ['1d 1h', true], ['10d 20h 30m', true],
    ['', false], [' ', false], ['2d ', false], [' 4h', false], ['2d4h', false], ['2d  5m', false], ['30m 4h', false], ['4h 2d', false], ['1h 2h', false], ['0m', false], ['05m', false], ['1d 0h', false], ['4H', false], ['4', false], ['4 h', false], ['1d 2h 3m 4m', false], ['1.5h', false], ['in 4h', false], ['4h\n', false], ['2d, 4h', false], ['2d 4h ', false],
  ]),
  good: fence(r`/^(?=[1-9])(?:[1-9]\d*d(?: (?=[1-9])|$))?(?:[1-9]\d*h(?: (?=[1-9])|$))?(?:[1-9]\d*m)?$/`),
  bad: [
    { why: 'also takes an empty text and parts without a space', reply: fence(r`/^(?:[1-9]\d*d)? ?(?:[1-9]\d*h)? ?(?:[1-9]\d*m)?$/`) },
    { why: 'takes the parts in any order', reply: fence(r`/^[1-9]\d*[dhm](?: [1-9]\d*[dhm]){0,2}$/`) },
    { why: 'needs the days', reply: fence(r`/^[1-9]\d*d(?: [1-9]\d*h)?(?: [1-9]\d*m)?$/`) },
    { why: 'takes zeros in front', reply: fence(r`/^(?=\d)(?:\d+d(?: (?=\d)|$))?(?:\d+h(?: (?=\d)|$))?(?:\d+m)?$/`) },
  ],
}, {
  name: 'regex_thousands_commas', kind: 'regex', level: 'hard',
  ask: `I want to make long numbers in a text easier to read. Write one JavaScript regular expression re so that text.replace(re, ',') puts in the commas and changes nothing else. For example

Of 1234567.891234 kg, 25000 kg went to 1200 shops.

must become

Of 1,234,567.891234 kg, 25,000 kg went to 1200 shops.

- Commas divide the digits before the decimal point into groups of three, counted from the right.
- Digits after a decimal point never get a comma.
- A number with four digits or fewer before the point stays as it is, such as 1200 or 1200.5.
- Every number consists of digits, maybe followed by one point and more digits. A point can also end a sentence directly after a number. A minus can stand in front, but no letters touch a number, and there are no commas in the numbers yet.

${end}`,
  check: regexCheck({ use: 'replace', to: ',' }, [
    ['Of 1234567.891234 kg, 25000 kg went to 1200 shops.', 'Of 1,234,567.891234 kg, 25,000 kg went to 1200 shops.'],
    ['', ''], ['no numbers', 'no numbers'], ['12345', '12,345'], ['999 1000 9999 10000 100000 1000000', '999 1000 9999 10,000 100,000 1,000,000'],
    ['0.123456789', '0.123456789'], ['1200.5 and 1234.56789', '1200.5 and 1234.56789'], ['-54321.12345', '-54,321.12345'],
    ['We sold 40000. Then 1234567890.', 'We sold 40,000. Then 1,234,567,890.'], ['7.1000 70000.1000', '7.1000 70,000.1000'], ['(123456)\n98765', '(123,456)\n98,765'],
  ]),
  good: fence(r`/(?<=\d)(?<!\.\d*)(?=(?:\d{3})+(?!\d))(?!(?<=(?<!\d)\d)\d{3}(?!\d))/g`),
  bad: [
    { why: 'puts commas behind the decimal point', reply: fence(r`/\B(?=(?:\d{3})+(?!\d))(?!(?<=\b\d)\d{3}(?!\d))/g`) },
    { why: 'numbers with four digits get a comma', reply: fence(r`/(?<!\.\d*)(?<=\d)(?=(?:\d{3})+(?!\d))/g`) },
    { why: 'only the first comma', reply: fence(r`/(?<=\d)(?<!\.\d*)(?=(?:\d{3})+(?!\d))(?!(?<=(?<!\d)\d)\d{3}(?!\d))/`) },
    { why: 'leaves out the comma after a single first digit also in longer numbers', reply: fence(r`/(?<=\d\d)(?<!\.\d*)(?=(?:\d{3})+(?!\d))/g`) },
  ],
}, {
  name: 'regex_css_hex_colour', kind: 'regex', level: 'easy',
  ask: `A form field takes a colour as CSS hex code. Write one JavaScript regular expression re so that re.test(text) is true exactly if the whole text is such a code.

- It begins with # and then has exactly 3, 4, 6 or 8 hexadecimal digits, for example #fff, #FFF8, #1a2B3c or #1a2b3cff.
- The letters a to f can be upper or lower case, also mixed.
- Nothing stands before or after the code, also no space.

${end}`,
  check: regexCheck({ use: 'test' }, [
    ['#fff', true], ['#FFF8', true], ['#1a2B3c', true], ['#1a2b3cff', true], ['#000', true], ['#AbCdEf', true],
    ['', false], ['#', false], ['#f', false], ['#ff', false], ['#12345', false], ['#1234567', false], ['#123456789', false], ['fff', false], ['##fff', false], ['#ggg', false], ['#ffg', false], [' #fff', false], ['#fff ', false], ['#fff;', false], ['x#ffffff', false], ['#fff #fff', false], ['#fff\n', false], ['a\n#fff\nb', false],
  ]),
  good: fence(r`/^#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i`),
  bad: [
    { why: 'takes seven digits', reply: fence(r`/^#(?:[0-9a-f]{3,4}){1,2}$/i`) },
    { why: 'only lower case', reply: fence(r`/^#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/`) },
    { why: 'takes five and seven digits', reply: fence(r`/^#[0-9a-f]{3,8}$/i`) },
    { why: 'does not know the codes with transparency', reply: fence(r`/^#(?:[0-9a-f]{3}){1,2}$/i`) },
  ],
}, {
  name: 'regex_log_groups', kind: 'regex', level: 'medium',
  ask: `Our log has lines like these:

2025-03-01 12:00:05 [WARN] disk-2: 91% full: clean up
2025-03-01 12:00:09 [INFO] Backup is done: 14 files

Write one JavaScript regular expression re with four named groups. I read a line with line.match(re)?.groups.

- time: the time of day, such as 12:00:05.
- level: the capital letters between the brackets, without the brackets.
- unit: the part of the system, if the line names one. It is a single word of letters, digits and hyphens that stands directly after the bracket and one space, and a colon and a space follow it. In the first line it is disk-2. In the second line there is none, because "Backup" has no colon right after it. The group is undefined then.
- message: the rest of the line, never empty. In the first line it is "91% full: clean up", in the second "Backup is done: 14 files".

A line that doesn't begin with a date (four, two and two digits), a time and a level in this form gives no match. You needn't check whether the date and the time exist. A line has no line break in it.

${end}`,
  check: regexCheck({ use: 'match', groups: ['time', 'level', 'unit', 'message'] }, [
    ['2025-03-01 12:00:05 [WARN] disk-2: 91% full: clean up', ['12:00:05', 'WARN', 'disk-2', '91% full: clean up']],
    ['2025-03-01 12:00:09 [INFO] Backup is done: 14 files', ['12:00:09', 'INFO', null, 'Backup is done: 14 files']],
    ['2024-12-31 23:59:59 [ERROR] web: x', ['23:59:59', 'ERROR', 'web', 'x']],
    ['2024-12-31 00:00:00 [DEBUG] at 10:30 [INFO] was seen', ['00:00:00', 'DEBUG', null, 'at 10:30 [INFO] was seen']],
    ['2024-12-31 00:00:01 [INFO] 10:30 is too early', ['00:00:01', 'INFO', null, '10:30 is too early']],
    ['2024-12-31 00:00:02 [INFO] A1: b: c', ['00:00:02', 'INFO', 'A1', 'b: c']],
    ['12:00:05 [WARN] disk: full', null], ['2025-03-01 12:00:05 WARN disk: full', null], ['see 2025-03-01 12:00:05 [WARN] disk: full', null], ['', null], ['2025-3-1 12:00:05 [WARN] disk: full', null],
  ]),
  good: fence(r`/^\d{4}-\d{2}-\d{2} (?<time>\d{2}:\d{2}:\d{2}) \[(?<level>[A-Z]+)\] (?:(?<unit>[A-Za-z\d-]+): )?(?<message>.+)$/`),
  bad: [
    { why: 'takes several words for the unit', reply: fence(r`/^\d{4}-\d{2}-\d{2} (?<time>\d{2}:\d{2}:\d{2}) \[(?<level>[A-Z]+)\] (?:(?<unit>[^:]+): )?(?<message>.+)$/`) },
    { why: 'a line without a unit gives no match', reply: fence(r`/^\d{4}-\d{2}-\d{2} (?<time>\d{2}:\d{2}:\d{2}) \[(?<level>[A-Z]+)\] (?<unit>[A-Za-z\d-]+): (?<message>.+)$/`) },
    { why: 'a colon without a space also ends a unit', reply: fence(r`/^\d{4}-\d{2}-\d{2} (?<time>\d{2}:\d{2}:\d{2}) \[(?<level>[A-Z]+)\] (?:(?<unit>[A-Za-z\d-]+):\s*)?(?<message>.+)$/`) },
    { why: 'an empty text instead of undefined', reply: fence(r`/^\d{4}-\d{2}-\d{2} (?<time>\d{2}:\d{2}:\d{2}) \[(?<level>[A-Z]+)\] (?<unit>[A-Za-z\d-]+(?=: )|)(?:: )?(?<message>.+)$/`) },
    { why: 'finds a line that does not begin with the date', reply: fence(r`/\d{4}-\d{2}-\d{2} (?<time>\d{2}:\d{2}:\d{2}) \[(?<level>[A-Z]+)\] (?:(?<unit>[A-Za-z\d-]+): )?(?<message>.+)$/`) },
  ],
}, {
  name: 'regex_placeholders', kind: 'regex', level: 'medium',
  ask: r`Our mail templates have placeholders with a name and maybe a filter:

Dear {{ first_name }}, you owe {{total|money}}. Write \{{name}} to get a name.

Write one JavaScript regular expression re that finds them. I use it like this:

[...text.matchAll(re)].map(m => [m[1], m[2]])

For the text above this must give [["first_name", undefined], ["total", "money"]].

- A placeholder is {{, a name, maybe a | with a filter, and }}.
- Names and filters begin with a letter from a to z (upper or lower case) and go on with letters, digits or underscores.
- Any number of spaces, also none, can stand after {{, before }} and on both sides of the |.
- If a backslash stands directly before {{, it is not a placeholder.
- Placeholders can follow each other without a gap, as in {{a}}{{b}}. Everything that breaks these rules, such as {{}} or {{ two words }}, is plain text.
- Three or more braces in a row never occur, except where one placeholder directly follows another.

` + end,
  check: regexCheck({ use: 'all', groups: ['1', '2'] }, [
    [r`Dear {{ first_name }}, you owe {{total|money}}. Write \{{name}} to get a name.`, [['first_name', null], ['total', 'money']]],
    ['', []], ['{{a}}{{b}}{{ c | d }}', [['a', null], ['b', null], ['c', 'd']]],
    ['{{}} {{ }} {{ two words }} {{1st}} {{a|}} {{|b}} {{a|b|c}} {{a-b}} {x} {{a} }', []],
    [r`\{{a}}{{b}}`, [['b', null]]], ['{{   Long_Name9   |up}}\n{{x1|  f_2  }}', [['Long_Name9', 'up'], ['x1', 'f_2']]],
    ['{{ no end {{yes}}', [['yes', null]]],
  ]),
  good: fence(r`/(?<!\\)\{\{ *([a-z][a-z\d_]*) *(?:\| *([a-z][a-z\d_]*) *)?\}\}/gi`),
  bad: [
    { why: 'also finds the placeholder after a backslash', reply: fence(r`/\{\{\s*([A-Za-z]\w*)\s*(?:\|\s*([A-Za-z]\w*)\s*)?\}\}/g`) },
    { why: 'misses the second of two placeholders without a gap', reply: fence(r`/(?:^|[^\\])\{\{\s*([A-Za-z]\w*)\s*(?:\|\s*([A-Za-z]\w*)\s*)?\}\}/g`) },
    { why: 'takes any text as a name', reply: fence(r`/(?<!\\)\{\{\s*([^|}]+?)\s*(?:\|\s*([^}]+?)\s*)?\}\}/g`) },
    { why: 'allows no spaces around the |', reply: fence(r`/(?<!\\)\{\{\s*([A-Za-z]\w*)(?:\|([A-Za-z]\w*))?\s*\}\}/g`) },
  ],
}, {
  name: 'regex_call_arguments', kind: 'regex', level: 'hard',
  ask: r`I need to collect all calls of the function tr in our source code. Write one JavaScript regular expression re that I use like this:

[...text.matchAll(re)].map(m => m[1])

m[1] must be everything between the parentheses of a call. For

x = tr("Hi :)") + tr(count(list), "say \")\"");

the result is these two texts:

"Hi :)"
count(list), "say \")\""

- A call is the word tr directly followed by an opening parenthesis. Names such as str, _tr or tr2 are other functions.
- The arguments can hold strings in double quotes. In a string, a backslash makes the next character an ordinary one, and parentheses mean nothing.
- Outside of strings, the arguments can hold pairs of parentheses, but no pair inside another pair. Strings can also stand inside such a pair.
- A call can have no arguments and can run over several lines.
- Double quotes appear only around strings. There are no comments, and tr never stands inside a string or inside the arguments of another call of tr.
- A call that is never closed gives no match. Also then the expression must end within a second for a text of 5000 characters.

` + end,
  check: regexCheck({ use: 'all', groups: ['1'] }, [
    [r`x = tr("Hi :)") + tr(count(list), "say \")\"");`, [['"Hi :)"'], [r`count(list), "say \")\""`]]],
    ['', []], ['tr()', [['']]], ['str("a"); _tr(1); tr2(2); tr (3); trr(4)', []],
    ['if (tr(a)) { f(tr("(", g(1), h(")", 2)), 5) }', [['a'], ['"(", g(1), h(")", 2)']]],
    ['tr(\n  "one",\n  two(\n    3\n  )\n)\ntr(4)', [['\n  "one",\n  two(\n    3\n  )\n'], ['4']]],
    [r`tr("\\") + tr("b)")`, [[r`"\\"`], ['"b)"']]],
    ['tr(' + 'abc, '.repeat(1000), []], ['tr(f(1), ' + '"s", '.repeat(900), []],
  ]),
  good: fence(r`/\btr\(((?:[^()"]|"(?:[^"\\]|\\[^])*"|\((?:[^()"]|"(?:[^"\\]|\\[^])*")*\))*)\)/g`),
  bad: [
    { why: 'stops at the first closing parenthesis', reply: fence(r`/\btr\(([^]*?)\)/g`) },
    { why: 'counts parentheses in strings', reply: fence(r`/\btr\(((?:[^()]|\([^()]*\))*)\)/g`) },
    { why: 'does not know \\" in a string', reply: fence(r`/\btr\(((?:[^()"]|"[^"]*"|\((?:[^()"]|"[^"]*")*\))*)\)/g`) },
    { why: 'never ends for a call that is not closed', reply: fence(r`/\btr\(((?:[^()"]+|"(?:[^"\\]+|\\[^])*"|\((?:[^()"]+|"(?:[^"\\]+|\\[^])*")*\))*)\)/g`) },
    { why: 'also finds str', reply: fence(r`/tr\(((?:[^()"]|"(?:[^"\\]|\\[^])*"|\((?:[^()"]|"(?:[^"\\]|\\[^])*")*\))*)\)/g`) },
  ],
}, {
  name: 'regex_line_ends', kind: 'regex', level: 'easy',
  ask: `Our editor should clean up a text when it saves it. Write one JavaScript regular expression re so that text.replace(re, '') removes all spaces and tabs at the end of every line and changes nothing else.

- Lines end with \\n only. All line breaks must stay, so empty lines are kept.
- A line that has only spaces and tabs becomes an empty line.
- The last line may have no line break. Clean it too.
- Spaces and tabs at the start or in the middle of a line stay.

${end}`,
  check: regexCheck({ use: 'replace', to: '' }, [
    ['one  \ntwo\t\nthree', 'one\ntwo\nthree'], ['', ''], ['a  \n\n\nb \t \n', 'a\n\n\nb\n'], ['  x  y  ', '  x  y'], [' \t \n\t\n  z', '\n\n  z'], ['\n\n', '\n\n'], ['a b\n\tc d\n', 'a b\n\tc d\n'],
  ]),
  good: fence(r`/[ \t]+$/gm`),
  bad: [
    { why: 'also removes empty lines', reply: fence(r`/\s+$/gm`) },
    { why: 'cleans only the end of the text', reply: fence(r`/[ \t]+$/g`) },
    { why: 'only the first line that needs it', reply: fence(r`/[ \t]+$/m`) },
    { why: 'leaves tabs', reply: fence(r`/ +$/gm`) },
  ],
}, {
  name: 'regex_markdown_links', kind: 'regex', level: 'medium',
  ask: `I want to list the links in Markdown texts. For

See [the plan](plan.md "Our plan (old)") and ![a map](map.png), or [ask us][help].

I need only the text "the plan" and the address "plan.md". Write one JavaScript regular expression re that I use like this:

[...text.matchAll(re)].map(m => [m[1], m[2]])

- A link is [text](address) or [text](address "title"). No space stands between ] and (, and one or more spaces stand before the title.
- The text is not empty and has no square brackets in it. The address is not empty and has no spaces or parentheses in it. The title can hold everything but double quotes.
- With a ! directly before the [ it is an image, not a link.
- Links can follow each other without a gap.
- Other uses of brackets, such as [ask us][help] or [x] (y), are not links. There are no backslashes in the texts, and a link never contains an image or a line break.

${end}`,
  check: regexCheck({ use: 'all', groups: ['1', '2'] }, [
    ['See [the plan](plan.md "Our plan (old)") and ![a map](map.png), or [ask us][help].', [['the plan', 'plan.md']]],
    ['', []], ['[a](b)[c](d)![e](f)[g](h)', [['a', 'b'], ['c', 'd'], ['g', 'h']]],
    ['[x] (y) [](z) [q]() [ref][id] then [Home page](https://example.org/a?b=c#d)', [['Home page', 'https://example.org/a?b=c#d']]],
    ['Look! [here](/x   "T")\n(see [there](../y.html))', [['here', '/x'], ['there', '../y.html']]],
    ['[one two](a b) [three](c "x") f(x)[0](1)', [['three', 'c'], ['0', '1']]],
  ]),
  good: fence(r`/(?<!!)\[([^\[\]]+)\]\(([^\s()]+)(?: +"[^"]*")?\)/g`),
  bad: [
    { why: 'also finds images, and the title is part of the address', reply: fence(r`/\[([^\[\]]+)\]\(([^)]+)\)/g`) },
    { why: 'misses a link that directly follows another one', reply: fence(r`/(?:^|[^!])\[([^\[\]]+)\]\(([^\s()]+)(?: +"[^"]*")?\)/gm`) },
    { why: 'finds images', reply: fence(r`/\[([^\[\]]+)\]\(([^\s()]+)(?: +"[^"]*")?\)/g`) },
    { why: 'does not find links with a title', reply: fence(r`/(?<!!)\[([^\[\]]+)\]\(([^\s()]+)\)/g`) },
  ],
}];
