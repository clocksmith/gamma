# Is there public recurring work with enough answered cases to test lessons?

**2026-12-30. Not by our rules. We counted 603 kinds of work, each one field of one project, in 16 public bug trackers. One was large and varied enough, and it fell 17 scored requests short. Two cheap tests of lessons, made of single words, showed no lead either. So Inkling wasn't asked.** That is a decision on spending. It doesn't show that lessons can't help.

[G3](../README.md#execution-order) wants lessons that Inkling keeps from feedback to beat looking up similar cases. [Our own corrections](../NOT_RUN.md) were too few to test that. So we counted public sources by [fixed rules](PLAN.md).

## The closest one

It is the component of a report to MongoDB's server tracker. The source is [The Public Jira Dataset](https://doi.org/10.5281/zenodo.15719919) (Montgomery, Lüders and Maalej, CC BY 4.0) with 2,686,282 issues and their change logs. An account other than the reporter's chose the component, and the log shows no other for 30 days.

| Part | Filed | Requests | With a component seen before |
| --- | --- | ---: | ---: |
| History | 2009-04 to 2014-06 | 672 | 30 components |
| Development | 2014-06 to 2015-11 | 189 | **183, and the rule asks for 200** |
| Closed, unread | 2015-11 to 2021-11 | 488 | 479 |

That comes from 1,520 cases in 1,393 separate groups. Another 44 were settled only after their part had ended, and belong to none. We don't move a border afterwards to save the source.

| On the 183 development requests | Right |
| --- | ---: |
| Nearest average of the solved cases | 57 |
| Word counts | 51 |
| Combination of the programs | 48 |
| Vote of the four nearest cases | 47 |
| Nearest case | 44 |
| Commonest component | 15 |

**Can the component be told from the report?** Unresolved. Claude Opus 5.6 and Claude Sonnet 5.6, each alone, named three components for each of 50 reports. Both missed the recorded one on 2 of the first 40, the most that the rule allows. But a correction of the count then took 10 of those 40 away. We didn't draw new ones, because the source had already failed.

## Two tests of lessons, without a model

A card holds a few words for each component or team. The learned cards also use past mistakes. Compare only within a row: the two tests differ in task, method and baseline.

| Test | No cards | Learned cards | Cards without the mistakes | Requests |
| --- | ---: | ---: | ---: | ---: |
| MongoDB: [cards choose among the first five](top5.py) | 47 | 46 | 47 | 159 of the newest 168 in the history |
| Mozilla: cards replace the profiles of 20 teams | 65 | 62 | 62 | 202 development requests |

- **MongoDB:** the test stopped by its own rule and didn't open the development requests. How strongly the cards count was chosen on the same 159.
- **Mozilla,** an earlier source, was exploratory. Its baseline also reads Mozilla's own descriptions of the teams. We set it aside because 92 of its 119 teams had three solved cases or fewer. We found no open licence for its texts, so neither they nor those programs are here.
- **Mistakes shown at least five times hardly come back more than by chance.** On MongoDB 16 of 126 development misses repeat one. With the right components shuffled among the misses the average is 15.8.

## Limits

- **One closed panel.** Only 9 closed requests have a new component, too few for a second.
- **The choice saw counts from the closed period.** 185 of the 479 were settled before 2018 and helped to choose this unit, by number and balance. 287 were filed from 2018 on.
- **Not the whole job.** Single choices that stayed are the clearer cases. Nobody checked whether an account was a person.
- **The archive is public.** Inkling and the two readers may have read it in training.

## What reopens it

A specific way of learning lessons, its matched rival, and a decision that their difference would change, all named before anything is spent. The closed part stays unread until then.

## How to repeat it

Tested with Python 3.12 and pymongo 4.20.3. Only `scan.py` needs pymongo. **Work in an empty folder outside this repository,** because the output holds reports and answers. `HERE` is this folder.

1. Fetch the archive (5.8 GB, MD5 `02f85309d966092ea130ca0797aea795`).
2. `unzip -p ARCHIVE.zip "ThePublicJiraDataset/3. DataDump/mongodump-JiraReposAnon.archive" | gzip -dc | python3 HERE/scan.py` writes `cases.jsonl`, in about 11 minutes.
3. `python3 HERE/choose.py` names the unit.
4. `python3 HERE/split.py MongoDB/SERVER Component --write open closed` writes the parts, and `open/known.jsonl` with the day on which each open case was settled.
5. `python3 HERE/count.py open/history.jsonl open/dev.jsonl` scores the cheap programs.
6. `python3 HERE/replay.py open/history.jsonl open/dev.jsonl open/known.jsonl` counts repeated mistakes, and `python3 HERE/top5.py` with the same three files tests the cards.

The tests, `test_*.py`, use made-up cases only. No report is quoted here. The digests show that a file is the same, not when it was made.

| File | SHA-256 |
| --- | --- |
| `cases.jsonl` | `43355c1d0aef6e5b0e3ba1a89a13579d18ba4df4aeb89b0a9f7b1e6cc32d9bd0` |
| `open/history.jsonl` | `5faa8a818eb61834d59c0bd00e823f92afe9f1ecc18d0cbd16895315001daa04` |
| `open/dev.jsonl` | `2e0b0451972add8a303ac5d243b7fdd74f8dae1be4efffe4d0f56fa10aedb85f` |
| `closed/closed.jsonl` | `715d0e7a29df19fbbc29666a0a88fe1eaa4c7a9139d500e5cecd868575ce4097` |
