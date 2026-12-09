# Six-Bit blind encodings

Independent PB (OPB) and MaxSAT (WCNF) encodings of the shared-dictionary capacity problem, built as a
fair baseline **without reading the Six-Bit solver code or results**. The only inputs used were §1–2 of
`bits-sixbit-capacity-and-certificates/paper.md` (problem statement) and the preregistered instance
file that section links (Gamma `9ed28000`, `capacity-deficit-race-v1/instances-a.json`).

## Problem

Files `F` (strings of Unicode code points) and an optional byte cap `L`. A dictionary `D` is valid when
every file is a concatenation of entries of `D` and every entry is eligible:

- no entry equals a whole file;
- a single character is otherwise always eligible;
- a longer entry occurs as a substring of at least two distinct files and, when capped, has UTF-8
  length at most `L` bytes.

Minimise `|D|`, or decide `|D| <= K`. `sbenc/reference.py` states these rules directly; it shares no
code with the encoder and is used to replay every dictionary a solver returns.

## Encoding (`sbenc/encode.py`)

Variables: `x_s` per candidate entry, `c_{b,k}` per interior boundary of each unique block `b`,
`y_{b,i,j}` per eligible interval `[i, j)` inside `b`. Objective: `min sum x_s` (WCNF: soft unit `-x_s`, weight 1).

| Constraint | OPB | WCNF |
| --- | --- | --- |
| link | `x_s - y >= 0` | `-y v x_s` |
| parse | flow: per boundary `k`, `sum_j y_{k,j} = c_k` and `sum_i y_{i,k} = c_k`, with `c_0 = c_n = 1` | `c_k -> OR_j y_{k,j}`, `c_k -> OR_i y_{i,k}`, `y_{i,j} -> c_i`, `y_{i,j} -> c_j` |
| usage | `sum_{occ} y - x_s >= 0` | `-x_s v OR_{occ} y` |
| cover | `sum x_s >= 1` over entries covering a position (sets of at most 64) | same clause |
| merge (opt.) | `~y_{i,k} + ~y_{k,j} + ~x_{[i,j)} >= 1` for `j - i <= M` | same clause |
| budget (opt.) | `-sum x_s >= -K` | not used: compare the optimum with `K` |

### Soundness of each step

Write "the optimum is preserved" for: every valid dictionary of size `m` yields a satisfying
assignment with objective at most `m`, and every satisfying assignment yields a valid dictionary of
size at most its objective. Both directions are argued for the full combination of options.

1. **Candidate pruning.** Every segment of a parse is an interval of a file whose string is in `D`, so
   it is eligible. Only eligible strings that occur as an interval inside some block get an `x`.
   An entry that never occurs that way is never used, and deleting unused entries keeps `D` valid.
   Eligibility by the two-file and cap rules is closed under prefixes, so the candidates starting at a
   position form one run of lengths (computed by incremental string ids). The whole-file rule is
   applied per interval.
2. **Forced cuts and blocks.** A boundary that no eligible interval crosses is a cut in every parse,
   since every segment is eligible. A file therefore parses iff each block between forced cuts parses.
   This generalises the paper's adjacent-pair rule: any minimal non-eligible crossing counts.
3. **Block deduplication.** Whether a block parses depends only on its text and `D`, so each distinct
   block text is encoded once. On A08 this turns 145 blocks into 102.
4. **OPB flow.** The exact parse (cuts = parse boundaries, `y` = its segments) satisfies both
   equalities. Conversely, each cut node has in-degree and out-degree 1 (0 and `n` excepted), every
   other node has both 0, and the graph is acyclic, so the `y`s form exactly one path `0 -> n`.
   That path is a parse, and every segment has `x = 1`. The cuts are determined by `y`, so each
   parse has exactly one assignment, with no free `c` symmetry.
5. **WCNF reachability.** There are no at-most-one constraints (`--amo` adds them). From cut 0 there
   is a chosen segment to some `j` with `c_j = 1`; repeat until `n` (positions strictly increase).
   This gives a parse from entries with `x = 1`. The exact parse satisfies every clause.
6. **Usage (dominance).** Each entry in `D` must label a used segment. Given any valid `D` and parse
   `P`, `D' = {entries used in P}` is valid, satisfies usage, and `|D'| <= |D|`. This prunes junk
   `x = 1` in the decision version (`--K`). Turn it off with `--no-usage`.
7. **Cover clauses (implied).** Every position is covered by some segment whose string is in `D`, and
   that string is one of the candidates spanning the position inside its block. The clause holds in
   every model. Clauses are kept when the distinct-candidate set has at most `--cover-max` entries
   (default 64). They are deduplicated and subsumption-filtered. Those positions sit next to forced
   cuts, where the clauses give the core-guided and LP bounds direct hitting-set structure.
8. **Merge symmetry breaking (optional, `--merge-max M`).** Forbid adjacent segments `[i,k)`, `[k,j)`
   when `x_{[i,j)} = 1` and `j - i <= M`. Take a parse `P` with the fewest segments for `D`, then
   `D'` from step 6. Two adjacent segments of `P` whose concatenation is in `D'` could merge into a
   parse with fewer segments, so no such pair exists. `(D', P)` satisfies every constraint at once.
9. **Budget.** `sum x <= K` is the decision question itself.

Deliberately **not** included: linear-algebra (rank) bounds or anything from the paper's method
sections. This is the strongest generic PB/MaxSAT modelling I would build without them.

