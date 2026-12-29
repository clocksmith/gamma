"""Plain question -> first SQL by word/phrase retrieval and train slot transfer.
python3 -IB rival.py TRAIN DEV DB
python3 -IB rival.py --train-check TRAIN DB
Prints only aggregate counts.
"""
import sqlite3
from collections import Counter,defaultdict
from pathlib import Path
import argparse, json, re, math, heapq

CHOSEN='signature'
MODES=('copy','transfer','signature','vote')
LEX=re.compile('--[^\\n]*|/\\*.*?\\*/|"(?:[^"]|"")*"|\'(?:[^\']|\'\')*\'|`[^`]*`|\\[[^\\]]*\\]|[\\w$]+|!=|<>|==|<=|>=|[()=<>]',re.S)
WORD=re.compile('\\b\\w+\\b')
def render(q, values):
    # One pass, whole variable names, so prefix collisions cannot cascade.
    # The corpus uses double quotes on strings, bare values on numerics.
    def replace(m):
        text = m[0]
        if text[:1] in ('"', "'"):
            k = text[1:-1]
            if k in values:
                return "'" + str(values[k]).replace("'", "''") + "'"
            return text
        return str(values.get(text, text))
    return LEX.sub(replace, q)
def engine(db):
    con=sqlite3.connect(db.resolve().as_uri()+'?mode=ro&immutable=1',uri=True,cached_statements=0)
    con.execute('pragma query_only=ON')
    con.execute('pragma trusted_schema=OFF')
    def auth(a,x,y,*args):
        good=a in (sqlite3.SQLITE_READ,sqlite3.SQLITE_SELECT) or a==sqlite3.SQLITE_FUNCTION and y.lower() not in ('load_extension','writefile','readfile')
        return sqlite3.SQLITE_OK if good else sqlite3.SQLITE_DENY
    con.set_authorizer(auth)
    ticks=0
    def stop():
        nonlocal ticks
        ticks+=1
        return ticks>3000
    con.set_progress_handler(stop,10000)
    cache={}
    def run(q):
        nonlocal ticks
        if q not in cache:
            ticks=0
            try: cache[q]=frozenset(con.execute(q))
            except sqlite3.Error as exc:
                if 'authorized' in str(exc): raise RuntimeError('unexpected operation') from None
                cache[q]='cap' if 'interrupt' in str(exc) else 'error'
        return cache[q]
    return run
def material(t,values):
    return ' '.join(WORD.sub(lambda m:str(values.get(m[0],m[0])),t).lower().split())

def plain(t,vals):
    # An unfilled marker gives away a type, mask it before retrieval.
    return re.sub(r'\b[a-z]+_\w+\d+\b','unknown',material(t,vals))
def rows(groups,split):
    for g in groups:
        defaults={v['name']:v['example'] for v in g['variables']}
        for s in g['sentences']:
            if s['question-split']!=split:raise ValueError('split mismatch')
            vals={**defaults,**s['variables']}
            yield plain(s['text'],vals),s['text'],vals,g['sql'],g['group']
def slots(template,vals):
    for k in template.split():
        if k in vals:
            value=str(vals[k])
            yield k,'#num' if value.isdigit() else '#'+re.sub(r'\d+$','',k),value

def features(words):
    for n in (1,2,3):
        for i in range(len(words)+1-n):
            yield tuple(words[i:i+n])
def index(docs):
    postings=defaultdict(list)
    for i,doc in enumerate(docs):
        for f in dict.fromkeys(features(doc)):postings[f].append(i)
    norm=[0.0]*len(docs)
    lookup={}
    for f,ids in postings.items():
        weight=(1+math.log((len(docs)+1)/(len(ids)+1)))**1.5 * (1,.65,.35)[len(f)-1]
        lookup[f]=(weight,ids)
        for i in ids:norm[i]+=weight
    inv=[1/math.sqrt(max(1,n)) for n in norm]
    def scores(tokens):
        result=[0.0]*len(docs)
        for key in dict.fromkeys(features(tokens)):
            if key in lookup:
                w,ids=lookup[key]
                for i in ids:result[i]+=w
        return [a*b for a,b in zip(result,inv)]
    return scores

