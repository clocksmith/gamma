# Can rules learned from past mistakes repair Inkling's own drafts?

North-star link: G3 wants lessons kept from feedback to beat looking up examples, at the same feedback and full cost.
Headroom check: 349 of 1,217 saved database queries by stock Inkling are wrong, 85 of them visibly (they fail or return nothing).

**Written on 2026-12-30 before any count, and extended before each step.** No Inkling run is part of this page. [The result](RESULT.md) in short.

## The mechanism

A rule has a **trigger**, a pattern in Inkling's own draft, perhaps with a word of the question, and a **repair**. It is kept if it turned a wrong past draft into a right one and broke no right one. When no trigger fires, the draft stays as it is. Trying the edits still costs a few database queries. Deleting a rule must undo it exactly. The test stopped before checking that.

**Why this isn't a third test with [cards of single words](../routing_supply/RESULT.md):** a program finds the trigger in the real thing too, and here it can also make the repair and run the query. So the stand-in is close to the mechanism. What it can't do is a repair that needs understanding.

## The free count

- **Data:** the 1,217 saved drafts with their marks. They have been used for other questions, so this is exploratory. The 1,216 fresh questions stay closed.
- **Repairs, fixed before the count:** take DISTINCT off or put it on, drop the last or first selected column, swap two selected columns, drop or add ORDER BY's direction, drop LIMIT, exchange COUNT(*) and COUNT(DISTINCT x), INNER and LEFT JOIN, >= and >, = and LIKE, INTERSECT and OR.
- **Triggers:** one repair that can be applied, plus at most one word of the question or one clause of the draft.
- **Two halves** that share no key query. Rules are learned on one and applied to the other, then the reverse. At most 12 rules for each half. The first rule that fires acts.
- **Controls:** rules learned from shuffled marks with the same limit of 12, 20 times, and the repairs that need no feedback, such as DISTINCT only if the question asks for it.

## Step 1: only the ceiling

**How many different wrong drafts does any single edit on the list repair, in hindsight?** Every place where an edit fits is tried, and the marks pick the winner. No rule is learned, so this is the most that rules with these edits could win.

- **Fewer than 53 of the 349** (15.2%): the idea ends here on this work.
- **53 or more:** also counted is how many stay if only kinds of edit count that repaired something in the other half. The halves are fixed by a hash of the 636 key groups.
- **It says nothing** about repairs that a model writes itself. That would be another claim.

The program is `ceiling.py` (3cec6c7e382522375f9ec11d023831a426be92e98495c508200b3c77b87e497f), with the published grader. It was tested on a made-up database only. Counting a column tries the columns of the tables that the draft names.

**Result, 2026-12-30 22:28 UTC: 103 of 349, so step 1 doesn't end it.** Kinds that repaired at least two key groups in the other half leave 75. The 103 come from 69 of the 226 wrong key groups and 31 of the 36 databases, at most 9 from one. Of the 85 drafts whose fault shows when run, 13 are among them. **Read this with care:** 37 of the 103 only swap two selected columns, and nothing else repairs them. Whether the key wants one order or the other may not be learnable. Without them the ceiling is 66.

**Checked afterwards, at our reviewer's request:** on all 1,217 drafts the published grader at its own limits equals the original marks, my reading takes the same query, and respacing changes nothing. Of the 2,788 edits, 13 ran longer than 5 seconds. With 30 seconds one of them is right, so the ceiling could be 104. (Step 2 settled that later: it is 103 at 30 seconds, too.)

## Step 2, the fitting. Once, for exploration

