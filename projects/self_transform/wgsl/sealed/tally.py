"""Grade sealed answers and print totals only, never a task's name, text or compiler message.

python3 tally.py RUN_FOLDER SEALED_FOLDER PRIVATE_OUTPUT   Per-task grades go to PRIVATE_OUTPUT, which nobody building the method opens.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
KINDS = ('logic', 'syntax', 'both')


def tally(rows, grades, fault):
    if not (len(rows) == len(grades) == len(fault)) or {r['id'] for r in rows} != set(grades) or set(grades) != set(fault):
        raise SystemExit('tasks do not match')
    cut = {r['id'] for r in rows if not r['ended'] or (r['think']['started'] and not r['think']['closed'])}
    solved = {i for i, g in grades.items() if g['solved']}
    of = Counter(fault.values())
    return dict(tasks=len(rows), solved=len(solved), compiled=sum(g['compiled'] for g in grades.values()),
                solved_by_fault={k: f'{sum(fault[i] == k for i in solved)} of {of[k]}' for k in KINDS},
                missed_after_a_cut=len(cut - solved), thinking_tokens=sum(r['think']['tokens'] for r in rows),
                answer_tokens=sum(r['answer_tokens'] for r in rows), seconds=round(sum(r['wall_ns'] for r in rows)/1e9, 1))


def decide(arms):
    """The plan's rule. Thinking arms end in nothing special, so the folder prefix says which is which."""
    direct = max(a['solved'] for n, a in arms.items() if n.startswith('direct/'))
    think = max(a['solved'] for n, a in arms.items() if n.startswith('think/'))
    return dict(best_without_a_thought=direct, best_thinking=think, room=direct <= 32 and think - direct >= 8)


def main(run, sealed, private):
    for line in (HERE/'TASKS.sha256').read_text().splitlines():
        digest, name = line.split()
        if sha256((sealed/name).read_bytes()).hexdigest() != digest:
            raise SystemExit('not the registered set: ' + name)
    code = "import('./tasks.mjs').then(m=>console.log(JSON.stringify(Object.fromEntries(m.tasks.map(t=>[t.name,t.fault])))))"
    fault = json.loads(subprocess.run(['node', '-e', code], cwd=sealed, check=True, capture_output=True, text=True).stdout)
    arms, detail = {}, {}
    for folder in sorted(p.parent for p in run.glob('*/*/receipt.json')):
        receipt, answers = json.loads((folder/'receipt.json').read_text()), folder/'answers.jsonl'
        if receipt['answers'] != sha256(answers.read_bytes()).hexdigest() or receipt['data'] != sha256((sealed/'requests.jsonl').read_bytes()).hexdigest():
            raise SystemExit('receipt ' + folder.name)
        r = subprocess.run(['node', 'grade.mjs', str(answers.resolve())], cwd=sealed, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit('the grader failed, its message is withheld')
        grades = {g['id']: g for g in map(json.loads, r.stdout.splitlines())}
        name = f'{folder.parent.name}/{folder.name}'
        arms[name] = tally([json.loads(x) for x in answers.read_text().splitlines()], grades, fault)
        detail[name] = grades
    with private.open('x') as f:
        json.dump(detail, f, indent=1, sort_keys=True)
    private.chmod(0o600)
    print(json.dumps(dict(arms=arms, **decide(arms)), indent=1, sort_keys=True))


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:4]))
