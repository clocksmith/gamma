# Adaptive Capacity-Aware Routing in Sparse Mixture-of-Experts Transformers. Abstract: We study dynamic top-k routing policies that vary active expert counts per token to reduce inference latency without sacrificing language modeling quality.

Headline Accuracy Claim. Across our core English reasoning suite (MMLU-Pro, GSM8K, and BBH), Adaptive-TopK matches dense-equivalent quality while reducing average active FLOPs per token by 34% compared to fixed top-2 routing.

Throughput and Latency Setup. All latency benchmarks are measured at batch size 16 on 8x H100 GPUs with sequence length 2048 using FP16 weights and fused MoE kernels.

Router Architecture. Each MoE layer uses a lightweight linear gate producing softmax probabilities over 16 experts, followed by a learned threshold parameter tau initialized at 0.15.

Load-Balancing Loss. During pretraining, we add an auxiliary load-balancing loss weighted at 0.01 to prevent expert collapse across tokens in a micro-batch.

Training Corpus and Compute. All models are trained for 400B tokens on a deduplicated web, code, and scientific text corpus using AdamW with cosine decay.

Baseline Models. We compare against a dense 7B model, a fixed top-2 16x1B MoE model, and an expert-choice MoE model matched on total parameter count.

Evaluation Protocol. Downstream benchmarks are evaluated zero-shot for MMLU-Pro and 5-shot for GSM8K using greedy decoding and standardized prompt templates.

Memory Footprint Analysis. All 16 experts remain resident in GPU HBM rather than offloaded to CPU RAM because PCIe Gen4 host-to-device bandwidth is too slow for per-token expert paging; savings come solely from active compute and KV-cache-independent FFN latency.

Ablation on Gate Initialization. Initializing tau above 0.30 causes early under-routing to a single expert and slows convergence by roughly 12% in the first 50B tokens.

Latency Scaling with Batch Size. At batch size 16, Adaptive-TopK achieves a 1.31x end-to-end token throughput speedup over fixed top-2 routing.

Note on Toy Synthetic Parity Benchmarks. In an exploratory synthetic bit-parity diagnostic (Appendix A.1), Adaptive-TopK showed unstable gate oscillations when trained without layer normalization. Because production language models always include pre-norm layers, this synthetic instability does not affect the main English reasoning suite results.

Limitation on Low-Resource Multilingual and Code-Switching Tasks. Section 6.2 Error Analysis: Contrary to the parity observed on English reasoning, on low-resource multilingual translation and code-switching benchmarks Adaptive-TopK drops 4.8 points below fixed top-2 routing because rare subword tokens receive low gate confidence and are prematurely routed to a single expert.

Batch-Size-1 Interactive Decoding Reversal. Section 6.3 Systems Bottleneck: While Adaptive-TopK speeds up batch-16 throughput by 1.31x, at batch size 1 (single-user interactive decoding) end-to-end latency is actually 6% SLOWER than fixed top-2 routing because memory-bandwidth loading of union-active experts dominates and dynamic dispatch adds kernel launch overhead.

Mitigation Directions. Future work could enforce a minimum top-2 floor for rare vocabulary tokens and fuse speculative expert prefetching for batch-1 decoding.

Conclusion. Adaptive-TopK is effective for batched English inference, but practitioners must account for its multilingual accuracy drop and batch-1 latency regression before deploying it universally.

NVLink-C2C Hardware Revision Note. Follow-up profiling on Grace-Hopper NVLink-C2C nodes eliminates the PCIe Gen4 host-to-device bandwidth bottleneck cited in the memory footprint analysis; however, keeping all 16 experts resident in GPU HBM still stands as the required deployment design because dynamic token-level paging introduces non-deterministic tail-latency spikes that violate p99 serving SLAs.
