# CPU timing diagnostic

Only the first four strict-range training examples. No evaluation labels.
Use the separate frozen CPU reference and the same nonthinking Inkling
template. Extend the old 128-token assertion to 144, within the model's
1024-token attention window. Save keys, residual and depth states immediately
before layer 23 output projection. Retain six previous positions to warm up
two causal width-four convolutions. Time the remaining network, the entire
200,058-way readout and NLL separately. Report one warmup then the three
individual repeats. Six CPU threads. No concurrent GPU study.

On the four supports, fit one unit-norm 12-term direction at that site by
the same three positions and one with identically shaped random factors.
Give both one forward-mode derivative through the same tail and a sign
chosen from that slope. Probe both at ±0.001 as a finite-difference check
and at five signed radii 1/64, 1/16, 1/4, 1 and 4 for finite response.
Log every changed top-eight set. The packed expert products are linear for
fixed indices. Carry both value and directional derivative with the same
native kernel. Apply forward-mode differentiation to the other operations.
No backward tape, full gradient, edited test outputs or claim of a new
specialist. This diagnostic measures FP32 behavior before any lattice step.
