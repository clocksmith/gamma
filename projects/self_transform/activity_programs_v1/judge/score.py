"""Paired six-class scoring. Accuracies and shares are fractions, changes are pp.

Each task is defined by truth alone. Subjects absent from one skill still count
in the majority denominator and have null accuracy and gain on that skill.
Changed confusions are [truth, base prediction, arm prediction, count] for
every changed decision, including one wrong class changing to another.
Base confusion matrices index truth rows and prediction columns from 1 to 6.
"""
import numpy as np

TASKS = ("motion", "posture")
ARMS = ("adapter", "fixed", "program")


def _labels(values, key, shape):
    a = np.asarray(values)
    if (a.ndim != 1 or a.shape != shape or a.dtype.kind not in "iuf"
            or not np.isin(a, range(1, 7)).all()):
        raise ValueError(f"{key} must be aligned flat labels in 1..6")
    return a.astype(int)


def _counts(truth, base, pred=None):
    n = len(truth)
    was = base == truth
    now = was if pred is None else pred == truth
    correct = int(now.sum())
    stats = dict(n=n, correct=correct, accuracy=correct / n if n else None)
    if pred is None:
        return dict(stats, errors=n - correct)
    corrected = int((~was & now).sum())
    broken = int((was & ~now).sum())
    net = corrected - broken
    return dict(stats, corrected=corrected, broken=broken, net=net,
                gain_pp=100 * net / n if n else None)


def _report(truth, base, groups, pred=None):
    out = _counts(truth, base, pred)
    rows = {sid: _counts(truth[ix], base[ix], None if pred is None else pred[ix])
            for sid, ix in groups.items()}
    out["by_subject"] = rows
    if pred is None:
        out["subjects_with_errors"] = sum(row["errors"] > 0 for row in rows.values())
        out["confusion"] = np.bincount((truth - 1) * 6 + base - 1,
                                       minlength=36).reshape(6, 6).tolist()
    else:
        out["positive_subjects"] = sum(row["net"] > 0 for row in rows.values())
        changes = np.column_stack((truth, base, pred))[base != pred]
        keys, freq = np.unique(changes, axis=0, return_counts=True)
        out["changed_confusions"] = np.column_stack((keys, freq)).tolist()
    return out


def evaluate(y, subject, preds):
    """Score aligned rows. All gates use integer counts before any rounding."""
    y = _labels(y, "y", np.shape(y))
    subject = np.asarray(subject)
    if (subject.shape != y.shape or subject.dtype.kind not in "iufU"
            or (subject.dtype.kind == "f" and not np.isfinite(subject).all())):
        raise ValueError("subject must be aligned flat finite IDs")
    required = {"base"} | {f"{t}_{a}" for t in TASKS for a in ARMS}
    if set(preds) != required:
        raise ValueError(f"prediction keys must be {sorted(required)}")
    p = {k: _labels(v, k, y.shape) for k, v in preds.items()}
    subjects = np.unique(subject)
    masks = {"motion": y <= 3, "posture": y >= 4}
    if not all(m.any() for m in masks.values()):
        raise ValueError("both skills need at least one row")

    def report(task, key=None):
        mask = masks[task]
        ids = subject[mask]
        groups = {str(s): ids == s for s in subjects}
        return _report(y[mask], p["base"][mask], groups,
                       None if key is None else p[key][mask])

    tasks = {}
    for task, other in zip(TASKS, reversed(TASKS)):
        base = report(task)
        headroom = (100 * base["errors"] >= 5 * base["n"]
                    and 2 * base["subjects_with_errors"] > len(subjects))
        arms = {}
        for arm in ARMS:
            key = f"{task}_{arm}"
            target, cross = report(task, key), report(other, key)
            arms[arm] = dict(target=target, other=cross,
                             cross_skill_loss_pp=-cross["gain_pp"],
                             majority_positive=2 * target["positive_subjects"] > len(subjects),
                             cross_skill_ok=-100 * cross["net"] <= cross["n"])
        reference = arms["adapter"]["target"]["net"]
        for arm in arms.values():
            arm["share"] = arm["target"]["net"] / reference if reference > 0 else None

        def meets(name, minimum_pp):
            a = arms[name]
            return (a["majority_positive"] and a["cross_skill_ok"]
                    and 100 * a["target"]["net"] >= minimum_pp * base["n"])

        adapter_ok = headroom and meets("adapter", 3)
        program_ok = (adapter_ok and meets("program", 2)
                      and 2 * arms["program"]["target"]["net"] >= reference)
        tasks[task] = dict(base=base, headroom=headroom, arms=arms,
                           adapter_pass=adapter_ok, program_pass=program_ok)
    return dict(tasks=tasks, subject_count=len(subjects),
                adapter_pass=all(t["adapter_pass"] for t in tasks.values()),
                program_pass=all(t["program_pass"] for t in tasks.values()))
