# Reproduction

Run **bash verify.sh** here to check the hashes, certify the lower bound using independent integer arithmetic and recompute the result, including costs, the training minimum and the selected method. The second reader uses direct multiplication of complex fourth roots on the saved small sequences. The exact response of the state update is tested independently of the implementation of the path search.

Run **WITH_TENSORS=1 bash verify.sh** to add C11 compilation and compare every one of the ten training curves, all ten final generators, every generated placement cost and the examples. The exhaustive Python search covers short trajectories independently. It checks the same physical command and all available choices. During fixture development, the independent checker initially omitted the required modulo-four input reduction in the carry control. Exhaustion caught the mismatch on a six-word example. This was fixed before locking and training.

To start a new run, use Python 3.10 or later and NumPy in a new directory with the same structure relative to phase_fourth. Copy only the files named in LOCK.sha256, plus LOCK.sha256 and the two analysis scripts. Run the following commands.

    bash run.sh >trial.log 2>&1
    python3 -B audit_channel.py >decision.json
    python3 -B tables_channel.py >TABLES.md

Training generators and costs are deterministic. Memory, timing and therefore the time eligibility can change. The study contains only generated numerical interval coordinates and bits, plus the previous verified sizes of the four numerical adapters. Real deployment requires its own checks.
