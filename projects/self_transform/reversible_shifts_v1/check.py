from toy import load, trial, edit, Path, np

train = load(Path("data"), "tra")
tiny = (train[0][:300], train[1][:300])
for kind, dim in [("labels", 10), ("image", 64)]:
    tasks = [np.roll(np.arange(dim), i).tolist() for i in [1, 2, 3, 4, 2, 3, 4, 1]]
    row, d = trial(dict(kind=kind, seed=45, tasks=tasks), train, tiny)
    assert d["B"]["first"] == d["C"]["first"]
    print(
        kind,
        [
            (k, row[k]["max_step"], d[k]["logit_bound"], d[k]["mean_nonzero"])
            for k in "BC"
        ],
    )
x = np.array([2**31 - 1], dtype="i4")
try:
    edit(x, np.array([1]), 1)
except OverflowError:
    pass
else:
    raise AssertionError()
assert x[0] == 2**31 - 1
print("controls passed")
