"""The compact specialist's value updates, split by block group. Same runtime and checks as locate.py."""
from pathlib import Path
import sys

import locate

ARMS = {'v_core': (tuple(range(6, 18)), (2,)), 'v_stem_core': (tuple(range(18)), (2,)),
        'v_core_coda': (tuple(range(6, 24)), (2,)), 'v_outer': (locate.outside('core'), (2,))}


def main(out, library):
    from common import check, emit, runtime, sha
    from live import Resident, attach, rows
    from packet import Engine
    from play import stamps
    runtime('lora_function_locate_more', 'dev-prompts.json')
    check(sha(library.read_bytes()) == locate.LIBRARY, 'library')
    blob = (locate.HERE.parent / 'direct01' / 'rank1.bin').read_bytes()
    check(sha(blob) == locate.FULL, 'packet')
    packets = {arm: locate.masked(blob, *keep) for arm, keep in ARMS.items()}
    tok = attach()
    items = rows(tok, 'dev')
    check(len(items) == 16, 'prompts')
    emit(event='inputs', count=len(items), compact=list(ARMS))
    if '--check' in sys.argv:
        return
    session = Resident(tok)
    engine = Engine(library, session.weights)
    initial = stamps(session.weights)
    for arm, packet in packets.items():
        label = 'compact_' + arm
        with engine.installed(packet):
            emit(event='active', arm=label, packet=sha(packet), **session.facts())
            session.decode(items, label, out)
        check(stamps(session.weights) == initial, 'undo')
        session.verify(label, full=True)
    emit(event='complete', arms=len(ARMS), **initial)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
