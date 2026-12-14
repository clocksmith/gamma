# Turning one dense plane reversibly

## Real operation

For one row q let p be the vector of ones on the sixteen chosen positions and zeros elsewhere. Put k = 16 and let m be the one-byte normalization parameter multiplied by 128. Both are fixed for every change to the same base projection. Let d be the integer improvement vector from the chosen packet on the existing lattice, independent of q. Compute

    e = k d − p (pᵀd)
    v = e / k

so pᵀv = 0, including during undo. If v vanishes the row stays unchanged. Otherwise use coordinates X = pᵀq / √k and Y = vᵀq / ‖v‖. The real program is

    q ← q − p (eᵀq) / (2 k² m)
    q ← q + e (4 k m pᵀq) / (4 k³ m² + eᵀe)
    q ← q − p (eᵀq) / (2 k² m)

Each assignment reads the current row. In the two coordinates the first and last assignments subtract tY from X, where t = ‖v‖ / (2√k m). The middle one adds 2tX/(1+t²) to Y. Multiplication of X+iY by (1+it)/(1−it) is exactly their product. All directions perpendicular to p and v are fixed. The rotation acts on a full row. Adjacent pairs need not preserve their own lengths.

Why choose these axes? To first order for small v, the middle change is v times the ratio of the current mean on the selected positions to m. A positive mean near m gives a coherent change in the desired direction. The two other assignments move all selected positions to compensate for the change of length. The response need not be close to d when the mean is wrong, when d points along p or when vᵀq is large. Neither proximity nor commutativity is built in.

## Finite operation

For each outer assignment round the scalar to nearest with ties away from zero and subtract the same integer from each of the k selected positions. This leaves eᵀq exactly unchanged. For the central assignment compute the common numerator multiplier and denominator in integers. Round unselected coordinates independently to nearest, halves away from zero. On the selected coordinates the **sum of the real increments is zero**. Take floors and round up the negative sum of floors many entries, choosing largest remainders first, ties in address order. The count is in [0,k−1]. An exchange argument shows this choice minimizes sum of squared rounding errors subject to zero sum. This leaves pᵀq exactly unchanged.

The inverse recomputes the same rounded functions and subtracts their outputs in reverse order. Negating the displacement and repeating the forward rounding would mishandle a tied remainder. A scalar row may use wider integers internally, with all three assignment results checked against signed int16. A separate preflight checks all rows before any write. The accepted map is injective, and each inverse returns its own preimage. No claim of a permutation of the full int16 cube. The address list and the low-precision mean are model-dependent metadata. They do not hold original pivot codes. The writer never sets a weight to an estimated original value. It must work for other starting rows with the same metadata and within the same bounds.

## Widths

The angle is never materialized. Require |dᵢ| ≤ 65,535. Thus |eᵢ| < 2²¹. A dot product eᵀq is below 2⁴⁸ in absolute value for 3,072 coordinates and int16 q. The central numerator per component is less than 2⁶¹ because |pᵀq| ≤ 2¹⁹ and m ≤ 2¹⁴. Its denominator is positive and below 2⁵⁵. Sums, products, doubled remainders and all three tested preflight destinations therefore fit signed int64. The reference implementation checks limits before reuse. The second implementation uses independent signed floor arithmetic. The two cell checks use the same decoded d. Their agreement tests the new rotation and address choice. Reproducing earlier hashes tests the upstream field.

The integer changes are reversible even though the real norm identity now holds only approximately. To bound the error of a row length measurement compute both lengths multiplied by 2¹⁶, rounded down by exact integer square roots. If the absolute difference of these results is c, the true scaled difference lies between max(0,c−1) and c+1. Sum squares with exact dyadic row scales and require the upper squared error for the rotation times four to lie below the lower squared error for translation before claiming a factor of two.
