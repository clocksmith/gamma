"""Replay two fixed development packets on one fresh base. No teacher, fitting or answer key."""
from hashlib import sha256
from pathlib import Path
import os
import sys
import torch as t

from common import HERE, check, emit, raw, runtime, sha
from live import Resident, attach, rows
from packet import Engine


def stamps(words):
    full, half = sha256(), sha256()
    for site in words:
        full.update(raw(site))
        half.update(raw(site.bfloat16().view(t.int16)))
    return dict(fp32=full.hexdigest(), bf16=half.hexdigest())


def main(out, library):
    runtime("st14_replay", "dev-prompts.json")
    check(not os.environ.get("LANG_FILES"), "unset the teacher directory")
    for line in (HERE / "PLAY.sha256").read_text().splitlines():
        expected, path = line.split()
        check(sha((HERE / path).read_bytes()) == expected, path)
    tok = attach()
    prompts = rows(tok, "dev")
    packets = {name: (HERE / "task_packets" / (name + ".bin")).read_bytes()
               for name in ("wave", "rank1")}
    check(len(prompts) == 16, "input count")
    emit(event="inputs", count=len(prompts), library=sha(library.read_bytes()),
         packets={k: sha(v) for k, v in packets.items()})
    if "--check" in sys.argv:
        return
    model = Resident(tok)
    engine = Engine(library, model.weights)
    initial = stamps(model.weights)
    emit(event="start", **initial)
    model.decode(prompts, "base", out)
    model.verify("base", full=True)
    for name, blob in packets.items():
        with engine.installed(blob) as timing:
            emit(event="active", arm=name, install=timing[0], **model.facts())
            model.decode(prompts, name, out)
        after = stamps(model.weights)
        check(after == initial, "site mismatch")
        model.verify(name, full=True)
        emit(event="closed", arm=name, undo=timing[1], **after)
    emit(event="complete", count=len(packets))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
