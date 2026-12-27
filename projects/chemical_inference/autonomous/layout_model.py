"""Learn a binary layout patch score and maximize it under observed cells."""

from dataclasses import dataclass
from itertools import chain
from math import log
from operator import add


ROWS = 8
COLS = 16
SCORE_SCALE = 1 << 20
_HOLE_SHAPES = ((3, 4), (5, 8))
_PATCH_CELLS = ((0, 0, 8), (0, 1, 4), (1, 0, 2), (1, 1, 1))
_SCORE_SHIFTS = tuple(
    (ROWS * COLS - row * COLS - col - 4, (ROWS - row - 1) * COLS - col - 4)
    for row in range(ROWS - 1)
    for col in range(0, COLS - 1, 3)
)


@dataclass(frozen=True)
class _Patch:
    row: int
    col: int
    fixed_cells: tuple[tuple[int, int], ...]
    tables: tuple[tuple[int, ...], ...]


@dataclass(frozen=True)
class _Step:
    groups: tuple[tuple[int, ...], ...]
    patches: tuple[_Patch, ...]


@dataclass(frozen=True)
class _Model:
    patch_weights: tuple[int, ...]
    score_blocks: tuple[int, ...]
    plans: dict[tuple[int, int], tuple[_Step, ...]]
    fit_work: dict[str, int]


def _validate(layout: str, masked: bool = False) -> None:
    alphabet = "01?" if masked else "01"
    if len(layout) != ROWS * COLS or sum(layout.count(bit) for bit in alphabet) != len(layout):
        raise ValueError(f"expected an {ROWS}x{COLS} row-major layout of {alphabet!r}")


def _patch_ids(top: int, bottom: int, width: int):
    for shift in range(width - 1):
        yield (((top >> shift) & 3) << 2) | ((bottom >> shift) & 3)


def _compile_plan(height, width, weights, group_cache, table_cache):
    # Cells are introduced in column order, within each column from top to bottom.
    # A cell stays live through its last interior patch. Any patch on the rim
    # touches a subset of an interior patch and cannot extend this lifetime.
    last_use = tuple(
        min(col + 1, width - 1) * height + min(row + 1, height - 1)
        for col in range(width)
        for row in range(height)
    )
    patch_origins = [[] for _ in last_use]
    for col in range(-1, width):
        for row in range(-1, height):
            latest = min(col + 1, width - 1) * height + min(row + 1, height - 1)
            patch_origins[latest].append((row, col))

    live = ()
    plan = []
    for cell, origins in enumerate(patch_origins):
        raw_cells = live + (cell,)
        live = tuple(index for index in raw_cells if last_use[index] > cell)
        raw_bits = {index: 1 << shift for shift, index in enumerate(reversed(raw_cells))}
        raw_count = 1 << len(raw_cells)

        kept_bits = tuple(raw_bits[index] for index in live)
        group_key = (raw_count, kept_bits)
        if group_key not in group_cache:
            groups = [[] for _ in range(1 << len(live))]
            for raw in range(raw_count):
                retained = 0
                for bit in kept_bits:
                    retained = (retained << 1) | bool(raw & bit)
                groups[retained].append(raw)
            group_cache[group_key] = tuple(map(tuple, groups))

        patches = []
        for row, col in origins:
            fixed_cells = []
            variable_bits = []
            for dy, dx, patch_bit in _PATCH_CELLS:
                y, x = row + dy, col + dx
                if 0 <= y < height and 0 <= x < width:
                    variable_bits.append((raw_bits[x * height + y], patch_bit))
                else:
                    fixed_cells.append((y * COLS + x, patch_bit))
            fixed_cells = tuple(fixed_cells)
            variable_bits = tuple(variable_bits)
            table_key = (raw_count, variable_bits)
            if table_key not in table_cache:
                variable_mask = sum(bit for _, bit in variable_bits)
                codes = tuple(
                    sum(patch_bit for live_bit, patch_bit in variable_bits if raw & live_bit)
                    for raw in range(raw_count)
                )
                table_cache[table_key] = tuple(
                    () if fixed & variable_mask else tuple(weights[fixed | code] for code in codes)
                    for fixed in range(16)
                )
            patches.append(_Patch(row, col, fixed_cells, table_cache[table_key]))
        plan.append(_Step(group_cache[group_key], tuple(patches)))
    return tuple(plan)


