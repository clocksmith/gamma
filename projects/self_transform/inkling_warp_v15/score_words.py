"""Strict UPOS scoring. Inputs are UTF-8 JSON. Invalid runs emit no score."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

UPOS = frozenset(
    "ADJ ADP ADV AUX CCONJ DET INTJ NOUN NUM PART PRON PROPN PUNCT SCONJ SYM VERB X".split()
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, "duplicate object key")
        obj[key] = value
    return obj


def reject_number(_):
    raise ValueError("numbers are not allowed")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_input(path):
    data = Path(path).read_bytes()
    obj = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,
                     parse_int=reject_number, parse_float=reject_number,
                     parse_constant=reject_number)
    return obj, digest(data)


def nonempty_string(value):
    return isinstance(value, str) and bool(value.encode("utf-8"))


def lengths(prompts):
    require(isinstance(prompts, list) and prompts, "expected nonempty prompt list")
    sizes = {}
    for item in prompts:
        require(isinstance(item, dict) and item.keys() == {"id", "words"},
                "invalid prompt fields")
        sid, words = item["id"], item["words"]
        require(nonempty_string(sid) and sid not in sizes, "invalid or repeated id")
        require(isinstance(words, list) and 11 <= len(words) <= 20
                and all(map(nonempty_string, words)), "invalid word list")
        sizes[sid] = len(words)
    return sizes


def validate(mapping, sizes, role):
    require(isinstance(mapping, dict) and mapping.keys() == sizes.keys(),
            f"{role} must map exactly the prompt ids")
    for sid, count in sizes.items():
        tags = mapping[sid]
        require(isinstance(tags, list) and len(tags) == count,
                f"misaligned {role}")
        require(all(isinstance(tag, str) and tag in UPOS for tag in tags),
                f"invalid UPOS in {role}")


def error_type(expected, actual):
    """Group mismatches without reporting either tag or its direction."""
    pair = {expected, actual}
    if pair & {"PUNCT", "SYM"}:
        return "punctuation_or_symbol"
    if pair == {"NOUN", "PROPN"}:
        return "noun_kind"
    if pair == {"VERB", "AUX"}:
        return "verb_function"
    if pair == {"ADJ", "ADV"}:
        return "modifier_kind"
    if pair == {"DET", "PRON"}:
        return "reference_word"
    if pair <= {"ADP", "CCONJ", "SCONJ", "PART"}:
        return "linking_word"
    return "other"


def score(sizes, keys, predictions):
    errors = Counter()
    per_id = {}
    exact = right = 0
    for sid, count in sizes.items():
        hits = 0
        for expected, actual in zip(keys[sid], predictions[sid], strict=True):
            if expected == actual:
                hits += 1
            else:
                errors[error_type(expected, actual)] += 1
        per_id[sid] = {"pass": hits == count, "right": hits, "words": count}
        exact += hits == count
        right += hits
    words = sum(sizes.values())
    return {
        "sentences": len(sizes), "exact": exact, "sentence_accuracy": exact / len(sizes),
        "words": words, "right": right, "token_accuracy": right / words,
        "error_types": errors, "per_id": per_id,
    }


def main(paths):
    require(len(paths) == 3, "usage: score_words.py prompts.json keys.json predictions.json")
    hashes = {"scorer": digest(Path(__file__).read_bytes())}
    prompts, hashes["prompts"] = read_input(paths[0])
    sizes = lengths(prompts)
    keys, hashes["keys"] = read_input(paths[1])
    validate(keys, sizes, "keys")
    predictions, hashes["predictions"] = read_input(paths[2])
    validate(predictions, sizes, "predictions")
    result = score(sizes, keys, predictions)
    result["sha256"] = hashes
    print(json.dumps(result, ensure_ascii=True, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, UnicodeError, RecursionError, json.JSONDecodeError):
        sys.exit("unreadable or malformed input")
    except ValueError as exc:
        sys.exit(str(exc))
