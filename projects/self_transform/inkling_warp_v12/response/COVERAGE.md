# A common word grid for all three geometries

Across the nine combinations of physical layer and pairing, the largest share of excluded weight energy was **0.04614%** and the largest share of excluded coordinates was **0.10255% or less**. No numerical eligibility issue requires a different representation in this trial. The measurement covers the [specific CL12 grid](../lifts/README.md). A small set of excluded channels can still be critical to decisions. This is a coverage result only.

The three physical matrices contain 21,233,664 original BF16 values. Conversion to FP32 in the CPU model preserves every bit in the upper sixteen bits of each starting word. CL12 can write new lower bits. It can restore the full starting FP32 pattern including those zeros. Casting an edited matrix back to BF16 between these operations would invalidate the inverse. There were no zero words, values beyond the magnitude limit or nonfinite inputs. The exclusion was purely from fractional grid coordinates. For layer 17 we also had to join two shard spans to reconstruct the projection.

[Scope before inspection](DOMAIN.md) · [Every layer and pairing](ELIGIBLE.md) · [Per-head exclusions and digests](domain.json) · [Eligibility test](words12.py) · [Second check](domain_check.py)

## Replay

Use **bash verify_domain.sh** for the archived counts. Pass the absolute path to the provisioned 282-shard checkpoint as its argument to verify the originals locally with NumPy and the Python blake3 package. The loader verifies the exact manifest and each of the four affected shards against the BLAKE3 digests. It reads directly from files or via a pipe with shards numbered 16, 21, 22 and 27 in that order. A separate pass over just the three tensors hashes each matrix and the aggregate in the exact loader framing. It tests the exponent and the trailing zero bits in the BF16 significand for eligibility independently of the floating-point arithmetic. The two masks matched on every word and the energy checks matched within the declared numerical tolerance.

The [separate decision and rank comparison](PLAN.md) requires learned programs. It cannot be answered from these counts.
