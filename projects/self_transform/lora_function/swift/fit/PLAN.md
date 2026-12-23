North-star link: G4 replaces a working LoRA with a compact change written into Inkling's stored weights. If [the fresh test](../fresh/PLAN.md) finds that `k256b4`, cut from Swift rank 4's change in the weights alone, does not stand in for rank 4, this cuts the same change by what the attention matrices really see.
Headroom check: on the first 120 development questions, `k256b4` kept 82.8% of rank 4's saving and left out 13.7% of its change in the weights ([write1](../write/RESULT.md)). A matrix's output moves only along the inputs it receives, so a cut measured on recorded inputs can hold more of what changes the answer in the same bytes.

# Draft: does a cut measured on recorded inputs keep more of rank 4 than the cut in the weights?

**Not run, decided 2026-12-22.** The fresh test ended in the outcome this draft waits for, but [rank 4 itself took more seconds than stock there, and no fewer steps than asking stock to be brief](../fresh/RESULT.md). Even an exact copy of rank 4 would fail, so no result here could change a decision. The method and its tests stay for a teacher whose saving is worth copying.

**Draft, not frozen.** It runs only if the fresh test ends with T1 and T2 holding and a check from 1 to 6 failing. It is then frozen, with any change noted, before it runs. Nothing here touches the 120 bin questions.

**The cut.** For a matrix with change D = B @ A, its output moves by D @ x. [weighted.py](weighted.py) keeps the directions of D that hold the most of the mean of |D @ x|², which is |D @ L|² for C = L @ Lᵀ, the inputs' mean second moment. It cuts D @ L = B @ (A @ L) by its SVD, maps each input direction back by L⁻¹, chooses directions across all 96 matrices by that measure, and chooses each code step and gain by it too. The file is [compact.py](../../compact.py)'s STLR format, so writing in and the exact undo are unchanged. With plain inputs it gives compact.py's file, and on made-up inputs that lie in a third of the dimensions it leaves out 2.8% of what the inputs see at 900 bytes, where compact.py leaves out 64% ([tests](test_weighted.py)).

**Inputs.** [record.py](record.py) reads each development question with rank 4 installed: the prompt, rank 4's own locked thought and the answer, in one pass, as think.serve fed them. Each thought must re-encode to its locked token hash. Every product with an attention matrix's transpose adds x xᵀ to that matrix's sum, and nothing else changes in the engine. The 240 [development questions](../more/requests.jsonl) are split in two:

- questions 121 to 240 give the moments the cut is fitted on;
- questions 1 to 120 give moments the cut does not see, to measure it on.

The moments are drawn from private thoughts, so they stay on Jupiter. Only their hashes and summaries are published.

**Files.** Weighted files at `k256b4`'s 262,080 bytes and at half and a quarter of that, with 4-bit codes. Beside each, compact.py's file of the same size. For every file, the share of rank 4's change it leaves out is reported in the weights, on the fitted moments, and on the unseen ones.

**Development check.** [write.py](../write/write.py), unchanged, answers the first 120 questions with the weighted files, read by [read.py](../write/read.py) beside `k256b4`'s locked write1 replies. The smallest weighted file that stands in by that rule goes to a fresh test in its own plan: a [staged screen](../../SCREEN.md) of stock, rank 4 and the file with [screen_bins.py](../../screen_bins.py) on a new private draw of bin questions, since the first 120 are opened by the six-arm run. Only `qualify` from its reader leads to the rivals, nearby questions and review. Questions 1 to 120 were not used to fit the cut, but the builder has read their key and chose `k256b4` on them, so this check chooses and claims nothing.

**Not here.** Fitting on the bin questions, any setting chosen from the fresh test's answers, and nonlinear functions.
