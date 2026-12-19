# Contract for judging odd-one-out puzzles

You receive a file of puzzles. Each has an `id` and five words. It has no answers. Four of the five words share a category and one does not.

For each puzzle decide which single word does not belong, and name the category of the other four. Consider meaning, grammar and spelling. If two or more words could each be defended as the outlier, or you cannot find a category, answer `unclear`.

Do not read other files in this repository. Do not look anything up.

## Output

Write one JSON object at the path you are given. Keys are the puzzle ids. Each value has `answer`, one of the five words or `unclear`, and `category`, a few words.

```json
{"c01-01": {"answer": "grape", "category": "citrus fruits"}, "c01-02": {"answer": "unclear", "category": ""}}
```

Report only the output path and how many puzzles you marked unclear.
