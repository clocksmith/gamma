North-star link: G4, replace a working LoRA with a compact reversible function of Inkling's stored weights. A win here says which kind of function deserves a fit on the model.
Headroom check: adapter #3 beat stock on cost on its own questions (28,147 steps against 52,125, both about as right). r2b4, an ordinary cut of 484,264 bytes, keeps 96.8% of that. So a function has to hold more of #3 in the same bytes, or as much in fewer.

# Can any function of the stored weights carry part of a LoRA's change?

**Fixed on 2026-12-31 (UTC) before any number was read. Weights only: no model run, no question, no answer.** Requested through a relay whose source isn't confirmed. It allows no run on Inkling.

D is #3's change to one of its 120 attention matrices, W the stored matrix. All shares are of the squared change, summed over matrices.

| Family | What is fitted | Reads as alive if |
| --- | --- | --- |
| 1. One stored weight | r_i c_j f(W_ij) with f = sin z, sin 2z, cos z, cos 2z, tanh z or z, less its mean, z = W over its own spread | the best f holds at least half of what one more plain direction (the third) holds with as many numbers, and twice what the same f holds with W's rows shuffled |
| 2. One shared turn of the residual stream | D = W G with one G for all matrices that read the stream (a rotation is exp(G)), G fitted on even blocks and scored on odd ones | it holds at least 10% on the odd blocks, and with W's rows shuffled at most 1% |
| 3. Phase code | g sin(a_i + b_j), 4 bits a phase, as many numbers as a plain direction | at r2b4's size it leaves out at most 90% of what the best plain cut leaves out (rank 2 at 4 bits, rank 4 at 2 bits, rank 8 at 1 bit) |

**Planted check.** The same code must find a sine of W planted at 2% of the change, or nothing counts.

If all three fail, copying this kind of LoRA by a function of the weights ends here, and only a function trained on the job itself is left. If one lives, it alone gets a plan for one Inkling run, with a price, for the owner to decide. The left-out share doesn't say what a file keeps (Swift's file left out 13.7% and lost most of its saving), so a pass here is a reason to test and not a result.
