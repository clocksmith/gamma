"""Verify an A08 dictionary using only Python's standard library."""
import argparse
import hashlib
import json
from pathlib import Path


def check(corpus, dictionary, slots, cap):
    files = [s.encode("utf-8") for s in corpus["programs"]]
    metadata = corpus["files"]
    if len(metadata) != 6 or len(files) != 6:
        raise ValueError("Expected the six A08 inputs")
    for file, source in zip(files, metadata):
        if len(file) != source["bytes"] or hashlib.sha256(file).hexdigest() != source["sha256"]:
            raise ValueError("Source bytes differ from corpus metadata")
    words = [word.encode("utf-8") for word in dictionary]
    if not words or len(set(words)) != len(words) or len(words) > slots:
        raise ValueError("Empty, duplicate, or excess dictionary")
    for string, word in zip(dictionary, words):
        if not word or word in files or (cap and len(word) > cap):
            raise ValueError("Length or whole-file rule failed")
        occurrences = sum(word in file for file in files)
        if occurrences < (1 if len(string) == 1 else 2):
            raise ValueError("Dictionary entry does not meet sharing rule")
    reconstructed = []
    for file in files:
        parent = {0: None}
        for i in range(len(file)):
            if i in parent:
                for idx, word in enumerate(words):
                    if file.startswith(word, i):
                        parent.setdefault(i + len(word), (i, idx))
        if len(file) not in parent:
            raise ValueError("No complete parse")
        cursor = len(file)
        ids = []
        while cursor:
            cursor, idx = parent[cursor]
            ids.append(idx)
        decoded = b"".join(words[idx] for idx in reversed(ids))
        if decoded != file:
            raise ValueError("Decoded bytes differ")
        reconstructed.append({"bytes": len(decoded), "tokens": len(ids),
                              "sha256": hashlib.sha256(decoded).hexdigest()})
    return {"verified_entries": len(words), "max_entry_bytes": max(map(len, words)),
            "files": reconstructed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path)
    parser.add_argument("witness", type=Path)
    parser.add_argument("--slots", type=int, default=71)
    parser.add_argument("--cap", type=int)
    args = parser.parse_args()
    instance = json.loads(args.suite.read_text())["corpora"]["A08"]
    words = json.loads(args.witness.read_text())["dictionary"]
    print(json.dumps(check(instance, words, args.slots, args.cap), indent=2))
