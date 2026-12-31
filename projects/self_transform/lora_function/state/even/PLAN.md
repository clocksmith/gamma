North-star link: G4 replaces a working LoRA with a compact change written into Inkling's stored weights. [GOALS.md](../../../README.md#project-goals) lets us call that the best choice only against rivals of equal size. Here `k512b4`, the 524,160-byte file of the [fresh test](../fresh/PLAN.md), faces #3 cut the ordinary way to the same size.
Headroom check: on 60 open questions `k512b4` got 60 right in 14,745 steps, 282 more than #3 whole. So an ordinary cut can take at most about 282 steps fewer than the file unless it beats #3 itself. The closest one leaves out 28.5% of #3's squared change and `k512b4` 25.9%. **A tie is a likely outcome, and after a tie the file is not shown to be the best choice at its size.**

# Is `k512b4` better than #3 cut the ordinary way to its size?

**Frozen before the fresh test's key was opened.** The rivals below were made from #3's weights alone, before anyone read an answer from that test, so nothing in it could shape them.

**What is new in the file, and what is not.** `k512b4` holds #3's own strongest directions in small codes. Kept beside the weights as a LoRA, those directions would make the same change up to rounding. So this does not ask whether writing beats a LoRA in what it answers. It asks whether our way of cutting beats the usual one: `k512b4` gives each of 114 matrices from 1 to 5 directions, by how much change each holds a byte. An ordinary small LoRA has one rank everywhere.

**The rivals.** One rank over #3's 120 matrices is 482,304 numbers, so a file no larger than `k512b4` has room for rank times bits equal to 8 and no more. That leaves four shapes, and all four are rivals. A fifth, `r3b3`, is 4% larger than `k512b4`, so that a win cannot be put down to the file's few extra bytes. [even.py](even.py) cuts them with [compact.py](../../compact.py)'s own coder, which fits each step and gain, so they are at least as close to #3 as with ordinary rounding.

| File | Rank | Bits | Bytes | Directions | Share of the squared change left out | SHA-256 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `r2b4` | 2 | 4 | 484,264 | 240 | 28.5% | `52be6419…` |
| `r3b3` | 3 | 3 | 545,032 | 360 | 27.1% | `eb6a20cc…` |
| `r1b8` | 1 | 8 | 483,784 | 120 | 38.9% | `704227c9…` |
| `r4b2` | 4 | 2 | 485,224 | 480 | 43.4% | `c079b8a7…` |
| `r8b1` | 8 | 1 | 487,144 | 960 | 60.3% | `d7694547…` |
| `k512b4` | 1 to 5 | 4 | 524,160 | 242 | 25.9% | `a59dee0a…` |

The four are 7% to 8% smaller than the file, since the next whole rank does not fit. `r2b4` still has 240 directions to the file's 242.

**The run.** Only if the fresh test's stage 1 says `qualify`. [bins.py](../../bins.py), pinned and unchanged, asks one rival the same 120 questions, written in the way `k512b4` was: same prompt, level 0.1, window 1152, 64 answer tokens, greedy. `k512b4`, #3 and stock keep their stage 1 replies. Seconds are not compared, so these runs may share the machine with stage 2.

**The closest rival goes first.** `r2b4` runs alone. If the file does not beat it, the question is answered and the others do not run. If it does, all four of them run.

**One rule for each rival.** The file **beats** a rival if either holds:

- the rival is more than 3 net losses behind stock, so it lost the skill;
- the file takes fewer steps, in total and with the middle 95% of the mean gap a question below zero over 10,000 resamples of the 20 sets, and is at most 3 net losses behind the rival.

Otherwise the file **loses to** a rival that takes fewer steps by the same test, and **ties with** any other.

**Locked first.** `read.py lock` holds each run to this plan without the key and prints one digest, which is published before the run is read. [read.py](read.py) refuses a run whose receipt names another file, other questions, prompts, settings or weights. It also holds each run to the exact number of stored weights that its file moves, which was worked out from the checkpoint before any run. A receipt does not name every module that the runner loads. The launcher checks those against EVEN.sha256.

**Changed 2026-12-23, after stage 1 was graded and before any rival answered a question.** [Stage 1 said `stop`](../fresh/RESULT.md): the file matched #3 and kept its saving, but got one fewer right than stock. This plan was to run only after `qualify`. The rivals now run anyway, on the same 120 questions, because the owner asked for the comparison to be finished and because it says which file of this size is worth another blind test. The rivals, their order, the rule and the lock are unchanged. The reader now needs every stage 1 check but the match with stock, and it prints stage 1's outcome beside the verdict. The file's answers were known when this was decided, and no rival's were. No outcome here makes up for the miss in stage 1.

## Outcomes

- **The file beats all five:** cutting by strength beats one rank everywhere at this size, on this skill.
- **It beats the four but not `r3b3`:** it beats every ordinary cut no larger than itself, and one 4% larger does as well or better. The result says both.
- **It ties with or loses to one of the four:** an ordinary cut this small does as well or better. G4's first result can still stand, since it needs no rival of equal size, but the file is not called the best choice. The result says so in its first line.

## The full cost, reported either way

| | Written into the weights | Merged by [our installer](../../char/adapter.py), as #3 is here | Kept apart |
| --- | --- | --- | --- |
| Extra memory in use | none | a second copy of the 120 matrices, 1,896,873,984 bytes | its own small matrices |
| Extra work a step | none | none | two more products a matrix, not measured here |
| In and out | about 5.3 s a batch in the size test | about 0.2 s a batch for #3 whole | not measured here |
| Undo | exact, by taking the same steps back | exact, by putting the old matrices back | nothing to undo |

These are costs of how a change is installed, not of which cut it is. `k512b4` and `r2b4` can both go in any of the three ways, and both are written in here. On disk `k512b4` takes 524,160 bytes and `r2b4` 484,264. Both need #3's training first, then a cut that asks no questions. **So after a tie, the ordinary cut is as good and smaller.** The result fills this table with the numbers stage 1 measures.

## Not settled here

**A LoRA trained at this size.** Both kinds of cut start from a rank-16 LoRA. Training at rank 1 or 2 from the start could do better than either. The author reports that their [public recipe](https://github.com/ericzhou12/halo/tree/c074088f07ec178ec424f24745a26b853947cf7e/competition/state_tracking) trained #3 in 33 minutes on one H200. This matters only if the file beats the cuts. It would need a rented GPU, so it then gets its own plan and the owner's approval. Until it has run, even a win here is only a win over cuts of #3.

**Other limits.** `k512b4` was the smallest of four sizes to pass a check on open questions. The rivals had no such check. They are not asked the nearby questions. One skill, one wording and one level of effort, as in the fresh test.

**Runs.** EVEN.sha256 pins every input. Those it shares with the fresh test have the same hashes. [even.sh](even.sh) waits for more than 64,000,000 kB of free memory, then checks them. A process that dies from an outside cause is run again unchanged in a new folder, and the result says so. A stop by one of the worker's own checks is a result.
