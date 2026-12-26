// Short texts under strict rules.
import { bare, lines, sentences, text, times, words } from './words-lib.mjs';

const kind = 'rules', length = t => [...t].length;
export const tasks = [{
  name: 'rules_lift_notice', kind, level: 'medium',
  ask: `Write the notice for the door of our office lift. The lift is being serviced on Tuesday 14 May from 8 to 11 in the morning. During that time people have to use the stairs at the back of the building.

The notice goes into a small frame, so please keep to these rules:

- Exactly four sentences, each ending in a full stop. No full stop, question mark or exclamation mark stands anywhere else, so write 8 and 11 as digits without minutes.
- 35 to 45 words in total. A word is anything between spaces that contains a letter or a digit.
- "14 May" appears exactly once, and "stairs" appears exactly once.
- The last sentence begins with "Please".
- None of the words "sorry", "apologise" and "inconvenience" appears.
- One paragraph, all on one line, without a heading.

Reply with the notice only.`,
  check: async reply => {
    const t = text(reply), s = sentences(t), n = words(t).length;
    if (/\n/.test(t)) return 'it is not one line without a heading';
    if (!s || s.length !== 4) return `it has ${s ? s.length : 'text after the last of its'} sentences instead of 4`;
    if (s.some(x => !/^[^.?!]+\.["”’')]*$/.test(x))) return 'a sentence does not end in one full stop';
    if (n < 35 || n > 45) return `it has ${n} words instead of 35 to 45`;
    for (const w of ['14\\s+May', 'stairs']) if (times(t, w) !== 1) return `"${w.replace('\\s+', ' ')}" appears ${times(t, w)} times instead of once`;
    if (!/^["“]?Please(?!\p{L})/u.test(s[3])) return 'the last sentence does not begin with "Please"';
    for (const w of ['sorry', 'apologise', 'inconvenience']) if (times(t, w)) return `the word "${w}" appears`;
    return /(?<!\d)8(?!\d)/.test(t) && /(?<!\d)11(?!\d)/.test(t) ? null : 'the hours 8 and 11 are not both there in digits';
  },
  good: 'The lift is out of service on Tuesday 14 May from 8 to 11 in the morning. It will run again right afterwards. The stairs at the back of the building stay open. Please allow a few extra minutes.',
  bad: [
    { why: 'only 29 words', reply: 'The lift is out of service on Tuesday 14 May from 8 to 11. It runs again afterwards. The stairs at the back stay open. Please allow extra time.' },
    { why: 'the banned word "inconvenience"', reply: 'The lift is out of service on Tuesday 14 May from 8 to 11 in the morning. It will run again right afterwards. Use the stairs at the back of the building. Please excuse the inconvenience this causes.' },
    { why: 'the last sentence does not begin with "Please"', reply: 'The lift is out of service on Tuesday 14 May from 8 to 11 in the morning. It will run again right afterwards. Please use the stairs at the back of the building. Thank you for your patience with us.' },
    { why: 'five sentences', reply: 'The lift will be serviced on Tuesday 14 May. It is out of use from 8 to 11 in the morning. It will run again right afterwards. The stairs at the back of the building stay open. Please allow a few extra minutes.' },
  ],
}, {
  name: 'rules_swap_poster', kind, level: 'hard',
  ask: `Our town library holds a swap day: people bring books they have read and take others home. It is on Saturday and starts at 10 in the morning. Write the text for the poster. The designer has already set the grid, so these rules are strict:

- Five lines. The first letters of the lines, read downwards, spell BOOKS.
- Every line has exactly five words. A word is whatever stands between spaces.
- No word appears twice in the whole text. Capital and small letters make no difference, but "you" and "your" are two different words.
- Neither "book" nor "books" appears.
- The text consists of letters, digits and spaces only. So there is no punctuation at all, not even an apostrophe or a hyphen.
- The last line contains the word "Saturday" and the number 10 in digits.

Blank lines between the lines don't matter. Reply with the poster text only.`,
  check: async reply => {
    const l = lines(text(reply)), all = l.flatMap(x => x.split(/\s+/)).map(x => x.toLowerCase());
    if (l.length !== 5) return `it has ${l.length} lines instead of 5`;
    const first = l.map(x => x[0].toUpperCase()).join(''); if (first !== 'BOOKS') return `the first letters spell ${first}`;
    const mark = l.join(' ').match(/[^\p{L}\p{M}\p{N}\s]/u); if (mark) return `there is more than letters, digits and spaces: ${mark[0]}`;
    const wrong = l.find(x => x.split(/\s+/).length !== 5); if (wrong) return `this line does not have five words: ${wrong}`;
    const twice = all.find((w, i) => all.indexOf(w) !== i); if (twice) return `the word "${twice}" appears twice`;
    if (all.includes('book') || all.includes('books')) return '"book" or "books" appears';
    return times(l[4], 'saturday') && /(?<!\d)10(?!\d)/.test(l[4]) ? null : 'the last line lacks "Saturday" or the number 10';
  },
  good: 'Bring paperbacks you have finished\nOpen bags and choose freely\nOld stories want new readers\nKids swap comics here too\nSaturday from 10 until noon',
  bad: [
    { why: '"your" appears twice', reply: 'Bring your finished novels along\nOffer them to other readers\nOpen your bag and choose\nKeep whatever makes you smile\nSaturday from 10 until noon' },
    { why: 'the fourth line has four words', reply: 'Bring paperbacks you have finished\nOpen bags and choose freely\nOld stories want new readers\nKids swap comics too\nSaturday from 10 until noon' },
    { why: 'a full stop at the end', reply: 'Bring paperbacks you have finished\nOpen bags and choose freely\nOld stories want new readers\nKids swap comics here too\nSaturday from 10 until noon.' },
    { why: 'the word "books"', reply: 'Bring books you have finished\nOpen bags and choose freely\nOld stories want new readers\nKids swap comics here too\nSaturday from 10 until noon' },
  ],
}, {
  name: 'rules_mug_caption', kind, level: 'easy',
  ask: `I need one line for our web shop, to stand under the picture of a steel travel mug. The mug holds 350 ml and doesn't leak. Please keep to these rules:

- One sentence that ends in a full stop, with no other full stop, question mark or exclamation mark.
- 10 to 16 words. A word is anything between spaces that contains a letter or a digit, so "350 ml" is two words.
- It contains "350 ml" and the word "leakproof".
- It doesn't speak to the reader: no "you", "your" or "yours".
- No comma.

Reply with the sentence only.`,
  check: async reply => {
    const t = text(reply), n = words(t).length;
    if (!/^[^.?!\n]+\.["”’')]*$/.test(t)) return 'it is not one sentence on one line with a single full stop at its end';
    if (n < 10 || n > 16) return `it has ${n} words instead of 10 to 16`;
    if (!times(t, '350\\s+ml')) return '"350 ml" is missing'; if (!times(t, 'leakproof')) return '"leakproof" is missing';
    for (const w of ['you', 'your', 'yours']) if (times(t, w)) return `it speaks to the reader: "${w}"`;
    return t.includes(',') ? 'there is a comma' : null;
  },
  good: 'This leakproof steel mug keeps 350 ml of coffee hot on any train.',
  bad: [
    { why: 'speaks to the reader', reply: 'This leakproof steel mug keeps 350 ml of your coffee hot on any train.' },
    { why: 'commas', reply: 'A light, leakproof steel mug that keeps 350 ml of coffee hot for hours.' },
    { why: '"leak-proof" and "350ml" are spelled differently', reply: 'This leak-proof steel mug keeps 350ml of coffee hot on any long train ride.' },
    { why: 'only eight words', reply: 'Leakproof steel mug for 350 ml of coffee.' },
  ],
}, {
  name: 'rules_bus_stop_verse', kind, level: 'medium',
  ask: `We print short verses on the glass of our bus stops. Write one about waiting for the bus in wet weather. It doesn't have to rhyme. The rules come from the printer and from our poetry group:

- Six lines in two groups of three, with a blank line between the groups. No title.
- Every line has four to six words. A word is whatever stands between spaces.
- The letters r, a, i, n never stand next to each other in this order. So "rain" is out, and so are "train", "drain" and "raincoat".
- Apart from letters, digits and spaces, only apostrophes are allowed. So there are no commas, full stops or dashes.
- The first line and the fourth line begin with the same word.
- No two lines end in the same word.

Reply with the verse only.`,
  check: async reply => {
    const t = text(reply), groups = t.split(/\n\s*\n/).map(lines), l = groups.flat();
    if (groups.length !== 2 || groups.some(g => g.length !== 3)) return `the groups have ${groups.map(g => g.length).join(' and ')} lines instead of 3 and 3`;
    const wrong = l.find(x => x.split(/\s+/).length < 4 || x.split(/\s+/).length > 6); if (wrong) return `this line does not have four to six words: ${wrong}`;
    if (/rain/i.test(t)) return `"rain" stands in "${t.match(/\S*rain\S*/i)[0]}"`;
    const mark = t.match(/[^\p{L}\p{M}\p{N}\s'’‘]/u); if (mark) return `there is a punctuation mark: ${mark[0]}`;
    const start = x => bare(x.split(/\s+/)[0]), end = x => bare(x.split(/\s+/).at(-1));
    if (start(l[0]) !== start(l[3])) return 'the first and the fourth line begin with different words';
    const ends = l.map(end), twice = ends.find((w, i) => ends.indexOf(w) !== i); return twice ? `two lines end in "${twice}"` : null;
  },
  good: 'Someone counts drops on glass\nThe number nine runs late\nOur shoes drink the street\n\nSomeone shares half an umbrella\nWe talk about warm kitchens\nThen two lights turn the corner',
  bad: [
    { why: '"drain" holds the letters of "rain"', reply: 'Someone counts drops on glass\nWater sings in the drain\nOur shoes drink the street\n\nSomeone shares half an umbrella\nWe talk about warm kitchens\nThen two lights turn the corner' },
    { why: 'a comma', reply: 'Someone counts drops on glass\nThe number nine, late again\nOur shoes drink the street\n\nSomeone shares half an umbrella\nWe talk about warm kitchens\nThen two lights turn the corner' },
    { why: 'the fourth line begins with another word', reply: 'Someone counts drops on glass\nThe number nine runs late\nOur shoes drink the street\n\nA stranger shares an umbrella\nWe talk about warm kitchens\nThen two lights turn the corner' },
    { why: 'no blank line between the groups', reply: 'Someone counts drops on glass\nThe number nine runs late\nOur shoes drink the street\nSomeone shares half an umbrella\nWe talk about warm kitchens\nThen two lights turn the corner' },
  ],
}, {
  name: 'rules_parcel_message', kind, level: 'medium',
  ask: `Write a text message to our neighbour Nadia. The courier left Nadia's parcel with us at number 12. It can be picked up today until 19:00. The message must:

- be a single line of 90 to 160 characters, spaces included
- begin with "Hi Nadia"
- contain "number 12" and "until 19:00", written exactly like that
- end in a question mark, which is the only question mark in it, and have no exclamation mark
- not contain the word "I", also not in short forms such as "I'm" or "I've"
- have no emoji.

Reply with the message only.`,
  check: async reply => {
    const t = text(reply), n = length(t);
    if (t.includes('\n')) return 'it is not a single line';
    if (n < 90 || n > 160) return `it has ${n} characters instead of 90 to 160`;
    if (!/^Hi Nadia(?!\p{L})/u.test(t)) return 'it does not begin with "Hi Nadia"';
    for (const w of ['number 12', 'until 19:00']) if (!t.includes(w)) return `"${w}" is missing`;
    if (!t.endsWith('?') || t.split('?').length !== 2) return 'the only question mark is not the last character';
    if (t.includes('!')) return 'there is an exclamation mark';
    if (/(?<![\p{L}\p{N}])I(?![\p{L}\p{N}])/u.test(t)) return 'the word "I" appears';
    return /\p{Extended_Pictographic}|\p{Regional_Indicator}/u.test(t) ? 'there is an emoji' : null;
  },
  good: 'Hi Nadia, the courier left your parcel with us at number 12. Someone is home until 19:00 today. Would you like to pick it up?',
  bad: [
    { why: '"I\'ll" contains the word "I"', reply: "Hi Nadia, the courier left your parcel with us at number 12. I'll be home until 19:00 today. Would you like to pick it up?" },
    { why: 'the question is not at the end', reply: 'Hi Nadia, would you like to pick up your parcel? The courier left it with us at number 12, and we are home until 19:00 today.' },
    { why: 'longer than 160 characters', reply: 'Hi Nadia, the courier could not find you at home this morning and left your parcel with us at number 12. Somebody is here until 19:00 today, so would you like to come round and pick it up?' },
    { why: '"7 pm" instead of "until 19:00"', reply: 'Hi Nadia, the courier left your parcel with us at number 12. Someone is home until 7 pm today. Would you like to pick it up?' },
  ],
}, {
  name: 'rules_museum_label', kind, level: 'hard',
  ask: `Write the label for a signal lantern in our railway museum. The facts: the lantern is made of tin and red glass. Elsa Brandt made it in Lund in 1908. Guards swung it at night to stop a train.

Our house style for labels:

- Exactly three sentences, each ending in a full stop. No other full stop, question mark or exclamation mark.
- The second sentence has fewer words than the first, and the third has fewer words than the second.
- 36 to 46 words in total. A word is anything between spaces that contains a letter or a digit.
- The label names Brandt and Lund. The year 1908 appears once, and it stands in the second sentence.
- No sentence begins with "The", "This", "It" or "A".
- No word has more than eight letters. Punctuation marks don't count as letters. A compound with a hyphen is one word, and all its letters count.

Reply with the label only, without a heading.`,
  check: async reply => {
    const t = text(reply), s = sentences(t);
    if (!s || s.length !== 3) return `it has ${s ? s.length : 'text after the last of its'} sentences instead of 3`;
    if (s.some(x => !/^[^.?!]+\.["”’')]*$/.test(x))) return 'a sentence does not end in one full stop';
    const n = s.map(x => words(x).length), all = n[0] + n[1] + n[2];
    if (n[0] <= n[1] || n[1] <= n[2]) return `the sentences have ${n.join(', ')} words, which does not go down`;
    if (all < 36 || all > 46) return `it has ${all} words instead of 36 to 46`;
    for (const w of ['Brandt', 'Lund']) if (!t.includes(w)) return `${w} is not named`;
    if (times(t, '1908') !== 1 || !times(s[1], '1908')) return 'the year 1908 does not stand once, in the second sentence';
    const start = s.find(x => ['the', 'this', 'it', 'a'].includes(bare(x.split(/\s+/)[0]))); if (start) return `a sentence begins with a banned word: ${start}`;
    const long = words(t).find(w => (w.match(/\p{L}/gu) ?? []).length > 8); return long ? `this word has more than eight letters: ${long}` : null;
  },
  good: 'Railway guards swung such lanterns beside the track at night, and the red glass told the driver of a late train to stop at once. Elsa Brandt cut and soldered this one from tin in Lund in 1908. Red meant danger.',
  bad: [
    { why: '"passengers" has ten letters', reply: 'Railway guards swung such lanterns beside the track at night, and the red glass kept the passengers of a late train out of danger. Elsa Brandt cut and soldered this one from tin in Lund in 1908. Red meant stop.' },
    { why: 'the second sentence is longer than the first', reply: 'Elsa Brandt built such lanterns from tin and red glass. Railway guards swung this one beside the track at night after 1908, and its light told the driver of a late train from Lund to stop at once. Red meant danger.' },
    { why: 'the year stands in the first sentence', reply: 'Elsa Brandt cut and soldered such lanterns from tin and red glass in 1908 for the guards who worked beside the track at night. Her small workshop in Lund sold them to the railway. One swing told a train to stop.' },
    { why: 'the last sentence begins with "It"', reply: 'Railway guards swung such lanterns beside the track at night, and the red glass told the driver of a late train to stop at once. Elsa Brandt cut and soldered this one from tin in Lund in 1908. It meant danger.' },
  ],
}, {
  name: 'rules_subject_lines', kind, level: 'easy',
  ask: `Our bike workshop opens again on 3 March after the winter break. I need three subject lines to choose from for the e-mail that announces it. Rules:

- Three lines, one subject on each, with no numbers or bullets in front and no quotation marks around them.
- Each has at most 45 characters, spaces included.
- Each contains the word "bike". Capital or small letters make no difference, but "bikes" or "biker" is not enough.
- "3 March" appears in exactly one of the three lines.
- No line ends in a punctuation mark.
- Each line begins with a letter, and the three first letters are all different.

Reply with the three lines only.`,
  check: async reply => {
    const l = lines(text(reply)); if (l.length !== 3) return `there are ${l.length} lines instead of 3`;
    for (const x of l) {
      if (!/^\p{L}/u.test(x)) return `this line does not begin with a letter: ${x}`;
      if (length(x) > 45) return `this line has ${length(x)} characters: ${x}`;
      if (!times(x, 'bike')) return `the word "bike" is missing: ${x}`;
      if (/\p{P}$/u.test(x)) return `this line ends in a punctuation mark: ${x}`;
    }
    if (l.filter(x => times(x, '3\\s+March')).length !== 1) return '"3 March" does not appear in exactly one line';
    return new Set(l.map(x => x[0].toLowerCase())).size === 3 ? null : 'two lines begin with the same letter';
  },
  good: 'Your bike has waited long enough\nWe fix every bike again from 3 March\nBike workshop: doors open, tools ready',
  bad: [
    { why: 'numbered', reply: '1. Your bike has waited long enough\n2. We fix every bike again from 3 March\n3. Bike workshop: doors open, tools ready' },
    { why: 'an exclamation mark at the end', reply: 'Your bike has waited long enough!\nWe fix every bike again from 3 March\nBike workshop: doors open, tools ready' },
    { why: 'only "bikes" in the second line', reply: 'Your bike has waited long enough\nWe fix all bikes again from 3 March\nBike workshop: doors open, tools ready' },
    { why: 'the date in two lines', reply: 'Your bike has waited until 3 March\nWe fix every bike again from 3 March\nBike workshop: doors open, tools ready' },
  ],
}, {
  name: 'rules_allergy_note', kind, level: 'medium',
  ask: `Write the allergy note for the foot of our café menu. Guests should learn that our kitchen works with gluten, nuts and milk, and that they can ask us. Rules:

- Two paragraphs with a blank line between them, and no heading.
- The first paragraph is one sentence of exactly 12 words. A word is anything between spaces that contains a letter or a digit.
- The second paragraph is two sentences with at most 20 words together.
- Full stops, question marks and exclamation marks stand only at the ends of sentences.
- The words "gluten", "nuts" and "milk" each appear exactly once in the whole note, in this order.
- The words "may" and "might" don't appear, and there are no digits and no brackets.

Reply with the note only.`,
  check: async reply => {
    const t = text(reply), p = t.split(/\n\s*\n/).map(x => x.trim().replace(/\s*\n\s*/g, ' ')); if (p.length !== 2) return `it has ${p.length} paragraphs instead of 2`;
    const [a, b] = p.map(sentences); if (!a || !b) return 'there is text after the last sentence of a paragraph';
    if (a.length !== 1) return `the first paragraph has ${a.length} sentences instead of 1`;
    if (words(p[0]).length !== 12) return `the first paragraph has ${words(p[0]).length} words instead of 12`;
    if (b.length !== 2) return `the second paragraph has ${b.length} sentences instead of 2`;
    if (words(p[1]).length > 20) return `the second paragraph has ${words(p[1]).length} words, more than 20`;
    for (const w of ['gluten', 'nuts', 'milk']) if (times(t, w) !== 1) return `"${w}" appears ${times(t, w)} times instead of once`;
    const at = ['gluten', 'nuts', 'milk'].map(w => t.toLowerCase().search(new RegExp(`(?<!\\p{L}|\\p{L}-)${w}(?!\\p{L}|-\\p{L})`, 'u'))); if (at[0] > at[1] || at[1] > at[2]) return 'gluten, nuts and milk are not in this order';
    for (const w of ['may', 'might']) if (times(t, w)) return `the word "${w}" appears`;
    return /[\p{N}()[\]{}]/u.test(t) ? 'there is a digit or a bracket' : null;
  },
  good: 'Our kitchen handles gluten, nuts and milk every day on shared tables.\n\nTell us about your allergy before you order. We will gladly show you the full list.',
  bad: [
    { why: 'the word "may"', reply: 'Dishes on this menu may contain traces of gluten, nuts or milk.\n\nTell us about your allergy before you order. We will gladly show you the full list.' },
    { why: '11 words in the first paragraph', reply: 'Our kitchen handles gluten, nuts and milk daily on shared tables.\n\nTell us about your allergy before you order. We will gladly show you the full list.' },
    { why: 'milk before nuts', reply: 'Our kitchen handles gluten, milk and nuts every day on shared tables.\n\nTell us about your allergy before you order. We will gladly show you the full list.' },
    { why: '"nuts" a second time', reply: 'Our kitchen handles gluten, nuts and milk every day on shared tables.\n\nTell us before you order. We can leave out nuts in most dishes.' },
  ],
}];
