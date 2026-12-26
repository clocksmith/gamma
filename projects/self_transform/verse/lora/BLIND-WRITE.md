# Contract for writing poem orders

Write 48 orders for short rhyming poems. A small local model will be tested on them. You write the orders only, no poem.

Each order has these parts:

- `lines` and `scheme`: 6 orders for each of `AABB`, `ABAB`, `ABBA` (4 lines), `AABBA` (5), `AABBCC`, `ABABCC` (6), `AABBCCDD`, `ABABCDCD` (8).
- `low` and `high`: the fewest and the most syllables of a line. Use ranges of 2 to 4 between 5 and 10, such as 7 to 9, 6 to 8 or 5 to 9.
- `about`: what the poem is about or for, as it stands after "Write a poem of 4 lines", such as "about a kettle that whistles too loud" or "for a friend who plants a tree". Things that a real person would ask for: cards, signs, thanks, children, animals, weather, work, food, travel, hobbies, small troubles. No real people, no brands, nothing offensive.
- `word`: one ordinary word that must appear in the poem. It suits the subject. One word, lower case, no hyphen.

No subject and no `word` comes twice. Vary who speaks and who is spoken to. Every order must be possible to fulfil well.

Write one JSON file, `orders.json`, in the current folder: {"orders": [{"lines": 4, "scheme": "AABB", "low": 7, "high": 9, "about": "...", "word": "..."}]}
Check yourself that there are 48, 6 for each scheme, that `lines` fits the scheme, and that nothing comes twice. Report only that the file is written.
