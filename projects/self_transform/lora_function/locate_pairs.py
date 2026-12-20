"""What the public specialist's last-block experts need beside them. Same run and checks as locate_coda.py."""
from pathlib import Path
import sys

import locate_coda

ALL, INPUT = ('gate_proj', 'up_proj', 'down_proj'), ('gate_proj', 'up_proj')
STEM, CORE, CODA = tuple(range(6)), tuple(range(6, 18)), tuple(range(18, 24))
# arm: (attention output updates, expert layers, expert slots, vocabulary head)
locate_coda.ARMS = {'pair_every_input': (False, STEM + CORE + CODA, INPUT, False),
                    'pair_core_coda': (False, CORE + CODA, ALL, False),
                    'pair_core_coda_input': (False, CORE + CODA, INPUT, False),
                    'pair_stem_coda': (False, STEM + CODA, ALL, False),
                    'pair_coda_attention': (True, CODA, ALL, False),
                    'pair_coda_head': (False, CODA, ALL, True)}

if __name__ == '__main__':
    locate_coda.main(Path(sys.argv[1]).resolve())
