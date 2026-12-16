"""Use the same host-only semantic and grammar checks for a current-turn program."""
from pathlib import Path
import sys
from call_check import verify,STUDIES
from pointer_code import KINDS


if __name__=='__main__':
    kind=sys.argv[1]
    assert kind in KINDS
    STUDIES[kind]=[kind]
    args=[Path(x) for x in sys.argv[2:]]
    data=verify(kind,*args)
    assert data==verify(kind,*args)
    sys.stdout.buffer.write(data)
