"""Recount warmed tokens for the role, while binding the full context key."""
from pathlib import Path
from hashlib import sha256
import sys

here=Path(__file__).resolve().parent
file=here/'recount.py'


def corrected():
    # Keep the pre-run scorer immutable and check the exact patch location.
    source=file.read_bytes()
    assert sha256(source).hexdigest()==next(row.split()[0] for row in (here/'FREEZE.sha256').read_text().splitlines() if row.endswith('  recount.py'))
    text=source.decode()
    old='visits=len(ids)*48,'
    assert text.count(old)==1
    text=text.replace(old,"visits=(len(ids) if kind=='root' else len(plan['prefix']))*48,")
    env={'__name__':'corrected_recount','__file__':str(file)}
    exec(compile(text,str(file),'exec'),env)
    return env['run']


if __name__=='__main__':
    if not __debug__:raise SystemExit('Checks required')
    import json
    print(json.dumps(corrected()(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,indent=2))
