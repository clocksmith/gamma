"""Frozen, first-round greedy replay for the autonomous drafting development study."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import types
import unicodedata


WIDTHS = (32, 64)
VOCABULARY_SIZE = 248_320  # Runtime logits in the autonomous pilot README.
TOKEN_BITS = (VOCABULARY_SIZE - 1).bit_length()
TRACE_FIELDS = {"prompt", "input", "anchor", "top", "output"}
SCHEMA = "gamma.autonomous.compare/v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def validate_ids(value, where, *, distinct=False):
    if type(value) is not list or any(
        type(token) is not int or not 0 <= token < VOCABULARY_SIZE for token in value
    ):
        raise ValueError(f"{where}: expected a list of vocabulary IDs")
    if distinct and len(set(value)) != len(value):
        raise ValueError(f"{where}: repeated candidate ID")


def validate_dataset(document, name):
    if type(document) is not dict or set(document) != {"sha256", "cases"}:
        raise ValueError(f"{name}: expected sha256 and cases")
    model = document["sha256"]
    if type(model) is not str or len(model) != 64 or any(c not in "0123456789abcdef" for c in model):
        raise ValueError(f"{name}: invalid model SHA-256")
    cases = document["cases"]
    if type(cases) is not list or not cases:
        raise ValueError(f"{name}: cases must be a nonempty list")
    for index, case in enumerate(cases):
        where = f"{name} case {index}"
        if type(case) is not dict or set(case) - {"group"} != TRACE_FIELDS:
            raise ValueError(f"{where}: invalid case schema")
        for field in ("prompt", "group"):
            value = case.get(field, "ungrouped")
            if type(value) is not str or not value.strip():
                raise ValueError(f"{where}: empty or invalid {field}")
        for field in ("input", "top", "output"):
            validate_ids(case[field], f"{where}.{field}", distinct=field == "top")
        validate_ids([case["anchor"]], f"{where}.anchor")
        minimum_output = max(WIDTHS) + 1 if name == "evaluation" else 0
        if not case["input"] or len(case["top"]) != 64 or len(case["output"]) < minimum_output:
            raise ValueError(f"{where}: incomplete input, prefill ranking or continuation")
        if case["top"][0] != case["anchor"]:
            raise ValueError(f"{where}: prefill rank 1 must equal the anchor")


def read_json(data):
    def unique_keys(pairs):
        record = {}
        for key, value in pairs:
            if key in record:
                raise ValueError(f"duplicate JSON key {key!r}")
            record[key] = value
        return record

    return json.loads(data, object_pairs_hook=unique_keys)


def validate_splits(train, evaluation):
    validate_dataset(train, "train")
    validate_dataset(evaluation, "evaluation")
    if train["sha256"] != evaluation["sha256"]:
        raise ValueError("train and evaluation model SHA-256 differ")
    seen_text, seen_input = set(), set()
    for split, cases in (("train", train["cases"]), ("evaluation", evaluation["cases"])):
        for index, case in enumerate(cases):
            prompt = " ".join(unicodedata.normalize("NFKC", case["prompt"]).casefold().split())
            tokens = tuple(case["input"])
            if prompt in seen_text or tokens in seen_input:
                raise ValueError(f"{split} case {index}: duplicate prompt or tokenized prompt")
            seen_text.add(prompt)
            seen_input.add(tokens)


def public_case(case):
    return {"input": list(case["input"]), "anchor": case["anchor"], "top": list(case["top"])}


def training_batch(train):
    return [dict(public_case(row), output=list(row["output"])) for row in train]


def ranked_supports(predict, train, case, width, size):
    rows = predict(training_batch(train), public_case(case), width, size=size)
    if type(rows) is not list or len(rows) != width:
        raise ValueError("predict must return exactly k support lists")
    for position, row in enumerate(rows, 1):
        validate_ids(row, f"support at position {position}", distinct=True)
        if len(row) > size:
            raise ValueError(f"support at position {position} exceeds {size}")
    return rows


def lookup_path(method, case, width):
    path = method.lookup(public_case(case), width)
    validate_ids(path, "prompt lookup")
    if len(path) > width or set(path) - set(case["input"]):
        raise ValueError("lookup must stay within k and copy only prompt IDs")
    return path


def fixed_with_copy(case, lookup, size):
    """Fit one prompt-specific set to the same per-position ID cap."""
    copy_ids = list(dict.fromkeys(lookup + case["input"][::-1]))
    copy_budget = max(size // 2, len(set(lookup)))
    return list(dict.fromkeys(copy_ids[:copy_budget] + case["top"][:size]))[:size]


def shared_path(basis, lookup, width):
    """Use the digital lookup ranking whenever its ID is in the shared set."""
    allowed = set(basis)
    return [
        lookup[i] if i < len(lookup) and lookup[i] in allowed else basis[0]
        for i in range(width)
    ]


def unary_path(rows):
    path = []
    for row in rows:
        if not row:
            break
        path.append(row[0])
    return path


def draft_arms(method, train, case, width):
    lookup = lookup_path(method, case, width)
    arms = {
        "digital_prompt_lookup": ([[token] for token in lookup], lookup, False, 0, 1),
        "target_only": ([], [], False, 0, 0),
    }
    for size in WIDTHS:
        rows = ranked_supports(method.predict, train, case, width, size)
        arms[f"position_specific_{size}"] = (rows, unary_path(rows), False, len(case["top"]), size)
        if hasattr(method, "predict_shared"):
            shared = ranked_supports(method.predict_shared, train, case, width, size)
            if any(row != shared[0] for row in shared[1:]):
                raise ValueError("trained shared control returned different support by position")
            path = shared_path(shared[0], lookup, width) if shared[0] else []
            arms[f"trained_shared_copy_{size}"] = (shared, path, True, len(case["top"]), size)
            allowed = set(shared[0])
            reranked = [
                next((token for token in row if token in allowed), fallback)
                for row, fallback in zip(rows, path)
            ]
            arms[f"trained_fixed_position_rank_{size}"] = (
                shared, reranked, True, len(case["top"]), size
            )
        if hasattr(method, "predict_without_copy"):
            no_copy = ranked_supports(method.predict_without_copy, train, case, width, size)
            arms[f"position_without_copy_{size}"] = (
                no_copy, unary_path(no_copy), False, len(case["top"]), size
            )
        if hasattr(method, "draft_conditional"):
            control = method.draft_conditional(
                training_batch(train), public_case(case), width, size=size, coupling=0.0
            )
            validate_ids(control, "zero-coupling draft")
            if control != unary_path(rows):
                raise ValueError("zero coupling must reproduce the unary path")
            path = method.draft_conditional(
                training_batch(train), public_case(case), width, size=size, coupling=0.25
            )
            validate_ids(path, "conditional draft")
            if len(path) > width or any(token not in row for token, row in zip(path, rows)):
                raise ValueError("conditional draft escaped the frozen unary supports")
            arms[f"conditional_{size}"] = (rows, path, False, len(case["top"]), size)

        prefill = case["top"][:size]
        arms[f"shared_prefill_{size}"] = (
            [prefill] * width, [prefill[0]] * width, True, len(prefill), size
        )
        fixed = fixed_with_copy(case, lookup, size)
        # If lookup abstains, default to the highest ranked available prefill ID.
        first_prefill = next((token for token in prefill if token in fixed), fixed[0])
        ordered = [first_prefill] + [token for token in fixed if token != first_prefill]
        arms[f"fixed_prefill_copy_{size}"] = (
            [ordered] * width, shared_path(ordered, lookup, width), True, len(prefill), size
        )
        expanded = list(dict.fromkeys(prefill + case["input"]))
        arms[f"expanded_prefill_copy_{size}"] = (
            [expanded] * width, shared_path(expanded, lookup, width), True, len(prefill),
            size + len(case["input"]),
        )
    return arms


def prefix_length(checks):
    for position, success in enumerate(checks):
        if not success:
            return position
    return len(checks)


def measure(rows, path, shared, prefill_ids, row_capacity, case, width, *, arm):
    output = case["output"]
    hits = [target in row for row, target in zip(rows, output)]
    oracle = prefix_length(hits)
    accepted = prefix_length([guess == target for guess, target in zip(path, output)])
    if accepted > oracle or any(guess not in row for guess, row in zip(path, rows)):
        raise ValueError("draft escaped its declared support")
    length_bits = width.bit_length()
    slots = rows[:1] if shared else rows
    input_ids = 0 if arm.startswith("shared_prefill_") else len(case["input"])
    writes = TOKEN_BITS * (input_ids + 1 + prefill_ids)
    reads = TOKEN_BITS * len(path) + length_bits
    full_width = width + 1
    if arm == "target_only":
        writes = reads = 0
        full_width = 1
    # The palette is an alternative per-request write if silicon generates supports.
    # Full-vocabulary ID payload is used for the actual represented proposal.
    return {
        "accepted_draft_prefix": accepted,
        "committed_with_target_token": accepted + 1,
        "target_token_kind": (
            "correction" if accepted < len(path) else "bonus" if len(path) == width else "next_after_short_draft"
        ),
        "support_oracle_prefix": oracle,
        "support_oracle_committed": oracle + 1,
        "support_hit_positions": [i for i, hit in enumerate(hits, 1) if hit],
        "support_widths": [len(row) for row in rows] + [0] * (width - len(rows)),
        "support_union_size": len({token for row in slots for token in row}),
        "support_sha256": fingerprint(rows),
        "draft_ids": path,
        "verification_positions": {
            "full_width": full_width,
            "submitted_path": len(path) + 1,
            "through_decision": accepted + 1,
        },
        "logical_payload_bits": {
            "conditioning_ids": writes,
            "draft_read_ids_and_count": reads,
            "accepted_count_and_target_id_if_feedback": (
                0 if arm == "target_only" else length_bits + TOKEN_BITS
            ),
            "palette_ids_and_row_counts_if_precomputed": (
                TOKEN_BITS * sum(map(len, slots)) + row_capacity.bit_length() * len(slots)
            ),
            "draft_read_palette_indices_and_count_if_precomputed": (
                0 if arm == "target_only"
                else length_bits + sum((len(row) - 1).bit_length() for row in rows[:len(path)])
            ),
        },
    }


def aggregate(rows):
    result = {}
    for arm, first in rows[0]["arms"].items():
        scores = [row["arms"][arm] for row in rows]
        summary = {
            field: sum(score[field] for score in scores)
            for field in (
                "accepted_draft_prefix", "committed_with_target_token", "support_oracle_prefix",
                "support_oracle_committed",
            )
        }
        for field in ("verification_positions", "logical_payload_bits"):
            summary[field] = {
                key: sum(score[field][key] for score in scores) for key in first[field]
            }
        committed = summary["committed_with_target_token"]
        summary["cases"] = len(rows)
        summary["mean_accepted_draft_prefix"] = summary["accepted_draft_prefix"] / len(rows)
        summary["mean_support_oracle_prefix"] = summary["support_oracle_prefix"] / len(rows)
        summary["committed_per_full_width_position"] = committed / summary["verification_positions"]["full_width"]
        summary["committed_per_submitted_position"] = committed / summary["verification_positions"]["submitted_path"]
        summary["logical_write_read_bits_per_committed"] = (
            summary["logical_payload_bits"]["conditioning_ids"]
            + summary["logical_payload_bits"]["draft_read_ids_and_count"]
        ) / committed
        result[arm] = summary
    return result


def compare(train, evaluation, method):
    validate_splits(train, evaluation)
    result = {}
    for width in WIDTHS:
        rows = []
        for index, case in enumerate(evaluation["cases"]):
            # Proposal receives only the approved fields and disjoint training rows.
            arms = draft_arms(method, train["cases"], public_case(case), width)
            rows.append({
                "case_index": index,
                "prompt_sha256": digest(case["prompt"].encode()),
                "group": case.get("group", "ungrouped"),
                "input_tokens": len(case["input"]),
                "target_sha256": fingerprint(case["output"][:width + 1]),
                "arms": {name: measure(*draft, case, width, arm=name) for name, draft in arms.items()},
            })
        groups = {row["group"] for row in rows}
        result[str(width)] = {
            "overall": aggregate(rows),
            "groups": {
                group: aggregate([row for row in rows if row["group"] == group])
                for group in sorted(groups)
            },
            "per_prompt": rows,
        }
    return result


def freeze(args):
    files = {
        "scorer": Path(__file__),
        "train": args.train,
        "evaluation": args.evaluation,
        "method": args.method,
    }
    sources = {name: path.read_bytes() for name, path in files.items()}
    manifest = {
        "schema": SCHEMA,
        "status": "development_shared_checkout",
        "sha256": {name: digest(source) for name, source in sources.items()},
        "draft_widths": WIDTHS,
        "support_caps": WIDTHS,
        "vocabulary_size": VOCABULARY_SIZE,
    }
    manifest["manifest_sha256"] = fingerprint(manifest)
    return manifest, sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "score"))
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--evaluation", type=Path, required=True)
    parser.add_argument("--method", type=Path, default=Path(__file__).with_name("predictions.py"))
    parser.add_argument("--expect", help="manifest SHA-256 recorded before scoring")
    args = parser.parse_args()
    try:
        manifest, sources = freeze(args)
        if args.action == "freeze":
            print(json.dumps(manifest, indent=2, sort_keys=True))
            return
        if args.expect != manifest["manifest_sha256"]:
            raise ValueError("freeze SHA-256 differs or is missing")
        train = read_json(sources["train"])
        evaluation = read_json(sources["evaluation"])
        validate_splits(train, evaluation)
        method = types.ModuleType("frozen_predictions")
        exec(compile(sources["method"], str(args.method), "exec"), method.__dict__)
        result = {
            "freeze": manifest,
            "model_sha256": evaluation["sha256"],
            "case_counts": {"train": len(train["cases"]), "evaluation": len(evaluation["cases"])},
            "training_group_counts": {
                group: sum(row.get("group", "ungrouped") == group for row in train["cases"])
                for group in sorted({row.get("group", "ungrouped") for row in train["cases"]})
            },
            "comparison": compare(train, evaluation, method),
        }
    except (OSError, ValueError) as error:
        parser.exit(2, f"comparison rejected: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
