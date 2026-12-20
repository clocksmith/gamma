"""The frozen WGSL worker with the thought skipped: every request goes straight to its answer. Same arguments as generate.py."""
from pathlib import Path
import sys

import generate

frozen = generate.serve


def serve(model, tok, batch, special, out):
    # No token equals -1, so no lane enters the thinking stage.
    return frozen(model, tok, batch, [-1, *special[1:]], out)


if __name__ == '__main__':
    generate.serve = serve
    p = generate.argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--notes', type=Path, required=True)
    p.add_argument('--arms', nargs='+', required=True)
    p.add_argument('--count', action='store_true')
    generate.execute(p.parse_args(sys.argv[1:]))
