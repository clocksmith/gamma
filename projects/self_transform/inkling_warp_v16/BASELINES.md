# How much can a small text index learn while the user works?

**Measure what can be done without loading a model, from exactly the feedback available at each turn.** This is the first screen for the [twenty-job stream](ORDER.md). It neither selects a neural mechanism nor grants permission for a qualification trial.

## Before scoring

Use the independently written [grader](score.py). Pin jobs, items, both independent keys, adjudications and the input order before comparison. An unresolved reading may not vanish from the denominator. Report disagreement separately. Keep the conventions and final eight answers per job out of every learner. Judge two decisions together on all 160 final requests, count the two component scores and report every job, including losses. The other 320 requests receive feedback only after prediction. Use one CPU thread, no external calls and a limit of 60 seconds per job for adaptation. Record implementation, state, machine, preparation and execution costs. Check an independent process produces identical decisions.

## Controls

The [index](lexical.py) keeps the words and corrected answers for earlier items in that job. Compare a smoothed base rate, the closest item, four similarity-weighted neighbors and two ridge regressions. The dictionary, inverse document frequencies and similarities use only preceding text plus the current query. Use a deterministic vocabulary, unigrams, adjacent word pairs and within-word character substrings. Exclude author IDs from features. The adaptive control uses the method with the fewest mistakes on previous requests across the whole stream. Break ties in listed order. Commit both decisions before updating the error counts or adding an item.

For a further competitor, allow independently written application code to read exactly the public questions and the 16 examples per job, with no access to the final eight or the user's private definition. Report its preparation separately. This can be a harder rival than scoring a text index. All controls have the same output contract. No actual decisions are acted on.

## How it will be used

For planning, an illustrative one extra correct pair per twenty new requests is eight more successes in 160. If the strongest measured control scores 152 or higher the proposed eight-request improvement leaves no room below perfection. Do not spend GPU time pursuing that quality margin. When headroom exists, check the arithmetic again as additional rivals finish. This is a practical scale for planning. The adoption decision still requires a clearly better observed tradeoff under the complete ledger, independent new cases, uncertainty across jobs, and a separate hardware replay. No weak control or unmeasured rival can confer a win.
