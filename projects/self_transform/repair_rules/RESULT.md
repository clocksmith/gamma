# Can rules learned from past mistakes repair Inkling's own database queries?

**2026-12-30. Hardly, in the form we tried. Rules that met our conditions on one half of the questions could repair at most 18 of 349 wrong queries, both halves together. We required 53. So no rules were selected, and Inkling wasn't asked for anything new.** The count is exploratory: it uses saved answers whose marks were already open.

[G3](../README.md#execution-order) wants lessons kept from feedback to beat looking up examples. Here a lesson is a rule: a pattern in Inkling's own draft and an edit that repairs it. It is kept only if it repaired drafts for at least two different key queries and broke no right draft.

## What was counted

Stock Inkling had written 1,217 queries for [an earlier test](../error_signals/RESULT.md), and 349 were wrong. [The rules](REPAIR-RULES.md) were fixed before each step: twelve kinds of small edits, such as taking DISTINCT off, exchanging > and >=, or swapping two columns.

| Of the 349 wrong queries, repaired | All edits | Without column swaps |
| --- | ---: | ---: |
| by any single edit, picked with the answer in hand | 103 | 66 |
| by the one edit of each kind that a program picks without the answer | 100 | 64 |
| by a kind of edit that some qualifying rule from the other half uses | 46 | 27 |
| **by a qualifying rule from the other half that fires** | **18** | **14** |

**Where the others drop out.** For 246 no single edit on the list works. Of the 100 with a working edit that the program picks, 54 have no qualifying rule for any kind of edit that would repair them. For another 28, none of the qualifying rules for a working edit fires. The remaining 18 are every possible repair, before conflicts between rules and before any harm. We can't tell whether too few examples, the ban on harm or the simple triggers cost the most.

## What this doesn't show

- **Nothing about harm on new queries or a lead over looking up examples.** The test stopped before either was measured.
- **Nothing about repairs that Inkling would write itself,** or about longer triggers. Only these edits, triggers and this rule for keeping them were counted.
- **Not that the bar would have been met with looser rules or missed with other work.** "Broke no right draft" is strict, and we didn't try others afterwards.
- **The feedback is generous.** The learner is told which edits would have repaired or broken each past draft, 4,036 edited queries graded against the key. Choosing them took 4,660 runs without it. The search for the first row comes on top.

## How to repeat it

The questions, keys and databases are Spider's and aren't published here. [counts.json](counts.json) is the program's whole output.

1. Put [ceiling.py](ceiling.py), [fit.py](fit.py) and [the published grader](../lora_function/quick/sql/grade.py) into one folder, with the list of database hashes that the earlier test used.
2. `python3 ceiling.py KEY DATABASES ANSWERS MARKS GROUPS` gives the first row, with a limit of 5 seconds for each query. With 30 seconds it is the same.
3. `python3 fit.py KEY DATABASES ANSWERS QUESTIONS MARKS GROUPS` gives the table, in about 7 minutes. "FIT-SPEC.md" in its comments is step 2 of [the rules](REPAIR-RULES.md).

On all 1,217 queries the grader, run again, equals the original marks. `python3 test_fit.py` and `python3 ceiling.py --test` use made-up databases only.

| File | SHA-256 |
| --- | --- |
| `ceiling.py` | `3cec6c7e382522375f9ec11d023831a426be92e98495c508200b3c77b87e497f` |
| `fit.py` | `7aa23b23ddde2d48424f8b29da93c7b2113c9e593027b8f37090c5953e3d180d` |
