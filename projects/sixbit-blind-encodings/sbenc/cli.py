"""Command line: encode an instance, decode and verify a solver answer."""
import argparse
import json
import re
import sys
import time

from .instance import analyze, stats
from .encode import Options, build, write_opb, write_wcnf, write_map
from .reference import check_dictionary


def load_files(path):
    data = json.load(open(path))
    return data["files"] if isinstance(data, dict) else data


def cmd_encode(a):
    files = load_files(a.instance)
    L = None if a.L in (None, "none", "inf") else int(a.L)
    t = time.time()
    an = analyze(files, L)
    model = build(an)
    opt = Options(usage=not a.no_usage, cover_max=a.cover_max, merge_max=a.merge_max, K=a.K,
                  objective=not a.decision)
    out = {"instance": a.instance, "L": L, "analysis": stats(an)}
    if a.opb:
        out["opb"] = write_opb(model, opt, a.opb)
    if a.wcnf:
        out["wcnf"] = write_wcnf(model, opt, a.wcnf, amo=a.amo)
    if a.map:
        write_map(model, a.map)
    out["seconds"] = round(time.time() - t, 2)
    print(json.dumps(out))


def read_assignment(path):
    """Positive variables from a solver log: RoundingSat 'v x1 -x2', MaxSAT 'v 0110...' or 'v 1 -2'."""
    pos = set()
    for line in open(path):
        if not line.startswith("v "):
            continue
        toks = line[2:].split()
        if len(toks) == 1 and re.fullmatch(r"[01]+", toks[0]):
            pos |= {i + 1 for i, ch in enumerate(toks[0]) if ch == "1"}
            continue
        for t in toks:
            t = t.lstrip("x")
            if t.startswith("-x"):
                continue
            if t.startswith("-") or t == "0":
                continue
            pos.add(int(t))
    return pos


def cmd_decode(a):
    files = load_files(a.instance)
    L = None if a.L in (None, "none", "inf") else int(a.L)
    xmap = json.load(open(a.map))["x"]
    pos = read_assignment(a.log)
    D = sorted(xmap[str(v)] for v in pos if str(v) in xmap)
    err = check_dictionary(files, D, L)
    print(json.dumps({"size": len(D), "valid": err is None, "error": err,
                      "max_entry_bytes": max((len(s.encode()) for s in D), default=0)}))
    if a.out:
        json.dump(D, open(a.out, "w"), indent=0)


def main(argv=None):
    p = argparse.ArgumentParser(prog="sbenc")
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("encode")
    e.add_argument("instance")
    e.add_argument("--L", default="160", help="byte cap on multi-character entries, or 'none'")
    e.add_argument("--opb")
    e.add_argument("--wcnf")
    e.add_argument("--map")
    e.add_argument("--K", type=int)
    e.add_argument("--decision", action="store_true", help="OPB without objective (needs --K)")
    e.add_argument("--cover-max", type=int, default=64)
    e.add_argument("--merge-max", type=int, default=0)
    e.add_argument("--no-usage", action="store_true")
    e.add_argument("--amo", action="store_true", help="WCNF: add at-most-one per boundary")
    e.set_defaults(fn=cmd_encode)
    d = sub.add_parser("decode")
    d.add_argument("instance")
    d.add_argument("--L", default="160")
    d.add_argument("--map", required=True)
    d.add_argument("--log", required=True)
    d.add_argument("--out")
    d.set_defaults(fn=cmd_decode)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
