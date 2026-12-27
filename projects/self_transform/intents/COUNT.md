# A free count: do thousands of decided messages leave room above ordinary classifiers?

North-star link: [G4](../GOALS.md#g4-specialization) needs a skill that a weight change adds and that cheap help doesn't have. Here only decided cases define the answer, so nobody can write it down as rules.
Headroom check: this count is the first half of it. It asks whether ordinary classifiers leave at least 30 of 320 messages. The second half would ask stock Inkling.

**No model runs, and a pass earns no training.** We sort public customer messages into three parts, fit three ordinary classifiers and count. The rule is the reviewer's, and it was fixed before the files were opened for this count. The count hasn't run yet.

## The messages

**BANKING77:** "online banking queries annotated with their corresponding intents", 10,003 for training and 3,080 for testing, in 77 intents, under CC BY 4.0. [The paper](https://arxiv.org/abs/2003.04807) is by Casanueva and others, and [the source](https://github.com/PolyAI-LDN/task-specific-datasets/tree/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data) is pinned. The files aren't committed. The script takes only these two:

| File | sha256 |
| --- | --- |
| train.csv | `b06e26ac675513959a63135f11b94ea7786ed02da65db93a5650d8838cbc664b` |
| test.csv | `d12d6e3bc4c3103966ae786dc435913c0c563dfa328f5a3646d0e62cfeeb474d` |

**The count measures agreement with the published labels, and nothing else.** The paper doesn't say who labelled the messages or how disagreements were settled. The set's card calls the labels expert-generated and gives no protocol. No label is corrected after a prediction.

## The split

1. **Equal messages form one group.** Equal means the same after lowercasing, collapsing whitespace and replacing each run of digits by one placeholder.
2. **The official test stays sealed.** The script reads its texts only to count its groups and to drop equal ones from training. It never uses the test's labels.
3. **Groups are sorted by the sha256 of `tri1-intent-v1` and the smallest row ID,** written together without a space. A row's ID is its place after the header, from 0. The message and the label of that row stand for the group.
4. **The first 320 are for this count, the next 32 for a later screen with stock, and the rest for fitting.**

## The rivals

All are fitted on the fitting part alone. A message becomes two TF-IDF vectors of length 1, one of words and word pairs, the other of strings of 3 to 5 characters. They weigh the same.

| Rival | How it decides |
| --- | --- |
| Nearest | the label of the nearest message by cosine |
| Five | the most frequent label among the five nearest |
| SVM | a linear one for each label against the rest, C = 1 |

Ties go to the nearest message, then to label order. Cosines are rounded to 12 places first, so that equal distances count as equal. Everything else that the rule leaves open stands in [the script](count.py), with the packages' versions. An SVM that doesn't converge ends the count without a verdict.

## The stops

**The count stops the idea if one of these holds:**

- **Supply fails:** the sealed test holds fewer than 128 groups, or a label is missing from fitting.
- **Everything fits a prompt:** all training examples left after step 2, once each, and one request take 8,192 of Inkling's tokens or fewer.
- **Too little room:** the ceiling leads the best rival by fewer than 30 of 320. The ceiling is the sum of the largest label counts over messages that are equal byte for byte.

It also reports the groups, the fitting supply for each label, conflicting labels, how often the rivals disagree, how often the right label is among the five nearest, and the tokens of the label names and of one example for each label. **Of the later 32 it shows only the total.** Their labels stay hidden until that screen's prompt is frozen. For the same reason no other part is shown by label, because the set's totals are public and the 32 would follow by subtraction.

**A pass shows room above these three rivals only.** It earns a plan for the screen with stock Inkling.

## Limits

- **The ceiling is always 320 here.** Each of the 320 stands for another group, so no two are equal. The third stop therefore holds only if a rival gets 291 or more.
- **300 of 320 is a planning scenario, not a ceiling.** The best model in the paper's table 3, a BERT trained on all examples, gets 93.66% of the official test. That would be about 300 here, but it is another split, so it bounds nothing. A fixed pair of sentence encoders gets 93.36% there, nearly as much. The same BERT kept fixed gets 87.19%, about 279. So room under 320 isn't room that training is known to win.
- **The stop stays at 291 all the same.** Measured from 300 it would be 271, and by the reviewer's sums that fires 90 times in 100 against one rival that is right 87% of the time. It would throw away even a gain as large as BERT's.
- **Some labels may be wrong.** [A later study](https://aclanthology.org/2022.insights-1.19) flagged 14% of the training messages automatically. Those flags are neither confirmed errors nor a ceiling.
- **Four example messages were seen.** The set's readme shows them with their intents, and the host saw them when it checked the terms. The reviewer saw one example, on the set's card. Nobody knows which part they fall in.
- **The set is public and old.** Inkling may have met it in training, which this count can't show.
- **Earlier work here used this training file,** for [two small LoRAs](../inkling_warp_v12/service/README.md) and for a sealed panel. The panel stays sealed, and any later claim of transfer has to say that both share this source.

## How to run it

    python3 count.py split TRAIN.csv TEST.csv WORK
    python3 count.py tokens WORK TOKENIZER.json
    python3 count.py rivals WORK
    python3 count.py verdict WORK

`tokens` needs the package tokenizers, and `rivals` needs scikit-learn 1.6.1. They may come from two environments. WORK is new and stays private, because it holds messages. The commands print counts, label names and hashes, and no message. None can run twice on one WORK. [The tests](test_count.py) use made-up messages.
