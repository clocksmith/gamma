North-star link: [G1 and G2](../README.md#g1-self-awareness) need work where Inkling, after a thought, is still wrong in a way that nothing shows.
Headroom check: unknown for our queries and lists. No model has answered them, and the old counts below come from other kinds of requests.

# Audit: we put off the screens of queries and lists

**We put both screens off until we have a follow-up test worth running.** Each would take 30 to 36 minutes. A pass would let us count what simple checks already catch, and it could show the first guesses. But after that G1 needs a new signal, and we have none. This audit ran no model. G1 and G2 stay open.

## What a pass would lead to

- **For G1, to a test without a candidate.** Inkling's internal signals gave [no useful gain in four tests](../error_signals/AUDIT.md). In the one on queries, the best list with them found 221 wrong ones, and the best without them 220. A new job with silent mistakes doesn't give us a new signal.
- **For G2, to a repair of guesses.** So far Inkling has guessed on none of 4 code requests in [the first screen](RESULT-1.md) and on none of eight [ledgers with no supported answer](../lora_function/ceam/RESULT.md). Each time the prompt allowed it to say so. These are few cases of two kinds, and queries may differ.

## What the old counts do and don't say

- **Queries:** after a thought, [20 of 120 finished public queries](../error_signals/GROUND.md) that returned rows were wrong. A looser grader accepts 7 of these 20. Reviewing the 30 longest thoughts already catches 11 of the 20, without any signal from inside. So at that price a perfect ranking could add at most 9.
- **Lists:** [one of four](../weak_spots/RESULT.md) was wrong.
- **They don't predict our screens.** Our requests tell Inkling to ask, and our queries spell out the columns and are marked on twelve databases. That changes what counts as a silent mistake. If each request independently had a one-in-four chance of a silent mistake, G1 would pass 59% of the time. If the two requests of a pair always fail together, it's 26%.
- **The hours in [the plan](PLAN.md#the-first-screen-if-the-owner-allows-a-run) are one example and no minimum.** They assume a certain gain of a new signal.

## Needless questions, an idea for G2

In the first screen Inkling asked needlessly on one whole request, and once more after its thought had been cut short. We leave out the one that was cut short. Then it asked five times, and four of the questions were needed. **So even a perfect choice saves one call in five there.** No saved answer shows whether Inkling gets the work right once it is told that nothing is missing.

## What would reopen it

1. **For G1:** a signal that isn't one of those already tested, with a reason why it should find mistakes that confidence misses. Then a job with enough silent mistakes is worth a screen.
2. **For G2:** a job where Inkling guesses although a fact is missing, or where it often asks needlessly and does the work right when told to go on.
3. **Longer real code changes** may be such a job for G1: of ten, 4 thoughts were cut short, and [2 of the 6 finished replies were silently wrong](../small_changes/RESULT.md). They need more time, so they need their own plan, price and yes.