def fit(train: list[str]) -> _Model:
    """Fit add-one-smoothed 2x2 patch log frequencies on complete layouts."""
    if not train:
        raise ValueError("fit requires at least one training layout")
    counts = [1] * 16
    for layout in train:
        _validate(layout)
        rows = [int(layout[start : start + COLS], 2) for start in range(0, len(layout), COLS)]
        for top, bottom in zip(rows, rows[1:]):
            for patch_id in _patch_ids(top, bottom, COLS):
                counts[patch_id] += 1
    total = sum(counts)
    weights = tuple(round(log(count / total) * SCORE_SCALE) for count in counts)

    # Every four-column block covers three adjacent patches. Blocks overlap by
    # one column, so score uses 35 lookups for all 105 patches.
    blocks = tuple(
        sum(weights[patch_id] for patch_id in _patch_ids(block >> 4, block & 15, 4))
        for block in range(256)
    )
    group_cache = {}
    table_cache = {}
    plans = {
        (height, width): _compile_plan(height, width, weights, group_cache, table_cache)
        for height, width in _HOLE_SHAPES
    }
    return _Model(
        weights,
        blocks,
        plans,
        {
            "training_patch_observations": total - 16,
            "score_block_entries": len(blocks),
            "score_block_patch_lookups": 3 * len(blocks),
            "frontier_group_entries": sum(len(group) for groups in group_cache.values() for group in groups),
            "factor_projection_entries": sum(raw_count for raw_count, _ in table_cache),
            "factor_weight_entries": sum(len(table) for tables in table_cache.values() for table in tables),
        },
    )


def score(model: _Model, full: str) -> float:
    """Sum the trained patch scores of a complete layout, in natural-log units."""
    _validate(full)
    bits = int(full, 2)
    weights = model.score_blocks
    total = sum(
        weights[(((bits >> top) & 15) << 4) | ((bits >> bottom) & 15)]
        for top, bottom in _SCORE_SHIFTS
    )
    return total / SCORE_SCALE


def _solve(model, observed, work):
    _validate(observed, masked=True)
    missing = [index for index, char in enumerate(observed) if char == "?"]
    if not missing:
        return observed
    top = missing[0] // COLS
    bottom = missing[-1] // COLS
    left = min(index % COLS for index in missing)
    right = max(index % COLS for index in missing)
    height, width = bottom - top + 1, right - left + 1
    if len(missing) != height * width or (height, width) not in model.plans:
        raise ValueError("expected one rectangular 3x4 or 5x8 hole")

    origin = top * COLS + left
    values = [0]
    backtrace = []
    for step in model.plans[height, width]:
        terms = []
        for patch in step.patches:
            if not (0 <= top + patch.row < ROWS - 1 and 0 <= left + patch.col < COLS - 1):
                continue
            fixed = sum(bit for offset, bit in patch.fixed_cells if observed[origin + offset] == "1")
            terms.append(patch.tables[fixed])
            if work is not None:
                work["fixed_bit_reads"] += len(patch.fixed_cells)

        # The low bit of each raw state is the new cell; the other bits encode
        # the previous frontier. Grouping removes cells with no future factors.
        updates = chain.from_iterable(zip(values, values))
        for term in terms:
            updates = map(add, updates, term)
        raw_values = list(updates)
        groups = step.groups
        if len(groups[0]) == 1:
            values = raw_values
            backtrace.append(None)
        else:
            if len(groups[0]) == 2:
                best = [
                    first if raw_values[first] >= raw_values[second] else second
                    for first, second in groups
                ]
            else:
                value_at = raw_values.__getitem__
                best = [max(group, key=value_at) for group in groups]
            values = [raw_values[index] for index in best]
            backtrace.append(best)
        if work is not None:
            work["active_patch_factors"] += len(terms)
            work["factor_additions"] += len(terms) * len(raw_values)
            work["transition_candidates"] += len(raw_values)
            work["state_comparisons"] += len(raw_values) - len(groups)
            work["peak_candidate_states"] = max(work["peak_candidate_states"], len(raw_values))

    answer = list(observed)
    state = 0  # The final frontier is empty.
    for cell in range(len(backtrace) - 1, -1, -1):
        step_backtrace = backtrace[cell]
        raw = state if step_backtrace is None else step_backtrace[state]
        col, row = divmod(cell, height)
        answer[origin + row * COLS + col] = "1" if raw & 1 else "0"
        state = raw >> 1
    return "".join(answer)


def solve(model: _Model, observed: str) -> str:
    """Return a maximum-score completion preserving every observed cell."""
    return _solve(model, observed, None)


def solve_with_work(model: _Model, observed: str) -> tuple[str, dict[str, int]]:
    """Report deterministic counts for the same search performed by solve."""
    work = dict.fromkeys((
        "active_patch_factors",
        "factor_additions",
        "fixed_bit_reads",
        "transition_candidates",
        "state_comparisons",
        "peak_candidate_states",
    ), 0)
    return _solve(model, observed, work), work
