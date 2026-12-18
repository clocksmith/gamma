"""Prepare live work or a clean reconstruction using no recorded digests or original states."""
from pathlib import Path
import sys

from protocol import select, load
from common import check, sha, write

BASE = Path(__file__).resolve().parents[1]/'lesson_choice/evidence/teaching'


def assemble(root, phase):
    src = load(BASE/'support.json')
    queries = select(load(BASE/'requests.json'))
    target = root/phase
    target.mkdir(mode=0o700)
    jobs = {}
    for i, row in enumerate(queries):
        name = row['id'][:3]
        omit = i % 5 if phase == 'cold' else None
        jobs[name] = [dict(id=v['id'], item=v['item'], label=v['label'])
                      for k, v in enumerate(src[name]) if k != omit]
    write(target/'jobs.json', jobs)
    write(target/'work.json', queries)
    if phase == 'cold':
        visible = load(root/'live/out/visible.json')
        check(len(visible) == 10 and all(len(r) == 2 and set(r) <= {'Yes', 'No'} for r in visible),
              'visible replies')
        write(target/'answers.json', visible)
    names = sorted(target.glob('*.json'))
    (target/'INPUTS.sha256').write_text(''.join(sha(f)+'  '+str(f.relative_to(root))+'\n' for f in names))


if __name__ == '__main__':
    check(sys.argv[2] in ('live', 'cold'), 'phase')
    assemble(Path(sys.argv[1]), sys.argv[2])
