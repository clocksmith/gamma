# On open questions, three worked examples give stock 89% of the file's saving

**Shown three of #3's own worked answers, stock got all 36 right in 38% fewer decode steps than without them.** The 524 KB file got all 36 right in 43% fewer. So most of what the file saves on this skill can also be had from a prompt, with no change to the weights. The file keeps a small lead of about 21 steps a question.

**This is step 2 of the [plan](PLAN.md), on questions whose key was already open.** It chooses which styles to test and is not a blind result. The plan runs the blind step only if the [fresh test](../fresh/RESULT.md) passed, and it stopped. So the plan's own question, whether examples already give the skill, has no formal answer.

[Locked answers](OUTPUTS.sha256), pushed before they were graded · [Reader](read.py) · digest of these runs `dba0567f509188288140a10ebcd01a645737fb44fa931e3f56548cdc7e2fbf3d`

| 36 open questions | Right | Decode steps | Against the file | Thoughts cut off |
| --- | ---: | ---: | ---: | ---: |
| Stock, no examples | 35 | 15,787 | +75% | 2 |
| `k512b4`, no examples | 36 | 9,019 | | 0 |
| Stock with `taught` | 36 | 9,761 | +8% | 0 |
| Stock with `steps` | 33 | 5,017 | −44% | 0 |
| Stock with `one` | 36 | 16,638 | +84% | 1 |
| Stock with `answers` | 32 | 21,519 | +139% | 8 |
| Stock with `slice` | 12 | 3,757 | −58% | 0 |

**The rule picks `steps` and `taught`.** Both are at most 2 net losses behind stock and take at most a tenth more steps than the file.

- **`taught` is as right as the file and slightly slower.** The file took fewer steps on 25 of the 36 questions and on average in each of the six sets. The middle 95% of that gap runs from −30.7 to −10.3 steps a question, but six sets are few.
- **`steps` is much shorter and less often right.** Code wrote its examples, so it does not need #3 at all. It took fewer steps than the file on all 36 and missed three. A blind test would have to say whether that rate holds.
- **The other three fail.** With answers alone, stock thinks for longer. With one example nothing is saved. `slice` teaches a shortcut that stock gets wrong.

**The cost that steps leave out.** `taught` adds 1,412 prompt tokens to each question and `steps` 1,093, where a question has about 268. A server can read a fixed opening once and keep it. We have not measured that here. Seconds are not compared, because these runs shared the machine.

**The reader was checked first.** Two prompts past 1,024 positions gave the same tokens with the cache and without it, to within 0.0001.

**What it means for G4.** The [goal](../../../README.md#project-goals) says that examples in the prompt must not already give the skill. Here they give most of it, and a blind test could at best show a small lead for the file. We take that as a reason to look for a skill where a prompt leaves more room, not to draw another blind set for this one. The [quick round](../../QUICK.md) now gives stock solved examples in its first 32 questions, so this question comes first for every new skill.

**Limits.** 36 questions, one draw of the examples and five styles. `taught` needed #3 once, to write its examples. Its prompts hold #3's thought text and are not published; their hashes are in [EXAMPLES.sha256](EXAMPLES.sha256).
