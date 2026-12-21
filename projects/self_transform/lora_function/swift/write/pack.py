"""Swift rank 4 as compact files that compact.py writes into the stored weights. No prompt, answer or model weight is read.

usage: pack.py ADAPTER_FOLDER OUT_FOLDER NAME=BITS:BYTES...
Each matrix change is cut into its strongest directions, and the directions holding the most change a byte are kept until the file
is full (compact.pack). Runs from the folder that holds Swift's adapter.py and compact.py.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import adapter
import compact

# Swift's short names, as its file and adapter.py give them, to the engine weights compact.py writes.
NAMES = {'wq_du': 'q_proj.linear', 'wk_dv': 'k_proj.linear', 'wv_dv': 'v_proj.linear', 'wo_ud': 'o_proj.linear'}


def pairs(folder):
    return {(block, NAMES[site]): v for (block, site), v in adapter.load(folder, 4).items()}


if __name__ == '__main__':
    found, out = pairs(Path(sys.argv[1])), Path(sys.argv[2])
    for spec in sys.argv[3:]:
        name, rest = spec.split('=')
        bits, limit = map(int, rest.split(':'))
        blob, missed = compact.pack(found, limit, bits)
        with (out/(name + '.stlr')).open('xb') as file:
            file.write(blob)
        edit = compact.unpack(blob)
        print(json.dumps(dict(name=name, bytes=len(blob), limit=limit, bits=bits, matrices=len(edit), of=len(found),
                              directions=sum(len(v[0]) for v in edit.values()), change_left_out=round(missed, 4),
                              sha=sha256(blob).hexdigest())), flush=True)
