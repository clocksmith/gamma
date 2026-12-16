# Four examples plus two application rules cover all 36 known search requests

**The application replay handled all 36 requests on the old, new and restored tool without a single excess read.** It reused decisions from the four-example prompt and matched the result with eighteen examples. The same two rules with the late adapter got 31. Ordinary code plus prompting exhausts accuracy headroom on this fixture. This is a development result for the application. Self-Transform stays at Rung 2.

[Application comparison](LITERAL-TABLE.md) · [Recorded decisions on a physical GPU](CHAT-RESULT.md) · [Replay recipe](LITERAL.md) · [Hashed results](receipts/literal.json)

## Which change mattered?

1. The existing application can recognize a request that lacks a single supported search term and directory. Ask for clarification before delegating. This handled the twelve missing-term requests. In the original four-example run, three of those requests had led to a call the simulator blocked. All 24 other decisions under the newer vocabulary were already right.
2. The older interface cannot express shallow search. Interpret the request once under the richer vocabulary and let the existing compatibility code decline an unsupported search on the older tool. That fixed the remaining old-version miss on request four. Independently interpreting the same English under each tool had reached 35/36 after the first change.

The late adapter still missed five of the 24 requests containing a literal. The standalone English parser still read past the requested directory once. It is unsafe to substitute that parser for the demonstrated decisions.

## What this establishes

The two changes were proposed **after** seeing the original failures. We replayed the recorded choices against two actual, pinned tool implementations and an in-memory filesystem. No live tool saw a request. Two runs produced identical records for eight sources, two policies, 36 requests and three attempts each. A second simulator checked all 1,728 attempts, including file access counts, the exact result and the original result after reversal.

This replay did not regenerate any model output. It keeps the original physical scores intact, measures no new deployment time and makes no claim about unseen requests. Its directory and literal recognition cover three directories and six terms. It cannot resolve general free-form references or changing user intent. The separate [128-call extraction task](USUAL-RESULT.md) still requires the model to identify multiple fields and copy their precise values.
