# Six-Bit to VeriPB: a faithful translator, and why it stops at small dimension

`sixbit_veripb.py` turns a Six-Bit rank certificate (`bits-rank/v1`: field and claimed rank) or a defect-tree certificate (`bits-defect-tree/v1`, the format of the published A08 proof) into two files: an OPB formula for one budget question and a VeriPB 3.0 proof that the formula has no solution. The translator does not judge the certificate. It writes the derivation the certificate describes, and VeriPB alone decides. A false or broken certificate leaves the last step short of `0 >= 1`, so VeriPB rejects it.

**Result:**
- On small inputs the translation is faithful. VeriPB accepted every valid certificate and rejected every certificate that claims a feasible budget is impossible.
- Its size grows exponentially with the dimension it has to certify. At the paper's scale (A08: rank 67, budget 70) it cannot be written out.
- An outside checker needs a rule for finite-field linear algebra (below).

## The formula (`Model.encode_opb`)

One variable `x_e` for each eligible entry that occurs inside a forced block. For each distinct forced block, a path-flow graph has one arc variable `y` per eligible interval. The constraints are:
- **Source:** some arc leaves offset 0.
- **Conservation:** at every interior offset, outgoing arcs ≥ incoming arcs.
- **Linking:** each arc implies its entry, `x_e + ~y >= 1`.
- **Budget:** `-Σ x_e >= -K`.

A solution exists exactly when some eligible dictionary of at most K entries spells every block. Files split into blocks at forced cuts, and no eligible entry crosses a cut, so this is the same as spelling every file. The encoding was written for the translator; the blind encodings are separate and are compared in PROTOCOL.md.

## The derivation

1. **Cut lemma (pure addition).** Take a functional z with z(v(s)) ≠ 0 for a block s, and let S be the offsets reachable from 0 using only arcs whose entry e has z(v(e)) = 0. Then:
   - The end of the block is not in S, by the concatenation identity.
   - Summing source and conservation over S, cancelling entering arcs with literal axioms and adding the linking constraints of the leaving arcs gives, after saturation, `Σ_{e: z(v(e))≠0} x_e >= 1`.
   - The same cut taken after one offset gives the clause "some entry covers this position".
2. **Spanning lemma (addition, division, rounding).** Let S be a space every dictionary on the current branch must span, of dimension m, and let w_e be each entry's coordinates on a dual basis of S. For a space Y of coefficient vectors, let A_Y be the entries some c ∈ Y does not annihilate.
   - Claim: `x(A_Y) >= dim Y`.
   - Base case (dim 1): the cut lemma.
   - Step: take the distinct hyperplanes `{c ∈ Y : c·w_e = 0}` over e ∈ A_Y (t ≥ 2 of them). Each entry of A_Y lies in A_H for all but one of them. Summing the t constraints and dividing by t−1 with rounding up gives `x(A_Y) >= dim Y`.
   - At Y = all of S, adding the budget constraint leaves `0 >= dim S − K`.
   - This is Chvátal–Gomory reasoning over the lattice of subspaces that the entry vectors generate.
3. **Tree (redundance, then the same lemmas).** At a branch position, the translator groups the covering entries by the subspace they add, exactly as the certificate's checker does. Each group gets a fresh literal g, defined by redundance in both directions: `g → OR(group)` and `OR(group) → g`.
   - **Inside a branch:** a functional that vanishes on the block span but not on the branch's subspace is justified by the first group on the path that it does not annihilate. Every entry of that group lies in A_z.
   - **At a leaf:** the spanning lemma on the leaf's space of dimension K+1 gives the clause "not all groups on this path".
   - **At an interior node:** the cover clause plus its children's clauses give the parent's clause.
   - **At the root:** contradiction.

Only `pol` (addition, literal axioms, division, saturation) and `red` (fresh literals) are used. The only `red` steps define fresh variables, so the proof keeps the formula's satisfiability, with no use of dominance or deletion.

## Validation (Jupiter, VeriPB 3.0.2 built from tag `3.0.2`, binary SHA-256 `aff04440…7247`)

The suite (`build_suite.py`, seed 1) has 689 small W2 corpora: five published gadgets, 400 mutations of them and 400 random block compositions. Exhaustive minima come from `capacity-complexity-v1/evaluate.py`. Six-Bit's own `capacity-ladder-v1/ladder.py` supplied every defect tree, and each was also accepted by the independent Six-Bit verifier. Results are in `validation-receipt.json`.

| Certificate | Claim | Count | VeriPB accepted |
|---|---|---:|---:|
| Rank, refuting rank − 1 | true | 587 | 587 |
| Six-Bit defect tree (86 single-leaf, 4 with a branch) | true | 90 | 90 |
| Rank certificate refuting the exhaustive minimum (a feasible budget) | false | 587 | 0 |
| Rank certificate refuting rank where rank is the minimum | false | 472 | 0 |
| Defect tree claiming the exhaustive minimum is impossible | false | 90 | 0 |
| Defect tree with one child deleted (claim still true, argument incomplete) | true claim, broken proof | 4 | 0 |
| Defect tree with one kernel coordinate changed | true claim, invalid kernel | 90 | 90 (not scored) |

