import sys, time, resource, hashlib
from pathlib import Path
import torch as t
from cpu import Model, PIN

if not __debug__:
    raise ValueError()
print(
    "[run-contract] run_name=inkling_cpu pairs_input_spec=Paris7 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=smoke.py device=cpu schedule=A_then_B runtime_mode=cpu"
)
print(PIN, t.__version__, t.get_num_threads())
start = time.monotonic()
model = Model(Path(sys.argv[1]))
print("load", time.monotonic() - start)
ids = [371, 151451, 149879, 151194, 149884, 152717, 13]
h = model.hidden(ids, True)
out = model.logits(h[4:])
print(
    "greedy",
    out.argmax(1).tolist(),
    out.topk(4).values.tolist(),
    out.topk(4).indices.tolist(),
)
print(
    "logits sha",
    hashlib.sha256(out.numpy().tobytes()).hexdigest(),
    "maxrss_kib",
    resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
)
assert out.argmax(1).tolist() == [152717, 13, 68014]
