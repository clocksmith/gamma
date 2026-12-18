"""Measure a fresh local policy stage, including startup and I/O, on the host."""
import platform
from pathlib import Path
import resource
import subprocess
import sys
from time import monotonic_ns

from common import check, sha, write


def main(stage, root):
    args = [stage, '.', 'model.json']
    result = {'train': 'model.json', 'choose': 'choices.json', 'decide': 'decisions.json'}[stage]
    if stage in ('choose', 'decide'):
        args += ['--choices', 'choices.json']
    if stage == 'decide':
        args += ['--out', result]
    here = Path(__file__).resolve().parent
    check(not (root/result).exists(), 'fresh output required')
    start = monotonic_ns()
    subprocess.run([sys.executable, '-B', str(here/'policy.py'), *args], cwd=root, check=True)
    elapsed = monotonic_ns() - start
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = dict(stage=stage, digest=sha(root/result), wall_ns=elapsed,
                  cpu_seconds=usage.ru_utime + usage.ru_stime, output_bytes=(root/result).stat().st_size,
                  peak_bytes=usage.ru_maxrss*(1 if sys.platform == 'darwin' else 1024),
                  host=platform.machine(), system=platform.system(), python=sys.version.split()[0])
    import numpy
    record['numpy'] = numpy.__version__
    write(root/(stage+'.json'), record)
    print(record)


if __name__ == '__main__':
    main(sys.argv[1], Path(sys.argv[2]))
