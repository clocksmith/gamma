# Checkpoint anchors, CPU v2

New study. The v1 artifacts stay pinned at af6baec781. A CPU comparison is
authorized. No Jupiter, GPU, model download, paper edit or paid service.

## Qualification before opening cases

1. Reproduce v1's -25 and -166 margins. Using support only to select polarity,
   recover +64 and +156 with at most 512 bytes and exact rollback. Draw a
   fresh 64-bit seed after freezing. Require all 16 sparse, 16 Walsh and 16
   mixed 16×16 controls to correct a separate random probe and restore bytes.
   These are planted dictionary tests with the desired edit supplied.
2. Verify the Qwen3.5-0.8B text manifest, tokenizer and 18 shards. Test two
   overlapping edits to MLP down weights at physical layers 22 and 23. Use
   normalized activation keys from before the corresponding down projection.
   Only unmodified output rows and the final RMS gain supply the other factor.
   No downstream hidden state or gradient is required. Apply descending,
   unwind ascending. Rebuild remaining edits from base after any removal.
   Require A, B, AB and base to differ on each matrix, AB=BA, AB−A=B,
   BA−B=A and both final per-matrix hashes equal base, including row scales.
   Do not interpret this as constant-time independent unload.

## Independent single screen

The independent author froze cases and generator before access. The independent
scorer froze [criteria](criteria.md) and tests. No method changes after opening.
The two skills are pair formatting and inclusive last-byte arithmetic. Four
supports each. Each arm answers all 48 fresh prompts including retention.
Exact first line, greedy unrestricted vocabulary, append one ASCII space after
Answer:, stop at a newline, EOS or six tokens. Log caps. ICL prepends four
complete demonstrations. No query answer enters fitting, decoding or selection.

Scored programs edit only layer 23, with layers 22 and 23 on the same int16
row lattice for all arms (peak/16384 in FP32). Also generate the original
dequantized base separately. Cache activations only up to the last down
projection for identical prefixes. The implementation stores dense evaluation
copies and reuses prefixes to reduce CPU time. It measures accuracy and
reconstruction, not a memory or decode-speed win. CPU reference only, no
claim of token parity with a different runtime.

For each learned arm use the same four support prefills. Compare base and
both signs of one Frobenius-0.12 direction on each support, 12 sequence NLL
evaluations total. Minimize mean per-example mean target NLL including LF.
Ties favor base then positive. The two counterfactuals per example reuse
the exact upstream computation. No backprop. Select each support's highest
NLL target position and strongest alternative from base logits. Capture the
key at the **preceding** position, before the target is seen. Include the
whole teacher-forcing input in the recipe to reproduce shape and rounding.
Activations are causally masked. No differences of divergent traces.

- Anchor sums unit output contrasts (scaled by frozen gamma) times unit keys.
- Seed draws the same number of independent Gaussian factor pairs, fixed seed
  1789368711 plus layer. Coordinate restricts the anchor to its top 48 entries.
- Reset LoRA uses a fresh rank-one SVD of the support map via thin QR. Its
  factors stay FP32. This is a forward-only matched reset adapter, not Adam.
- ICL and unchanged base need no sign search. Count prompt lengths separately.
  All controls see at most the same four supports. Allocation is matched by
  score calls and recipe byte ceiling for the four fitted arms. It does not
  equate FLOPs, working RAM or ICL token counts.

The common recipe uses 40 header bytes (version/mode/sign/sites/count and
32-byte model fingerprint), then two bytes per anchor for length and position
plus 18 bits per input token and each of two output IDs, padded to whole
bytes per anchor. A 32-byte SHA-256 closes the packet. Drop trailing anchors
if over 512 bytes, still score all four supports. The fixed decoder, model,
tokenizer, Python library versions and numerical runtime are shared. The
seed arm carries the same records for accounting even though a seeded decoder
could omit them. Verify the selected effective matrix hash after reconstruction.
Report LoRA resident bytes separately. No hidden learned basis.

Use the independent gate unchanged. Require also no original-vs-lattice
base decision changes for promotion. Failure ends this version before a
proposer fork. A pass permits an independently confirmed shift study, never
a general transfer claim by itself. No tuning or replacing tasks after access.
