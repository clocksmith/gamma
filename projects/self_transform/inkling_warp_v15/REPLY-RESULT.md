# A declaration lets the specialist start after the whole prompt

**The ordinary model solved 14 of 16 functions given the declaration. Turning on the scheduled attention specialist at the first answer input raised this to 16, while every recorded prompt state and first prediction matched the ordinary run.** Four examples already solved all 16. This is a way to avoid replaying the prompt on this development set. It establishes no serving advantage.

[Paired results](REPLY-TABLE.md) · [Frozen decision](REPLY.md) · [Events](receipts/reply01.jsonl) · [Ordinary starts](ONSET-RESULT.md)

The program supplied a declaration through the opening brace from the request. It contained no implementation. The 15,944-byte correction then fixed two errors and lost no previously working answer. On **star**, the previous answer took the wrong side of a comparison, passing 22 of 324 inputs. The new answer passed all 324. On **cliff**, the new function passed the grammar and all 324 inputs. An earlier after-the-fact brace repair could already recover cliff. Only one gain remains against that repaired control.

The [3,440-byte value correction](receipts/reply01_smallheader.score.json) also fixed star. Its cliff output was byte-identical to the ordinary failure. Only the [larger correction](receipts/reply01_fullheader.score.json) qualified under the original scoring rule. Starting with just the literal fn led to 1/16 for the larger and zero for the smaller program. Both ingredients mattered for this result.

The 133 declaration tokens counted against the original output budgets. The worker spent 661.79 seconds on setup, four conditions and checks, with peak RSS 21,415,088 KiB. The correction used external calls. We checked the first logits, valid KV history and convolution state before it started, then the model and factual logits after removal. The 15 factual predictions preceded the intervention. They do not test continuing a conversation while it is active.

A real switch would also pay for selecting the program and handling the generated history afterward. A conventional delayed adapter can use the very same declaration. Replaying these questions cannot decide between them. No further comparison on this set counts as fresh evidence.