## Size on the 6-file instance (A08: six three.js `src/renderers/common/Storage*.js`, 10,367 bytes)

Analysis (`L = 160`): alphabet 73; 139 forced cuts; 145 blocks, 102 unique (10,274 code points);
390,092 candidate entries; 1,014,917 candidate intervals. Encoding takes 4.5 s and 0.93 GB RSS in Python.

| File | Variables | Constraints | Bytes |
| --- | ---: | ---: | ---: |
| `A08-L160.opb` (default options) | 1,415,182 | 1,426,148 (20,548 equalities, 590 cover) | 75,664,472 |
| `A08-L160.wcnf` (default options) | 1,415,182 | 3,453,131 hard + 390,092 soft (590 cover) | 91,238,737 |

Uncapped (`--L none`): 775,375 candidate entries, 1,809,753 intervals; OPB 2,595,301 variables /
2,606,267 constraints (140,827,037 bytes); WCNF 6,220,738 hard + 775,375 soft (171,964,523 bytes).

## Solvers (built locally, no sudo, under `~/.local/sixbit-blind-solvers`)

| Tool | Version / commit | Build |
| --- | --- | --- |
| RoundingSat | `master` `d4edbf7908a9bb951fd181940919e0f3ac7ab1ee` (2026-03-03), SoPlex 7.1.6 | CMake 4.2.3, Boost 1.87.0 headers via `b2 install` (`-DCMAKE_PREFIX_PATH=<boost>`) |
| VeriPB (for RoundingSat proofs) | 3.0.2, `74539020bfd1246dcd2eafc98694247d7f570937` | `cargo build --release` (Rust 1.100.1 via rustup, local `CARGO_HOME`) |
| certified-cgss (RC2/CGSS with VeriPB logging) | `7b49f63b3f179273ea697287b291529489a5a84e` (2026-04-27) | Python 3.12 venv, `setup.py install`, pybind11 include path |
| VeriPB (for CGSS proofs) | 2.3.0.post1 (VeriPB-archive `5c485722194cbd9422d3eb169c8e621ca82aeb17`) | pip in a Python 3.12 venv with Homebrew GMP |

There is no certified track in the MaxSAT Evaluation yet: the MSE 2026 slides list "introducing a
certified track" as future work. certified-cgss is the VeriPB-certified version of CGSS, an MSE
core-guided solver (Berg, Bogaerts, Nordström, Oertel, Vandesande, CADE 2023). Its proofs use the
older v2 syntax (`e ... <id>`), which VeriPB 3 rejects, so they are checked with VeriPB 2.3.0.
Known CGSS bug: it crashes (`TypeError` in `get_core`) when the hard clauses are trivially
contradictory. The encoder flags that case statically (`"feasible": false`), and RoundingSat proves it.

## Commands

```bash
S=~/.local/sixbit-blind-solvers
cd projects/sixbit-blind-encodings
python3 scripts/get_instance.py A08                       # -> instances/A08.json (hash-checked)
python3 -m sbenc.cli encode instances/A08.json --L 160 \
    --opb out/A08-L160.opb --wcnf out/A08-L160.wcnf --map out/A08-L160.map.json
# uncapped: --L none ; decision: --K 71 [--decision] ; options: --cover-max N --merge-max M --no-usage --amo

# PB, certified
$S/roundingsat/build/roundingsat out/A08-L160.opb --print-sol=1 --time-limit=1800 \
    --proof-log=out/rs.pbp > out/rs.log
$S/veripb/target/release/veripb out/A08-L160.opb out/rs.pbp

# MaxSAT, certified
$S/cgss-venv/bin/python $S/certified-cgss/examples/rc2.py -lxamW -T 1,16 -E 50,50 -vvv \
    out/A08-L160.wcnf out/cg.pbp > out/cg.log
$S/veripb2-venv/bin/veripb --wcnf out/A08-L160.wcnf out/cg.pbp

# replay a solver's dictionary against the reference rules
python3 -m sbenc.cli decode instances/A08.json --L 160 --map out/A08-L160.map.json --log out/rs.log
```

## Tests

`python3 tests/test_small.py --n 200 --seed 7 --proofs 60` generates random 2–4-file instances over
`{a,b}`, `{a,b,c}`, `{a,é}` and `{a,b,é}` (é is 2 bytes, which exercises the byte cap), with
`L ∈ {none, 1, 2, 3}`. It rotates three option sets (defaults; everything off; cover 1000 + merge 6 +
AMO). Each instance runs through both solvers. The optimum must equal exhaustive brute force over
`sbenc.reference`, the returned dictionary must replay, the encoder's static feasibility must agree,
and the first `--proofs` instances' proofs must verify with VeriPB at exactly the brute-force value
(`INF` when infeasible).

Results (2026-12-08):

| Run | Instances | Infeasible | Failures | Proofs verified |
| --- | ---: | ---: | ---: | --- |
| `--n 200 --seed 7 --proofs 60` | 200 | 40 | 0 | 105 / 120 (the other 15: CGSS crash on trivially infeasible input) |
| `--n 200 --seed 11 --proofs 40` (with é) | 200 | 41 | 0 | 70 / 80 (10 CGSS infeasible crashes) |
| `--n 40 --seed 3 --maxlen 9 --proofs 10` | 40 | 8 | 0 | 18 / 20 (2 CGSS infeasible crashes) |
