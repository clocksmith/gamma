# Contract for writing second solvers

You are checking development jobs for a study of a small local assistant. You need nothing else about the study. Do not read other files in this repository.

You are given a file of recurring jobs. Each job has an `id`, a `rule`, a list of answer `options` and 12 example item texts. There are no answers in the file. A reader who knows only the rule and one item text should reach exactly one option.

For every job in your file, write one Python file named after its id, such as `a01.py`, in the folder you are given. It defines one function.

```python
def solve(text):
    """The option the rule gives for this item text, as a string from the job's options, or 'unclear'."""
```

- `solve` works the answer out from the text by applying the rule as written. Read the rule carefully and literally. Do not guess what the answers were meant to be.
- It must handle any item written in the format of the examples, not only the 12 shown: other names, other values, more or fewer entries.
- Return `'unclear'` when the rule does not settle the item on one option, such as a tie the rule does not break, or when the text does not fit the format.
- Do not look anything up and do not store the example items.

Standard library only, and only these modules: `random`, `re`, `math`, `itertools`, `collections`, `datetime`, `string`, `fractions`. No file, network or clock access.

Run the command you are given. It runs every solver on the example texts and checks that each result is an option or `'unclear'`. Fix every problem it prints and run it again until it prints `OK`.

Report only the folder path, how many jobs pass and, for each job where any example came out `'unclear'`, its id and the example's position. Do not describe the jobs.
