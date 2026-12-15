# Does one reversed reading pass help a recurrent reader?

A forward state at "duck" cannot distinguish "I saw her duck under the beam" from "I saw her duck lay an egg" if its prefix tokens are identical. The full input is already available during tagging. Can we use one of the model's existing three passes to bring that evidence back, without a second copy of the sentence?

## Freeze before the first evaluation

Use the independently prepared [English Web Treebank](https://github.com/UniversalDependencies/UD_English-EWT) splits under [words](words/REPRODUCE.md), checked against [their hashes](words/SHA256SUMS). The local EWT source was already provisioned. This is an English UPOS development experiment using the training portion. Some of this public corpus could have occurred in pretraining. Keep the separate 200-document reserve, its seed and every earlier reserve closed. One distinct document per development sentence. Give the model only the 256 training and 64 selection examples with labels and the 80 development input sentences. Each input already has word boundaries. Never include a gold tag in the model's input. A different author supplied [the strict scorer](score_words.py). Score on Mars only after prediction hashes are recorded on Jupiter.

## A reversible change to the computation graph

Inkling visits 0–5, then 6–17 three times, then 18–23. It resets to a common anchor and passes selected messages between visits. On pass two only, index attention distances and all four convolution predecessor links as if the words were in reverse order. Preserve the subtoken order *inside* every word. Use the same row address on entry, exit, skip connections and feedback. Thus the middle pass sees a different directed graph while later layers know exactly where each word belongs. Each word is encoded with one leading space. No system instructions, generation, future target tokens, sentence mixing, checkpoint change or new layer. Use only with a complete observed input. Never use future answers for causal prediction.

For a permutation P mapping the canonical rows to reading order, each affected kernel uses the incidence pattern Pᵀ C P. The inverse rebinds the original graph. No inverse of the neural activations is claimed. Check the full model digest and probe logits after every arm, and identical first-pass feature hashes for runs with identical prefixes and arm-independent batching. Report materialized graph scratch, feature captures and runtime. The stored model in this CPU reference has FP32 work tensors.

## Controls and decision

| Arm | Reading order |
|---|---|
| forward | Original causal computation |
| mirror | Reverse by word on the second visit of the core |
| shuffle | Same visit, length-dependent hashed permutation of words |
| open | Same visit, attention sees both directions with absolute distances, original convolutions |
| allopen | Same bidirectional attention rule on all 48 steps |
| echo | Two copies with newline separator, classify the second, ordinary causal attention |
| backward | Read words right to left for the entire computation |
| lookahead | Sum normalized forward features at this word and one or two later, clamped at sentence end |
| twoway | Sum normalized forward and backward features at the same word, two full reads |

Use the same 9,968-byte serialized classifier and program format for every arm. Normalize each word-final state to length 48. Fit a 17-class linear readout at the ends of passes 1, 2, 3 and at final output. Use 80 deterministic full-batch Adam steps with the last 60 quantized to four values per coordinate as fixed in tag.py. Keep the best validation choice by exact sentences, then correct words, then lower loss, then first candidate. Do not pick on development. Include all 39,168 two-bit coefficients, 17 FP32 scales, 17 biases, eight-byte header and SHA-256. Recover predictions from the selected bytes. Cost the uncompressed training and reporting buffers separately.

Primary endpoint is entire sentences correct including punctuation. Secondary is correct words. Report paired rescues and regressions against each alternative. Require mirror to beat **both forward and shuffle by at least eight of 80** complete sentences to pursue this particular ordering as a useful mechanism. Require at least four more correct sentences than **each remaining control** to justify the cost of developing a full contest around it. A tie or lead under those thresholds closes the corresponding claim. No threshold change or new holdout follows a miss. The training host gets six CPU threads, no GPU, 52 GiB RAM ceiling, 2 GiB disk ceiling and a three-hour screen budget. Publish misses. Repeat the best claim from frozen inputs before promotion. The winning controls remain useful even when the hypothesis loses.

This screen cannot earn Rung 3. The graph can be programmed externally. It neither proves a unique advantage for in-place mutation nor demonstrates self-authorship. Full qualification would require fresh independent data, matched specialist training, whole-system memory and time, strong ordinary classifiers and sequence taggers, prompting, retrieval and equally resourced adapters. Relevant controls include [LLM2Vec](https://arxiv.org/abs/2404.05961) for bidirectionality and [sequence repetition](https://arxiv.org/abs/2601.17585) for rereading. The simple attention mask here implements only the mask change, without reproducing those full training recipes.
