import hashlib
import json
import sys
from pathlib import Path
from study import run, dev

if __name__ == "__main__":
    data = Path("holdout/events.json").read_bytes()
    assert (
        hashlib.sha256(data).hexdigest()
        == "18d05c3fa974e74e46beecbb352364c2d348ee6333f28cdebbbbd739a99bbfba"
    )
    config = {
        "live": (400, "live"),
        "fixed": (400, "fixed"),
        "static": (400, "static"),
        "adam": (0, "adam0.003"),
    }
    run(dev() + json.loads(data), 300, config, sys.argv[1])