- **Feedback:** for past drafts the learner is told which edits would have repaired or broken them. That is more than knowing that a draft was wrong. The number of extra checked queries is reported as its cost.
- **One edit for each kind, chosen without the key:** of the variants in the program's order, the first that runs and returns rows.
- **Time limit: 30 seconds for every query,** the published grader's own. This also decides whether a draft visibly fails. Interrupted queries are counted and reported.
- **Halves:** as in step 1, with key groups kept whole. Rules learned on one half act on the other, and the net gain is summed over both.
- **Trigger:** the kind can be applied, and either nothing more, or one word of the question, or one keyword of the draft. Words are lower-case runs of a to z and 0 to 9.
- **Admission:** a rule must repair drafts of at least two key groups that no earlier rule covers. It may break no draft of its **whole** half, covered or not. So taking a rule out can't expose a harm that was known.
- **Order:** the rule with the most repairs on drafts not yet covered comes first. Then the drafts on which it fires are set aside, and the next is chosen, up to 12. Ties go to the rule that fires on more drafts, then to the kind and the word in alphabetical order, then to no word before a keyword of the draft before a word of the question. The first rule that fires acts.
- **Rivals without feedback, three, fixed now.** The bar counts from the best of them.
  1. No change.
  2. If a draft fails or returns nothing, exchange = and LIKE, if the result returns rows. Otherwise take DISTINCT off when the question has none of "different", "distinct" and "unique", and put it on when it has one.
  3. The same, but between the two steps, for drafts that return rows: if the outer SELECT has exactly two plain columns (a qualifier is fine), split both last names into lower-case words of a to z and 0 to 9. If each phrase stands exactly once in the question, without overlap and in the opposite order, swap the columns with the edit chosen as above. Otherwise go on. This rival was added after the ceiling count, and the output says so.
- **Shuffles:** in the learning half, whole key groups exchange their full outcome lists. Two groups match if the sorted lists of (visible state, kinds that apply) of their drafts are equal; drafts are paired in that order, ties by ID. Rules are learned again with the same limit of 12. Seeds 1 to 20. A tie with any shuffle is a stop. Report how many groups can move and how many outcomes changed.
- **Reported apart:** repairs and harms on the 85 visible faults and on the rest, by kind, and without column swaps. Deleting one rule, and putting it back in its place, must restore every answer.

## The first stage may end it

Before any rule is chosen: how many different wrong drafts of the held-out halves could be repaired by **any** trigger that meets the admission in the other half (two groups, no harm), with its one fixed edit? Summed over both halves. **Fewer than 53, column swaps included: print STOP and end there.** The same count without column swaps is only shown. No rules, no shuffles.

Print the way down as well: wrong drafts; repaired by any edit; by the one edit chosen without the key; by a kind that some admitted trigger uses; by an admitted trigger that fires.

## What it prints

Counts only, as JSON: net, repairs and harms for the learned rules, for the rules without feedback and for each shuffle, by half; the number of rules and of extra checked queries; the parts reported apart; and STOP or GO by these bars: net at least 53, lead over the rules without feedback at least 11, and more than every one of 20 shuffles. No question, query, word of a rule, database name or ID. Also the held-out drafts that were right and on which a rule fired, in drafts and key groups, and how many edited queries had to be run on new drafts, failed tries included.

**Result, 2026-12-30 22:53 UTC: STOP at the first stage, 18 against a bar of 53.** The way down: 349 wrong drafts, 103 repaired by any edit, 100 by the one edit chosen without the key, 46 by a kind of edit that some admitted trigger uses, **18 by an admitted trigger that fires**. Without column swaps: 66, 64, 27 and 14. There were 5 admissible triggers in one half and 24 in the other. No rules were chosen and no shuffles were run. At 30 seconds 1 draft and 13 edits were interrupted. The ceiling stays 103.

## What it decides

| Outcome | Then |
| --- | --- |
| Learned rules gain fewer than 53 answers net | The idea ends here on this work |
| They gain 53 or more, but lead the best rival without feedback by fewer than 11, or a shuffle does as well | Ends too: not enough evidence that feedback helps |
| They gain 53 or more, lead by at least 11 and beat all 20 shuffles | We design a priced test with Inkling, and ask the owner |

A later test of G3 would also have to beat looking up the nearest verified repairs, with the same feedback.
