# Exactly two real dimensions suffice for all 512 fitting decisions

For the 512 archived CLINC150 fitting states and the unmodified 64 output rows of Inkling 2 Mini, the minimum **real rank of an additive correction** that gets all assigned winners right is two. This is a fact about fitting labels on given inputs. It provides no guarantee about training, numerics or generalization.

[Argument](PROOF.doc.jsonl) · [Exact checks](recomputed.json) · [Replay](REPLAY.doc.jsonl) · [What happens after rounding](../finite_rank/README.md) · [Question fixed before calculation](PLAN.doc.jsonl)

## Why rank one is insufficient

On fitting rows 465, 49 and 186, the correct destinations are 32, 18 and 6 respectively, using zero-based indices. On each row, both other destinations start with strictly higher scores. A rank-one change adds a question-dependent multiple of one fixed vector to the 64 scores. To overtake both rivals, the correct destination has to be either the largest or smallest of the same three entries of that vector. Three different entries cannot each be a strict extreme.

The [saved list](lower.json) contains **147 disjoint triples**, each with all nine relevant dot products given as integers in units of 2⁻⁷⁰. A rank-one correction therefore gets at most **365/512** right even if each input can use any scalar. This upper bound need not be tight. Two separate calculations checked 882 strict inequalities and matched all 32,768 unmodified dot products exactly.

## Why rank two suffices even for arbitrary assignments

The first 512 columns of the input matrix have determinant 32,995 modulo the prime 65,521. The [modular inverse](inverse.u16) proves independence over the dyadic inputs interpreted as rationals. We can linearly interpolate a constant and a numerical class coordinate on the 512 inputs. Those two functions let class j receive a score increment proportional to twice the product of j and the label, minus j squared. Compared to the target, each rival loses the squared distance between the two indices. Choose a positive scale greater than the highest original advantage of a rival. Every desired class now wins strictly.

This construction does not require a low-rank match to any particular score matrix. The [separate rank-63 result](../fold/README.md) specifies all the relative responses on every coordinate. Here we specify one winner per fitting request. [Grivas et al.](https://aclanthology.org/2022.acl-long.465/) study the related question of which classes are attainable by a given low-rank classifier. Here the head is fixed and the correction must realize all the given winners at once.

Rank eight already fitted every training example in the [development routing comparison](../route/README.md). The 166-answer difference between that arm and FQ01 arose on different inputs. A lower bound on the rank needed for interpolation cannot explain it.
