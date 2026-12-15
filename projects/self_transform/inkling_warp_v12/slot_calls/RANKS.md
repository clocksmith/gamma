# Complete calls on development data

All columns except the last two count requests out of 128. A correct call requires the action, all typed arguments in order, and termination within 48 tokens. The grammar allows whitespace next to separators. Literal equality does not. Retention uses 16 unrelated prompts without any retrieved examples.

|Method|Stopped|Parseable|Action|Fields|Literal|Complete|YES/NO|Full vocabulary|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|base|72|26|0|0|0|0|15|15|
|examples|128|127|94|49|42|42|15|15|
|r1|128|128|73|41|26|26|15|15|
|r2|128|128|90|42|30|30|15|15|
|r4|128|128|91|48|37|37|14|14|
|r8|128|128|93|48|37|37|15|15|
|r16|128|128|98|56|45|45|14|14|
|r32|128|128|96|58|46|46|14|14|

Rank 32 gained +9 calls (+7.03 percentage points) relative to rank four. The minimum is 20 additional calls. The best [outside generator](OUTSIDE.md) was features-features-one with 38 complete calls.

|Rank 32 compared with|Gained|Lost|Both right|Both wrong|Identical tokens|
|---|---:|---:|---:|---:|---:|
|base|46|0|0|82|0|
|examples|15|11|31|71|41|
|r1|22|2|24|80|48|
|r2|17|1|29|81|62|
|r4|11|2|35|80|68|
|r8|11|2|35|80|85|
|r16|7|6|39|76|91|
|features-features-one|17|9|29|73|42|

### Permission to fit the compact arms

- Outside procedures below 64 passed.
- Gain of at least 20 over rank four failed.
- Above unedited passed.
- Above four retrieved examples passed.
- Above every outside generator passed.
- At least 80% of fitting tokens passed.
- All originally correct probe decisions kept failed.

**Stop before fitting compact arms.**
The 192 reserved requests did not contribute to these scores. None of these comparisons awards a novelty claim.

## Optimization check

The unedited model got 1,795/3,611 fitting tokens with mean negative log likelihood 3.11172. The three-site SVD initialization cost 661.90 seconds including a full supervised pass. Training columns below are recomputed with frozen factors at update 96 under teacher forcing. Whole means every target position, including stop. Each time charges that initial pass.

|Rank|FP32 file B|Loss|Right tokens|Whole / 256|Fit s|Final check s|
|---:|---:|---:|---:|---:|---:|---:|
|1|64,560|0.32696|3,255|84|2579.1|402.5|
|2|129,072|0.28303|3,311|95|2581.1|407.4|
|4|258,096|0.23928|3,355|109|2583.4|363.6|
|8|516,144|0.20736|3,388|125|2581.0|390.5|
|16|1,032,240|0.18653|3,407|127|2576.6|410.1|
|32|2,064,432|0.17460|3,407|129|2581.8|368.3|

The first three site columns give the percentage of the initial loss gradient energy captured by its leading singular vectors. The last three are effective ranks of the final weight changes, computed as the exponential of entropy of normalized squared singular values. Neither quantity determines the rank needed for a behavior.

|Rank|L11 %|L17 %|L23 %|L11 effective|L17 effective|L23 effective|
|---:|---:|---:|---:|---:|---:|---:|
|1|77.13|68.63|89.91|1.00|1.00|1.00|
|2|82.30|84.89|96.50|1.07|1.28|1.65|
|4|89.14|90.65|98.96|1.76|1.27|1.60|
|8|95.01|95.50|99.52|1.98|1.77|1.77|
|16|97.76|97.79|99.77|1.74|1.82|1.40|
|32|99.04|99.09|99.90|1.41|1.55|1.28|

## CPU timing across two processes

Each row generated full outputs. The number of new tokens can differ. Repeated prefixes are shared within batches. Nodes count distinct prompt prefixes summed over batches. Cache is the largest allocated attention and convolution history for a batch, including indices. Retrieval is measured separately. Generation includes prompt and output passes plus host work inside the generation loop. This single order cannot resolve small differences in latency.

|Method|Input|Nodes|Emitted|History B|Retrieval s|Prefill s|Decode s|Generation s|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|base|8,682|1,926|4,197|860,357,880|0.000|85.20|319.13|404.71|
|examples|23,113|17,214|1,909|636,422,272|0.133|817.12|294.78|1113.12|
|r1|8,682|1,926|1,768|860,357,880|0.000|92.97|172.00|265.25|
|r2|8,682|1,926|1,754|860,357,880|0.000|91.00|158.72|250.12|
|r4|8,682|1,926|1,762|860,357,880|0.000|85.20|142.63|228.26|
|r8|8,682|1,926|1,752|860,357,880|0.000|97.14|170.37|267.92|
|r16|8,682|1,926|1,760|860,357,880|0.000|84.46|143.21|227.98|
|r32|8,682|1,926|1,775|860,357,880|0.000|88.61|159.20|248.20|

[The first generation batch was rejected](INTERRUPTION.md) after all six fits. All 14 file hashes matched on restart. The first process reached the freeze after 12225.82 s. The generation process took 5654.25 s. Elapsed through completion including the interruption was approximately 18060 s. Peak recorded RSS through fitting was 31,584,412 KiB and the generation high-water mark was 21,718,552 KiB.

Maximum cached versus direct prefix logit difference on 16 checks 4.14848e-05. Each unmerged fit kept the same three projection digests. All 16 full probe logit vectors returned bit for bit after clearing each arm. The checkpoint tensor digest matched at exit. These measurements involve no in-place edits or inverse timing.
