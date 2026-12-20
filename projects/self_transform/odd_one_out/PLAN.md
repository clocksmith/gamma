North-star link: Odd-one-out is on the owner's shortlist, and unlike the rule jobs no short program answers it. This run finds whether it leaves room for a prepared edit, and whether that room is quality or cost.
Headroom check: This run is the headroom check. Nothing has been measured on these puzzles. Guessing gets one in five.

# Does odd-one-out leave room above plain Inkling?

A development measurement on two sets of five-word puzzles, C and D. Separate sessions [wrote](WRITE.md) them. Two more sessions [judged](JUDGE.md) each set without the answers, and a puzzle stays only if both gave the author's word. One puzzle left C that way. Three left D because they repeated a C puzzle.

| Arm | Level | Thought |
| --- | --- | --- |
| `direct` | 0.2 | none; `Answer:` forced |
| `think` | 0.2 | greedy, at most 400 tokens |

Both use the helper screen's locked [worker](../helper_screen/think.py), three passes and six threads. Level 0.2 was the cheapest thinking arm there.

**Reading, for C and D separately.**

- **Quality room:** `think` misses at least 10% of both sets. A prepared edit could add answers.
- **Cost room:** `think` leads `direct` by at least three standard errors on C, net over the root of repairs plus losses, and leads again on D. A prepared edit could reach those answers without the thought.
- **Neither:** direct answering is already the bar, and odd-one-out is dropped in this form.

Outputs are hashed and committed before grading. All authors and judges were sessions of one model family, so their agreement shows the puzzles are clear to that family. Explaining the shared category, which the shortlist also asks for, is not scored here.
