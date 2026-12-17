"""One offline, read-only comparison of the project's released predictions and evaluations."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from cards import desc,order,RAW,STYLES


def emit(data,destination):
    def get(name):
        return (HERE/name).read_text()
    template=get("page.html")
    for tag,block in (("SHEET",get("sheet.css")),("SCRIPT",get("view.js"))):
        assert template.count('@@'+tag+'@@')==1
        template=template.replace('@@'+tag+'@@',block)
    payload=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    # No text from a request, file or method is ever evaluated as markup.
    payload=payload.replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    content=template.replace('@@PAYLOAD@@',payload).encode()
    with destination.open("xb") as f:f.write(content)
    print(destination.name,len(content),sha256(content).hexdigest())


def cost(n,book):
    if n=="code":
        a=book["ledger"][n]
        return {"type":"code","prep":a['preparation_s'],"bytes":a['source_bytes'],
                "use":sum(a['measured_ns']['per_item'][320:])/1e6}
    if n.startswith('larger-'):
        arm=n[7:]
        entries=book['larger_cost']['arms']
        chosen=[entries[q]['wall']for q in (['A','B']if arm=='alone'else [arm])]
        return {'type':'larger','total':sum(q['total']for q in chosen)/1e9,
                'peak':book['larger_cost']['device_peak']}
    raw=n.removeprefix("code-if-unsure-").split("-")[0]
    arm=book["ledger"][raw]
    result={'type':'ink','raw':STYLES[raw],'buffer':arm['host_after_feedback'],
            'total':arm['worker_ms']/1000,'late':arm['later_ms']/1000,'median':arm['late']['median'],
            'restore':arm['transfer'],'removals':arm['surviving'],'approvals':arm['approved_bytes'],'peak':arm['gpu_peak'],'update':arm['longest_confirmation_sum']}
    if n.startswith("code-if-unsure-"):result["also"]=cost("code",book)
    elif n not in RAW:
        r=book["ledger"][n]
        result['reader']={f:r[f] for f in ('largest','files','extra_train_ms','extra_use_ms',
                                                'extra_check_ms','retained_teaching_bytes','isolated','update_peak_ms','role_checks')}
    return result


def collect(source):
    from publish import rebuild
    from prepare import read,digest,ids,FAMILIES
    sys.path.insert(0,str(HERE.parents[1]/'assessment'))
    from grade import grade
    forecasts=source/'predictions.json'
    extra=source/'fallback.json'
    score=read(source/'results.json')
    with TemporaryDirectory()as d:
        root=Path(d)/'corpus'
        rebuild(source/'decisions.zip',root)
        cases=read(root/'stream/queue.json')
        gold=read(root/'stream/later.json')
        rules=read(root/'source/writer/rules.json')
        assert score==grade(root/'stream',forecasts,extra)
    book=read(forecasts)
    all_answers=book['stream']|book['later']|read(extra)['answers']
    seq=ids()
    assert seq==[q['id']for q in cases['items']]and set(gold)==set(seq[320:])
    assert sorted(rules)==FAMILIES==sorted(cases['jobs'])
    assert all(len(rules[k])==2 and all(type(r)==str for r in rules[k])for k in rules)
    methods=list(order())
    assert len(set(methods))==len(methods)==55 and set(methods)==set(all_answers)
    rows=[]
    past={q['id']:q['after'] for q in cases['items'][:320]}
    assert list(past)==seq[:320] and all('after'not in q for q in cases['items'][320:])
    for n in methods:
        v=all_answers[n]
        x=score['later'][n]
        a=[v[k]for k in seq[320:]]
        assert sum(i==gold[k] for i,k in zip(a,seq[320:],strict=True))==x['exact']
        before=[v[i]for i in past] if n in score['early'] else None
        if before is not None:
            assert sum(v[k]==g for k,g in past.items())==score['early'][n]['exact']
        rows.append(dict(id=n,title=desc(n),answers=a,exact=x['exact'],cost=cost(n,book),teaching=before,
                         earlier=score['early'][n]['exact'] if n in score['early'] else None))
    return dict(history=cases['items'][:320],jobs=cases['jobs'],rules=rules,
                questions=[dict(q,gold=gold[q['id']])for q in cases['items'][320:]],
                methods=rows,sha=digest((source/'results.json').read_bytes()))


if __name__=='__main__':
    if not __debug__:raise SystemExit("Enable assertions")
    emit(collect(Path(sys.argv[1])),Path(sys.argv[2]))
