"""Sparse confusion counts. Use zero-based destinations in draw order."""
import json
from collections import Counter
from pathlib import Path
import draw
import judge

def build():
    data=judge.read('labels.json')
    summary=judge.read('verdict.json')['response']['scores']
    judge.ck(draw.report(data)==judge.read('PANEL.json')['splits']['assess']['labels'],'labels')
    idx,y,_=zip(*data)
    pairs={}
    for stem in ('controls','predictions'):
        for r in judge.lines(Path('runs')/(stem+'.jsonl')):
            judge.ck(idx==tuple(r['indices']),'request IDs')
            a=r['arm']
            matrix=Counter(zip(y,r['predicted'],strict=True))
            judge.ck(sum(v for (i,j),v in matrix.items() if i==j)==summary[a]['correct'],'accuracy')
            judge.ck(a not in pairs and sum(matrix.values())==896,'roster')
            pairs[a]=[[i,j,v] for (i,j),v in sorted(matrix.items())]
    judge.ck(set(pairs)==set(summary),'missing method')
    return dict(columns=['expected','chosen','count'],entries=pairs)


if __name__=='__main__':
    print(json.dumps(build(),sort_keys=True,separators=(',',':')))
