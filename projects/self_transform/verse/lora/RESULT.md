North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) starts from a LoRA that does what cheaper help can't.
Headroom check: [measured](../RESULT.md). A thought gets 14 of 23 orders right, and at once stock gets 1 of 24.

# Result: the LoRA doesn't learn to write rhyming verse at once

**The LoRA gets 2 of 24 poems right. With a thought, stock Inkling got 14 of the 23 it was asked.** By [the rule](PLAN.md#the-rule), 7 or fewer closes this. There is no second LoRA, and [the blind test](BLIND.md) isn't run. Nobody here has read its 128 orders.

| Way | Right, of 24 | Tokens written for each poem | Lines with the right length | Rhymes that hold |
| --- | ---: | ---: | ---: | ---: |
| Stock, at once | 1 | 67 | 100 of 138 | 17 of 64 |
| With two examples | 2 | 52 | 114 of 125 | 17 of 64 |
| **The LoRA** | **2** | 52 | 85 of 125 | 25 of 64 |
| `retry`: stock, then up to three more tries after the marker's message | 5 | 203 | 104 of 125 | 24 of 64 |
| *Stock with a thought, [measured before](../RESULT.md) in a browser* | *14 of 23* | *946, on the 12 that count* | | |

The last two columns were counted afterwards and decide nothing. `retry` is judged on its last try.

- **It took on the manner, not the rules.** Its replies are clean: only the poem, near the subject, without the labels and notes that stock sometimes leaves in. But it rhymes "weak" with "neck" and "spoons" with "noon", and 32 of its 125 lines are too short. The hunt for a rhyme also breaks its English: "eat our noon", "in just a few cheer", and in one of the two right poems "drive me back with load".
- **It rhymes a little more often than stock,** and keeps the length no better. Two examples in the prompt do more for the length, at no training.
- **Training looked better than the test, again.** The loss on 32 poems held back fell from 2.46 to 1.75, and was flat from step 30 of 66. All 15 known facts stayed right.

## What it means

This is the second LoRA in a row that was asked to skip a thought and couldn't: [odd-one-out](../../odd_one_out/lora/RESULT.md) was the first. Both learned from some 200 to 250 worked answers. In both, stock does the job well only after working something out: a rule that fits, or words that rhyme and count. Our guess, which these tests don't prove, is that a small LoRA picks up habits and doesn't pick up that work.

Two misses of one kind call for an audit before a third try, so no other LoRA of this kind is trained now. A LoRA that shortens the thought and keeps it is another kind.

## Checks and limits

- Pushed before anything was marked: [what was asked, with the LoRA and the runner](ASK.sha256), and [the answers](ANSWERS.sha256) in commit 0e418d7d9. [read.py](read.py) applies the rule.
- **One mark was seen too early.** While `retry` was running, its log showed one of us that its first try had 1 of 24 right. The rule, the runner and the LoRA were already fixed and published, and nothing was changed after it.
- **Training started twice.** Our own memory limit of 24 GB stopped the first run, and the second began again from the start with more. Only the second is in [the log](evidence/training.jsonl).
- **The LoRA was saved in the wrong folder,** so the test's first start failed before it asked anything. The file was copied, and its hash is the one that training reported.
- We had seen the marks of earlier ways on these 24 orders, so this is a screen. The thought ran on another machine, so its 14 is a guide.
- One training run, one setting, one seed, one kind of order. More poems, or more weight on the words that must rhyme, stay untested.
- The marker gives form only, and counts near rhymes as wrong.
- A reviewer from another model family read the replies and this page. It found every reply given to the same prompt as stock's, with no thought and none cut short, so the LoRA didn't fail for a dull reason.
