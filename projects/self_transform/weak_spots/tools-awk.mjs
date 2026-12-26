import { fence, awkCheck } from './tools-lib.mjs';

const r = String.raw, all = list => list.map(([text, want]) => [text.length ? text.join('\n') + '\n' : '', want]);
const end = 'It must be plain POSIX awk that runs on macOS, without gawk extensions, and it is called as awk \'PROGRAM\' FILE, without options. Reply with only the program, the part between the quotes, in one code block.';
const items = (name, extra = '') => r`/^\[/ { part = $0; next }
NF == 0 { next }
part == "[items]" { ${name} price[$1] = $2; next }
part == "[orders]" {
  if ($2 in price) { print $1, name[$2], price[$2] * $3; total += price[$2] * $3 }
  else print $1, "unknown", $2
}
END { ${extra}print "total", total + 0 }`;
const whole = 'code = $1; cents = $2; text = $0; sub(/^[^ ]+ +[^ ]+ +/, "", text); name[code] = text;';
const table = (number, right, header) => r`BEGIN { FS = "|" }
{ if (NF > columns) columns = NF
  for (i = 1; i <= NF; i++) {
    cell[NR, i] = $i
    if (length($i) > width[i]) width[i] = length($i)
    if (NR > 1 && ${number}) text[i] = 1
  } }
END {
  for (n = 1; n <= NR; n++) {
    line = ""
    for (i = 1; i <= columns; i++) {
      right = ${right}
      line = line (i > 1 ? "  " : "") sprintf(${header} ? "%" width[i] "s" : "%-" width[i] "s", cell[n, i])
    }
    sub(/ +$/, "", line); print line
  }
}`;
const csv = ({ undouble = r`c = "\""; i++`, find = 'if (n == 1) { for (k = 1; k <= count; k++) at[f[k]] = k }' } = {}) => r`function cells(s,   i, c, quoted, n) {
  n = 1; f[1] = ""; quoted = 0
  for (i = 1; i <= length(s); i++) {
    c = substr(s, i, 1)
    if (quoted) {
      if (c == "\"") {
        if (substr(s, i + 1, 1) == "\"") { ${undouble} } else { quoted = 0; continue }
      }
      f[n] = f[n] c
    } else if (c == "\"") quoted = 1
    else if (c == ",") f[++n] = ""
    else f[n] = f[n] c
  }
  return n
}
{ count = cells($0); n = NR; ${find} }
NR == 1 {
  if (!("title" in at)) { print "missing column: title"; exit }
  if (!("price" in at)) { print "missing column: price"; exit }
  next
}
{ print f[at["title"]] "\t" f[at["price"]] }`;
const ranges = ({ clear = 'split("", seen); ', test = '!($i in seen)', first = r`if (NF == 1) { print $1, "-"; next }`, sorted = 'for (j = n; j > 1 && a[j - 1] > a[j]; j--) { t = a[j]; a[j] = a[j - 1]; a[j - 1] = t }' } = {}) => r`{
  ${first}
  n = 0; ${clear}
  for (i = 2; i <= NF; i++) if (${test}) { seen[$i] = 1; a[++n] = $i + 0; ${sorted} }
  out = ""
  for (i = 1; i <= n; i = j + 1) {
    j = i
    while (j < n && a[j + 1] == a[j] + 1) j++
    out = out (i > 1 ? "," : "") a[i] (j > i ? "-" a[j] : "")
  }
  print $1, out
}`;

