# A finite bound for one layer of paired edits

## What is being bounded

Fix a layer, graph pairing, band and the actual initial 32-bit words. Measure a proposed change in units of 2⁻²³. Both pair coordinates must be valid on this grid. A pair containing any excluded word has zero change. The third head of a group has zero change as well. The target is an array of signed integers D. An entry of D is the nearest integer to the teacher's change, with midpoint ties going to even.

There are five or six pairs per row of one band before exclusions. The same signed-byte turn and two signed-byte harmonic strengths act on all pairs of that band, including in different rows. Allow a separate unrestricted real shift for each row, band **and** component. Ignore the range of the final word. This contains every admitted map with the original shared row factors. The resulting optimum bounds how well the original packet can approximate a fixed D. The argument is for a single application on this layout. More applications, a different grouping or a different training objective change the question.

## Eliminating translations

Let H subtract the mean independently within the eligible positions of each row of this band. Let $d$ be the residual in one component after a particular unshifted transformation. The best arbitrary uniform shift in each row is its mean residual. A row with $m>0$ eligible entries contributes

$$60\|Hd\|^2=60\sum d_i^2-(60/m)(\sum d_i)^2=(60/m)\sum_{i<j}(d_i-d_j)^2.$$

The multiplier 60 is divisible by every possible m. Empty rows contribute zero. The C search uses the middle formula. A separate NumPy calculation checks each winner using the last one. The two unrestricted component means are independent. The transformations and means of different bands can be optimized independently.

## Searching the finite turns and waves

Consider one candidate turn t. Apply the original three integer shears to get $(X,Y)$ for each input. For integer strength p, the next component is $x'=X+\mathrm{rn}(p\,L(Y)/64)$, where L is the original 1,024-entry sine lookup including its phase rounding. Now $y'=Y+\mathrm{rn}(q\,L(x')/64)$. These roundings are nearest, ties away from zero. Changing q never changes $x'$. Use the actual rounded $x'$ before constructing any q-dependent term.

An upper bound U on the optimal 60-scaled total error starts at the exact shift-only loss. The following pruning test safely avoids enumerating many triples. For the first component let a be the target *destination* minus X, $l=L(Y)$ and $N$ the number of eligible pairs in the band. The squared residual before rounding, after eliminating shifts and scaling by 60 and 64², is

$$F(p)=4096 A -128 p B +p^2 C,$$

where $(A,B,C)=60(\langle Ha,Ha\rangle,\langle Ha,Hl\rangle,\langle Hl,Hl\rangle)$. With rounding each component changes by at most one half. H is an orthogonal projection, so its action cannot increase the error norm. If

$$F(p)\ge4096\left(\lceil\sqrt{U}\rceil+\lceil\sqrt{15N}\rceil\right)^2,$$

the rounded first component already costs at least U. No q can improve the incumbent. Otherwise compute that cost P exactly. If P is still less than U, repeat the test for the second component, using $U-P$, $l=L(x')$ and the exact rounded first result. When the test cannot exclude q, evaluate its exact loss. Ties need no update. This argument covers all $256^3$ triples including −128. The code never treats two shears as commuting. For a zero incumbent, nonnegativity suffices.

## Arithmetic bounds

The input check requires both eligible codes at most 5,100,000 in absolute value and each target increment at most 1,048,576. Each tangent has magnitude at most 1/8 and the middle shear coefficient at most 1/4. A nearest rounding adds at most one half. Hence the first intermediate code is below 5,737,501, the second below 6,534,376 in magnitude. The net first-coordinate movement, before waves, is bounded by $(5,100,000+6,534,376)/8+1$. The other movement is below 1,434,376. Each harmonic adds at most 32,768. Both component residuals are below 2,600,000. Even at $N=6\cdot2304$ the per-component sum $60N(2,600,000)^2$ is below $2^{63}-1$. Row-local squared products, centered moments and cross-products fit in signed 64 bits. Only the initial shift-only costs are summed unconditionally, at much smaller residuals. Subsequent addition is guarded by subtraction from the incumbent. Use signed 128-bit arithmetic in F, the ceiling-square comparison and checking the integer square roots. Square-root estimates are adjusted by integer comparisons until exact.

## The float target and limits

The file factors are FP32 and multiply with gain one. For factors bounded by 0.1 and rank at most 32, each product is exact in binary64. At most 32 additions at unit roundoff $2^{-53}$ give an absolute summation error below $10^{-5}$ grid units, even allowing cancellation, for the computed scalar products. Recompute every ambiguous rounding by exact rational arithmetic. The discrete optimum is then an integer over the rounded target. The reported singular values and compressed factor comparisons are numerical diagnostics.

For a real factor product T in the same units, let $s^2$ be the optimal squared error against D, after adding the irreducible errors on untouched words and dividing the scaled losses by 60. By the reverse triangle inequality, every original admitted program incurs at least $\max(0,s-\sqrt{2304\cdot3072}/2)$ error norm against T. To upper-bound the explained fraction use the squared ratio of this quantity to $\|D\|+\sqrt{2304\cdot3072}/2$. A small rounding allowance cannot turn a large measured gap here into an advantage in teacher approximation.

None of the above requires that hidden features be isotropic. Conversely it supplies no bound on logit error, probability of a good response or the merit of an arbitrary invertible function. A low-rank factor may be aligned with the task even when a much higher-rank change has little effect.
