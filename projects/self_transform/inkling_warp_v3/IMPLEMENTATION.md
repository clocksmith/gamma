# What the GPU packet does

The two tasks use the same output contract. The compiler starts from four
archived support sequences for each one. The full position and competitor
decisions come from the previous FP16 fit. Its seven step sizes already
cost 28 support scores per task. The IQ03 replay fixes +0.25 without running
a new search. The new compilation time excludes this historical selection.

The compiler retains the multiplier from the older twelve-term fit, using a
small Gram calculation to find its norm. It then drops the four closing
terms. It records four interior offsets, eight competitor IDs packed in
18 bits each, two site IDs, two FP32 multipliers, a version, a truncated
checkpoint fingerprint, a checksum and Brotli-compressed support text.
Entry positions are implicit. The interior is the legacy highest-loss
interior position, which can be a digit. The installed packet needs no
closing term to reconstruct either layer. Decoding binds the runtime to
the full manifest hash separately.

For each support, a fresh score call supplies the attention output
projection inputs at sites 22 and 23. The output factor uses target minus
competitor readout rows, the final normalization gains and an immediate
convolution coefficient. This is a proxy for downstream influence.
Normalize each input and output vector. A cold apply captures both sites
in four calls, then writes layer 23 before layer 22. A cold undo regenerates
layer 22's terms in four calls, restores it, then regenerates layer 23's
terms in four further calls. Each call still executes the full model.

At startup, quantize rows of the loaded FP16 weights once using max
absolute value divided by 16,384. In the shader, each invocation owns
two signed 16-bit codes. For each code it sums the eight factor products,
multiplies by the packet gain divided by the row scale and rounds using
floor(x + 0.5). The sign acts **after** rounding. Check bounds before
committing. The inverse subtracts the same integer from the code. It
never attempts to reconstruct the code from a rounded FP16 product.
The kernel refreshes the FP16 serving view using pack2x16float.

These observations apply to this model, tokenizer and WebGPU runtime.
The initial lattice codes and scales match IQ02. Its JS rendering and
the WGSL rendering have different FP16 hashes. Both differ from the
original loaded projections. All restoration tests compare against IQ03's
own initial lattice and view. No original matrix or dense delta is read
back for restoration. Startup conversion and SHA-256 verification do use
temporary host copies. Hashing reads codes, scales and serving views
at both sites after each recorded move.

| Storage | Bytes | Lifetime |
| --- | ---: | --- |
| Original serving buffers, refreshed in place | 28,311,552 | Existing GPU consumer |
| Authoritative Q16 codes | 28,311,552 | Additional GPU allocation |
| Two FP32 scale arrays | 18,432 | Additional GPU allocation |
| Selected key buffers | 73,728 | Allocated for the run |
| Kernel control, flag and readback | 24 | Allocated for the run |
| Two eight-term FP32 factor tables | 344,064 | Retained for resident switching, destroyed before packet-only undo |
| One factor table | 172,032 | One stage of packet-only undo |
| Largest individual code or view digest readback | 14,155,776 | Temporary GPU staging and host copy per buffer |

These are component sizes. Allocator rounding, process overhead, model
execution, temporary typed arrays and the ordinary KV cache are additional.
Per-process peak RSS includes the runtime and is not a GPU peak measurement.
A resident factor switch can skip support replay, but its cost profile then
differs from carrying only a packet. Neither path includes an economic
comparison to an optimized adapter runtime.
