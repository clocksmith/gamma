# Half the expert weights suffice here after reading the question

**Each of four 7.835 GB expert sets solved all 16 development functions with full prompt processing. None qualified when used throughout the request.** A fixed set of 64 experts per layer was enough after the first answer token had been chosen. Eight of its answers changed text. All still passed their 324 input checks.

[Recorded comparisons](RESIDENT-TABLE.md) · [Prior decision rule](RESIDENT.md) · [CPU events](receipts/resident01.jsonl) · [Selected 424-byte mask](receipts/resident01_uniform.bin)

## What the split reveals

* The full model normally chooses eight of 128 experts at each of 48 visits. The uniform policy restricts it to eight of 64. Over 665 generation positions, 92.576% of the original eight at the **current** inputs were retained. The input states themselves can diverge as generation proceeds.
* Uniform throughout lost two of the 15 protected facts. Each contribution-based policy lost one. They stopped before code generation. Allocating by visit frequency kept all 15, but the [meter function](receipts/resident01_wholevisits.score.json) terminated without parsing. With the same set activated after the prompt, it worked.
* Every delayed arm reproduced the full first code score vectors and factual logits. The factual test ends there. It gives no protection guarantee for later tokens. Allocating by visit count changed the fewest texts, two. All four policies tied on execution. The specialized coverage objective offered no extra gain. Follow the original rule and use the uniform set first.

## What gets paid for

A 12,360-byte attention program plus the mask costs 12,784 B. The proposed permanent set occupies 7,835,222,016 expert bytes. The other half of the expert data has to remain accessible during full prompt processing. The CPU experiment enforced the selection rule over the existing model, with all expert data available. It measured neither a GPU allocation nor a service saving. The calibration covered 1,676 positions and cost 74.37 seconds including ranking. With every arm, verification and model setup, this worker ran for 989.22 seconds. Mars grading is additional.

The next test must give ordinary prompts and unadapted calibration the same option. Charge any fallback rows during full prompt processing and every change of layout. This is a distinct execution policy that changes outputs. It cannot replace exact placement silently. No reserve or live request was used.

Verify RESIDENT-RESULT.sha256, run python3 -B resident_report.py resident01 here and use [the public recount](verify.sh) for dependencies. Each arm restored the original whole-model and probe digests.
