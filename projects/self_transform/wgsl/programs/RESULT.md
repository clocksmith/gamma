North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) needs a skill that a prompt can't give stock Inkling. Whole compute shaders are the first candidate that passes our sorting test.
Headroom check: 11 of 32 shaders failed. A cheaper help than training [mends 4 to 6 of them](../second_try/RESULT.md).

# Result: stock Inkling writes 21 of 32 whole compute shaders right

**The 11 misses were nearly all shaders that don't compile.** By [the rule](PLAN.md#the-rule), fixed beforehand, that makes whole shaders "a skill to teach". It doesn't yet justify a LoRA: first the failure message goes back to Inkling. G4 stays at zero qualified skills.

| What happened | Shaders of 32 |
| --- | ---: |
| **Right** on every set of inputs | **21** |
| **Broken:** finished, but doesn't compile | 7 |
| **Cut:** the thought or the answer hit its limit | 4 |
| **Wrong:** finished, compiles, wrong values | 0 |

The rule asks for at most 22 right and at least 6 broken.

**What broke the seven:**

| Fault | Shaders | In the prompt's notes? |
| --- | ---: | --- |
| A barrier that not every invocation surely reaches | 3 | yes |
| A reserved word used as a name | 2 | no |
| Other grammar: a declaration without `var`, a missing pair of parentheses | 2 | no |

Of the four that were cut, three end in the middle of the code. The fourth compiles and gives a wrong value.

**All 20 shaders whose thought and answer were finished and that compile are right.** The other right one had its thought cut. So on these tasks the trouble was WGSL's rules, not the algorithm. That is one reading of a small test, and a broken shader could hide a wrong algorithm as well.

## What it cost

It wrote 87,811 tokens, 68,133 of them thought, and read 57,977. That took 5 hours and 7 minutes on Jupiter's processor. The median thought had 1,162 tokens for a right shader and 2,842 for a miss.

## Checks

- [The hashes of the answers](ANSWERS.sha256) were pushed in commit ba38fea74, before any was marked.
- [sort.py](sort.py) checked the model, code, questions and limits against the plan, and then applied the rule.
- Marking all 32 a second time gave the same marks.
- The window was widened after the practice run and before the first of these questions, [as the plan says](PLAN.md#the-rule). That mattered. In the old window 12 of the 32 thoughts or answers would have hit the limit: 9 of the 11 misses and 3 of the 21 right ones. The verdict would very likely have been "the window is the limit".

## Limits

- One run, one wording, one solved example, one effort level. With 21 right of 32, the true share may well lie anywhere between about half and four fifths.
- Both lines are close. Two more right shaders would have given 23, "too little room". Two fewer broken ones would have given 5, and the rule asks for 6.
- Agents of one model family wrote the tasks and the notes. The notes don't mention reserved words or the two points of grammar, which broke four of the seven. Better notes might mend those, and that wasn't tried. So "a skill to teach" is the rule's name for this result, not proof that only training can teach it.
- These tasks and their good shaders are published. They can't be used again for a blind test or for training.

## Next

[Second try](../second_try/PLAN.md) takes the 11 shaders that fail one small visible test. It compares two ways, each with two attempts and thoughts of at most 3,000 tokens. In one, Inkling gets its failed shader back with the failure message, and a second time if it fails again. In the other it starts afresh twice, with some chance in its choice of words. A practice run comes first. A LoRA may be planned only if neither way mends at least 4 of the 11, and then with new tasks.

**What came of it:** [both ways mend enough](../second_try/RESULT.md), 4 and 6 of the 11. So no LoRA is planned for whole shaders.
