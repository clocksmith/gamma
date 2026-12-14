# Verify or repeat the fitted phase test

Run **bash verify.sh** here. The archived grade is a pure Python calculation using exact integer inequalities, component times, original array identities and independently generated state digests. This validates the chain of evidence and arithmetic on the receipts. A repeat with the actual arrays is needed to validate the measured distances and timing. **WITH_TENSORS=1 bash verify.sh** adds synthetic tests in NumPy with the C kernels. Each run compiles into a temporary directory and removes that library on exit.

For full reproduction set MODEL to the already provisioned Inkling 2 Mini text checkpoint pinned by [the original measurements](../complex_lora/matrix.py) and OUT to a fresh private location. Use a C11 compiler with a 128-bit integer extension and a little-endian Python environment with NumPy and PyTorch. No inference extension is needed. In this directory run

    source setup.sh
    bash lock.sh |cmp - LOCK.sha256
    nice -n 10 python3 -B test_sphere.py
    nice -n 10 python3 -B -u trial_sphere.py --public-factors --out "$OUT"
    python3 -B grade_sphere.py "$OUT"

Alternatively use **--pipe** to send exactly the two pinned BF16 arrays in layer order on stdin from a provisioned host. The setup reads only numerical arrays and the published metadata, rechecking the nine factor and model pins. Adapter repositories are never executed. This is CPU code. The test was limited to a single numerical thread. Temporary row buffers used in diagnosis are distinct from the in-place transitions. Peak RSS includes both. Raw and decoded weights are excluded from the archive.

For each set, compare the SHA-256 of the factors, root, scale and fixed-point field, then the arm digests and the integer error sums. Divide a squared cost by the recorded denominator to get physical squared units. The primary table reports ratios and the code grades with rational upper and lower margins. Read [the proof](MATH.md) and [the numerical assumptions](CERTIFICATE.md) for why matching a given row's length is different from general rotation and why undo only targets the integer state. The inverse observer uses a separate interval solver and significand reconstruction. It is a check against the deployed algorithm using the same target field, with no access to the initial row while solving. Verify every transition both against an installation from base and by the final root. Record implementation or machine discrepancies rather than substituting matching averages.
