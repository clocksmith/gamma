"""Recount the measured events, durations and reference bindings without the live decoder."""
from pathlib import Path
import sys,hashlib,math,statistics,json

def read(p):return json.loads(Path(p).read_text())
def check(ok,msg):
    if not ok:raise ValueError(msg)
def digest(x):return hashlib.sha256(x).hexdigest()
def metrics(xs):
    order=sorted(xs)
    check(all(type(v)is int and v>=0 for v in order),'timer value')
    return dict(n=len(order),median=statistics.median(order),p90=order[math.ceil(len(order)*.9)-1],
                p99=order[math.ceil(len(order)*.99)-1],maximum=max(order),total=sum(order),
                under5=sum(v<5000000 for v in order),under20=sum(v<20000000 for v in order))
def score(meta,events,root,expected_words=200058*2304):
    loaded=events[0]
    check(loaded['event']=='head' and loaded['sha']==root and loaded['words']==expected_words,'start')
    check(loaded['base']==meta['states']['lanes'][0]==meta['states']['compact'][0],'selected start')
    check(meta['words']==64*2304 and 12288<=meta['magnitude'][0]<=meta['magnitude'][1]<16384,'range')
    check(len(meta['body'])==len(set(meta['packets']))==3 and len(set(meta['readouts']))==4,'configuration')
    check(len(events)==306 and events[3]==dict(event='prepared',shared=True),'record length')
    for j,k in enumerate(('lanes','compact')):
        check(len(set(meta['states'][k]))==8,'degenerate')
        z=events[1+j]
        check(z['event']=='rejections' and z['mode']==k and z['cases']==[
            'bad mode','bad envelope','bad envelope','presence','invalid slot','out of range','presence','bad active state'],'admission')
    expanded,last=events[-2:]
    check(expanded['event']=='expanded' and expanded['storage']==64*2304*12 and len(expanded['read_ns'])==300,'memory')
    check(last['event']=='done' and last['sha']==root and 0<last['peak_kib']<4*2**20,'teardown')
    result={'expanded':dict(nbytes=expanded['storage'],build_ns=expanded['build_ns'],read_ns=metrics(expanded['read_ns']))}
    pattern=[1,3,7,6,4,5,7,3,1,0]*10
    armdef=('lanes','compact','external')
    schedule=[]
    for q in range(10):
        z=list(armdef)[::(-1 if q%2 else 1)]
        schedule.extend(x for x in z[q%3:]+z[:q%3] for _ in range(10))
    check([e.get('mode','external') for e in events[4:-2]]==schedule,'order')
    for kind in armdef:
        rows=[x for x in events[4:-2] if x.get('mode','external')==kind]
        before=0
        decodes={x:[] for x in '0ABC'}
        timed=[]
        peel=[]
        check(len(rows)==100,'event count')
        for i,(row,m) in enumerate(zip(rows,pattern,strict=True)):
            check(row['source']==before and row['active']==m and row['i']==i,'transition')
            if kind=='external':
                check(row['event']=='outside','external')
                duration=row['ns']
            else:
                check(row['event']=='step' and row['sha']==meta['states'][kind][m],'physical bytes')
                check((1<<row['slot'])==m^before and row['install']==(m>before),'mode')
                duration=row['total_ns']
                check(duration==sum(row[f+'_ns'] for f in ('packet','source','write','after')),'sum')
            check(duration>0,'clock')
            timed.append(duration)
            if before==7 and m==6:peel.append(duration)
            want=[j for j in (0,1,2) if m&(1<<j)] or [-1]
            for j,obj in zip(want,row['reads'],strict=True):
                check(obj['slot']==j and obj['sha']==meta['readouts'][j+1],'coefficients')
                if kind!='external':
                    check(obj['body']==(None if j<0 else meta['body'][j]),'file reconstruction')
                decodes['0ABC'[j+1]].append(obj['read_ns'])
            before=m
        check(before==0 and len(peel)==10,'last')
        summaries=dict(all_ns=metrics(timed),peel_ns=metrics(peel),
                       install_ns=metrics(t for t,r in zip(timed,rows) if r['source']<r['active']),
                       remove_ns=metrics(t for t,r in zip(timed,rows) if r['source']>r['active']),
                       decode_ns={x:metrics(z) for x,z in decodes.items()},
                       actions=len(timed),verified_readouts=sum(map(len,decodes.values())))
        if kind!='external':
            summaries.update({k:metrics(r[k] for r in rows) for k in ('packet_ns','source_ns','write_ns','after_ns')})
        result[kind]=summaries
    return dict(root=root,statistics=result,unload_without_packet=True,states_verified=200,
                peak_kib=last['peak_kib'],reference_peak_kib=meta['peak_kib'],live_ns=last['total_ns'],
                full_hash_ns=last['final_ns'],reference_s=meta['seconds'],development_only=True)
def recount(path,b,f):
    root=read(b/'locked.json')['base_head']
    meta=read(path/'targets.json')
    packets=[(b/'BF01.bin').read_bytes(),(f/'fit.bin').read_bytes(),(b/'binary.bin').read_bytes()]
    check(all(len(p)==18496 for p in packets),'packet size')
    check([digest(p) for p in packets]==meta['packets'],'programs')
    check([digest(p[64:]) for p in packets]==meta['body'],'payloads')
    return score(meta,[json.loads(line) for line in (path/'trace.jsonl').read_text().splitlines()],root)
if __name__=='__main__':
    print(json.dumps(recount(*map(Path,sys.argv[1:])),indent=2))
