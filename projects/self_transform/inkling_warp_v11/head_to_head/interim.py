"""Expose exactly the primary packet comparison. Do not modify any score or verification threshold."""
import contextlib,hashlib,io,json,sys,tempfile
from pathlib import Path
import display,recount

PENDING=('walsh1024','walsh2048')
def expected(root):
    root=root.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp)
        (home/'duel').symlink_to(root/'duel')
        for kind in ('signed','coupling','query'):
            (home/kind).mkdir()
            names=('retain.json',) if kind=='signed' else ('runs',)
            interim=('predictions.jsonl','retention.jsonl') if kind=='signed' else ('verdict.json',)
            for name in names:(home/kind/name).symlink_to(root/kind/name)
            for name in interim:(home/kind/name).symlink_to(root/kind/'primary'/name)
        before=(recount.AUX,recount.SPECTRAL)
        try:
            assert before[1]==('walsh512',*PENDING) and set(PENDING).issubset(before[0])
            recount.SPECTRAL=('walsh512',)
            recount.AUX=tuple(a for a in before[0] if a not in PENDING)
            result=recount.summary(home)
        finally:
            recount.AUX,recount.SPECTRAL=before
    result['omitted_secondary_widths']=list(PENDING)
    return result

def compare(a,b):
    for g in recount.GROUPS:
        first=a['groups'][g]
        second=b['groups'][g]
        for k in ('scores','retention','fit','margins'):
            assert all(v==second[k][arm] for arm,v in first[k].items())
            assert all(v.removesuffix('_offset') in PENDING for v in set(second[k])-set(first[k]))
        for k in ('comparisons','winning_choices'):assert first[k]==second[k]
    return True

def render(row,panels):
    data=row['groups']
    raw=json.dumps(row,indent=2,allow_nan=False)+'\n'
    markup=io.StringIO()
    saved=display.AUX
    try:
        display.AUX=tuple(a for a in saved if a not in PENDING)
        with contextlib.redirect_stdout(markup):
            print('> Initial [comparison](../../primary/PLAN.md) on the three primary programs. The two wider Walsh sizes are reported separately if completed. No independent confirmation.\n')
            display.report(data)
    finally:
        display.AUX=saved
    content=markup.getvalue().replace('](../','](../../').replace('](../../../primary/','](../../primary/').replace('](PLAN.md)','](../PLAN.md)')
    page=Path('viewer.html.in').read_text().replace('Public development cases only','Primary comparison · Development only')
    viewer=display.viewer(data,panels,page,hashlib.sha256(raw.encode()).hexdigest())
    return {'recount.json':raw,'TABLES.md':content,'decisions.html':viewer}

def main():
    go=sys.argv[1:]
    assert go in (['write'],['verify'],['compare'])
    panel=recount.read(Path('../duel/panels.json'))
    result=expected(Path('..'))
    output=Path('primary')
    if go==['write']:output.mkdir()
    for name,data in render(result,panel).items():
        path=output/name
        if go==['write']:
            with path.open('x') as f:f.write(data)
        else:assert path.read_text()==data,path
    if go==['compare']:compare(result,recount.read(Path('recount.json')))
if __name__=='__main__':main()
