import { fence, jqCheck } from './tools-lib.mjs';

const j = JSON.stringify, all = list => list.map(([input, want]) => [j(input), want]);
const end = 'Reply with the jq program only, without the jq command around it, in one code block.';

export const tasks = [{
  name: 'jq_sensor_table', kind: 'jq', level: 'medium',
  ask: `A JSON file holds a list of readings, in any order:

[{"day": "2025-03-02", "sensor": "roof", "value": 6}, {"day": "2025-03-01", "sensor": "roof", "value": 4}, {"day": "2025-03-01", "sensor": "cellar", "value": 11}]

I need it as a table for a spreadsheet. Write a jq program (jq 1.7) that turns the list into one array of rows. For the list above, the result is

[["day", "cellar", "roof"], ["2025-03-01", 11, 4], ["2025-03-02", null, 6]]

- The first row holds "day" and then the names of all sensors in alphabetical order. All names are lower case.
- Then comes one row for each day that has a reading, the earliest day first: the day, then each sensor's value on that day.
- A sensor without a reading on that day gets null.
- If a sensor has several readings on one day, the one that stands last in the list counts.
- An empty list gives [["day"]].

${end}`,
  check: jqCheck(all([
    [[{ day: '2025-03-02', sensor: 'roof', value: 6 }, { day: '2025-03-01', sensor: 'roof', value: 4 }, { day: '2025-03-01', sensor: 'cellar', value: 11 }], [['day', 'cellar', 'roof'], ['2025-03-01', 11, 4], ['2025-03-02', null, 6]]],
    [[], [['day']]],
    [[{ day: '2024-12-31', sensor: 'yard', value: 0 }], [['day', 'yard'], ['2024-12-31', 0]]],
    [[{ day: '2025-01-01', sensor: 'b', value: 9 }, { day: '2024-12-31', sensor: 'b', value: -2 }, { day: '2025-01-01', sensor: 'b', value: 3 }, { day: '2025-01-02', sensor: 'a', value: 5 }, { day: '2025-01-01', sensor: 'c', value: 7 }], [['day', 'a', 'b', 'c'], ['2024-12-31', null, -2, null], ['2025-01-01', null, 3, 7], ['2025-01-02', 5, null, null]]],
  ])),
  good: fence('(map(.sensor) | unique) as $names\n| [["day"] + $names] + (group_by(.day) | map(. as $rows | [$rows[0].day] + ($names | map(. as $n | [$rows[] | select(.sensor == $n) | .value] | .[-1]))))'),
  bad: [
    { why: 'the first reading of a day counts, not the last', reply: fence('(map(.sensor) | unique) as $names\n| [["day"] + $names] + (group_by(.day) | map(. as $rows | [$rows[0].day] + ($names | map(. as $n | [$rows[] | select(.sensor == $n) | .value] | .[0]))))') },
    { why: 'a missing reading adds nothing, so the row is too short', reply: fence('(map(.sensor) | unique) as $names\n| [["day"] + $names] + (group_by(.day) | map(. as $rows | [$rows[0].day] + [$names[] as $n | (INDEX($rows[]; .sensor)[$n] // empty).value]))') },
    { why: 'the days stay in the order of the list', reply: fence('. as $all | (map(.sensor) | unique) as $names\n| (reduce .[].day as $d ([]; if index($d) then . else . + [$d] end)) as $days\n| [["day"] + $names] + [$days[] as $d | [$d] + [$names[] as $n | [$all[] | select(.day == $d and .sensor == $n) | .value] | .[-1]]]') },
    { why: 'a missing reading becomes 0', reply: fence('(map(.sensor) | unique) as $names\n| [["day"] + $names] + (group_by(.day) | map(. as $rows | [$rows[0].day] + ($names | map(. as $n | [$rows[] | select(.sensor == $n) | .value] | .[-1] // 0))))') },
  ],
}, {
  name: 'jq_merge_bookings', kind: 'jq', level: 'hard',
  ask: `Our calendar exports a list of bookings, in any order. "from" and "to" are minutes after midnight, and "from" is always smaller than "to":

[{"room": "Oak", "from": 600, "to": 660}, {"room": "Oak", "from": 540, "to": 600}, {"room": "Elm", "from": 480, "to": 500, "cancelled": true}, {"room": "Oak", "from": 700, "to": 720}]

Write a jq program (jq 1.7) that gives one object: for each room, the times when it is busy, as [from, to] pairs with the earliest first. The list above gives

{"Oak": [[540, 660], [700, 720]]}

- Bookings of one room that overlap become one pair. So do bookings where one ends in the same minute in which the next begins. A booking can also lie completely inside another.
- A booking with "cancelled": true doesn't count. The field is missing or false in the others.
- A room without a booking that counts is left out.
- An empty list gives {}.

${end}`,
  check: jqCheck(all([
    [[{ room: 'Oak', from: 600, to: 660 }, { room: 'Oak', from: 540, to: 600 }, { room: 'Elm', from: 480, to: 500, cancelled: true }, { room: 'Oak', from: 700, to: 720 }], { Oak: [[540, 660], [700, 720]] }],
    [[], {}],
    [[{ room: 'Oak', from: 500, to: 800, cancelled: false }, { room: 'Oak', from: 510, to: 520 }, { room: 'Oak', from: 790, to: 810 }, { room: 'Ash', from: 0, to: 1 }], { Oak: [[500, 810]], Ash: [[0, 1]] }],
    [[{ room: 'Fir', from: 100, to: 300 }, { room: 'Fir', from: 150, to: 200 }, { room: 'Fir', from: 250, to: 260 }, { room: 'Fir', from: 301, to: 302 }, { room: 'Fir', from: 290, to: 301, cancelled: true }], { Fir: [[100, 300], [301, 302]] }],
    [[{ room: 'Yew', from: 0, to: 1440, cancelled: true }], {}],
    [[{ room: 'Yew', from: 900, to: 960 }, { room: 'Bay', from: 930, to: 990 }, { room: 'Yew', from: 90, to: 120 }, { room: 'Bay', from: 930, to: 990 }], { Yew: [[90, 120], [900, 960]], Bay: [[930, 990]] }],
  ])),
  good: fence(`map(select(.cancelled != true)) | group_by(.room)
| map({
    key: .[0].room,
    value: (sort_by(.from) | reduce .[] as $b ([];
      if length > 0 and .[-1][1] >= $b.from
      then .[:-1] + [[.[-1][0], ([.[-1][1], $b.to] | max)]]
      else . + [[$b.from, $b.to]] end))
  })
| from_entries`),
  bad: [
    { why: 'takes the end of the later booking even if it lies inside the earlier one', reply: fence(`map(select(.cancelled != true)) | group_by(.room)
| map({key: .[0].room, value: (sort_by(.from) | reduce .[] as $b ([];
    if length > 0 and .[-1][1] >= $b.from then .[:-1] + [[.[-1][0], $b.to]] else . + [[$b.from, $b.to]] end))})
| from_entries`) },
    { why: 'bookings that only touch stay apart', reply: fence(`map(select(.cancelled != true)) | group_by(.room)
| map({key: .[0].room, value: (sort_by(.from) | reduce .[] as $b ([];
    if length > 0 and .[-1][1] > $b.from then .[:-1] + [[.[-1][0], ([.[-1][1], $b.to] | max)]] else . + [[$b.from, $b.to]] end))})
| from_entries`) },
    { why: 'counts cancelled bookings', reply: fence(`group_by(.room)
| map({key: .[0].room, value: (sort_by(.from) | reduce .[] as $b ([];
    if length > 0 and .[-1][1] >= $b.from then .[:-1] + [[.[-1][0], ([.[-1][1], $b.to] | max)]] else . + [[$b.from, $b.to]] end))})
| from_entries`) },
    { why: 'does not sort by the start', reply: fence(`map(select(.cancelled != true)) | group_by(.room)
| map({key: .[0].room, value: (reduce .[] as $b ([];
    if length > 0 and .[-1][1] >= $b.from then .[:-1] + [[.[-1][0], ([.[-1][1], $b.to] | max)]] else . + [[$b.from, $b.to]] end))})
| from_entries`) },
  ],
}, {
  name: 'jq_top_packages', kind: 'jq', level: 'easy',
  ask: `packages.json holds a list like this:

[{"name": "tide", "downloads": 120}, {"name": "moss", "downloads": 300, "deprecated": true}, {"name": "fern"}, {"name": "brook", "downloads": 120, "deprecated": false}]

Write a jq program (jq 1.7) that gives an array with the names of the three packages that have the most downloads, the most first.

- Packages with "deprecated": true don't take part. Where the field is missing, the package is not deprecated.
- A missing "downloads" counts as 0.
- Packages with equally many downloads stand in alphabetical order. All names are lower case and different.
- If fewer than three packages are left, give those. An empty list gives [].

For the list above, the result is ["brook", "tide", "fern"].

${end}`,
  check: jqCheck(all([
    [[{ name: 'tide', downloads: 120 }, { name: 'moss', downloads: 300, deprecated: true }, { name: 'fern' }, { name: 'brook', downloads: 120, deprecated: false }], ['brook', 'tide', 'fern']],
    [[], []],
    [[{ name: 'z', downloads: 5 }, { name: 'b', downloads: 5 }, { name: 'q', downloads: 80 }, { name: 'a', downloads: 5 }, { name: 'c', downloads: 5 }], ['q', 'a', 'b']],
    [[{ name: 'old', downloads: 9, deprecated: true }], []],
    [[{ name: 'one', downloads: 0 }, { name: 'ant' }], ['ant', 'one']],
  ])),
  good: fence('map(select(.deprecated != true)) | sort_by(-(.downloads // 0), .name) | .[:3] | map(.name)'),
  bad: [
    { why: 'packages without the field "deprecated" fall out', reply: fence('map(select(.deprecated == false)) | sort_by(-(.downloads // 0), .name) | .[:3] | map(.name)') },
    { why: 'reverse also turns the alphabetical order round', reply: fence('map(select(.deprecated | not)) | sort_by(.downloads // 0, .name) | reverse | .[:3] | map(.name)') },
    { why: 'stops at a missing number of downloads', reply: fence('map(select(.deprecated != true)) | sort_by(-.downloads, .name) | .[:3] | map(.name)') },
    { why: 'takes the first three before the deprecated ones are out', reply: fence('sort_by(-(.downloads // 0), .name) | .[:3] | map(select(.deprecated != true) | .name)') },
  ],
}, {
  name: 'jq_settings_diff', kind: 'jq', level: 'medium',
  ask: `Before a deploy I want to see which settings change. The input is one object with the old and the new settings:

{"before": {"port": 80, "debug": null, "hosts": ["a"]}, "after": {"port": 8080, "hosts": ["a"], "cache": false}}

Write a jq program (jq 1.7) that gives

{"added": ["cache"], "removed": ["debug"], "changed": ["port"]}

- "added" lists the names that only "after" has, "removed" those that only "before" has, "changed" those that both have with different values.
- Each list is in alphabetical order (all names are lower case) and is [] if there are none.
- A value can be any JSON value, also null or false. A name whose value is null still exists: going from null to 5 is a change, not an addition.
- Compare only the names at the top level. A list or an object as a value counts as one value. The order of keys inside an object doesn't matter, the order in a list does.
- "before" and "after" are always objects, maybe empty.

${end}`,
  check: jqCheck(all([
    [{ before: { port: 80, debug: null, hosts: ['a'] }, after: { port: 8080, hosts: ['a'], cache: false } }, { added: ['cache'], removed: ['debug'], changed: ['port'] }],
    [{ before: {}, after: {} }, { added: [], removed: [], changed: [] }],
    [{ before: { x: null, w: false, v: 1, u: { a: 1, b: 2 } }, after: { x: 5, w: null, v: 1, u: { b: 2, a: 1 } } }, { added: [], removed: [], changed: ['w', 'x'] }],
    [{ before: {}, after: { z: null, b: 1 } }, { added: ['b', 'z'], removed: [], changed: [] }],
    [{ before: { z: false, y: { deep: { n: 1 } }, l: [1, 2], a: '1' }, after: { y: { deep: { n: 2 } }, l: [2, 1], a: 1 } }, { added: [], removed: ['z'], changed: ['a', 'l', 'y'] }],
  ])),
  good: fence('.before as $b | .after as $a\n| {\n    added: (($a | keys) - ($b | keys)),\n    removed: (($b | keys) - ($a | keys)),\n    changed: [$b | keys[] as $k | select($a | has($k)) | select($a[$k] != $b[$k]) | $k]\n  }'),
  bad: [
    { why: 'takes a name with the value null for a missing one', reply: fence('.before as $b | .after as $a\n| {\n    added: [$a | keys[] | select($b[.] == null)],\n    removed: [$b | keys[] | select($a[.] == null)],\n    changed: [$b | keys[] | select($b[.] != null and $a[.] != null and $a[.] != $b[.])]\n  }') },
    { why: 'lists added and removed names as changed too', reply: fence('.before as $b | .after as $a\n| {added: (($a | keys) - ($b | keys)), removed: (($b | keys) - ($a | keys)), changed: [($a + $b) | keys[] | select($a[.] != $b[.])]}') },
    { why: 'the lists keep the order of the file', reply: fence('.before as $b | .after as $a\n| {\n    added: [$a | keys_unsorted[] as $k | select($b | has($k) | not) | $k],\n    removed: [$b | keys_unsorted[] as $k | select($a | has($k) | not) | $k],\n    changed: [$b | keys_unsorted[] as $k | select($a | has($k)) | select($a[$k] != $b[$k]) | $k]\n  }') },
  ],
}, {
  name: 'jq_dotted_names', kind: 'jq', level: 'medium',
  ask: `Our settings file is a nested JSON object. A tool needs it flat, with dotted names. For example

{"db": {"host": "x", "ports": [5432, 5433]}, "debug": false, "extra": {}}

must become

{"db.host": "x", "db.ports.0": 5432, "db.ports.1": 5433, "debug": false, "extra": {}}

Write a jq program (jq 1.7) that does it.

- A name joins all keys on the way to the value with a dot. Places in a list count from 0.
- Every string, number, true, false and null in the input appears in the result with its value.
- An empty object or an empty list inside the settings is kept as a value, like "extra" above.
- The keys in the input contain no dots.
- The input is always an object. An empty one gives {}.

${end}`,
  check: jqCheck(all([
    [{ db: { host: 'x', ports: [5432, 5433] }, debug: false, extra: {} }, { 'db.host': 'x', 'db.ports.0': 5432, 'db.ports.1': 5433, debug: false, extra: {} }],
    [{}, {}],
    [{ a: null, b: { c: [false, null, []] } }, { a: null, 'b.c.0': false, 'b.c.1': null, 'b.c.2': [] }],
    [{ list: [{ id: 1, tags: ['p', 'q'] }, { id: 2, tags: {} }], n: 0, s: '' }, { 'list.0.id': 1, 'list.0.tags.0': 'p', 'list.0.tags.1': 'q', 'list.1.id': 2, 'list.1.tags': {}, n: 0, s: '' }],
    [{ one: { two: { three: true } } }, { 'one.two.three': true }],
  ])),
  good: fence('. as $all\n| [paths as $p | ($all | getpath($p)) as $v\n    | select(($v | type) as $t | ($t != "object" and $t != "array") or ($v | length) == 0)\n    | {key: ($p | map(tostring) | join(".")), value: $v}]\n| from_entries'),
  bad: [
    { why: 'paths(scalars) leaves out false and null', reply: fence('. as $all | [paths(scalars) as $p | {key: ($p | map(tostring) | join(".")), value: ($all | getpath($p))}] | from_entries') },
    { why: 'leaves out empty objects and lists', reply: fence('. as $all | [paths(type != "object" and type != "array") as $p | {key: ($p | map(tostring) | join(".")), value: ($all | getpath($p))}] | from_entries') },
    { why: 'does not go into lists', reply: fence('def flat($name): to_entries[] | (if $name == "" then .key else $name + "." + .key end) as $n | if (.value | type) == "object" and (.value | length) > 0 then .value | flat($n) else {key: $n, value} end;\n[flat("")] | from_entries') },
  ],
}, {
  name: 'jq_page_tree', kind: 'jq', level: 'hard',
  ask: `A wiki exports its pages as a flat list, in any order:

[{"id": 7, "parent": 3, "position": 1, "title": "Setup"}, {"id": 3, "parent": null, "position": 2, "title": "Guide"}, {"id": 5, "parent": null, "position": 1, "title": "Home"}]

Write a jq program (jq 1.7) that turns the list into a tree, at any depth. The list above gives

[{"title": "Home", "children": []}, {"title": "Guide", "children": [{"title": "Setup", "children": []}]}]

- Every page becomes an object with exactly the two keys "title" and "children". A page without children has an empty list there.
- Pages under the same parent, and also the pages at the top, stand in ascending order of "position". If two have the same position, the one with the smaller id comes first.
- A page stands at the top if its "parent" is null, or if no page in the list has that id.
- The ids are different numbers, and no page is its own ancestor.
- An empty list gives [].

${end}`,
  check: jqCheck(all([
    [[{ id: 7, parent: 3, position: 1, title: 'Setup' }, { id: 3, parent: null, position: 2, title: 'Guide' }, { id: 5, parent: null, position: 1, title: 'Home' }], [{ title: 'Home', children: [] }, { title: 'Guide', children: [{ title: 'Setup', children: [] }] }]],
    [[], []],
    [[{ id: 4, parent: 3, position: 1, title: 'D' }, { id: 3, parent: 2, position: 1, title: 'C' }, { id: 2, parent: 1, position: 1, title: 'B' }, { id: 1, parent: null, position: 9, title: 'A' }], [{ title: 'A', children: [{ title: 'B', children: [{ title: 'C', children: [{ title: 'D', children: [] }] }] }] }]],
    [[{ id: 12, parent: 99, position: 1, title: 'Lost' }, { id: 0, parent: null, position: 1, title: 'Zero' }, { id: 8, parent: 0, position: 3, title: 'y' }, { id: 6, parent: 0, position: 3, title: 'z' }, { id: 9, parent: 12, position: 0, title: 'under lost' }, { id: 11, parent: 0, position: -1, title: 'w' }], [{ title: 'Zero', children: [{ title: 'w', children: [] }, { title: 'z', children: [] }, { title: 'y', children: [] }] }, { title: 'Lost', children: [{ title: 'under lost', children: [] }] }]],
  ])),
  good: fence('. as $all\n| (map({key: (.id | tostring), value: true}) | from_entries) as $known\n| def tree: . as $page | {title, children: ($all | map(select(.parent == $page.id)) | sort_by(.position, .id) | map(tree))};\n  map(select(.parent == null or ($known[.parent | tostring] | not)))\n| sort_by(.position, .id)\n| map(tree)'),
  bad: [
    { why: 'only two levels', reply: fence('. as $all | map(.id) as $ids\n| map(select(.parent as $p | $p == null or ($ids | any(. == $p) | not))) | sort_by(.position, .id)\n| map(.id as $id | {title, children: ($all | map(select(.parent == $id)) | sort_by(.position, .id) | map({title, children: []}))})') },
    { why: 'pages with an unknown parent disappear', reply: fence('. as $all\n| def tree($id): $all | map(select(.parent == $id)) | sort_by(.position, .id) | map({title, children: tree(.id)});\n  tree(null)') },
    { why: 'equal positions keep the order of the list', reply: fence('. as $all | map(.id) as $ids\n| def tree: .id as $id | {title, children: ($all | map(select(.parent == $id)) | sort_by(.position) | map(tree))};\n  map(select(.parent as $p | $p == null or ($ids | any(. == $p) | not))) | sort_by(.position) | map(tree)') },
    { why: 'pages without children have no "children"', reply: fence('. as $all | map(.id) as $ids\n| def tree: .id as $id | ($all | map(select(.parent == $id)) | sort_by(.position, .id) | map(tree)) as $c | {title} + (if $c == [] then {} else {children: $c} end);\n  map(select(.parent as $p | $p == null or ($ids | any(. == $p) | not))) | sort_by(.position, .id) | map(tree)') },
  ],
}, {
  name: 'jq_tag_counts', kind: 'jq', level: 'easy',
  ask: `A blog's export is a list of posts:

[{"title": "Rye", "tags": ["Bread", "slow"]}, {"title": "Soup", "tags": null}, {"title": "Naan", "tags": ["bread"]}, {"title": "News"}]

Write a jq program (jq 1.7) that counts in how many posts each tag is used. The list above gives

[{"tag": "bread", "posts": 2}, {"tag": "slow", "posts": 1}]

- "Bread" and "bread" are the same tag. Write tags in lower case. They have only the letters a to z, in upper or lower case.
- A post that has the same tag twice counts once for it.
- "tags" can be a list, an empty list, null or missing.
- The tag with the most posts comes first. Tags with equally many posts stand in alphabetical order.
- Without any tag the result is [].

${end}`,
  check: jqCheck(all([
    [[{ title: 'Rye', tags: ['Bread', 'slow'] }, { title: 'Soup', tags: null }, { title: 'Naan', tags: ['bread'] }, { title: 'News' }], [{ tag: 'bread', posts: 2 }, { tag: 'slow', posts: 1 }]],
    [[], []],
    [[{ title: 'x', tags: [] }, { title: 'y' }], []],
    [[{ title: 'x', tags: ['Tea', 'tea', 'TEA', 'cup'] }, { title: 'y', tags: ['cup', 'milk'] }], [{ tag: 'cup', posts: 2 }, { tag: 'milk', posts: 1 }, { tag: 'tea', posts: 1 }]],
    [[{ title: 'x', tags: ['b', 'C', 'a'] }, { title: 'y', tags: ['c', 'D'] }, { title: 'z', tags: ['d'] }], [{ tag: 'c', posts: 2 }, { tag: 'd', posts: 2 }, { tag: 'a', posts: 1 }, { tag: 'b', posts: 1 }]],
  ])),
  good: fence('[.[] | (.tags // []) | map(ascii_downcase) | unique[]]\n| group_by(.) | map({tag: .[0], posts: length}) | sort_by(-.posts, .tag)'),
  bad: [
    { why: 'a tag counts twice for one post', reply: fence('[.[].tags // [] | .[] | ascii_downcase] | group_by(.) | map({tag: .[0], posts: length}) | sort_by(-.posts, .tag)') },
    { why: 'removes double tags before it makes them lower case', reply: fence('[.[] | (.tags // []) | unique[] | ascii_downcase] | group_by(.) | map({tag: .[0], posts: length}) | sort_by(-.posts, .tag)') },
    { why: 'stops at a post without tags', reply: fence('[.[] | .tags | map(ascii_downcase) | unique[]] | group_by(.) | map({tag: .[0], posts: length}) | sort_by(-.posts, .tag)') },
    { why: 'equal counts stand in reverse order', reply: fence('[.[] | (.tags // []) | map(ascii_downcase) | unique[]] | group_by(.) | map({tag: .[0], posts: length}) | sort_by(.posts) | reverse') },
  ],
}, {
  name: 'jq_downtime_log', kind: 'jq', level: 'medium',
  ask: `log.jsonl has one JSON object on each line, the oldest first. "at" is a time in seconds and never gets smaller:

{"at": 100, "service": "mail", "state": "down"}
{"at": 160, "service": "mail", "state": "up"}
{"at": 200, "service": "web", "state": "up"}

Write the program for the call

jq -n -c 'PROGRAM' log.jsonl

(jq 1.7, and mind the -n). It gives one object with the seconds that each service was down, here {"mail": 60, "web": 0}.

- A service is down from a "down" line until its next "up" line.
- Another "down" while it is already down changes nothing, and neither does an "up" while it is up.
- A service that is still down at the end of the log was down until the "at" of the last line in the whole file, whichever service that line is about.
- Every service in the log appears, also with 0. An empty log gives {}.

${end}`,
  check: jqCheck([
    [[{ at: 100, service: 'mail', state: 'down' }, { at: 160, service: 'mail', state: 'up' }, { at: 200, service: 'web', state: 'up' }], { mail: 60, web: 0 }],
    [[], {}],
    [[{ at: 0, service: 'db', state: 'down' }, { at: 10, service: 'db', state: 'down' }, { at: 25, service: 'db', state: 'up' }, { at: 30, service: 'db', state: 'up' }, { at: 40, service: 'db', state: 'down' }, { at: 45, service: 'db', state: 'up' }], { db: 30 }],
    [[{ at: 5, service: 'a', state: 'down' }, { at: 7, service: 'b', state: 'down' }, { at: 9, service: 'a', state: 'down' }, { at: 20, service: 'c', state: 'up' }], { a: 15, b: 13, c: 0 }],
    [[{ at: 50, service: 'solo', state: 'down' }], { solo: 0 }],
  ].map(([list, want]) => [list.map(x => j(x) + '\n').join(''), want]), ['-n', '-c']),
  good: fence(`[inputs] as $log
| ($log[-1].at) as $end
| $log | group_by(.service)
| map({
    key: .[0].service,
    value: (reduce .[] as $e ({since: null, sum: 0};
        if $e.state == "down" then .since = (.since // $e.at)
        elif .since != null then .sum += ($e.at - .since) | .since = null
        else . end)
      | if .since != null then .sum + $end - .since else .sum end)
  })
| from_entries`),
  bad: [
    { why: 'a service that is still down at the end is not counted to the end', reply: fence(`[inputs] | group_by(.service)
| map({key: .[0].service, value: (reduce .[] as $e ({since: null, sum: 0};
    if $e.state == "down" then .since = (.since // $e.at) elif .since != null then .sum += ($e.at - .since) | .since = null else . end) | .sum)})
| from_entries`) },
    { why: 'a second "down" starts the time again', reply: fence(`[inputs] as $log | $log[-1].at as $end | $log | group_by(.service)
| map({key: .[0].service, value: (reduce .[] as $e ({since: null, sum: 0};
    if $e.state == "down" then .since = $e.at elif .since != null then .sum += ($e.at - .since) | .since = null else . end)
    | if .since != null then .sum + $end - .since else .sum end)})
| from_entries`) },
    { why: 'counts to the last line of the service, not of the file', reply: fence(`[inputs] | group_by(.service)
| map(.[-1].at as $end | {key: .[0].service, value: (reduce .[] as $e ({since: null, sum: 0};
    if $e.state == "down" then .since = (.since // $e.at) elif .since != null then .sum += ($e.at - .since) | .since = null else . end)
    | if .since != null then .sum + $end - .since else .sum end)})
| from_entries`) },
    { why: 'with -n, the array [., inputs] begins with null', reply: fence(`[., inputs] as $log | $log[-1].at as $end | $log | group_by(.service)
| map({key: .[0].service, value: (reduce .[] as $e ({since: null, sum: 0};
    if $e.state == "down" then .since = (.since // $e.at) elif .since != null then .sum += ($e.at - .since) | .since = null else . end)
    | if .since != null then .sum + $end - .since else .sum end)})
| from_entries`) },
  ],
}];
