"""Join an authored set with its judge, drop disputed items and write label-free requests."""
import json
from pathlib import Path
import sys

from common import compact


def assemble(authored, judged):
    kept, removed, jobs = [], [], []
    for job in authored['jobs']:
        rows = []
        for n, item in enumerate(job['items'], 1):
            rid = f"{job['id']}-{n:02d}"
            verdict = judged.get(rid, 'missing')
            if verdict == item['answer']:
                rows.append(dict(id=rid, options=job['options'], rule=job['rule'], item=item['text'],
                                 answer=item['answer']))
            else:
                removed.append(dict(id=rid, author=item['answer'], judge=verdict))
        if len(rows) < 10:
            removed.extend(dict(id=r['id'], author=r['answer'], judge='job below ten items') for r in rows)
        else:
            kept.extend(rows)
            jobs.append(job['id'])
    # One item per job in turn, so a partial run still covers every job.
    kept.sort(key=lambda r: (int(r['id'].split('-')[1]), r['id']))
    return kept, removed, jobs


if __name__ == '__main__':
    authored, judged, out = (Path(p) for p in sys.argv[1:])
    kept, removed, jobs = assemble(json.loads(authored.read_text()), json.loads(judged.read_text()))
    out.mkdir(parents=True)
    (out/'authored.json').write_bytes(authored.read_bytes())
    (out/'judged.json').write_bytes(judged.read_bytes())
    (out/'removed.json').write_text(json.dumps(removed, indent=1, sort_keys=True) + '\n')
    (out/'key.json').write_text(json.dumps({r['id']: r['answer'] for r in kept}, indent=1, sort_keys=True) + '\n')
    with (out/'requests.jsonl').open('x') as file:
        for r in kept:
            file.write(compact({k: r[k] for k in ('id', 'options', 'rule', 'item')}))
    print(json.dumps(dict(jobs=len(jobs), items=len(kept), removed=len(removed), enough=len(kept) >= 200)))
