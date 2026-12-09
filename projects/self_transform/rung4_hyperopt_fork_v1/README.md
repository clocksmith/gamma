# Rung 4: four-arm fork on a published self-improving optimizer

`chandra_fork.py` applies the Self-Transform v2 four-arm fork to the SGD/SGD
hyperoptimizer of Chandra et al. 2022 using their released package
`gradient-descent-the-ultimate-optimizer` 1.0 (MIT). CPU only; needs torch and
torchvision (MNIST is downloaded by torchvision). The frozen addendum is
256one `private/papers/self-transform-matched-state/v2/PROTOCOL-RUNG4-CHANDRA.md`.
It runs only if the v2 rung 3 promotion rule passes in all three settings.
