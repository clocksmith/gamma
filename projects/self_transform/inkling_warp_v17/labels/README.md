# Fix the intended decisions before the split

**A separate author and judge picked the same pairs on 480 fictional requests, but the judge identified six ambiguities. All six were replaced.** A third reader, given only those six requests and their instructions, reached different answers on three and flagged four as unresolved. The union had five IDs. Replace the whole review set, including the sixth, to keep the criterion independent of any particular verdict. The author produced fresh wording under the same rules. A new scorer agreed on all six replacements and reported no ambiguity. None saw model outputs or the order of the split.

The [brief](../BRIEF.doc.jsonl) was the only task information given to the author. Each rater received the brief, job list, criteria and item text in scope. No rater received the author's answers. Separate fresh contexts in the same harness provide development checks. They are neither a human assessment nor a promotion test.

[Source inventory](inputs.sha256) · [Decision and data pins](accepted.sha256) · [Acceptance check](../runner/accept.py) · [Independent scorer](score.py)

Before ordering, run `python3 -B runner/accept.py SOURCE NEW` against the separate author and reviewer directories. The acceptance script checks the six replacements, agreement on all retained items, job counts, minimum diversity, label counts, and unique requests. The accepted JSON uses canonical serialization. Preserve the initial files including rejected items. Use the [precommitted order](../PLAN.doc.jsonl) without inspecting scores or stratifying. The workers receive only the model inputs. Keep the actual judgments for later cases separate from execution.
