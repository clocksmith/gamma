North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) needs a skill that examples in the prompt do not already give. Knowing 27 tools and their arguments is more than three examples can show.
Headroom check: this is the headroom check. It runs stock Inkling only and trains nothing. We go on only if stock does not already do the job at once with a list of the tools in its prompt.

# Can Inkling call Reploid's tools without the tool list?

[Reploid](https://github.com/clocksmith/reploid) runs this same model and gives it tools for files, search, version control, helper agents and peers. The model has to be told about them in every new session. If a small change to the weights could hold that knowledge, the list would not be needed.

**Why this skill.** Two reviewers went through our [64 listed adapters](../ADAPTER_RANKING.md#ranked-candidates) and [left one standing](../QUICK.md#on-paper-four-of-the-six-are-out-2026-12-23), row 49, which writes database queries. That one is being prepared next to this. This looks at a skill we would teach ourselves.

**Why a tool list is a fair rival.** Tool names are facts, and facts can be looked up and put in the prompt. So this skill is worth teaching only if Inkling still goes wrong, or still has to think, with the facts in front of it. That is what the rule below asks.

## The screen

[48 requests](questions.jsonl), each with [every answer that is right](key.jsonl): 32 ask for one call and 16 for two. A separate agent wrote them from [the tool table](tools.py) without seeing any answer from Inkling, and ran the file requests on Reploid's real tools: all accepted answers to a request did the same thing. The set is open. It is for choosing, not for a claim.

| Arm | Tool list | Three solved examples | Thinks | Tokens before the request |
| --- | --- | --- | --- | ---: |
| `bare` | none | no | no | 134 |
| `three` | none | yes | no | 352 |
| `short` | one line a tool | no | no | 978 |
| `short3` | one line a tool | yes | no | 1,196 |
| `full3` | every argument explained | yes | no | 1,905 |
| `think` | one line a tool | yes, each with a short thought | yes, at level 0.2 | 1,263 |

Every arm gets the same instructions about the form of a call, after the list. Twenty of the model's 24 blocks see only the latest 1,024 tokens, so the short list matters: with it, almost all of the prompt stays in view. Both lists come from Reploid's own source at the commit named in `tools.py`.

The fixed part of each prompt is read once and copied, as a server with a cached prompt would do, and its cost is reported apart. The arms take turns in one process, so their seconds can be compared. Decoding is greedy.

[grade.mjs](grade.mjs) reads each reply with Reploid's own parser. A reply is right if it makes exactly the calls of one accepted answer, in order. Repeating a default, or using another name that the tool's code accepts, does not count against it.

## The rule

| Result | Next |
| --- | --- |
| A cheap arm gets at least 43 of 48, and at most 2 fewer than the best arm | **Stop.** Stock already does the job, and at most the reading of a cached list is left to save |
| Every arm gets fewer than 36 | **Look at the questions first.** The lists or the key may be at fault |
| Anything else | **There is room.** Ask the owner whether to train a LoRA on it |

The five arms that do not think are cheap. `think` is cheap too if its thoughts average at most 30 tokens a request, about the length of one call. 43 leaves at most 5 for a trained edit to win. The rule and the settings do not change after an answer exists.

If there is room, the training plan also has to beat a cheap rival that this screen leaves out: code that looks up the few tools that match a request and puts only those in the prompt.

## Limits

- The question author is the same kind of model as the builder. A final test needs another author and stays sealed.
- One set of three examples and one wording of each list are tried. The builder wrote the examples' thoughts.
- `CreateTool` and `RunGEPA` are left out because their arguments are programs and task sets.
- Seconds are from a shared computer. Steps are exact.

**Changed after a trial, before any of the 48 was asked.** A trial of the runner on two requests of the builder's own showed thoughts of 3 and 8 tokens. The first draft of the rule would have called that costly thinking, so `think` now counts as cheap when its thoughts are short. Nothing else changed.

**Pinned.** [Everything that runs](PINS.sha256) and [everything that marks](GRADER.sha256), with Reploid's parser. The six answer files are hashed and pushed before any is marked.

**Checked before any answer.** One reviewer broke the first checker and runner in several ways, and the question author found more in the tool table. All of it was fixed before the first of the 48 questions was asked. 304 answers broken on purpose are all marked wrong.

**The run, 2026-12-23.** A first run of the same files was killed with 36 of 48 done in each arm, when another of our jobs used up the computer's memory. It was started again from the beginning and finished. Nothing in either run was marked before [the hashes of the six answer files](ANSWERS.sha256) were pushed, and only the finished run counts. The seconds come from a computer that was also running our GPU tests.
