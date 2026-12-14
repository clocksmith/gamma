# Finite-sample interpolation and a rank-one obstruction

Write H for the n by d matrix of inputs. Let y(i) be the desired class number of row i, in the set 0 through K−1. W is the original K by d matrix. Decisions compare the K scores of each row of HWᵀ.

**Upper bound.** Suppose H has row rank n. Let T have rows (1, y(i)). Choose B of size d by 2 with HB = T. For example, invert any nonsingular n-column minor and set all unused rows of B to zero. Give class j the two-vector (−j², 2j), collecting these rows into U. Put

    D = c U Bᵀ.

Its rank is at most two. On input i, adding D changes class j's score by c times

    −j² + 2 j y(i) = y(i)² − (j − y(i))².

Thus the target gains at least c over any rival in relative score. Choose c strictly larger than the maximum unmodified rival advantage and positive. Every desired class wins strictly, including under any common strictly increasing real cap. The proof uses exact arithmetic. The construction may be catastrophically ill-conditioned or yield a saturated floating-point cap.

**Lower bound.** Consider three observations with distinct targets a, b and c. Assume that on each observation, both other targets have strictly higher original scores. In a rank-one correction u vᵀ the score changes on input i are a single scalar Hᵢ v times the K components of u. For that observation to have the right winner, both higher-scoring competitors must lose relative to its target. A zero scalar cannot do this. A positive scalar requires the target component of u to exceed both rivals. A negative one requires it to be below both. Three numbers cannot each be a strict extreme among the same three. This proves at least one error, including for corrections of rank zero. Summing the inequalities for triples sharing no observations gives the reported upper bound on rank-one accuracy. Class indices can recur in distinct triples.

**Evidence needed.** A nonsingular minor modulo a prime proves independence over the rationals for dyadic data, since the denominator maps to an invertible value. A modular inverse is a short multiplication witness. The three strict inequalities per pair of rivals can be verified by exact integer multiplication and comparison of the represented dyadic inputs. For the deployment question we must still train on one set and assess on different inputs. If H has full row rank, even arbitrary training labels admit the algebraic construction above.
