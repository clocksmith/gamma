# Contract for writing training poems

You write short rhyming poems to order, with the order. A small local model will learn from them. You need nothing else about the study.

Write 72 orders, each with a poem that fulfils it. An order has these parts:

- `lines` and `scheme`: 9 poems for each of `AABB`, `ABAB`, `ABBA` (4 lines), `AABBA` (5), `AABBCC`, `ABABCC` (6), `AABBCCDD`, `ABABCDCD` (8).
- `low` and `high`: the fewest and the most syllables of a line. Use ranges of 2 to 4 between 5 and 11, such as 7 to 9, 6 to 8, 5 to 9 or 8 to 10. All lines of a poem keep to one range.
- `about`: what the poem is about or for, as it stands after "Write a poem of 4 lines", such as "about a kettle that whistles too loud" or "for a friend who plants a tree". Everyday life: cards, signs, thanks, animals, weather, work, children, food, travel. No real people, no brands, nothing offensive.
- `word`: one ordinary word that must appear in the poem. It suits the subject.
- `poem`: the poem, its lines parted by `\n`, with no title.

A poem is right if a program says so: the number of lines, the word, the syllables of each line, true rhymes where the scheme wants them, and no two lines that end in the same word.

**It also has to be a good small poem.** Plain, natural English that makes sense and stays with its subject. Whole sentences, natural word order, no filler to reach a rhyme. Use different rhymes and different openings from poem to poem. No word ends more than five lines in the whole file. No subject and no `word` comes twice.

Write `{"poems": [{"lines": 4, "scheme": "AABB", "low": 7, "high": 9, "about": "...", "word": "...", "poem": "...\n..."}]}` to the path you are given. Run the check you are given and fix what it prints until it says OK. Change the poem, not the order's range, if a line is too long. Then read all poems once more as a reader would, and mend the weak ones. Report only the path and that it says OK.
