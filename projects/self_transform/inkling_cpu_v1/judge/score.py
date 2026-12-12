"""Score paired Boolean predictions. All thresholds use integer counts."""

from collections import Counter

TASKS = ("even", "below")
ARMS = ("adapter", "fixed", "program")
PREDICTIONS = ("base",) + tuple(f"{skill}_{arm}" for skill in TASKS for arm in ARMS)
FIELDS = {"task", "number", *PREDICTIONS}


def _truth(task, number):
    return number % 2 == 0 if task == "even" else number < 500


def _validate(rows):
    if not isinstance(rows, list):
        raise ValueError("expected a list of prediction rows")
    grouped = {task: {} for task in TASKS}
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or row.keys() != FIELDS:
            raise ValueError(f"row {index}: missing or unexpected fields")
        task, number = row["task"], row["number"]
        if task not in TASKS or type(number) is not int:
            raise ValueError(f"row {index}: invalid task or non-integer number")
        if any(type(row[key]) is not bool for key in PREDICTIONS):
            raise ValueError(f"row {index}: predictions must be Boolean")
        if number in grouped[task]:
            raise ValueError(f"row {index}: duplicate task and number")
        grouped[task][number] = row

    numbers = grouped["even"].keys()
    if numbers != grouped["below"].keys():
        raise ValueError("both tasks must cover the same numbers")
    if len(numbers) not in (24, 48):
        raise ValueError("expected 24 or 48 numbers per task")
    strata = Counter((n % 2, n < 500) for n in numbers)
    if len(strata) != 4 or len(set(strata.values())) != 1:
        raise ValueError("expected four equally sized parity and threshold strata")
    return grouped


def _compare(n, base_errors, errors):
    corrected = sorted(base_errors - errors)
    broken = sorted(errors - base_errors)
    return {
        "correct": n - len(errors),
        "corrected": len(corrected),
        "broken": len(broken),
        "net": len(corrected) - len(broken),
        "corrected_numbers": corrected,
        "broken_numbers": broken,
    }


def _compare_arms(n, errors, skill):
    return {
        arm: _compare(n, errors["base"], errors[f"{skill}_{arm}"])
        for arm in ARMS
    }


def _retained(cross):
    return cross["net"] >= -1 and cross["broken"] <= 2


def evaluate(rows):
    """Return a JSON-ready report or raise ValueError for malformed inputs.

    tasks[skill]['target'] scores that skill's arms on its own task.
    tasks[skill]['cross'] scores the same arms on the other task.
    Each comparison uses the base predictions for the task being scored.
    """
    grouped = _validate(rows)
    n = len(grouped["even"])
    errors = {
        task: {
            key: {num for num, row in by_number.items() if row[key] != _truth(task, num)}
            for key in PREDICTIONS
        }
        for task, by_number in grouped.items()
    }
    tasks = {}
    for skill, other in (("even", "below"), ("below", "even")):
        target = _compare_arms(n, errors[skill], skill)
        cross = _compare_arms(n, errors[other], skill)
        base_errors = len(errors[skill]["base"])
        adapter_net = target["adapter"]["net"]
        program_net = target["program"]["net"]
        adapter_pass = (
            5 * base_errors >= n
            and 8 * adapter_net >= n
            and _retained(cross["adapter"])
        )
        program_pass = (
            adapter_pass
            and 2 * program_net >= adapter_net
            and 100 * program_net >= 8 * n
            and _retained(cross["program"])
        )
        tasks[skill] = {
            "base_correct": n - base_errors,
            "base_errors": base_errors,
            "target": target,
            "cross_task": other,
            "cross": cross,
            "adapter_pass": adapter_pass,
            "program_pass": program_pass,
        }

    return {
        "n_per_task": n,
        "tasks": tasks,
        "adapter_pass": all(t["adapter_pass"] for t in tasks.values()),
        "program_pass": all(t["program_pass"] for t in tasks.values()),
    }
