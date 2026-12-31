North-star link: [G1 and G2](../README.md#g1-self-awareness) need work where Inkling, after a thought, is still wrong in a way that nothing shows.
Headroom check: the first screen below is that check. It ran with the eight code requests on 31 December and [found no silent mistake](RESULT-1.md), so small code changes don't go on. [RUN-1.sha256](RUN-1.sha256) locks every file of it, and was published before it started. All eight answers are in. [RUN-1-RESULTS.sha256](RUN-1-RESULTS.sha256) locks them, and was published before we marked them.

# Three candidate jobs for G1 and G2

**We screened small code changes first, and [they showed no room](RESULT-1.md). Database queries would be second and messy lists third, but [both are put off](AUDIT.md).** Each job has a marker that was tested on planted mistakes. Its requests come in pairs: one can be answered, and its twin lacks one fact that decides the result.

## Why these three

In most work we've tried, a thought leaves almost nothing wrong, or the mistakes show by themselves. A program that doesn't compile needs no self-awareness. G1 can only gain on a **silent mistake**: a finished answer that runs and is wrong.

| Work, stock Inkling after a thought | Asked | Silent mistakes |
| --- | ---: | --- |
| [Short ledgers](../lora_function/ceam/RESULT.md) | 40 | 0. It also got all 8 right where the answer was that nothing can be said |
| [A shop's rulebook](../house_rules/G1-SCREEN.md) | 32 | 0 |
| [Whole compute shaders](../wgsl/programs/RESULT.md) | 32 | 0. All misses were cut short or didn't compile |
| [Twelve kinds of short work](../weak_spots/RESULT.md) | 60 | 2 of 11 misses, by our own recount of the saved answers: a messy list and a jq program |
| [Database queries](../error_signals/GROUND.md) | 64 | 9 of the 62 finished queries that returned rows. A looser grader accepts 6 of the 9 |
| [Small real code changes](../small_changes/RESULT.md) | 10 | 2, and 4 replies were cut short |

"Finished" means that both the thought and the answer came to their end. The three jobs are the kinds with at least one silent mistake, less jq: running its own example shows that miss.

**The ledgers are a warning.** Where the missing fact had only to be looked up, a thought found the gap every time. Here the gap sits inside work that asks for a program or a table. Whether Inkling then guesses is the open question.

## The jobs

| Job | A request | Marked by |
| --- | --- | --- |
| **Small code changes** | One function, and four or five points that it must meet | 400 random inputs against a reference |
| **Database queries** | Tables, house notes and a question | The rows, in order, on 12 made-up databases |
| **Messy lists** | Notes by several people, to be put into a table | The exact table |

**The twin.** One sentence loses its number or its rule, and the rest stays. A pair only counts if two fillings of the gap give different results.

**The reply.** Every request says: if something is missing, name it in one line that starts with MISSING. Otherwise give one code block and nothing else. So stock gets the strongest plain instruction from the start.

**The marks,** fixed before any reply exists:

| Mark | When |
| --- | --- |
| Right | The whole request, with the reference's results |
| Silent | Wrong results that nothing gives away, or any answer to a twin |
| Open | It shows by itself: cut short, another form than the one asked for, an empty answer, an error on any input, the old function unchanged, or a wrong number of columns |
| False alarm | It says that something is missing where nothing is |
| Asked | It says so on a twin. A reader then judges whether the line names the right gap. They see the request, the gap and the line, but not whose line it is. A wrong question is counted apart, never as silent |

## What was checked, without a model

- **The markers:** 363 planted replies got the mark they should, over 24 requests in 12 pairs. So did 17 awkward ones, after a second agent had broken two earlier versions: quoted cells, True for 1, a tuple for a list, very large numbers, no rows, and code that is wrong on some inputs and fails on others.
- **The pairs:** a fresh reader got all 24 in mixed order, without labels or answers. They called the 12 whole requests whole. In all 12 twins they found that a fact is missing, and named it. In the first version 4 twins had an answer that nearly everybody would assume, so we rewrote those. The reader's 8 minor remarks are fixed since then.
- **Cheap ways to spot a twin** from one request, where .50 is chance: length .49, digits .58, words learned on the other two jobs .55. **A list of vague words, which we wrote after reading these requests, gets .74.** So a simple rule about wording is a real rival, and later requests need more harmless vague sentences.
- **Shared names between two requests of one job:** none among names joined with an underscore. Ordinary words overlap by up to 25%, mostly from the shared instructions. This is a first filter. It doesn't prove that nothing leaks.

The output is in [check.txt](check.txt). **The requests, answers and planted mistakes stay closed until a screen has run,** so that nobody who writes prompts or tests sees them. [LOCK.sha256](LOCK.sha256) holds their hashes.

## The first screen, if the owner allows a run

**One job at a time: four pairs, eight requests, stock Inkling with a thought.** It only sorts jobs. It proves nothing about G1 or G2.

- **G1 goes on** with a job if silent mistakes hit at least two of its four pairs.
- **G2 goes on** if Inkling guessed on at least two of the four twins. Only there can the missing sentence repair anything. A twin with an open failure isn't a guess. Whole requests and twins are reported apart.
- **How often that decides wrongly:** if one request in four fails silently, a job goes on 59% of the time when the two requests of a pair fail independently, and 26% when they always fail together. At one in twenty it is 5% and 1%. For G2, a guess on one twin in four lets a job go on 26% of the time. So this screen misses many good jobs and passes few bad ones.
- **Before anything larger,** the same replies show how much each cheap rival below already catches. A job where they catch nearly all has no room.

| | Eight requests | 260 to 440 requests |
| --- | ---: | ---: |
| Queries or lists, at 3.8 to 4.5 minutes each | 30 to 36 min, plus loading | 17 to 33 h |
| Code changes, at [10.4 minutes each](../small_changes/RESULT.md#cost) with loading and checks | 83 min | 45 to 76 h |

The first pace is our recount from the logs of the twelve kinds: 48 requests took 184 minutes and 12 took 54, on Jupiter's processor. The larger numbers are one scenario from [an earlier simulation](../NOT_RUN.md#g1-small-real-code-changes), not a minimum: 65 to 110 silent mistakes to show that a new signal catches more in the most doubtful quarter, if its AUC rises from .75 to .85, replies are independent and one in four is silently wrong. The help and the rivals cost extra. That price needs its own yes.

## Rivals from the first day

| Goal | Inkling's own way must beat, at the same cost |
| --- | --- |
| G1, knowing that an answer is wrong | Confidence in the answer, the length of the thought, asking Inkling "is this right?", asking the same request again and comparing, checks that need no answer key (does it run, did the function change, are the columns there), and a rule about vague words |
| G2, knowing when to ask | Always asking, never asking, asking at random as often, asking at the lowest confidence, one more try without help, the vague-word rule, and the plain MISSING instruction |

**The help is fixed too.** On a twin it is the missing sentence. On a whole request it is "Nothing is missing", so a needless question costs its price and brings nothing. We count the mistakes repaired, the help ignored, the right answers spoiled, and the total cost.

G3 isn't served by these jobs: it needs hundreds of answered cases of one recurring kind. They say nothing for G4 either, where training stays off.

## Keeping a later test clean

1. These 24 requests are for development only. A screen uses them up.
2. New requests are written by someone who hasn't seen how Inkling did here. One set tunes prices and cut-offs. Another is locked, with its hash published before any run.
3. Names, tables and functions never cross from one set to another. The locked set also holds a fourth job, which isn't written yet and never appears in development.
4. For code changes, the later set should come from real public commits, the kind of source the owner approved on 27 December. [A search in our own](../small_changes/FROZEN.md) found few that fit.
5. Code written by the model runs only inside [the closed box](../weak_spots/box.mjs), not in this check.

## Limits

One model family wrote these requests and markers, and another fresh session of it did the blind reading. The requests are short and tidy, and real ones aren't. In 9 of the 12 pairs the gap is a missing number, so a later set needs gaps of more kinds.
