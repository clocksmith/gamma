"""Reproduce the English EWT UPOS sentence splits using a committed private seed."""
import argparse
import collections
import hashlib
import hmac
import json
import os
from pathlib import Path
import stat
import unicodedata

PIN = "fa6b2c9fc048273ee52f9609bcdc5880df366b6b72847e01a353259ea78c2a37"
DEFAULT = Path.home() / "deco-scratch/iw12-service-stage/voice_sources/en_ewt-ud-train.conllu"
BASE = Path(__file__).resolve().parent
N = {"reserve": 200, "validation": 64, "dev": 80, "train": 256}
UPOS = set("ADJ ADP ADV AUX CCONJ DET INTJ NOUN NUM PART PRON PROPN PUNCT SCONJ SYM VERB X".split())
Sentence = collections.namedtuple("Sentence", "index doc words tags raw_norm words_norm")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def corpus(data):
    check(sha(data) == PIN, "Unexpected source SHA256")
    doc = None
    texts, sequences, stats = (collections.Counter() for _ in range(3))
    documents, candidates = set(), []
    for idx, block in enumerate(data.decode("utf-8").strip().split("\n\n")):
        rows, raw = [], None
        stats["sentences"] += 1
        for line in block.splitlines():
            if line.startswith("# newdoc id = "):
                doc = line.split(" = ", 1)[1]
                documents.add(doc)
            elif line.startswith("# text = "):
                raw = line.split(" = ", 1)[1]
            elif not line.startswith("#"):
                fields = line.split("\t")
                check(len(fields) == 10, "Malformed CoNLL-U row")
                rows.append(fields)
        check(doc and raw and rows, "Missing sentence metadata")
        ordinary = [r for r in rows if r[0].isascii() and r[0].isdecimal()]
        words = [r[1] for r in ordinary]
        a, b = normalize(raw), normalize(" ".join(words))
        texts[a] += 1
        sequences[b] += 1
        if len(ordinary) != len(rows):
            stats["excluded_noninteger"] += 1
            continue
        if not 11 <= len(rows) <= 20:
            stats["excluded_length_after_integer_check"] += 1
            continue
        check(all(r[0] == str(k) for k, r in enumerate(rows, 1)), "Bad integer indexing")
        candidates.append(Sentence(idx, doc, words, [r[3] for r in rows], a, b))
    eligible = collections.defaultdict(list)
    for s in candidates:
        if texts[s.raw_norm] != 1 or sequences[s.words_norm] != 1:
            stats["excluded_duplicates_after_length_check"] += 1
            continue
        eligible[s.doc].append(s)
    stats["documents"] = len(documents)
    stats["eligible_documents"] = len(eligible)
    stats["eligible_sentences"] = sum(map(len, eligible.values()))
    return eligible, dict(stats)


def split(eligible, seed):
    def rank(domain, value):
        message = ("ewt-words-v1\0" + domain + "\0" + str(value)).encode("utf-8")
        return hmac.digest(seed, message, "sha256")

    def order(domain, seq):
        return sorted(seq, key=lambda s: (rank(domain, s.index), s.index))

    available = set(eligible)
    chosen = {}
    for name in ("reserve", "validation", "dev"):
        docs = sorted(available, key=lambda d: (rank(name + "-doc", d), d))[:N[name]]
        available.difference_update(docs)
        chosen[name] = [order(name + "-row", eligible[doc])[0] for doc in docs]
    pool = [s for doc in available for s in eligible[doc]]
    chosen["train"] = order("train-row", pool)[:N["train"]]
    return {k: [(rank("id", s.index).hex()[:32], s) for s in rows] for k, rows in chosen.items()}


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def render(chosen, source_stats, commitment):
    files = {}
    seen_id, seen_doc, seen_text, seen_sequence = set(), set(), set(), set()
    sizes = {}
    for name, items in chosen.items():
        docs = {s.doc for _, s in items}
        check(len(items) == N[name], "Wrong split size")
        check(name == "train" or len(docs) == len(items), "Repeated document")
        check(seen_doc.isdisjoint(docs), "Shared document")
        seen_doc.update(docs)
        prompts, keys = [], {}
        for uid, s in items:
            check(uid.isascii() and uid not in seen_id, "Repeated or invalid ID")
            check(s.raw_norm not in seen_text and s.words_norm not in seen_sequence, "Repeated sentence")
            check(11 <= len(s.words) <= 20 and len(s.words) == len(s.tags), "Alignment error")
            check(all(s.words) and set(s.tags) <= UPOS, "Invalid words or labels")
            seen_id.add(uid)
            seen_text.add(s.raw_norm)
            seen_sequence.add(s.words_norm)
            prompts.append({"id": uid, "words": s.words})
            keys[uid] = s.tags
        prefix = "private/" if name == "reserve" else ""
        files[prefix + name + "-prompts.json"] = encode(prompts)
        files[prefix + name + "-keys.json"] = encode(keys)
        lengths = [len(s.words) for _, s in items]
        sizes[name] = {"sentences": len(items), "documents": len(docs), "tokens": sum(lengths),
                       "min_length": min(lengths), "max_length": max(lengths)}
    files["provenance.json"] = encode({
        "source": "Universal Dependencies English EWT, en_ewt-ud-train.conllu",
        "source_sha256": PIN, "seed_sha256": commitment,
        "unicode_version": unicodedata.unidata_version, "source_counts": source_stats,
        "splits": sizes, "distinct_documents_used": len(seen_doc),
        "overlapping_documents": 0, "duplicate_sentences": 0,
        "split_method": "See REPRODUCE.md and make_words.py",
    })
    return files


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "verify"))
    parser.add_argument("--source", type=Path, default=DEFAULT)
    args = parser.parse_args()
    for directory in (BASE, BASE / "private"):
        check(not directory.is_symlink() and stat.S_IMODE(directory.stat().st_mode) == 0o700,
              "Use private directories with mode 0700")
    seed = (BASE / "private/seed.bin").read_bytes()
    commitment = sha(seed)
    check(len(seed) == 32 and (BASE / "seed-commitment.sha256").read_text() ==
          f"{commitment}  private/seed.bin\n", "Seed commitment mismatch")
    eligible, counts = corpus(args.source.read_bytes())
    files = render(split(eligible, seed), counts, commitment)
    digests = {name: sha(data) for name, data in files.items()}
    for name in ("make_words.py", "REPRODUCE.md", "seed-commitment.sha256", "private/seed.bin"):
        digests[name] = sha((BASE / name).read_bytes())
    files["SHA256SUMS"] = "".join(f"{digests[name]}  {name}\n" for name in sorted(digests)).encode()
    if args.action == "build":
        check(not any((BASE / name).exists() for name in files), "Output already exists")
        for name, data in files.items():
            with (BASE / name).open("xb") as stream:
                stream.write(data)
    for name, data in files.items():
        check((BASE / name).read_bytes() == data, f"Reproduction failed for {name}")
    for name in list(digests) + ["SHA256SUMS"]:
        path = BASE / name
        check(not path.is_symlink() and stat.S_IMODE(path.stat().st_mode) == 0o600, "Use mode 0600 for files")
    print(files["provenance.json"].decode().strip())
    print(files["SHA256SUMS"].decode(), end="")
    print(sha(files["SHA256SUMS"]), " SHA256SUMS")


if __name__ == "__main__":
    main()
