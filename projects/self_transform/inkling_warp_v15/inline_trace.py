"""Score a literal in-place annotation, with no held-out calls or model training."""

from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys
from time import perf_counter
import torch as t

from mask import Resident, attach, runtime, check, emit, sha
from bound_book import expand
from bound_run import PIN
from call_language import BAR, END
from common import raw
from desk_serve import load, INPUTS
from desks import DESKS, HEAD, USER, MODEL, END as CLOSE, key
from pair_order import request
from programs import bind
from smallfit import ceiling
from tape import precompute


INSTRUCTION = (
    "Write the action name, then | and the complete request word for word. "
    "Mark each argument in place as [original words](field_name). "
    "Use one to four such links in mention order. Return only this line."
)
ARMS = ("short", "examples", "edit", "both")
LEFT, RIGHT, LABEL, DONE = 196989, 60, 7, 8


def package(blob, mode, start, end):
    check(sha(blob) == PIN and mode in ARMS, "source")
    check(all(type(x) is int and -3072 <= x <= 3072 for x in (start, end)), "bounds")
    data = (
        blob
        + struct.pack("<4sBhh", b"INL1", ARMS.index(mode), start, end)
        + INSTRUCTION.encode("ascii")
    )
    check(len(data) + 32 <= 16384, "budget")
    return data + sha256(data).digest()


def spans(text, target):
    name, *args = target.split("|")
    words = text.split()
    check(
        " ".join(words) == text and not set(text) & set("[]()|") and 1 <= len(args) <= 4, "source words"
    )

    def ways(cursor, left):
        if not left:
            yield []
            return
        role, term = left[0].split("=", 1)
        n = len(term.split())
        for i in range(cursor, len(words) - n + 1):
            if " ".join(words[i : i + n]) == term:
                for rest in ways(i + n, left[1:]):
                    yield [(i, i + n, role)] + rest

    (answer,) = ways(0, args)
    return name, words, {i: (j, role) for i, j, role in answer}


def annotate(text, target):
    name, words, fields = spans(text, target)
    tokens = [name + "|"]
    i = 0
    while i < len(words):
        if i in fields:
            j, r = fields[i]
            tokens.append("[" + " ".join(words[i:j]) + "](" + r + ")")
            i = j
        else:
            tokens.append(words[i])
            i += 1
    return " ".join(tokens)


def prompt(lang, tables, d, text, examples):
    head, rank = tables[d]

    def turn(s):
        return USER + s + CLOSE + MODEL

    check(head.count(HEAD) == 1, "heading")
    base = head.replace(HEAD, INSTRUCTION)
    if examples:
        for r in rank(dict(text=text))[:4]:
            base += turn(r["text"]) + annotate(r["text"], r["target"]) + CLOSE
    src = list(lang.tokens(base + turn(text)))
    check(0 < len(src) <= 512, "input")
    return src


def path(lang, d, text, target):
    """Use the reference only to advance along an already specified prefix grammar."""
    name, words, fields = spans(text, target)
    out = []
    branches = []

    def nextone(token, kind, options):
        options = sorted(set(options))
        check(token in options, "unreachable")
        if len(options) > 1:
            branches.append((len(out), kind, options, token))
        out.append(token)

    def label(name, options, stop, kind):
        piece = lang.tokens(name)
        check(piece in options, "vocabulary")
        for k, v in enumerate((*piece, stop)):
            nextone(v, kind, [q[k] if k < len(q) else stop for q in options if q[:k] == piece[:k]])

    label(name, [p for p, _ in lang.actions[d]], BAR, "action")
    shifted = [lang.tokens(" " + w) for w in words]
    check(all(q and q[0] not in (LEFT, RIGHT) for q in shifted), "word boundary")
    i = count = 0
    while i < len(words):
        opts = []
        if count < 4:
            opts.append(LEFT)
        if count or i + 1 < len(words):
            opts.append(shifted[i][0])
        if i not in fields:
            nextone(shifted[i][0], "open", opts)
            out.extend(shifted[i][1:])
            i += 1
            continue
        nextone(LEFT, "open", opts)
        j, r = fields[i]
        out.extend(lang.tokens(words[i]))
        i += 1
        while i < j:
            nextone(shifted[i][0], "close", [RIGHT, shifted[i][0]])
            out.extend(shifted[i][1:])
            i += 1
        nextone(RIGHT, "close", [RIGHT] + ([shifted[i][0]] if i < len(words) else []))
        out.append(LABEL)
        label(r, lang.labels, DONE, "role")
        count += 1
    out.append(END)
    check(out == list(lang.tokens(annotate(text, target) + CLOSE)) and len(out) <= 48, "canonical")
    return out, branches


