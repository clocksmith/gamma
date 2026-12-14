# Reproduce the finite bound

Use a full Gamma checkout. The proof is in [PROOF.md](PROOF.md). This directory uses CPython 3.10 or later, NumPy and a C11 compiler, little endian. No ML runtime is needed here.

    bash verify.sh

This checks the frozen implementation, both source manifests and the toy examples. The independent audit reconstructs the cutoff with arbitrary-precision exponents, proves the boundary tie count, bounds the means by integer enclosures and recomputes the best empirical means. The reported histogram and measured starting digest are inputs to that audit.

The full enumeration uses the same 64 real output rows as [the previous readout](../fold/README.md). Set MODEL to the directory containing the pinned BF16 manifest and shards. The loader verifies the manifest, shape and selected row bytes. No packet, checkpoint array or model request is needed on disk outside that installation.

    REPLAY_SOURCE=1 MODEL="$MODEL" bash verify.sh

This also visits each address for all three state budgets and every command. It verifies 4-byte prefix indices, the full inverse, the bit pattern of signed zero and the exact 90-degree relation. On real inputs the independent [reader](reference.py) repeats the adaptive arithmetic encoder and numeric score calculation without importing the deployment code. The comparison allows only numerical summation differences and host-dependent time, memory use and version strings. The initial collection used the same input bytes via a pipe from [a separate manifest parser](../fold/independent.py) on the checkpoint host.

Cost accounting includes the 64 by 3,168-byte state, per-pair degrees of freedom and boundary table. The declared 18,432-byte command payload is a **budget**. Installed readout decisions, serialization and equipment-specific switching need separate measurements.
