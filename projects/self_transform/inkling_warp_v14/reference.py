"""ST14 teacher, capture, base and four examples. Never reads a development answer key."""
from pathlib import Path
import sys
from common import runtime, emit, check
from live import Resident, attach, preflight, rows


def main():
    runtime('st14_teacher', 'TASKS.sha256')
    out = Path(sys.argv[1]).resolve()
    tok = attach()
    preflight(tok)
    if '--check' in sys.argv:
        return
    session = Resident(tok)
    with session.teacher():
        facts = session.facts()
        emit(event='active', arm='teacher', **facts)
        session.capture('train', out)
        session.capture('validation', out)
        session.decode(rows(tok, 'dev'), 'teacher', out)
    session.verify('teacher')
    for label in ['base', 'shots']:
        session.decode(rows(tok, 'dev', label == 'shots'), label, out)
    session.verify('reference', full=True)


if __name__ == '__main__':
    main()
