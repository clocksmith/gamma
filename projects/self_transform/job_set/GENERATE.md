# Contract for writing item makers

You are extending development jobs for a study of a small local assistant. You need nothing else about the study. Do not read other files in this repository.

You are given a file of recurring jobs. Each job has an `id`, a `rule`, a list of answer `options` and 12 `items`, each with `text` and the recorded `answer`. A reader who knows only the rule and one item text reaches exactly one option.

For every job in your file, write one Python file named after its id, such as `a01.py`, in the folder you are given. It defines two functions.

```python
def solve(text):
    """The option the rule gives for this item text, as a string from the job's options."""

def make(rng):
    """One new item text in the format of the existing items. rng is a random.Random."""
```

## The solver

- `solve` works the answer out from the text by applying the rule. It never looks an answer up and never contains the existing items.
- It must return the recorded answer for all 12 existing items.
- If you cannot reproduce a recorded answer by a fair reading of the rule, do not bend the solver to fit. Leave that job's file out and list the job, the item and the reason in `notes.json` in the same folder, as `{"a01": "item 7: ..."}`.

## The maker

- New items look like the existing ones: the same layout and punctuation, the same number of entries or a similar spread, the same kinds of names and values, a similar length. At most 110 characters, printable ASCII.
- Items state facts only. They never state or hint at the answer.
- Vary them. Draw items that trigger each exception in the rule and items at and beside each threshold, not only easy middles. Every option must come up, none in fewer than one draw in twenty.
- Every item must have one certain answer under the rule. Where the rule leaves a case open, such as a tie it does not settle, `make` must not produce that case. Draw again inside `make` until the item is certain.
- Use only `rng` for randomness, so the same `rng` state gives the same item.

## Limits

Standard library only, and only these modules: `random`, `re`, `math`, `itertools`, `collections`, `datetime`, `string`, `fractions`. No file, network or clock access. No code runs at import beyond definitions and constants.

## Check

Run the command you are given. It tests every solver on the existing items, draws 400 items from every maker and tests their form, their answers and how often each option comes up. Fix every problem it prints and run it again until it prints `OK`.

Report only the folder path, how many jobs validate and which ids are in `notes.json`. Do not describe the jobs.
