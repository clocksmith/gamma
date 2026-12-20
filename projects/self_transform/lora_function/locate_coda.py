"""The public specialist's experts in the last six blocks, with every other update switched off. Same checks as locate.py."""
from pathlib import Path
import sys

import locate

CODA = tuple(range(18, 24))
# arm: (attention output updates, expert layers, expert slots, vocabulary head)
ARMS = {'coda_alone': (False, CODA, ('gate_proj', 'up_proj', 'down_proj'), False),
        'coda_input': (False, CODA, ('gate_proj', 'up_proj'), False),
        'coda_gate': (False, CODA, ('gate_proj',), False),
        'coda_up': (False, CODA, ('up_proj',), False),
        'rest_alone': (False, tuple(range(18)), ('gate_proj', 'up_proj', 'down_proj'), False)}


def main(out):
    from common import check, emit, runtime
    from live import Resident, attach, rows
    from play import stamps
    runtime('lora_function_locate_coda', 'dev-prompts.json')
    tok = attach()
    items = rows(tok, 'dev')
    check(len(items) == 16, 'prompts')
    emit(event='inputs', count=len(items), public=list(ARMS))
    if '--check' in sys.argv:
        return
    session = Resident(tok)
    initial = stamps(session.weights)
    with session.teacher():
        check(session.facts()['sha'] == locate.TEACHER, 'public specialist')
        for arm, keep in ARMS.items():
            label = 'public_' + arm
            with locate.public(session, *keep) as kept:
                emit(event='active', arm=label, groups=kept, **session.facts())
                session.decode(items, label, out)
        check(session.facts()['sha'] == locate.TEACHER, 'public specialist drift')
    session.verify('locate_coda', full=True)
    check(stamps(session.weights) == initial, 'undo')
    emit(event='complete', arms=len(ARMS), **initial)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
