# What changing the readout can buy

Let h be the 2,304-dimensional vector immediately before the vocabulary
projection. Input and output weights are distinct. Exchanging the YES and
NO weight at column j changes only their two logit contributions. Before
a common monotone output cap, the exact-real margin is

    m(mask) = sum_j (1 - 2 mask[j]) h[j] (w_yes[j] - w_no[j]).

One can therefore apply the mask to h at decision time instead. External
replay uses the captured float32 vector and one float32 row difference,
with float64 products and accumulation. A runtime exposing only text would
not provide this alternative. The identity need not preserve ties under
rounding and says nothing about inner-layer edits or sampling from the
whole vocabulary.

## Reversibility

EX06 identifies the manifest by 128 bits of its digest and includes both
token addresses and a 128-bit checksum. One bit per column selects a pair
of corresponding half words. The WebGPU shader uses XOR to exchange entire
bit patterns, so there is no numeric conversion. The second application
reads only the edited state and the same packet. No previous weight value
is needed. This is exact on the original two deployed FP16 rows. Hashing
covers both 4,608-byte rows only. The shader binds no other weight ranges.

## Cost boundaries

* Each packet is 332 bytes. The device mask is 288 bytes. No basis or row
  scales are shared. The executable code and existing model are required.
* Verification transfers 9,216 bytes per state in two staging buffers.
  Host buffers used to hash previous states are zeroed. The training
  trace includes a 9,216-byte derived difference and 9,216 bytes per
  hidden vector. These are unnecessary for rollback. Fit arrays hold
  additional float64 copies and working matrices. The full base trace
  includes evaluation features for offline checks, outside packet cost.
* A readout adapter uses a 2,304-element vector and intercept in float32,
  or 9,220 bytes. The solver fits an output contrast, equivalent to a
  rank-one update on an augmented input. It does not install a deep LoRA.
* The strategy prior has nine float64 losses per controller, with an
  additional nine for the scalar comparison. Both editors may reuse old
  labeled cases. Caching all 48 support vectors costs 442,368 bytes plus
  labels and identifiers. This is separate from storing the final packet.
* Time per verified change includes validation, upload, dispatch,
  synchronization, transfer and SHA-256. Reported CPU fitting times include
  the scalar-offset comparison. Base and edited request times include
  reading the final hidden vector. These are instrumented measurements.
  The experiment did not measure peak memory or a cached service.

## What could make a winner impossible before scoring?

Each block has a small set of prediction vectors, one per strategy.
Let d be the largest number of answers in which a vector differs from
the fixed editor on that block. The improvement in correct answers is at
most d, even for a selector with the answer key. Sum d across blocks.
If only r blocks admit any disagreement, flipping signs on all other
blocks cannot affect a paired test statistic that sums gains. At least
2 to the power minus r of the assignments preserve the observed gain,
so this is a lower bound on its inclusive one-sided p-value. Holm
adjustment can only increase it. This is a bound on a test statistic,
independent of whether a randomization test is scientifically justified
on one sequence with history. It needs no query labels.

The supplementary bounds were committed before scoring. The full menu
is evaluated offline, and both selected paths are verified against the GPU.
This diagnostic cannot establish how an unexecuted candidate rounds on the
GPU. An oracle with per-message masks also has strictly different information
from a learned block-level selector.

### Implementation size and shared state

The runnable JavaScript harness is 9,824 bytes and the WGSL shader is
529 bytes. The harness includes model opening, test prompts, checks and
recording, not just decoding. Both files depend on the existing Doppler
and WebGPU installations. Neither is included in the 332 bytes. The
host refit code and independent scorer are separate. The two answer
rows already occupy 9,216 device bytes. An empty mask incurs the same
instrumented dispatch and hash checks as a nonempty one. A production
dispatcher could skip that work. We have not measured that optimization.
