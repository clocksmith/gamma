# Contract for writing screen jobs

You are writing development jobs for a study of a small local assistant. You need nothing else about the study. Do not read other files in this repository.

Write 20 fictional recurring jobs. Each job has one rule, a list of answer options and 12 items. A reader who knows only the rule and one item must reach exactly one option.

## What a job contains

- `id`: use the ids you are given.
- `title`: a few words.
- `rule`: plain English, at most 220 characters. It holds everything needed to answer. No outside knowledge.
- `options`: 5 to 8 answers. Either all whole numbers from 0 to 99, or all single words of at most 8 letters (letters only, such as `Tue`, `refund` or `Ann`).
- `items`: 12 objects with `text` (at most 110 characters, printable ASCII) and `answer` (one of the options).

## What makes a job fit

- Reaching the answer takes at least three steps. Good shapes: counting things that pass two filters; arithmetic with a cap, rounding or an exception; working-day or clock arithmetic; ranking several entries with a tie-break; an order of exceptions where a later fact overrides an earlier one. A job answered by spotting one keyword does not fit.
- Vary the shapes. At most three jobs may share a shape. Use different settings, such as a clinic, a depot, a library, a league, a kitchen or a lab.
- Every option is the correct answer for at least one item and for at most three.
- Items state facts only. They never state or hint at the answer. Include items that trigger each exception and items near each threshold.
- Each answer must be certain. Work every item out step by step before recording its answer, and recheck all 12 after finishing a job. If two careful readers could disagree, rewrite the item or the rule.
- Fictional only. No real people, companies or products.

## Output

Write one JSON file at the path you are given.

```json
{"jobs": [{"id": "a01", "title": "...", "rule": "...", "options": ["..."],
           "items": [{"text": "...", "answer": "..."}]}]}
```

Run the validator command you are given. Fix every problem it prints and rerun it until it prints `OK`. Report only the output path and that it validates. Do not describe the jobs.
