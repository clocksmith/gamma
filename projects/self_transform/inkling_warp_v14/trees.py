"""Export only arithmetic trees from development scores. No generated source is executed."""
from pathlib import Path
import json
import runpy
import sys

from report import R, HERE, require
from tasks import DEV, records
from score import GRID, language, score


def export(root, groups):
    grammar,translate=language()
    trees={}
    for folder,prefix in groups:
        for file in sorted((root/folder).glob('*.predictions')):
            arm=prefix+file.stem
            grade=json.loads((R/f'{arm}.score.json').read_bytes())
            files=[root/'data'/name for name in ('dev-prompts.json','dev-keys.json')]+[file]
            require(grade==score(files),'could not rescore '+arm)
            for k,raw in json.loads(file.read_bytes()).items():
                row=grade['items'][k]
                if not row['alternate_grammar']:
                    continue
                text=raw['text']
                if not row['native_grammar']:
                    _,text=translate(text)
                tree=grammar.Grammar(text).program(k)
                require(trees.setdefault(row['sha_text'],tree)==tree,'ambiguous expression')
    return trees


def verify(trees):
    run=runpy.run_path(str(HERE.parent/'inkling_warp_v12/generation/audit_functions.py'))['evaluate']
    keys={p['id']:key for p,_,key in records(DEV)}
    seen=set()
    for file in R.glob('*.score.json'):
        for k,row in json.loads(file.read_bytes())['items'].items():
            if row['alternate_grammar']:
                ref=row['sha_text']
                seen.add(ref)
                hits=0
                for (a,b),goal in zip(GRID,keys[k],strict=True):
                    try:
                        value=run(trees[ref],dict(a=a,b=b))
                        hits+=value==goal
                    except (ValueError,OverflowError,RecursionError):
                        pass
                require(hits==row['alternate_grid'],'semantic replay')
                if row['native_grammar']:
                    require(hits==row['native_grid'],'native replay')
            else:
                require(row['alternate_grid']==row['native_grid']==0,'invalid grammar')
    require(set(trees)==seen,'tree count')


if __name__=='__main__':
    if len(sys.argv)>1:
        result=export(Path(sys.argv[1]),[(s.partition(':')[0],s.partition(':')[2]) for s in sys.argv[2:]])
        verify(result)
        print(json.dumps(result,sort_keys=True,separators=(',',':')))
    else:
        verify(json.loads((R/'trees.json').read_bytes()))
