# Rectangular spectrum correction

At [the original freeze](https://github.com/clocksmith/gamma/commit/d53ad14725367bf89994383aef6fe7fce6030f40), the separate NumPy reader required one singular value per LoRA component. Six files passed. The seventh passed the file hash, then the script stopped before writing its record. Blender has 32 factors at a sink with 24 outputs. A matrix with only 24 rows has at most 24 singular values. A compact SVD therefore returns only 24 values, even for 32 nonzero components.

The corrected assertion uses the minimum of the two physical dimensions and the factor count. A new synthetic 24 by 93 matrix with 32 factors tests the expression against a direct SVD. All factors remain in the inference code. We kept the completed records and restarted at file seven. No model evaluation had started. The prior lock is [here](PREFLIGHT.sha256).
