# A bank of 170 outer experts lost the same function at both widths

**The simple four- and eight-expert rules solved 15 of 16. Both fitted rules solved 11.** The [requirement for GPU work](BANK.md) was 16. Stop this allocation. None of these numbers measures physical speed.

[Budget and response errors](BANK-TABLE.md) · [All capture and generation records](receipts/bank01.jsonl)

## Which answer failed?

Both simple programs missed wagon. It terminated but did not parse. Translation did not recover it in either arm. Both fitted programs also missed boulder, field, scale and yacht. The individual gains reduced calibration error relative to ordinary eight-expert weighting at **every layer**. Better local agreement still cost four complete solutions. These results concern one attention program and one familiar panel.

The bank allowed between eight and 23 available experts per outer layer. At each position we compared the original top eight with the eight highest available on the new input. The 55.66% overlap in the [four-expert arm](receipts/bank01_four.score.json) is measured **before** narrowing those eight to four. Inputs can diverge between arms. This is not the proportion of paths unchanged from the original full generation.

## Where the memory went

The 622 generation input positions in the training capture used different degrees of variety. In layer 18, thirteen entries covered 83.54% of the original choices. In layer 3, ten entries covered only 34.36%. Rechecking the count arrays for a common budget of 64 entries per layer, layer 18 would cover 100% and layer 2 about 92.4%. The separate [all-layer calculation](RESIDENT.md) spends the available memory across the 24 physical layers instead of reserving a full bank for each repeated layer. It was designed with the training counts and preliminary results here in view.

The unmodified prompt processing reproduced the first score vectors and all historical factual probes. They do not measure longer factual answers under this restriction. After each arm the entire model and the base factual logits recovered. Wall time 727.61 seconds including the full fit and control checks, six Jupiter CPU threads, peak RSS 21,617,264 KiB. Original development data only. Mars grades for [eight](receipts/bank01_eight.score.json), [pooled](receipts/bank01_pooled.score.json) and [individual](receipts/bank01_individual.score.json) accompany the four-expert record. Verify BANK-RESULT.sha256 and run the [offline recount](verify.sh).
