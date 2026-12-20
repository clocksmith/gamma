"""Can the stem and coda experts do it with fewer matrices each? Same run and checks as locate_coda.py."""
from pathlib import Path
import sys

import locate_coda

ENDS = (*range(6), *range(18, 24))
# arm: (attention output updates, expert layers, expert slots, vocabulary head)
locate_coda.ARMS = {'small_input': (False, ENDS, ('gate_proj', 'up_proj'), False),
                    'small_gate': (False, ENDS, ('gate_proj',), False),
                    'small_up': (False, ENDS, ('up_proj',), False)}

if __name__ == '__main__':
    locate_coda.main(Path(sys.argv[1]).resolve())
