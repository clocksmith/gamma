# Contract for judging screen jobs

You receive a file of jobs with rules, options and items. It has no answers. For each item decide which single option the rule gives, using only that rule and that item. Work each one out step by step, on paper or with a short calculation. If the rule and item do not settle on one option, answer `unclear`.

Do not read other files in this repository.

## Output

Write one JSON object at the path you are given. Keys are the job id, a hyphen and the item's position in its job as two digits, starting at `01`. Values are an option or `unclear`.

```json
{"a01-01": "Tue", "a01-02": "unclear"}
```

Report only the output path and how many items you marked unclear.
