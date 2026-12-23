"""Read write.py's run with the author's own scorer and the key, apart from the worker's own early stops.

usage: read.py KEY.json RUN LOCKED
RUN holds write.py's folders and LOCKED holds stage 2's. For each file: right answers by the scorer, gained and lost against stock and
#3, steps, the gap to stock, both rivals and #3, and the share of #3's saving it keeps. The worker's choice must follow from these.
"""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

STATE = Path(__file__).resolve().parents[1]


def state_reader():
    sys.path.insert(0, str(STATE))
    spec = importlib.util.spec_from_file_location('state_read', STATE/'read.py')
    found = importlib.util.module_from_spec(spec)
    sys.modules['state_read'] = found
    spec.loader.exec_module(found)
    return found


state = state_reader()
sys.path.insert(0, str(Path(__file__).resolve().parent))
import write  # noqa: E402


def read(key, run, locked_folder):
    run, locked_folder = Path(run), Path(locked_folder)
    result = json.loads((run/'result.json').read_text())
    locked = {a: state.rows(locked_folder/a/'answers.jsonl') for a in (*write.RIVALS, write.TEACHER)}
    out, whole = dict(files={}, not_asked=result['not_asked']), None
    for a in ('stock-0.1', write.TEACHER):
        again = state.rows(run/a/'answers.jsonl')
        out['replay ' + a] = [sum(all(r[f] == locked[a][i][f] for f in write.SAME) for i, r in again.items()), len(again)]
    for name, told in result['files'].items():
        finished = (run/name/'receipt.json').exists()
        receipt = json.loads((run/name/('receipt.json' if finished else 'stopped.json')).read_text())
        if sha256((run/name/'answers.jsonl').read_bytes()).hexdigest() != receipt['answers']:
            raise ValueError('answers changed ' + name)
        said = state.rows(run/name/'answers.jsonl')
        whole = receipt['of']
        good = {a: {i for i in said if state.right(key[i], x[i])} for a, x in (('file', said), *locked.items())}
        found = dict(bytes=receipt['bytes'], directions=receipt['directions'], asked=len(said), of=receipt['of'], stop=receipt['stop'], right=len(good['file']),
                     opened=sum(r['think']['started'] for r in said.values()), cut=sum(r['think']['started'] and not r['think']['closed'] for r in said.values()),
                     steps=write.steps(said, said), serve_s=round(receipt['serve_ns'] / 1e9, 1), switch_s=round(receipt['switch_ns'] / 1e9, 1), moved=receipt['weights_moved'],
                     same_questions={a: dict(right=len(good[a]), steps=write.steps(x, said), gained=len(good['file'] - good[a]), lost=len(good[a] - good['file']))
                                     for a, x in locked.items()})
        stock, teacher = found['same_questions']['stock-0.1']['steps'], found['same_questions'][write.TEACHER]['steps']
        found['share_of_saving'] = (stock - found['steps']) / (stock - teacher)
        if finished:
            sets = {i: key[i]['set'] for i in said}
            found['gaps'] = write.gaps(said, sets, locked)
            low, high = state.interval({i: key[i] for i in said}, said, locked[write.TEACHER])
            found['gap_to_teacher'] = dict(steps=found['steps'] - teacher, interval=[low, high])
            found['holds'] = (len(said) == receipt['of'] and found['right'] >= max(len(good['stock-0.1']), len(good[write.TEACHER]))
                              and found['opened'] == len(said) and not found['cut'] and all(g['fewer'] for g in found['gaps'].values()))
        else:
            found['holds'] = False
        if found['holds'] != told['holds']:
            raise ValueError('the worker read this file otherwise ' + name)
        out['files'][name] = found
    held = [n for n, f in out['files'].items() if f['holds']]
    out['chosen'] = min(held, key=lambda n: out['files'][n]['bytes']) if held else None
    out['valid'] = all(a == b == 12 for a, b in (out['replay stock-0.1'], out['replay ' + write.TEACHER])) and out['chosen'] == result['chosen']
    out['of'] = whole
    return out


if __name__ == '__main__':
    print(json.dumps(read(json.loads(Path(sys.argv[1]).read_text()), *sys.argv[2:4]), indent=1))
