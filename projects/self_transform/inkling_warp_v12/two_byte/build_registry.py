"""Build the existing checked kernel with the new, predeclared capacity only."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent


def render(out):
    src=HERE/'../narrow_cpu'
    txt=(src/'registered.h').read_text()
    for old,new in [('#define WINDOW 128','#define WINDOW 512'),('#define STREAM 4096','#define STREAM 16384')]:
        if txt.count(old)!=1:raise ValueError('unexpected constant')
        txt=txt.replace(old,new)
    (out/'registered.h').write_text(txt)
    (out/'wide.h').write_bytes((src/'wide.h').read_bytes())
    # Quoted includes resolve relative to the new file, then the pinned -I root.
    (out/'kernel.c').write_text((src/'registered.c').read_text()+(HERE/'nearest.inc').read_text())


if __name__=='__main__':render(Path(sys.argv[1]))