All 677 valid certificates were accepted and all 1,153 false or incomplete ones were rejected, with zero mismatches. So a later rejection of a valid certificate would point at the checker or at scale, not at the translator.

The kernel corruption is a difference to report, not a failure. The translator recomputes every subspace from entry vectors, so a damaged kernel only changes how covers are grouped. The claim stays true and the proof stays valid. Six-Bit's own verifier rejects the same certificate because the kernel is not orthogonal to the blocks. The VeriPB translation therefore checks the claim, not the certificate's bookkeeping.

The deleted-child test covers only 4 trees, because the ladder emits few branching trees on corpora small enough for exhaustive ground truth.

## Scaling: where the translation stops

`scale_probe.py` translated rank certificates for the six A08 files cut to their first L characters (so rank grows with L), then the full A08 questions. The limit was 100,000 derived subspace bounds for prefixes and 2,000 for full A08.

| Input | Rank (dimension) | Entries | Subspace bounds | Proof bytes | VeriPB |
|---|---:|---:|---:|---:|---|
| A08 cut to 8 chars | 3 | 30 | 7 | 413 | accepted, 0.001 s |
| A08 cut to 10 chars | 7 | 50 | 255 | 9,534 | accepted, 0.002 s |
| A08 cut to 12 chars | 10 | 59 | 3,199 | 154,613 | accepted, 0.009 s |
| A08 cut to 13 chars | 11 | 63 | 16,703 | 1,011,189 | accepted, 0.094 s |
| A08 cut to 14 chars | 14 | 69 | > 100,000 (stopped) | n/a | n/a |
| Full A08, capped, rank part only | 67 | 390,092 | first level alone: 384,544 distinct hyperplanes, each a 66-dimensional instance of the same lemma | not attempted | n/a |

The full-A08 count comes from `top_family.py`, which writes no proof; translating at dimension 67 in pure Python did not reach 2,000 bounds in several minutes and was stopped. The translator's entry and block counts for A08 (390,092 entries, 102 distinct blocks) match the v1 PB encoding's 390,092 entry variables. The arc count differs slightly (1,014,917 against 1,015,125) because the translator deduplicates identical blocks.

Each added dimension multiplied the number of subspace bounds by about 2.3 to 5.2 on these inputs. The first prefix with rank 14 already passes 100,000 bounds. A08 needs dimension 67 for the rank part alone and 71 at the tree's leaves. This is not a translator inefficiency to tune away:
- **Cutting planes have no rule for dimension.** Turning "these vectors span an r-dimensional space" into a count needs the averaging over subspaces above, and the subspaces the entry vectors generate grow exponentially with r.
- **No native rule exists.** VeriPB 3.0.2 has no XOR, mod-p or rank rule. Gocht and Nordström's parity encoding covers GF(2) equations, not dimension counting.

## What an outside checker would need instead

Any one of these would let a third party check Six-Bit's certificates at paper scale:

1. **A linear-algebra rule in the checker.** For example, "given vectors over F_p and covering constraints of the cut-lemma form for every functional in a stated space, add `Σ x >= dim`". The checker would recompute the rank itself (polynomial: Gaussian elimination). This is a VeriPB extension and would need its own soundness argument. The cut lemma and the tree part already translate as above.
2. **A formally verified checker for the Six-Bit format** (for example in CakeML or Lean, in the style of CakePB). It would carry machine-checked proofs of Lemma 1 and Theorems 1–2 and an executable that replays `bits-defect-tree/v1`. Trust would then rest on the proof assistant, as it does for CakePB.
3. **An extended-resolution-style encoding of Gaussian elimination with extension variables.** It is polynomial in principle, but the natural encoding needs an elimination step per dimension over pairs of candidate entries. A08 has about 390,000 entries, so that is on the order of 10^13 extension variables, which is not practical. We have not built it.

Until one of these exists, Six-Bit's impossibility answers at paper scale rest on its own zero-shared-code verifier (`verify_independent.py`, `verify_peel.py`), not on VeriPB. PROTOCOL.md scores that trust base separately.

## Reproduce

```sh
python3 -B build_suite.py SUITE 1
python3 -B run_suite.py SUITE /path/to/veripb --timeout 60          # exit 1 on any mismatch
python3 -B scale_probe.py a08.json a08-tree.json /path/to/veripb OUT --limit 100000 --a08-limit 2000
python3 -B sixbit_veripb.py instance.json certificate.json out.opb out.pbp [--no-cap] [--max-subspaces N]
veripb out.opb out.pbp
```
