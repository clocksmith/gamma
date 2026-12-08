"""Extract a Set A family from the preregistered instance file at the pinned Gamma commit.

The paper (section 1) links the benchmark protocol at Gamma 9ed28000; the instance file sits beside it.
Writes a JSON list of file texts.
"""
import hashlib, json, subprocess, sys
from pathlib import Path

COMMIT = "9ed28000eee2051b7bd314db62a8ac522dca1833"
PATH = "projects/algorithm_solver/literals/capacity-deficit-race-v1/instances-a.json"
SHA = "89b020c6ee4a39fb547021db20af13a3a12be06f17a094455a7e67eb6a9a0ecc"

def main():
    fam = sys.argv[1] if len(sys.argv) > 1 else "A08"
    out = Path(sys.argv[2] if len(sys.argv) > 2 else f"instances/{fam}.json")
    repo = Path(__file__).resolve().parents[3]
    raw = subprocess.run(["git", "-C", str(repo), "show", f"{COMMIT}:{PATH}"], check=True,
                         capture_output=True).stdout
    assert hashlib.sha256(raw).hexdigest() == SHA, "instance file hash differs from preregistration"
    corp = json.loads(raw)["corpora"][fam]
    for meta, text in zip(corp["files"], corp["programs"]):
        assert hashlib.sha256(text.encode()).hexdigest() == meta["sha256"], meta["path"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"family": fam, "paths": [m["path"] for m in corp["files"]],
                               "files": corp["programs"]}))
    print(out)

if __name__ == "__main__":
    main()
