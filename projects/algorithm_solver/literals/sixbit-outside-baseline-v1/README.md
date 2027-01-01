# Six-Bit outside solver comparison

The **original Canzar implementation** is the C++ Lagrangian branch-and-bound
engine in the [Google Code source archive](https://storage.googleapis.com/google-code-archive-source/v2/code.google.com/string-cover/source-archive.zip),
Git commit `1a63a54cd92542878b5f17639ccfa457afb54741`. The published source
archive SHA-256 is `0c72963ca7147ee0aec2fe48b8141cc11af930983c65c9f5d909468629a98b10`.
The stock executable splits inputs at newlines and removes control bytes.
The adapter supplies each file as an unmodified binary string. It assigns unit
cost to legal entries and cost strictly above the combined input length to
illegal ones before optimization. A legal parse uses at most the combined
input length in entries, so this penalty preserves every W2 decision at the
tested budgets. UTF-8 character boundaries are recognized before assigning
unit cost. The adapter also fixes one obsolete compiler include and logs
incumbents without changing the branching or bound algorithms. A floating
point optimality statement is solver-only evidence. Dictionaries are checked
by a separate byte-wise dynamic program.

The **SCIP exact-mode** arm is a separate implementation: our MPS adapter of
the published path-flow model and the independent SCIP 10.0.2 solver. The
model includes only eligible arcs. Selecting a token is binary. Given those
choices, a unit flow on each acyclic file graph exists exactly when each file
has a legal parse. No checked infeasibility result comes from a solver
message alone. The official arm64 macOS CLI supports exact mode. The
PySCIPOpt 6.3.0 wheel tested here did not expose the exact parameter. Exact
mode rejected the tested LP serialization; the MPS representation passed
qualification. See the [Canzar paper](https://epubs.siam.org/doi/10.1137/1.9781611972924.8)
and [SCIP exact mode](https://www.scipopt.org/scip/doc/html/EXACT.php).

## Reproduction

Use the following from this directory, keeping output outside the checkout.
The original compiler needs Boost headers and a C++14 toolchain. On Linux,
the paired runner also needs SciPy 1.15.2 and NumPy 1.26.4. On Orin, pin both
children using `taskset` at the parent, and choose an idle CPU.

```sh
curl -fL https://storage.googleapis.com/google-code-archive-source/v2/code.google.com/string-cover/source-archive.zip -o /tmp/string-cover.zip
python3 -B prepare_original.py /tmp/string-cover.zip /tmp/canzar-w2
python3 -B qualify_original.py --original /tmp/canzar-w2/original-w2 --out /tmp/canzar-qualify
taskset -c 10 python3 -B matched_panel.py --original /tmp/canzar-w2/original-w2 --out /tmp/outside-panel
# For a four-core run, add --shards 4 --shard {0,1,2,3} to four workers on distinct cores.
python3 -B summarize.py /tmp/outside-panel
python3 -B qualify.py --scip /path/to/scip --out /tmp/scip-qualify
python3 -B run_scip.py --scip /path/to/scip --out /tmp/scip-a08 --budgets 70 71 72
```

The frozen panel is 225 budget questions over 73 corpora, pinned at Gamma
`471cccb5f87ed7d67a0fbbc11042a6306a30e94d`. All 571 embedded file instances
match their frozen byte counts and hashes. Both arms compute an interval once
per corpus; no corpus is rerun for a repeated budget. Engines alternate
order, each with one logical CPU, a 60 s outer wall limit and a 4 GiB
memory limit. Time includes file preparation, model or interval construction,
process startup, solving and exporting the result. Independent witness and
proof replay is recorded separately. Both engines can retain checked
evidence found before a deadline. Canzar logs complete incumbents and BITS
writes an atomic snapshot after improving a bound or dictionary. The
wrapper also makes BITS honor the CPU inherited from the parent. The pilot
is retained but excluded because the frozen worker unconditionally moved
to CPU 0 while Canzar stayed on CPU 10. Four panel shards can run in
parallel on distinct CPUs. Each individual pair runs serially on the same
CPU, with order alternated within each shard.

## Six-file qualification

Both independent BITS checkers replayed the existing proof that 70 entries
cannot work. The separate byte checker replayed the three manuscript
dictionaries of size 72, 73 and 72. The initial A08 diagnostic on Orin gave
no new answer: BITS hit the wall deadline, and the original Canzar program
threw `std::bad_alloc` under the 4 GiB cap. Its CPU assignment differed between contenders. Exact SCIP reached its 4 GiB cap
at each of 70, 71 and 72 on the Mac. These are interruptions, not proofs of
infeasibility. They do not narrow the independently verified 71–72 interval.
The raw trial records and qualification checks are under `receipts/`.

At 71, raising the exact SCIP limit to 10,000 MiB and the time limit
to 120 s produced a timeout. This sensitivity run has no paired timing
claim.

## Completed comparisons

[Matched panel](receipts/panel/summary.json) · [Cold replay](receipts/panel/cold-replay.json) ·
[Fresh panel](receipts/fresh/summary.json) · [Runtime and binary identities](receipts/environment.json)

| Group stratum | File groups | Questions | Checked BITS | Checked Canzar | BITS only | Canzar only | Both checked | Neither checked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hard | 40 | 139 | 107 | 21 | 95 | 9 | 12 | 23 |
| Ordinary | 33 | 86 | 70 | 11 | 66 | 7 | 4 | 9 |
| All | 73 | 225 | 177 | 32 | 161 | 16 | 16 | 32 |

BITS produced 88 checked yes and 89 checked no verdicts. Canzar produced 32
checked yes verdicts and nine additional solver-reported no verdicts, all
agreeing with separately checked BITS no verdicts. Thus 152 BITS-only checked
questions had no external verdict. Canzar supplied a checked yes for 16
questions left open by BITS. At least one checked-only answer occurred in
66 groups for BITS and in nine for Canzar. A group can contribute to both
counts. There were zero conflicting verdicts.

The BITS processes completed in 45 groups, timed out in 26 and encountered
the memory cap in two. Canzar completed in 15, timed out in 18 and
encountered the memory cap in 40. A process can still earn a checked answer
from a retained pre-interruption dictionary or proof. The two
complete-invocation timings with identical nonempty sets of checked
decisions were H30 (11.29 versus 23.08 seconds) and OF19 (0.52 versus
1.22 seconds), BITS versus Canzar. These are individual cases.

The [corrected A08 pair](receipts/a08-matched/runs.jsonl) ran both engines on
Orin CPU 7 under the 60-second and 4-GiB limits. BITS checkpointed a proof
that ruled out 70. The original Canzar program ran out of memory before
retaining a legal dictionary. Both left 71 and 72 unresolved within their
run budgets. The existing 72-entry dictionary remains independently checked,
and the minimum remains 71 or 72.

The fresh test followed the [sealed selection rule](FRESH-PROTOCOL.doc.jsonl).
Seven new groups qualified. Across the five full-rank groups BITS checked
10 of 10 questions and Canzar checked one, with one additional concordant
solver-only no. Across two lower-rank groups the counts were four versus
zero checked answers. The original solver hit four time limits and two
memory limits. Only the picomatch pair qualified for the preregistered timing
comparison (0.51 versus 14.00 seconds); one pair is below the minimum of
three for a median. The cold replay checked the dictionaries and stronger
bounds in both ledger releases without invoking a solver.
