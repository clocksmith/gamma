# Triangle 6C development decision

**Pause pairwise token drafting. Use whole-candidate selection for the next digital comparison, with the binary chain as a control.** The token experiment found more candidate coverage but little usable ordering gain from pairwise scoring. The chain experiment converted more internal work into verified answers without changing its traffic, and still lost to an exact digital solver on reliability and interface efficiency. Both are shared-checkout development results.

## Qwen replay

The scorer froze its own source, A's method and both trace files before comparison. It checked 20 training and 10 evaluation tokenized prompts for exact duplicates and duplicate normalized text. Training had one seven-ID continuation. Available training positions were used, with absent positions masked. All evaluation continuations had 65 post-anchor IDs. The predictor received only `input`, `anchor` and `top` for each evaluation case. The scorer used the saved greedy continuation only to settle each proposed path and compute its support ceiling. Source inspection found no file access in the frozen method. A counterfactual test that replaces the evaluation answers and a mutation test that uses fresh input projections check the boundary. The shared checkout gave the seats access to the same files.

Here are totals for 64 draft positions and up to 64 IDs per candidate list. Each pair is **actual contiguous accepted draft IDs / support-oracle accepted draft IDs**. Add one target correction, bonus or next token per prompt for committed output. The anchor was already emitted.

| Arm | Prose, 4 prompts | Code, 4 prompts | Patterns, 2 prompts | Total |
| --- | ---: | ---: | ---: | ---: |
| Shared prefill | 0 / 4 | 0 / 3 | 0 / 1 | 0 / 8 |
| Equal-cap fixed prefill + copy | 0 / 4 | 0 / 3 | 65 / 65 | 65 / 72 |
| Expanded prefill + all prompt IDs | 0 / 4 | 0 / 3 | 65 / 65 | 65 / 72 |
| Position-specific unary | 4 / 21 | 14 / 154 | 0 / 128 | 18 / 303 |
| Position-specific, direct copy disabled | 6 / 22 | 14 / 99 | 0 / 64 | 20 / 185 |
| Position-specific, coupling 0.25 | 7 / 21 | 14 / 154 | 0 / 128 | 21 / 303 |
| Trained equal-cap fixed + lookup | 1 / 21 | 0 / 213 | 65 / 128 | 66 / 362 |
| Trained equal-cap fixed with the same positional ranks | 4 / 21 | 14 / 213 | 0 / 128 | 18 / 362 |
| Digital prompt lookup | 0 / 0 | 0 / 0 | 65 / 65 | 65 / 65 |

The bounded prefill + copy control fits prompt-copy IDs and prefill IDs into one list of the requested size. It keeps lookup tokens first, uses unused copy space for recent prompt IDs, and fills the list from prefill. The trained fixed comparator learns one prompt-conditioned shortlist from the same training evidence. Its lookup variant prefers admitted lookup IDs and falls back to its shared rank. The positional variant instead reuses A's unary ranks restricted to that fixed set, falling back to the lookup variant if there is no ranked overlap. Expanded prefill + copy has a larger set and is included to reproduce the earlier diagnostic. Digital lookup's support contains only its single path.

Zero coupling reproduced the unary path exactly at both widths and candidate caps. The three-token gain from coupling 0.25 came from one prose prompt (case 3, one accepted ID became four), with the same support oracle. One Python prompt accepted ten draft IDs in both unary and coupled paths. It retained all ten with the matched trained shared palette and positional ranking. At cap 64 the position-specific support ceiling trailed the trained shared list by 26 draft IDs at K=32 and by 59 at K=64. At cap 32 the position-specific ceiling was three IDs higher at each K, with the same actual accepted totals as the wider position-specific lists. A's independent training-only and pilot replays also found wider coverage from learned candidates and little actual gain from coupling. [Predictor evidence](predictor_notes.md)

The repeat prompt accounts for 64 of lookup's 65 accepted IDs at K=64. The counting prompt accounts for one. Two other continuations were exactly periodic across their saved output (one prose and one code), and the learning comparison has near-matched train/evaluation prompt templates. The coverage and ranking results are evidence for these captured continuations. An independent document and task-family split and more varied reference continuations would be needed to generalize.

| Draft width | Coupled committed / submitted positions | Prompt lookup committed / submitted positions | Target only committed / submitted positions |
| --- | ---: | ---: | ---: |
| 32 | 31 / 330 | 43 / 88 | 10 / 10 |
| 64 | 31 / 650 | 75 / 152 | 10 / 10 |

A full-width target call charges K + 1 positions. A submitted-path call charges the actual draft length + 1. The scorer also records positions through the first correction or bonus, which would require a verifier that can stop there. These are replay counts, with no decoder timing, cache-state replay or system energy measurement. The reported committed total includes one ordinary target token on a zero-match round. Only the accepted draft prefix measures work saved by drafting.

At K=64 and cap 64, the coupled arm's ten requests total 15,354 logical conditioning bits and 11,590 draft-return bits, about 869 bits per committed token. The separate optional feedback is 250 bits. This accounting uses 18-bit IDs and a seven-bit length field for draft/feedback. It assumes conditioning record lengths are conveyed out of band. Framing, training and resident state, weight values, calibration, logits, prefill, detector data and verification cost are additional. If silicon constructs and sends candidate ID palettes, the per-prompt charge is 74,176 bits for position-specific tables or 1,159 for the matched shared table, plus any weights and compiler work. Alternatively the medium must generate and rank its own palettes from the conditioning input. The report also gives the alternate index-coded return for a precomputed palette known to both ends. All data in this table are logical payload representations. Co-located digital lookup can avoid a separate interface.