def build(data,compare=False):
    lex=defaultdict(Counter)
    source=[]
    counts=Counter()
    for question,template,vals,sql,gid in data:
        counts.update(question.split())
        names={}
        for k,tag,value in slots(template,vals):
            lex[tuple(value.lower().split())][(tag,value)]+=1
            names[k]=tag
        pattern=[names.get(k,k) for k in template.split()]
        sig=tuple(sorted(t for t in pattern if t.startswith('#')))
        source.append((pattern,sig,sql[0],vals,template))
    vocab={s:c.most_common(1)[0][0] for s,c in lex.items() if len(s)>1 or sum(c.values())*2>=counts[s[0]]}
    longest=max(map(len,vocab),default=1)
    def parse(question):
        ts=question.lower().split()
        pat=[]; values=defaultdict(list)
        i=0
        while i<len(ts):
            for n in range(min(longest,len(ts)-i),0,-1):
                phrase=tuple(ts[i:i+n])
                if phrase in vocab:
                    tag,value=vocab[phrase]
                    break
            else:
                if ts[i].isascii() and ts[i].isdigit():tag,value='#num',ts[i]
                else:
                    pat.append(ts[i])
                    i+=1
                    continue
            values[tag].append((len(pat),value))
            pat.append(tag)
            i+=n
        return pat,values
    score=index([x[0] for x in source])
    if compare or CHOSEN=='copy':raw=index([x[0].split() for x in data])
    def predict(question):
        pat,values=parse(question)
        sig=tuple(sorted(t for t in pat if t.startswith('#')))
        def transfer(i):
            pattern,_,sql,vals,template=source[i]
            replacements={}
            for j,key in enumerate(template.split()):
                if key not in vals:continue
                tag=pattern[j];opts=values.get(tag,())
                if not opts:continue
                pos=pattern[:j].count(tag)
                if pos>=len(opts):continue
                if tag=='#city_name' and len(opts)==pattern.count(tag)==2:
                    def cue(t,k):
                        if k and t[k-1] in ('from','leaving','departing'):return -1
                        if k and t[k-1] in ('to','into','arriving'):return 1
                        return 0
                    a,b=[cue(pattern,k) for k,w in enumerate(pattern) if w==tag]
                    c,d=[cue(pat,k) for k,v in opts]
                    if (a-b)*(c-d)<0:pos=1-pos
                replacements.setdefault(key,opts[pos][1])
            return render(sql,{**vals,**replacements})
        result={}
        if compare or CHOSEN=='copy':
            sc=raw(question.lower().split())
            i=max(range(len(sc)),key=sc.__getitem__)
            result['copy']=render(source[i][2],source[i][3])
        sc=score(pat)
        if compare or CHOSEN=='transfer':
            result['transfer']=transfer(max(range(len(sc)),key=sc.__getitem__))
        for i,entry in enumerate(source):
            if sig!=entry[1]:sc[i]*=.55
        top=heapq.nlargest(13,range(len(sc)),key=sc.__getitem__)
        result['signature']=transfer(top[0])
        if not compare:return result[CHOSEN]
        votes=Counter()
        for i in top:votes[source[i][2]]+=sc[i]**6
        win=votes.most_common(1)[0][0]
        result['vote']=transfer(next(i for i in top if source[i][2]==win))
        return result
    return predict

def fit(train):
    return build(list(rows(train,'train')))

def evaluate(train,test,run,compare):
    predict=build(train,compare)
    seen={row[4] for row in train}
    texts={row[0] for row in train}
    # Predictions fixed before scoring. Only question text crosses this boundary.
    calls=[predict(row[0]) for row in test]
    totals=Counter()
    results={k:Counter() for k in MODES if compare or k==CHOSEN}
    for (question,_,vals,sql,gid),output in zip(test,calls):
        refs=[run(render(q,vals)) for q in sql]
        first=refs[0]
        ok=type(first)==frozenset
        valid=[r for r in refs if type(r)==frozenset]
        clean=ok and bool(first) and len(valid)==len(refs) and len(set(refs))==1
        shared=gid in seen
        totals['questions']+=1
        totals['shared_group']+=shared
        totals['shared_text']+=question in texts
        totals['N_first']+=ok
        totals['first_cap']+=first=='cap'
        totals['first_error']+=first=='error'
        totals['first_empty']+=ok and not first
        totals['unanimous_nonempty']+=clean
        totals['disagree_observed']+=len(set(valid))>1
        totals['incomplete']+=len(valid)<len(refs)
        totals['N_shared']+=ok and shared
        totals['N_new']+=ok and not shared
        for mode,res in results.items():
            pred=run(output[mode] if compare else output)
            res['cap_all']+=pred=='cap'
            res['error_all']+=pred=='error'
            if not ok:continue
            hit=pred==first
            res['cap_on_N']+=pred=='cap'
            res['error_on_N']+=pred=='error'
            res['hit']+=hit
            res['hit_empty']+=hit and not first
            res['hit_nonempty']+=hit and bool(first)
            res['hit_unanimous_nonempty']+=hit and clean
            res['hit_shared']+=hit and shared
            res['hit_new']+=hit and not shared
            res['variant_only_observed']+=not hit and pred in valid
            res['variant_only_empty']+=not hit and pred in valid and not pred
    return dict(totals=totals,results=results)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--train-check',action='store_true')
    p.add_argument('train',type=Path)
    p.add_argument('dev',type=Path,nargs='?')
    p.add_argument('db',type=Path)
    args=p.parse_args()
    data=list(rows(json.loads(args.train.read_text()),'train'))
    run=engine(args.db)
    if args.train_check:
        if args.dev is not None:raise ValueError('extra input')
        ids=set(sorted({r[4] for r in data})[::10])
        held_groups={i for i,row in enumerate(data) if row[4] in ids}
        held_questions=set(range(0,len(data),10))
        scores=Counter()
        for key,held in [('group',held_groups),('question',held_questions)]:
            out=evaluate([r for i,r in enumerate(data) if i not in held],[r for i,r in enumerate(data) if i in held],run,True)
            print(json.dumps({key:out},sort_keys=True),flush=True)
            for mode,res in out['results'].items():scores[mode]+=res['hit']/out['totals']['N_first']
        print(json.dumps({'best_by_mean_hit_rate':scores.most_common(1)[0][0]}))
    else:
        test=list(rows(json.loads(args.dev.read_text()),'dev'))
        print(json.dumps(evaluate(data,test,run,False),sort_keys=True))
if __name__=='__main__':main()
