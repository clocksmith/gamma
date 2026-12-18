"""Host timings for the public comparison. One process per stage."""
from pathlib import Path
import platform
import resource
import subprocess
import sys
from time import monotonic_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'readouts'))
from common import check, sha, write


def main(root, phase, action):
    here = Path(__file__).resolve().parent
    folder = root/phase
    check(phase in ('teaching', 'evaluation'), 'phase')
    if action == 'prepare':
        cmd = [here/'prepare.py', here.parent/'readouts/evidence', folder, phase]
        product = 'support.json'
    elif action == 'select':
        mode = 'learn' if phase == 'teaching' else 'lock'
        cmd = [here/'assess.py', mode, root]
        product = 'policy.json'
    elif action == 'grade':
        cmd = [here/'assess.py', phase, root]
        product = 'report.json'
    elif action == 'files':
        cmd = [here/'book.py', folder]
        product = 'files.json'
    else:
        raise ValueError('unknown action')
    output = folder/(action+'-time.json')
    check(not output.exists() and not (folder/product).exists(), 'no overwrite')
    start = monotonic_ns()
    subprocess.run([sys.executable, '-B', *cmd], check=True)
    wall = monotonic_ns()-start
    info = resource.getrusage(resource.RUSAGE_CHILDREN)
    write(output, dict(action=action, product=product, digest=sha(folder/product),
          wall_ns=wall, cpu_seconds=info.ru_utime+info.ru_stime,
          peak_bytes=info.ru_maxrss*(1 if sys.platform == 'darwin' else 1024),
          python=sys.version.split()[0], host=platform.machine(), os=platform.system()))
    print(phase, action, 'wall seconds', wall/1e9)


if __name__ == '__main__':
    main(Path(sys.argv[1]), *sys.argv[2:])