export const tasks = [{
  name: 'awk_order_prices', kind: 'awk', level: 'medium',
  ask: `A file has two parts, each below a line with its name in brackets. [items] always comes first:

[items]
A7 320 brass hinge
B2 45 wood screw

[orders]
1001 A7 3
1002 C9 1
1003 B2 10

An item line holds a code, the price in cents and the name, which can have several words with one space between them. An order line holds the order number, an item code and a count. Write an awk program that prints

1001 brass hinge 960
1002 unknown C9
1003 wood screw 450
total 1410

- One line for each order, in the order of the file: the number, the item's name, and price times count.
- If the items don't list the code: the number, the word unknown and the code. Such orders add nothing to the total.
- If a code is listed twice in [items], its last line counts.
- Empty lines can stand anywhere and mean nothing.
- The last line is always "total" and the sum, also "total 0" if there are no orders or the file is empty.

${end}`,
  check: awkCheck(all([
    [['[items]', 'A7 320 brass hinge', 'B2 45 wood screw', '', '[orders]', '1001 A7 3', '1002 C9 1', '1003 B2 10'], ['1001 brass hinge 960', '1002 unknown C9', '1003 wood screw 450', 'total 1410']],
    [[], ['total 0']],
    [['[items]', 'X1 5 cup', '[orders]'], ['total 0']],
    [['', '[items]', '', 'X1 5 cup', 'X2 7 big red mug', '', 'X1 6 small cup', '', '', '[orders]', '', '9 X1 2', '', '8 X2 0', '7 X1 1', ''], ['9 small cup 12', '8 big red mug 0', '7 small cup 6', 'total 18']],
    [['[items]', '[orders]', '1 Q 4'], ['1 unknown Q', 'total 0']],
  ])),
  good: fence(items(whole)),
  bad: [
    { why: 'keeps only the first word of a name', reply: fence(items('name[$1] = $3;')) },
    { why: 'takes empty lines for orders', reply: fence(items(whole).replace('NF == 0 { next }\n', '')) },
    { why: 'prints no 0 when there is no order', reply: fence(items(whole).replace('total + 0', 'total')) },
    { why: 'the first line for a code counts', reply: fence(items('if ($1 in price) next; ' + whole)) },
  ],
}, {
  name: 'awk_align_table', kind: 'awk', level: 'hard',
  ask: `A file holds a table with the cells separated by "|". The first line is the header. All lines have the same number of cells, and a cell can be empty:

name|stock|note
oak table|5|
chair|120|new
lamp|-7|last one

Write an awk program that prints it in aligned columns:

name       stock  note
oak table      5
chair        120  new
lamp          -7  last one

- A column is as wide as its longest cell, the header included. Two spaces stand between the columns.
- A column is aligned to the right, with its header, if every cell below the header is a whole number: digits only, maybe with one minus in front. An empty cell or 1.5 is not a whole number. All other columns are aligned to the left.
- If the file has only the header, every column is aligned to the left.
- Spaces at the end of a line don't matter, but spaces at its start do.
- For an empty file, print nothing.

${end}`,
  check: awkCheck(all([
    [['name|stock|note', 'oak table|5|', 'chair|120|new', 'lamp|-7|last one'], ['name       stock  note', 'oak table      5', 'chair        120  new', 'lamp          -7  last one']],
    [[], []],
    [['id|a long header', '7|3', '1200|44'], ['  id  a long header', '   7              3', '1200             44']],
    [['x|yy|z'], ['x  yy  z']],
    [['size|count|code', '1.5|3|12', '10|4|', '2|12345678|7'], ['size     count  code', '1.5          3  12', '10           4', '2     12345678  7']],
    [['n|k', '5|a-1', '-|3', '12|4'], ['n   k', '5   a-1', '-   3', '12  4']],
  ])),
  good: fence(table('$i !~ /^-?[0-9]+$/', 'NR > 1 && !(i in text)', 'right')),
  bad: [
    { why: 'takes 1.5 for a whole number', reply: fence(table('$i !~ /^-?[0-9.]+$/', 'NR > 1 && !(i in text)', 'right')) },
    { why: 'aligns the header to the left above numbers', reply: fence(table('$i !~ /^-?[0-9]+$/', 'NR > 1 && !(i in text)', '(right && n > 1)')) },
    { why: 'an empty cell does not stop a column from being numeric', reply: fence(table('$i != "" && $i !~ /^-?[0-9]+$/', 'NR > 1 && !(i in text)', 'right')) },
    { why: 'aligns every number to the right, whatever the rest of its column holds', reply: fence(table('0', '(cell[n, i] ~ /^-?[0-9]+$/)', 'right')) },
  ],
}, {
  name: 'awk_failing_paths', kind: 'awk', level: 'easy',
  ask: `Our web server's log has lines like these, with the time, the method, the path and the status:

09:14:02 GET /cart 200
09:14:03 GET /pay 503
09:14:07 POST /cart 500
09:14:09 GET /help 404

Write an awk program that prints, for each path with at least one failure, the path, the number of all its requests and the number of its failures, separated by single spaces. For the lines above:

/cart 2 1
/pay 1 1

- A failure is a status of 500 or more.
- The paths stand in the order in which they first appear in the log, whatever the status was there.
- Paths without a failure are left out. If there are none with a failure, or the log is empty, print nothing.

${end}`,
  check: awkCheck(all([
    [['09:14:02 GET /cart 200', '09:14:03 GET /pay 503', '09:14:07 POST /cart 500', '09:14:09 GET /help 404'], ['/cart 2 1', '/pay 1 1']],
    [[], []],
    [['10:00:00 GET /a 200', '10:00:01 GET /b 499'], []],
    [['1:00:00 GET /m 500', '1:00:01 GET /k 200', '1:00:02 GET /z 599', '1:00:03 GET /b 502', '1:00:04 GET /a 301', '1:00:05 GET /q 500', '1:00:06 PUT /k 500', '1:00:07 GET /k 500', '1:00:08 GET /a 500', '1:00:09 GET /m 200'], ['/m 2 1', '/k 3 2', '/z 1 1', '/b 1 1', '/a 2 1', '/q 1 1']],
  ])),
  good: fence('!($3 in all) { order[++n] = $3 }\n{ all[$3]++; if ($4 >= 500) bad[$3]++ }\nEND { for (i = 1; i <= n; i++) { p = order[i]; if (bad[p]) print p, all[p], bad[p] } }'),
  bad: [
    { why: 'the order of the first failures', reply: fence('{ all[$3]++ }\n$4 >= 500 { if (!($3 in bad)) order[++n] = $3; bad[$3]++ }\nEND { for (i = 1; i <= n; i++) print order[i], all[order[i]], bad[order[i]] }') },
    { why: 'for-in has no fixed order', reply: fence('{ all[$3]++; if ($4 >= 500) bad[$3]++ }\nEND { for (p in bad) print p, all[p], bad[p] }') },
    { why: '404 counts as a failure', reply: fence('!($3 in all) { order[++n] = $3 }\n{ all[$3]++; if ($4 >= 400) bad[$3]++ }\nEND { for (i = 1; i <= n; i++) { p = order[i]; if (bad[p]) print p, all[p], bad[p] } }') },
    { why: 'prints paths without a failure', reply: fence('!($3 in all) { order[++n] = $3 }\n{ all[$3]++; if ($4 >= 500) bad[$3]++ }\nEND { for (i = 1; i <= n; i++) print order[i], all[order[i]], bad[order[i]] + 0 }') },
  ],
}, {
  name: 'awk_contact_blocks', kind: 'awk', level: 'medium',
  ask: `An address book holds one block of lines for each person. One or more empty lines stand between the blocks, and there can also be some at the start and the end of the file:

name: Ida Moe
city: Bergen
phone: 555 0101

phone: 555 0199
name: Dr. Lee: Dentist
mail: lee@example.org

Write an awk program that prints one line for each block, with name, phone and city in this order and a semicolon between them:

Ida Moe;555 0101;Bergen
Dr. Lee: Dentist;555 0199;-

- The lines of a block can stand in any order. Each key appears at most once in a block, in lower case, followed by a colon and one space. The value is everything after that and can hold colons too.
- Ignore other keys, such as mail.
- If a block has no name, phone or city, print - in its place.
- The blocks keep their order. For an empty file, print nothing.

${end}`,
  check: awkCheck(all([
    [['name: Ida Moe', 'city: Bergen', 'phone: 555 0101', '', 'phone: 555 0199', 'name: Dr. Lee: Dentist', 'mail: lee@example.org'], ['Ida Moe;555 0101;Bergen', 'Dr. Lee: Dentist;555 0199;-']],
    [[], []],
    [['', '', 'city: Rome', 'name: Al', '', '', '', 'name: Bo', '', 'nickname: Cy', 'phone: 1', '', ''], ['Al;-;Rome', 'Bo;-;-', '-;1;-']],
    [['name: Solo'], ['Solo;-;-']],
    [['name: A', 'phone: 1', 'city: X', '', 'name: B', '', 'note: city: Y', 'name: C', 'phone: 3: 4'], ['A;1;X', 'B;-;-', 'C;3: 4;-']],
  ])),
  good: fence(r`function flush() { if (some) print (("name" in v) ? v["name"] : "-") ";" (("phone" in v) ? v["phone"] : "-") ";" (("city" in v) ? v["city"] : "-"); split("", v); some = 0 }
/^$/ { flush(); next }
{ some = 1; i = index($0, ": "); v[substr($0, 1, i - 1)] = substr($0, i + 2) }
END { flush() }`),
  bad: [
    { why: 'cuts a value at its second colon', reply: fence(r`BEGIN { FS = ": " }
function flush() { if (some) print (("name" in v) ? v["name"] : "-") ";" (("phone" in v) ? v["phone"] : "-") ";" (("city" in v) ? v["city"] : "-"); split("", v); some = 0 }
/^$/ { flush(); next }
{ some = 1; v[$1] = $2 }
END { flush() }`) },
    { why: 'values of the block before stay', reply: fence(r`function show(x) { return x == "" ? "-" : x }
function flush() { if (some) print show(v["name"]) ";" show(v["phone"]) ";" show(v["city"]); some = 0 }
/^$/ { flush(); next }
{ some = 1; i = index($0, ": "); v[substr($0, 1, i - 1)] = substr($0, i + 2) }
END { flush() }`) },
    { why: 'every empty line ends a block, also a second one', reply: fence(r`function show(x) { return x == "" ? "-" : x }
function flush() { print show(v["name"]) ";" show(v["phone"]) ";" show(v["city"]); split("", v) }
/^$/ { flush(); next }
{ i = index($0, ": "); v[substr($0, 1, i - 1)] = substr($0, i + 2) }
END { if (NR) flush() }`) },
    { why: 'the last block is missing if no empty line follows', reply: fence(r`function show(x) { return x == "" ? "-" : x }
/^$/ { if (some) print show(v["name"]) ";" show(v["phone"]) ";" show(v["city"]); split("", v); some = 0; next }
{ some = 1; i = index($0, ": "); v[substr($0, 1, i - 1)] = substr($0, i + 2) }`) },
  ],
}, {
  name: 'awk_compact_ranges', kind: 'awk', level: 'medium',
  ask: `Each line of a file has a name and then the numbers of the seats that are taken, separated by single spaces:

oak 3 1 2 7 10 9
elm 4 4
ash

Write an awk program that prints the seats in short form:

oak 1-3,7,9-10
elm 4
ash -

- The numbers are whole numbers from 0 to 999, in any order. A number that stands there twice counts once.
- Print the seats in ascending order. Numbers that follow each other directly become a range, also if there are only two of them, like 9-10. Commas without spaces stand between the parts.
- A name without numbers gets a - after it.
- The lines keep their order. The same name can appear on several lines, and each line stands for itself.
- For an empty file, print nothing.

${end}`,
  check: awkCheck(all([
    [['oak 3 1 2 7 10 9', 'elm 4 4', 'ash'], ['oak 1-3,7,9-10', 'elm 4', 'ash -']],
    [[], []],
    [['a 0', 'a 1 0', 'b 100 20 3 21 101 4 5'], ['a 0', 'a 0-1', 'b 3-5,20-21,100-101']],
    [['x 5 5 6 6 7 9 9 11', 'y 6 5', 'x 999 0 998'], ['x 5-7,9,11', 'y 5-6', 'x 0,998-999']],
  ])),
  good: fence(ranges()),
  bad: [
    { why: 'a double number breaks a range', reply: fence(ranges({ test: '1' })) },
    { why: 'numbers of the line before count as seen', reply: fence(ranges({ clear: '' })) },
    { why: 'does not sort', reply: fence(ranges({ sorted: '' })) },
    { why: 'two numbers in a row stay apart', reply: fence(ranges().replace('(j > i ? "-" a[j] : "")', '(j > i + 1 ? "-" a[j] : j > i ? "," a[j] : "")')) },
  ],
}, {
  name: 'awk_csv_columns', kind: 'awk', level: 'hard',
  ask: `A shop exports its articles as CSV, for example:

id,title,stock,price
1,Lamp,3,19.90
2,"Table, round",,120
3,"The ""Duke"" chair",5,"1,250"

Write an awk program that prints the title and the price of each article with a tab between them. For the file above (the gap stands for one tab):

Lamp	19.90
Table, round	120
The "Duke" chair	1,250

- A cell can stand in double quotes. Then it can hold commas, and "" inside it means one double quote. Print the cell's real text, without the quotes around it. A cell never holds a line break or a tab.
- The first line has the names of the columns. Their number and order differ from file to file, and a name can stand in quotes too.
- If the file has no column title, print only the line "missing column: title". If it has title but no price, print only "missing column: price".
- The file always has the line with the names. If nothing follows it and both columns exist, print nothing.

${end}`,
  check: awkCheck(all([
    [['id,title,stock,price', '1,Lamp,3,19.90', '2,"Table, round",,120', '3,"The ""Duke"" chair",5,"1,250"'], ['Lamp\t19.90', 'Table, round\t120', 'The "Duke" chair\t1,250']],
    [['price,"title"', '5,Cup', '"","a,b,""c"""', '7,'], ['5', '', '7'].map((p, i) => ['Cup', 'a,b,"c"', ''][i] + '\t' + p)],
    [['id,name,price', '1,Cup,5'], ['missing column: title']],
    [['title,id', 'Cup,5', 'Jug,6'], ['missing column: price']],
    [['a,b', '1,2'], ['missing column: title']],
    [['title,price'], []],
    [['"x,y",subtitle,price,title', '1,no,2,"""q"""', ',,,Bare'], ['"q"\t2', 'Bare\t']],
  ])),
  good: fence(csv()),
  bad: [
    { why: 'splits inside quotes', reply: fence(r`BEGIN { FS = "," }
{ for (i = 1; i <= NF; i++) { gsub(/^"|"$/, "", $i); gsub(/""/, "\"", $i) } }
NR == 1 {
  for (i = 1; i <= NF; i++) at[$i] = i
  if (!("title" in at)) { print "missing column: title"; exit }
  if (!("price" in at)) { print "missing column: price"; exit }
  next
}
{ print $(at["title"]) "\t" $(at["price"]) }`) },
    { why: 'drops doubled quotes completely', reply: fence(csv({ undouble: 'i++; continue' })) },
    { why: 'always takes the second and the fourth column', reply: fence(csv({ find: 'at["title"] = 2; at["price"] = 4' })) },
    { why: 'prints the missing column and then goes on', reply: fence(csv().replaceAll('; exit }', ' }')) },
  ],
}, {
  name: 'awk_total_time', kind: 'awk', level: 'easy',
  ask: `I note how long my work steps take, one step on each line. The time is always the last word of the line, as h:mm:ss or as m:ss:

sand the top 1:05:30
step 2: glue 45:00
wipe 0:20

Write an awk program that adds up the times and prints one line with the sum as h:mm:ss, here 1:50:50.

- In m:ss, the minutes can be more than 59, for example 75:10.
- Print the hours without a leading zero and as many digits as they need, for example 0:07:05 or 112:00:00. Minutes and seconds always have two digits and are at most 59.
- A line can be empty. Skip it.
- For an empty file, print 0:00:00.

${end}`,
  check: awkCheck(all([
    [['sand the top 1:05:30', 'step 2: glue 45:00', 'wipe 0:20'], ['1:50:50']],
    [[], ['0:00:00']],
    [['a 75:10', '', 'b 0:55'], ['1:16:05']],
    [['long run 99:59:59', 'x 12:00:01'], ['112:00:00']],
    [['only 7:05'], ['0:07:05']],
    [['', 'at 12:30:00 stop 0:09', ''], ['0:00:09']],
  ])),
  good: fence('NF {\n  n = split($NF, t, ":")\n  s += n == 3 ? t[1] * 3600 + t[2] * 60 + t[3] : t[1] * 60 + t[2]\n}\nEND { printf "%d:%02d:%02d\\n", int(s / 3600), int(s % 3600 / 60), s % 60 }'),
  bad: [
    { why: 'reads m:ss as hours and minutes', reply: fence('NF {\n  split($NF, t, ":")\n  s += t[1] * 3600 + t[2] * 60 + t[3]\n}\nEND { printf "%d:%02d:%02d\\n", int(s / 3600), int(s % 3600 / 60), s % 60 }') },
    { why: 'no two digits', reply: fence('NF {\n  n = split($NF, t, ":")\n  s += n == 3 ? t[1] * 3600 + t[2] * 60 + t[3] : t[1] * 60 + t[2]\n}\nEND { print int(s / 3600) ":" int(s % 3600 / 60) ":" s % 60 }') },
    { why: 'adds hours, minutes and seconds without a carry', reply: fence('NF {\n  n = split($NF, t, ":")\n  if (n == 3) { h += t[1]; m += t[2]; s += t[3] } else { m += t[1]; s += t[2] }\n}\nEND { printf "%d:%02d:%02d\\n", h, m, s }') },
    { why: 'takes the first time in the line', reply: fence('{\n  for (i = 1; i <= NF; i++) if ($i ~ /^[0-9]+:[0-9]/) break\n  if (i > NF) next\n  n = split($i, t, ":")\n  s += n == 3 ? t[1] * 3600 + t[2] * 60 + t[3] : t[1] * 60 + t[2]\n}\nEND { printf "%d:%02d:%02d\\n", int(s / 3600), int(s % 3600 / 60), s % 60 }') },
  ],
}, {
  name: 'awk_heading_outline', kind: 'awk', level: 'medium',
  ask: `I want a numbered outline of a Markdown file. Write an awk program that prints only the headings, each with its number in front. The file

# Start
#draft
## Get the tools
~~~
# not a heading
~~~
## C# notes
# Use

must give

1 Start
1.1 Get the tools
1.2 C# notes
2 Use

- A heading is a line that begins with one to six #, then one space, then text. The number of # is its level. All other lines, such as #draft or a line with seven #, are not headings.
- The number joins the counters of all levels down to the heading's own with dots. After each heading, the counting on all deeper levels starts again at 1.
- Print one space and the heading's whole text after the number.
- A line that begins with ~~~ starts a block of code, and the next line that begins with ~~~ ends it. Nothing in between is a heading. Every block is closed.
- The first heading has level 1, and a heading is never more than one level deeper than the heading before it.
- If there are no headings, print nothing.

${end}`,
  check: awkCheck(all([
    [['# Start', '#draft', '## Get the tools', '~~~', '# not a heading', '~~~', '## C# notes', '# Use'], ['1 Start', '1.1 Get the tools', '1.2 C# notes', '2 Use']],
    [[], []],
    [['plain text', ' # indented', '####### seven'], []],
    [['# A', '## B', '### C', '### D', '## E', '### F', '# G', '## H', '### I'], ['1 A', '1.1 B', '1.1.1 C', '1.1.2 D', '1.2 E', '1.2.1 F', '2 G', '2.1 H', '2.1.1 I']],
    [['# one two  three', '~~~js', '## no', '~~~', '## yes', 'text # no', '~~~', '#### no', '~~~', '### x', '#### x', '##### x', '###### x', '####### x', '###### y'], ['1 one two  three', '1.1 yes', '1.1.1 x', '1.1.1.1 x', '1.1.1.1.1 x', '1.1.1.1.1.1 x', '1.1.1.1.1.2 y']],
  ])),
  good: fence(r`/^~~~/ { inside = !inside; next }
inside { next }
match($0, /^#+ /) && RLENGTH <= 7 && length($0) > RLENGTH {
  level = RLENGTH - 1
  count[level]++
  for (i = level + 1; i <= 6; i++) count[i] = 0
  number = count[1]
  for (i = 2; i <= level; i++) number = number "." count[i]
  print number " " substr($0, RLENGTH + 1)
}`),
  bad: [
    { why: 'the lower counters do not start again', reply: fence(r`/^~~~/ { inside = !inside; next }
!inside && /^#+ / {
  level = index($0, " ") - 1
  if (level > 6) next
  count[level]++
  number = count[1]
  for (i = 2; i <= level; i++) number = number "." count[i]
  print number, substr($0, level + 2)
}`) },
    { why: 'counts headings in code', reply: fence(r`/^#+ / {
  level = index($0, " ") - 1
  if (level > 6) next
  count[level]++
  for (i = level + 1; i <= 6; i++) count[i] = 0
  number = count[1]
  for (i = 2; i <= level; i++) number = number "." count[i]
  print number, substr($0, level + 2)
}`) },
    { why: 'a line with seven # counts', reply: fence(r`/^~~~/ { inside = !inside; next }
!inside && /^#+ / {
  level = length($1)
  count[level]++
  for (i in count) if (i + 0 > level) count[i] = 0
  number = count[1]
  for (i = 2; i <= level; i++) number = number "." count[i]
  sub(/^#+ /, ""); print number, $0
}`) },
    { why: 'prints only the first word of the text', reply: fence(r`/^~~~/ { inside = !inside; next }
!inside && /^#+ / && length($1) <= 6 {
  level = length($1)
  count[level]++
  for (i = level + 1; i <= 6; i++) count[i] = 0
  number = count[1]
  for (i = 2; i <= level; i++) number = number "." count[i]
  print number, $2
}`) },
  ],
}];
