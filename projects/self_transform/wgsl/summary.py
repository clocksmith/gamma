"""Join locked answers with their grades and apply the plan's rule. Written before any answer was seen."""
import json
from pathlib import Path
import subprocess
import sys

root = Path(sys.argv[1])
arms = {}
for folder in sorted(p for p in root.iterdir() if (p/'receipt.json').exists()):
    grades = {}
    for line in subprocess.run(['node', 'grade.mjs', str(folder/'answers.jsonl')], check=True, capture_output=True,
                               text=True).stdout.splitlines():
        g = json.loads(line)
        grades[g['id']] = g
    rows = [json.loads(x) for x in (folder/'answers.jsonl').read_text().splitlines()]
    cut = {r['id'] for r in rows if not r['ended'] or (r['think']['started'] and not r['think']['closed'])}
    solved = sorted(i for i, g in grades.items() if g['solved'])
    failed = sorted(set(grades) - set(solved))
    arms[folder.name] = dict(
        tasks=len(rows), solved=len(solved), compiled=sum(g['compiled'] for g in grades.values()),
        failed_uncut=[i for i in failed if i not in cut], failed_cut=[i for i in failed if i in cut],
        solved_after_cut=[i for i in solved if i in cut], thinking_tokens=sum(r['think']['tokens'] for r in rows),
        answer_tokens=sum(r['answer_tokens'] for r in rows), seconds=round(sum(r['wall_ns'] for r in rows) / 1e9, 1),
        errors={i: grades[i]['error'] or f"{grades[i]['right']} of {grades[i]['total']} inputs" for i in failed})
best = max(arms.values(), key=lambda a: a['solved'])
print(json.dumps(dict(arms=arms, best_solved=best['solved'],
                      goes_forward=best['solved'] <= 18 and len(best['failed_uncut']) >= 4), indent=1, sort_keys=True))
