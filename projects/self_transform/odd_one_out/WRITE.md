# Contract for writing odd-one-out puzzles

You are writing development puzzles for a study of a small local assistant. You need nothing else about the study. Do not read other files in this repository.

Write 120 odd-one-out puzzles. Each puzzle is five single words. Four of them share a category and one does not. A solver sees the five words and must name the one that does not belong.

## What a puzzle contains

- `words`: five different words. Letters only, 2 to 8 letters each, lower case unless the word is always capitalised. Words an educated adult knows. The five words start with five different letters.
- `answer`: the word that does not belong.
- `category`: a few words naming what the other four share.
- `kind`: one of `things`, `places`, `science`, `actions`, `grammar`, `spelling`, `numbers`, `culture`.
- `level`: `easy`, `medium` or `hard`.

## Kinds

Write 15 puzzles of each kind.

- `things`: sorts of objects, animals, plants, foods, tools, clothes.
- `places`: geography and settings, such as rivers, capitals, landforms, rooms, buildings.
- `science`: elements, units, body parts, weather, space, mathematics terms.
- `actions`: verbs grouped by what they mean.
- `grammar`: part of speech, tense, plural or singular, comparative forms.
- `spelling`: letters only. A shared ending or opening, a doubled letter, a rhyme, a palindrome, a hidden shorter word.
- `numbers`: quantities, order, time, money, measures, shapes by their number of sides.
- `culture`: music, sport, games, art forms, festivals, myths. No real people and no brands.

## Levels

In each kind write five of each level.

- `easy`: the outlier comes from a distant category.
- `medium`: the outlier comes from a neighbouring category, such as four citrus fruits and a berry.
- `hard`: the outlier shares an obvious surface feature with the other four, and the true category has to be found to see that it does not fit.

## What makes a puzzle fit

- Exactly one defensible answer. Test every word in turn: is there a second reasonable reading, by meaning, grammar, spelling or length, under which that word is the outlier instead? If so, rewrite the puzzle. A `spelling` puzzle must not also have an outlier by meaning, and a meaning puzzle must not have one by spelling.
- The category must be something a careful solver can name. No trivia that needs looking up.
- Place the answer evenly: each of the five positions holds the answer in 20 to 28 puzzles.
- No word is the answer twice. No word appears in more than three puzzles.
- Nothing offensive. No real people, companies or products.
- Check every puzzle again after finishing all 120.

## Output

Write one JSON file at the path you are given.

```json
{"puzzles": [{"words": ["lemon", "orange", "grape", "tangelo", "pomelo"], "answer": "grape",
              "category": "citrus fruits", "kind": "things", "level": "medium"}]}
```

Run the validator command you are given. Fix every problem it prints and rerun it until it prints `OK`. Report only the output path and that it validates. Do not describe the puzzles.
