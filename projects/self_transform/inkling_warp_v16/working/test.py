"""Use both the original branch tests and the new multi-job session tests."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from splice import engine,HERE

if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    with TemporaryDirectory(prefix='exercise-') as work:
        root=Path(work)
        (root/'pages.mjs').write_bytes(engine((HERE.parent/'branch/pages.mjs').read_bytes()))
        test=(HERE.parent/'branch/test-pages.mjs').read_bytes()+b'\n'+(HERE/'test-io.mjs').read_bytes()
        (root/'tests.mjs').write_bytes(test)
        subprocess.run(['node','tests.mjs'],cwd=root,check=True)
