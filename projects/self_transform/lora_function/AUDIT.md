# Regime audit after two G4 targets: a thought already does what the adapters were picked for

**Stop choosing G4 targets by their gain over stock answering at once.** We picked character editing (#4) and evidence reconciliation (#7) for large gains their authors reported over stock at once. On our questions, stock after a thought matched or beat both adapters by far. The owner's bar, relayed on 2026-12-20, asks a replacement to "match stock thinking on fresh cases at lower total cost (including any fallback), or beat it at comparable cost, without hurting nearby abilities." No target picked this way can meet that bar by copying what its adapter does at once.

**What the parts screen changes, and what it does not.** On #7 the [parts screen](ceam/RESULT.md) found that blocks 6 to 17 of the adapter, alone, keep the ledger gain at once (32 of 40) and leave the thought alone. On the 60 nearby questions they open all 60 thoughts and get all 60 right, in 13.5% fewer decode steps than stock. So #7 is not a second miss, and the part to replace is half the adapter, not all of it. But stock after a thought still gets all 40 ledgers, so the gain at once is a fast mode. What a #7 replacement could still offer is the same 40 after a thought at lower cost, and that has not run.

## Why another target of the same kind would be misleading

- **Headroom below the thought.**
  - Characters: stock at once got 43 of 240, the adapter 61, stock after a thought 199.
  - Ledgers: stock at once 16 of 40, the adapter 30, blocks 6 to 17 alone 32, stock after a thought 40.
  - Swift's job questions: stock after a thought 238 of 240. The nearby questions: 60 of 60. The [helper screen](../helper_screen/RESULT.md): 474 to 477 of 480.
  - Each adapter closed part of the gap between answering at once and thinking. None closed all of it.
- **Cost.** The thought is what costs. On characters it took 47 times the adapter's decode steps at once and 13 times its serving time. On ledgers it took 42 times stock's steps at once and 3.3 times its time, because reading a ledger dominates an answer at once. An adapter that answers at once trades accuracy for that cost. The owner counts that as "a promising fast mode", not skill #1.
- **Damage.** With adapter 7 in, Inkling opens no thought at all: 0 of 60 against stock's 60. The parts screen puts that in blocks 18 to 23, so it can be left out. But an adapter screened only at once could hide the same thing.
- **Scale and authorship.** We drew every set so far from our own question makers, 40 to 240 questions each. None was written by someone else.
- **Budget.** No byte cap was set on either target, so neither miss came from a cap. The compact files for #4, 0.5 to 9.8 MB, tested mechanics only.
- **Rivals.** Thinking, examples in the prompt and simple settings have each matched or beaten an adapter here. A fallback router would also have to beat stock at once with the same router. No larger general model has been run as a rival on either set.

## Boundary for the next decision

1. **Screen stock's thought first.** Before an adapter runs, stock answers a fresh draw at once and after a thought. A target qualifies for a run in one of two cases:
   - stock after a thought leaves room, a gap the adapter's own claim could fill; or
   - the adapter's claim is cost, and stock's thought is the rival it must match at lower total cost.
2. **Use questions someone else wrote.** Prefer each adapter author's own public question maker or held-out set, drawn fresh, so builder, author and scorer stay apart.
3. **On #7 the claim is cost after a thought.** The next #7 run, if any, installs blocks 6 to 17 and lets Inkling think. It runs against stock's thought on a fresh draw. To pass, it must:
   - get as many ledgers right in fewer decode steps and less serving time;
   - keep the nearby questions.

   The few-shot control promised in [LOCATE.md](ceam/LOCATE.md) runs beside it. Nothing is fitted until then.
4. **Other candidates that fit, from the [ranking](ADAPTER_RANKING.md).**
   - WGSL logic repair has measured room: 44 of 48 after a thought, 27 at once, and no teacher yet.
   - State tracking (#3) claims thinking at fewer tokens on its own task, where the release's misses were replies cut off at 768 tokens.
   - Multi-hop lookup (#5) reports 77.67% against 51.33% for stock on deep held-out chains. Stock's thinking there is unknown.
   - Swift (#2) waits on separately authored questions below the ceiling.
5. **Charge the whole path.** Report total cost with any fallback, the replacement's size beside the adapter's, and nearby abilities after a thought.

**What stays:**
- every locked answer and grade above;
- the compact edit's exact undo on the real weights;
- the finding that keeping every direction removed the replacement's loops on 12 questions;
- the parts screen's map of adapter 7.

Self-Transform stays at Rung 2.
