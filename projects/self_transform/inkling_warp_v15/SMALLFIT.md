# Are there two cheap places to fit the same behavior?

A packet masked after training tests dependence. Fitting within each mask independently tests which other sites can learn the behavior. We need the second answer before paying for a compiler. All work here uses the already studied Hemlock development set. It cannot qualify a new skill or confer a rung.

## Fixed common procedure

Follow [the CPU and scorer contract](MASK.md), one resident Inkling on Jupiter. Pin the same 16 training pairs, four validation pairs, 16 development prompts, 96-token cap, 15 originally successful retention questions and six threads. Keep all development answers and grading keys on Mars. No reserve is an input. Use DIRECT's two epochs of eight batches of two, full token cross entropy, exact forward on hard routing, clipped gradient norm 1 and Adam with epsilon 1e-9. Pick the lower validation loss after steps 8 and 16, earlier on ties. Verify the capped output derivative on the first batch. Replay only the written packet for development. Record the base digest after each fit step over the 96 source tensors, then check the full checkpoint and reference logits after releasing the intervention and request histories.

Each treatment is a temporary external binding. Remove it to undo. No extra checkpoint or restoration image. A packet carries an 8-byte header with treatment and schedule, the data below and SHA-256 over header and data. Static site addressing is in the published decoder. All executions charge the same base harness including its usual working precision. The tables count decoded FP32 parameter storage separately from transient activations, tape, caches and optimizer state. The original shared rank-one format used 15,944 B including the router template and additional site fields. Here shorter encodings get their actual charge.

Before any learned branch, run Arm V, the attribution and M9 forward screens. Follow SHORTCUT's own stop rule independently. All learning below is independent of the pulse method. Use fresh outputs for every run. At most 52 GiB peak RSS. A nonfinite, missing gradient, wrong hard-forward control, failed recovery, missing packet hash or provenance mismatch stops the affected comparison.

## M3 controls

Compare the ordinary graph stopped after two visits with and without the four standard demonstrations. Both run the original six tail layers. Use prior three-pass base, prompt and Q/K/V runs and the [frozen plain exits](SHORTCUT.md). The two-pass plain packet must reach 14 native with every fact. If it gets 12 or 13, allow exactly one two-pass 16-update Q/K/V refit starting from the saved int8 factors and real gains cast to FP32. Under 12 retires this refit. A shortened graph always starts from fresh state. These clocks screen costs, including the variable length of continuations. No speed claim until randomized matched-token replay reaches 0.85 of reference time per step, the full lifecycle clears its threshold and warm cached prompting, external refitting and optimized code all lose. Warm caching is a separate control if behavior survives.

## M2 fresh fits

Use seed 151901 and the original order for the first run in each family. Q/K/V gets two more seeds, 151902 and 151903, each shuffling each original epoch with Python Random using 31 times the seed plus the epoch number. Fresh templates draw independent rounded normal codes of standard deviation 32, clipped at ±127. Start every gain at zero and check unchanged factual logits. Use an identity backward surrogate for code rounding. Template steps use 6% of initial RMS. One gain unit gives initial outer-product RMS of 1% of source standard deviation, or 0.0002 in the packed expert output family where a direct dense standard deviation is unavailable. Step the normalized gains by 0.12 with bounds ±4. Store both signed byte vectors and a separate FP32 gain per site.

| Family | Intervention | Packet B |
|---|---|---:|
| Attention | Shared Q, K and V templates over 24 layers | 12,360 |
| Middle K/V | Only layers 6 through 17 | 6,792 |
| Gate | One rank-one correction to the 24 pre-sigmoid router projections | 2,568 |
| Down | Four shared expert output templates, each covering six consecutive layers. Apply to the 1,152-channel hidden vector of each selected expert before mixing | 13,960 |

A site family qualifies at 12/16 native and 15/15 kept. The attention reference must qualify on its worst seed with spread no larger than two requests. Other families are screens with one seed. Middle K/V and attention overlap and count only once. Fewer than two disjoint passes stop the circuit-choice claim. A positive result still needs replication and different comparative advantages on fresh tasks. A mask-ranking failure retires the predictor regardless of these fits.

## M5 selection without changing expert mixture weights

Treat only visits two and three in the core, execution slots 18 through 41, with 128 FP32 selection offsets per slot. No selection offset enters the mixture formula. Fit three training orders as above, starting from zero. Use an Adam step of 0.005, with each table re-centered after a step. Also fit a logit-offset control before sigmoid with the same 3,072 parameters and step 0.05. This control can change mixture weights as well. Evaluate each selection packet at FP32 (12,328 B) and after rounding each row to signed bytes using the smallest covering power-of-two step, with signed 16-bit exponents from −24 to 0 (3,160 B). Replay seed one and require identical factual logits, development output and ordered expert IDs.

The hard path sorts the real scores plus corrected bias and gathers exactly eight sigmoid weights. The gate, logit and bias arms get an additional backward-only path. Evaluate the eight nearest outsiders as well on the training forward. Divide the corrected scores' distance to the detached midpoint of numbers eight and nine by temperature, then apply sigmoid. Multiply by detached uncorrected probabilities, normalize to total eight and use the resulting derivative against detached expert vectors. Subtract the detached soft mixture coefficients from themselves before adding that term, so the forward contribution is zero. Anneal temperature geometrically from 0.025 to 0.005 over the sixteen steps. Hard evaluation never runs outsiders. The resulting gradient is a search heuristic, with no claim to be a derivative through discrete sorting.

Require the worst FP32 seed to reach 8/16 with all facts kept, and at least 20% individually flippable task decisions under a fact certificate. Best seed below four retires this bias family. A passing score would still need random and high-margin controls, same-backend order replication, physical Doppler selection checks, independent qualification and cross-trajectory protection before studying useful prefix reuse. A bias program has the same semantics implemented externally. No advantage follows from calling it an edit.

## Run and replay

Verify SMALLFIT.sha256 and its dependencies. Source the existing CPU launcher. Run `python3 -Bu smallfit.py NEW_DIR PHASE` for ordinary (23 min), conditional exitrefit (34 min), breadth (210 min) and router (165 min). These are caps for the individual phases. Use the same worker and restoration checks throughout. Keep predictions private. Grade every completed arm with the pinned score.py on Mars. Copy only the event log, final packet bytes and scorecards to receipts using the run prefix. Run `python3 -B fit_report.py PREFIX PHASE` to check the lineage, steps, recovery and independent grades.