def prepare(lang, tables, d, rows, examples):
    data = []
    paths = []
    for r in rows:
        text = request(lang, r)
        goal, trace = path(lang, d, text, lang.text(r["goal"][:-1]))
        ids = prompt(lang, tables, d, text, examples)
        data.append(dict(case=r["case"], ids=ids, goal=goal))
        paths.append(trace)
    return data, paths


def score(run, batch, paths):
    hs, targets = precompute(run, batch)
    h = hs[:, 0].contiguous()
    expected = sum((r["goal"] for r in batch), [])
    check(len(h) == len(expected) and targets.tolist() == expected, "answer order")
    logits = run.model.logits(h)
    check(t.isfinite(logits).all() and logits.abs().max() <= 30.00001, "cap")
    pos = 0
    cases = []
    for record, choices in zip(batch, paths, strict=True):
        events = []
        for at, kind, opts, y in choices:
            scores = logits[pos + at, opts]
            if kind in ("open", "close"):
                fence = LEFT if kind == "open" else RIGHT
                check(len(opts) == 2 and fence in opts, "binary")
                k = opts.index(fence)
                # No source word, token ID, target label or generated text is recorded.
                events.append([kind, int(fence == y), k, float(scores[k]), float(scores[1 - k])])
            else:
                events.append([kind, int(opts[int(scores.argmax())] == y)])
        cases.append(dict(id=key(record["case"]), steps=events))
        pos += len(record["goal"])
    return cases, sha(raw(h)), sha(raw(targets))


def run(source, archive):
    start = perf_counter()
    runtime("st15_inline", "desks.json:fit-examples+validation-64 + retain")
    tasks = load(source)
    b = archive.read_bytes()
    check(sha(b) == PIN, "source")
    s = Resident(attach())
    lang, tables, params = expand(s.tok, b)
    emit(
        event="input",
        input=INPUTS,
        archive=PIN,
        policy_bytes=len(package(b, "both", 0, 0)),
        instruction=sha(INSTRUCTION.encode()),
        schema=sha(lang.schema),
    )
    for mode in ARMS:
        use_edit = mode in ("edit", "both")
        examples = mode in ("examples", "both")
        before = perf_counter()
        with bind(s, "attention", params) if use_edit else nullcontext():
            for d in DESKS:
                rows = tasks[d]["val"]["catalog"]
                for i in range(0, len(rows), 3):
                    batch, paths = prepare(lang, tables, d, rows[i : i + 3], examples)
                    cases, hs, targets = score(s, batch, paths)
                    emit(
                        event="observed",
                        mode=mode,
                        desk=d,
                        index=i,
                        source=key(batch),
                        features=hs,
                        targets=targets,
                        cases=cases,
                        prompt=sum(len(r["ids"]) for r in batch),
                        answer=sum(len(r["goal"]) for r in batch),
                        peak_kib=ceiling(),
                    )
                    check(perf_counter() - start < 90 * 60, "wall")
        emit(event="done", mode=mode, seconds=perf_counter() - before)
        s.verify(mode, full=True)
    emit(event="complete", seconds=perf_counter() - start, peak_kib=ceiling())


if __name__ == "__main__":
    run(*[Path(x).resolve() for x in sys.argv[1:]])