## Whole-candidate challenge

B's independent digital simulation fits the emission and transition scores of a binary-chain model. It writes 24 local input bits once, evolves 16 families of eight correlated candidate lineages, then reads at most four whole candidates in one batch. A separate scoring routine verifies each returned candidate against the exact max-sum solution quality. Across four inputs and 32 paired seeds per input, the scorer replayed these counts with exact MAP as the acceptance condition.

| Updates per lineage | Biased terminal selection | Random terminal selection | Ideal selector, same noisy read | Exact max-sum |
| --- | ---: | ---: | ---: | ---: |
| 96 | 63 / 128 | 10 / 128 | 84 / 128 | 128 / 128 |
| 384 | 96 / 128 | 30 / 128 | 119 / 128 | 128 / 128 |
| 96, neutral dynamics | 0 / 128 | 0 / 128 | 0 / 128 | 128 / 128 |

Going from 96 to 384 updates quadrupled internal updates per attempt (6,912 to 27,648) without adding traffic. Mean useful endpoints rose from 3.30 to 10.55, spread across 1.97 to 6.84 families. At 384 updates, biased selection took 172 modeled bits per attempt and recovered 0.09375 answers per record crossing or 0.1875 per batched boundary phase. Exact max-sum took 49 bits and returned 0.5 on either boundary convention. The long run spent about 229 modeled bits per verified answer versus 49. These figures count common input/return traffic and candidate writes, terminal header and reads. The terminal selector itself scored about 96 surviving endpoints per attempt in the simulator. A medium would have to pay for equivalent internal selection, or charge a silicon scan in full. Four source inputs with repeated seeds exercise recovery variance, with limited task diversity.

At the same read policy, even perfect recovery still costs 172 bits and four phases per verified answer. More trajectories could close the sensitivity and yield gaps where a fixed read budget still sees better candidates. They cannot remove the fixed write/read overhead or give an exact solver additional latency to save. A whole-system race would require a task with expensive digital generation and sufficiently cheap internal selection, maintenance, decoding and verification. With observed success probabilities of 0.75 and 1.0, a population attempt would need to cost less than 0.75 times the exact digital attempt to win on answers per cost, before accounting for any separate fallback. For this chain, max-sum is linear in sequence length and already obtains the optimum.

Reducing the cap to one at 384 updates dropped recovery to 59/128 and traffic to 98 bits, with five record crossings and four batched phases per attempt. Relaxing the accepted score to within three points of the optimum raised recovery to 125/128 at cap four and the same 172 bits. That relaxation changes the useful-answer definition and would also allow a faster approximate digital comparator. [Population evidence](population_notes.md)

## Next discriminating comparison

Use a frozen learned local patch score to reconstruct masked regions in held-out binary layouts. Write the mask and observed cells once and score whole returned reconstructions with an independent pass against the agreed validity and reconstruction-quality criteria. Hold out layout families from training. Use exact optimization on the small instances, graph-cut decoding where the fitted objective admits it, and compare the strongest applicable structured solver and batched digital search on the larger instances. Choose the comparison workload only after measuring that useful answers require materially more digital work to find than to verify. That screens out a new version of the chain control.

Start with a digital replay at a fixed terminal read cap. Cross independent families and update budgets with biased, random and oracle selection. Measure the fraction of useful candidates before selection and after readout, distinct useful families, time and total work to a verified answer. Keep the mask write, initialization, internal updates, selector, reads, retries and verifier in the ledger, and evaluate cost bounds with their assumptions stated. Continue only where the measured digital search cost and the observed rare-read yield leave headroom for boundary and internal costs at the same useful-answer quality and reliability. This tests whether additional internal work can buy enough verified answers to pay for crossing the interface.

## Reproduce

From `projects/chemical_inference/autonomous` on Orin:

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES=''
PYTHON_BIN=~/.local/share/uv/python/cpython-3.12-linux-aarch64-gnu/bin/python3.12
"$PYTHON_BIN" -B -m unittest discover -p test_compare.py
"$PYTHON_BIN" -B compare.py freeze --train train.json --evaluation evaluation.json
set -o pipefail
"$PYTHON_BIN" -B compare.py score --train train.json --evaluation evaluation.json \
  --expect c0e2fd532b67416b9964a26c6ec6cb0a859b0ec39439f31e93f14c5fb6116686 | cmp - report.json
"$PYTHON_BIN" -B population.py --control standard --seeds 32 --gap 0 --read-cap 4
"$PYTHON_BIN" -B population.py --control long --seeds 32 --gap 0 --read-cap 4
"$PYTHON_BIN" -B population.py --control neutral --seeds 32 --gap 0 --read-cap 4
"$PYTHON_BIN" -B population.py --control long --seeds 32 --gap 0 --read-cap 1
"$PYTHON_BIN" -B population.py --control long --seeds 32 --gap 3 --read-cap 4
```

[The Qwen report](report.json) contains the frozen input hashes, grouping, per-prompt results, draft IDs, support hashes, position counts and bit ledgers. Its SHA-256 is `40f80898a12f059aabd1ce5ec3c0f2438b8509d4d35ece1b85713cbaa1b98aa4`. The replay matched byte-for-byte and rejected a wrong manifest hash. The independent population replay used [population.py](population.py) at SHA-256 `588586839ec41e448c679a9587b9550d214ee7d4903debf9bd972429ee78fee2`. From `projects/chemical_inference`, `"$PYTHON_BIN" -B run_checks.py` passed all 188 checks.
