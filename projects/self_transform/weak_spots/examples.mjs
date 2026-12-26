// Two tasks that show the form. CONTRACT.md explains it.
import { box, code } from './box.mjs';

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
export const tasks = [{
  name: 'jq_example_totals', kind: 'jq',
  ask: `A JSON file holds a list of orders, like this:

[{"id": 1, "customer": "Ada", "lines": [{"sku": "A1", "count": 2, "price": 3.5}]}, {"id": 2, "customer": "Bo", "lines": []}]

Write a jq program that turns it into one object: each customer's name with the total price of all their orders. Customers whose total is 0 are left out. The names stand in alphabetical order.

Reply with the program in one code block.`,
  check: reply => box({}, async b => {
    const cases = [
      [[{ id: 1, customer: 'Ada', lines: [{ sku: 'A1', count: 2, price: 3.5 }] }, { id: 2, customer: 'Bo', lines: [] }], { Ada: 7 }],
      [[{ id: 1, customer: 'Zoe', lines: [{ sku: 'x', count: 1, price: 2 }, { sku: 'y', count: 3, price: 1 }] }, { id: 2, customer: 'Al', lines: [{ sku: 'x', count: 1, price: 2 }] }, { id: 3, customer: 'Zoe', lines: [{ sku: 'z', count: 1, price: 1 }] }], { Al: 2, Zoe: 6 }],
      [[], {}],
    ];
    for (const [input, want] of cases) {
      const r = await b.jq(code(reply), JSON.stringify(input), ['-c']); if (r.code) return 'jq stops: ' + r.err.slice(0, 300);
      let got; try { got = JSON.parse(r.out); } catch { return 'the output is not one JSON value'; }
      if (!same(got, want)) return `for ${JSON.stringify(input)} it gives ${JSON.stringify(got)} instead of ${JSON.stringify(want)}`;
    }
    return null;
  }),
  good: '```\nmap({customer, total: ([.lines[] | .count * .price] | add // 0)}) | group_by(.customer) | map({key: .[0].customer, value: (map(.total) | add)}) | map(select(.value != 0)) | from_entries\n```',
  bad: [
    { why: 'only one order for each customer', reply: '```\nmap({key: .customer, value: ([.lines[] | .count * .price] | add // 0)}) | map(select(.value != 0)) | sort_by(.key) | from_entries\n```' },
    { why: 'keeps customers with 0', reply: '```\ngroup_by(.customer) | map({key: .[0].customer, value: ([.[].lines[] | .count * .price] | add // 0)}) | from_entries\n```' },
    { why: 'ignores the count', reply: '```\ngroup_by(.customer) | map({key: .[0].customer, value: ([.[].lines[].price] | add // 0)}) | map(select(.value != 0)) | from_entries\n```' },
  ],
}, {
  name: 'rules_example_tea', kind: 'rules',
  ask: `Write a note for the office kitchen about the new kettle. It has exactly three sentences. The first is a question. The word "steam" appears exactly once, and no sentence has more than 12 words.

Reply with the note only.`,
  check: async reply => {
    const s = reply.trim().match(/[^.?!]+[.?!]+/g) ?? [], words = x => x.match(/[\p{L}\p{N}'’-]+/gu) ?? [];
    if (s.length !== 3 || s.join('').length !== reply.trim().length) return `it has ${s.length} sentences instead of 3`;
    if (!s[0].endsWith('?')) return 'the first sentence is not a question';
    const n = words(reply).filter(w => w.toLowerCase() === 'steam').length; if (n !== 1) return `"steam" appears ${n} times`;
    const long = s.find(x => words(x).length > 12); return long ? 'a sentence has more than 12 words: ' + long.trim() : null;
  },
  good: 'Have you met our new kettle? It boils a full litre in two minutes. Mind the steam when you open the lid.',
  bad: [
    { why: 'four sentences', reply: 'Have you met our new kettle? It is fast. It boils a litre. Mind the steam.' },
    { why: 'no question', reply: 'We have a new kettle. It boils a litre in two minutes. Mind the steam.' },
    { why: 'steam twice', reply: 'Have you met our new steam kettle? It boils a litre in two minutes. Mind the steam.' },
  ],
}];
