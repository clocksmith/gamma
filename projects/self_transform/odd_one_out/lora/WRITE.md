# Contract for writing training puzzles

You write odd-one-out puzzles that a small local model will learn from. You need nothing else about the study. Read no other file in this repository.

Write 126 puzzles. Each is five single words. Four share a category and one does not.

- `words`: five different words, letters only, 2 to 8 letters each, lower case unless the word is always capitalised. An educated adult knows them. They start with five different letters.
- `answer`: the word that does not belong.
- `category`: a few words that name what the other four share.
- `kind`: `things` (objects, animals, plants, foods, tools, clothes), `places` (rivers, capitals, landforms, rooms, buildings), `science` (elements, units, body parts, weather, space, mathematics), `actions` (verbs grouped by meaning), `grammar` (part of speech, tense, plural, comparative), `numbers` (quantities, order, time, money, measures, shapes) or `culture` (music, sport, games, art, festivals, myths; no real people and no brands).
- `level`: `easy` (the outlier comes from a distant category), `medium` (from a neighbouring one, such as four citrus fruits and a berry) or `hard` (it shares an obvious surface feature with the four, and the true category has to be found first).

**Eighteen of each kind:** 4 easy, 6 medium, 8 hard.

**One defensible answer.** Test every word in turn. Is there a second fair reading, by meaning, grammar, spelling or length, in which that word is the outlier? Then rewrite the puzzle. Facts must be right: check each word against the category.

**Variety.** Use at least 90 different categories. No word is the answer twice, and none appears in more than three puzzles. Each of the five positions holds the answer 20 to 30 times.

Write `{"puzzles": [{"words": [...], "answer": "...", "category": "...", "kind": "...", "level": "..."}]}` to the path you are given. Run `python3 check.py FILE` and fix what it prints until it says OK. Then read every puzzle once more for a second answer or a wrong fact, and run it again. Report only the path and that it says OK. Do not describe the puzzles.
