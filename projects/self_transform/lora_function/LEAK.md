North-star link: [G4](../GOALS.md#switch-combine-and-scale) asks that unrelated abilities survive while a specialist is on. It also needs a job one translation cannot hold, or no nonlinear form can show an advantage.
Headroom check: stock must solve at least 12 of 16 in a language before that language counts. A conflict needs 4 lost answers, so there is room in both directions.

# Does a Hemlock edit spoil Python and JavaScript?

The ten [612-byte files](RESULT.md#trained-on-the-task-612-bytes-of-translation-keeps-11-and-15-of-15-a-fold-does-not-beat-it) were trained on Hemlock requests and nothing else. So far we checked them against 15 short facts, not against the nearest ability Inkling already has: the same functions in a language it knows.

[leak.py](leak.py) takes the 16 Hemlock requests, changes the one word *Hemlock* to *Python* or *JavaScript*, and asks stock Inkling, each of the ten edited models and the public LoRA. [leak_grade.py](leak_grade.py) checks every answer on 324 inputs and counts answers written in Hemlock instead. No training.

**Rule.** Use only languages where stock solves at least 12.

- **Conflict** if, in one such language, both translation files lose at least 4 answers stock gets right. Then the next test trains one 612-byte file to write Hemlock when asked for Hemlock and leave the other language alone. Translation goes first. The fold and its controls run only if translation cannot do it.
- **No conflict** otherwise. Then translation already knows when to act, and this is not the job that needs a fold.

The other eight files and the public LoRA are reported but do not decide anything. Outputs are hashed and pushed before grading.

**Limits.** The requests reuse the functions the edits were graded on. This finds a place to test. It cannot show that any form is better.
