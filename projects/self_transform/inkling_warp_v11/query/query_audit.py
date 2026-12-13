"""Reconstruct and validate program, costs, coverage and restoration from the ledger."""
from pathlib import Path
import hashlib,json,math,struct,sys
import query_score as judge
from score_duel import require,decode,read_lines
from batches import GROUPS
Q16=('cee4f01dbf7c62633aa26a1784b45be273148e83dad9cb7e40e18bd04c5c537f',
     '54c40975603b20ce5abf9e4cfe6c5dd18c0246018c1c2d813f76f28a52edc752')

def read(p):return decode(Path(p).read_text())
def sha(blob):return hashlib.sha256(blob).hexdigest()

def packet(blob,base):
    require(len(blob)==448 and struct.unpack('<4sBBBBHHHHIIQ',blob[:32])==
        (b'QR01',1,23,24,2,3072,2304,16,257,32,16384,384),'header')
    require(hashlib.sha256(b'Inkling2Mini/QR01/Q16-pair\0'+bytes.fromhex(base)+
                           blob[:416]).digest()==blob[416:],'packet seal')
    words=[(byte>>shift)&3 for byte in blob[32:416] for shift in (0,2,4,6)]
    require(all(k!=3 for k in words),'bad instruction')
    return sum(bool(x) for x in words)

def charge(record,labels):
    y=[(1 if label=='YES' else -1)*x for x,label in zip(record['scores'],labels,strict=True)]
    bce=math.fsum(max(-x,0)+math.log1p(math.exp(-abs(x))) for x in y)/len(y)
    cost=math.fsum((x-2)**2 for x in y)/(2*len(y))
    correct=sum((x>0)==(label=='YES') for label,x in zip(labels,record['scores'],strict=True))
    require(correct==record['correct'] and math.isclose(bce,record['loss'],abs_tol=1e-10)
            and math.isclose(cost,record['cost'],abs_tol=1e-10),'training scores')

def trace(g,where,panels,pins):
    logs=list(read_lines(where/(g+'.trace.jsonl')))
    rows=iter(logs)
    def event(e,**extra):
        z=next(rows)
        require(z['event']==e and all(z[k]==x for k,x in extra.items()),'event '+e)
        return z
    run=where/g
    i=GROUPS.index(g)%3
    names=['integer','lora','angles']
    order=names[i:]+names[:i]
    event('loaded',threads=6)
    roots=[pins['base'][k] for k in ('codes','compute')]
    p=event('start',group=g,order=order,others=list(Q16),base=roots[0],compute=roots[1],
            code_bytes=14155776,scale_bytes=6144,view_bytes=28311552)
    taps=[]
    while sum(a['count'] for a in taps)<48:
        a=event('tap',batch=len(taps))
        require(0<a['count']<=48 and 0<a['parent_nodes']<=360,'capture')
        require(max(a['subset_error'],a['block_error'])<.001,'score gap')
        require(a['grad_error'] is None if taps else 0<=a['grad_error']<.001,'gradient gap')
        taps.append(a)
    require(sum(a['count'] for a in taps)==48,'training sample count')
    cache=event('cache')
    require(len(cache['raw'])==48 and cache['score_error']<.001,'joined cache')
    train=panels[g]['fit']
    labels=[a['gold'] for a in train]
    fits=judge.bucket(read_lines(run/'fits.jsonl'),g,'fit',judge.TRAIN,{r['id'] for r in train})
    def val(scores,arm,items):return [scores[arm][r['id']] for r in items]
    require(val(fits,'qbase',train)==cache['raw'],'base')
    saved=read(run/'locked.json')
    require(set(saved)==set(names),'arm seals')
    def check_install(z,undo):
        require(z['inverse']==undo and -32768<=z['lo']<=0<=z['hi']<32768,'bounds')
        require(0<=z['changed']<=7077888 and 0<=z['active']<=1536,'counts')
        require(all(z[k]>0 for k in ('decode_s','preflight_s','write_s','verification_s')),'time costs')
        if undo:require(z['roots']==roots,'failed inverse')
        else:require((z['roots'][0]!=roots[0])==(z['changed']>0),'install digest')
    def matches(undo,prior):
        check_install(undo,True)
        for k in ('active','changed','sha','movement'):
            require(undo[k]==prior[k],'different inverse')
    charges={}
    for name in order:
        seq=[]
        for s in range(25):
            v=event('update',arm=name,step=s)
            charge(v,labels)
            require(v['seconds']>=v['derivative_s']>0 and v['predicted']>=0,'cost')
            if s==0:
                gap=max(abs(a-b) for a,b in zip(cache['raw'],v['scores'],strict=True))
                require(gap<.001 and gap==cache['score_error'],'initial state')
            if name=='integer':
                check_install(v['apply'],False)
                if s:matches(v['undo'],seq[-1]['apply'])
                else:require(v['undo'] is None,'initial inverse')
                require(0<=v['coordinates']<=1536,'coordinate moves')
            else:
                require(v['damping']>0,'continuous solve')
            seq.append(v)
        end=event('endpoint',arm=name,sha=saved[name],scores=val(fits,name,train))
        charge(end,labels)
        require(0<=end['gap']<.001 and end['seconds']>=sum(v['seconds'] for v in seq),'endpoint')
        blob=(run/(name+'.bin')).read_bytes()
        require(sha(blob)==saved[name] and len(blob)==end['size']==dict(integer=448,lora=86016,
                angles=6144)[name],'corrupt file')
        if name=='integer':
            count=packet(blob,roots[0])
            last=seq[-1]['apply']
            require(last['active']==count and last['sha']==saved[name],'final program')
            matches(end['undo'],last)
        else:
            values=struct.unpack('<'+str(len(blob)//4)+'f',blob)
            require(all(math.isfinite(x) for x in values) and end['undo'] is None,'invalid factors')
            if name=='angles':require(max(map(abs,values))<2*math.atan(1/16)+1e-7,'excess angle')
        wrong=sum(a['predicted']<a['cost'] and b['cost']>=a['cost'] for a,b in zip(seq,seq[1:]+[end]))
        charges[name]=dict(update_s=end['seconds'],fit_error=end['gap'],wrong=wrong)
    lock=event('locked',sha=sha((run/'locked.json').read_bytes()))
    require(lock['base']>0 and lock['ideal']>=0 and lock['rounding_error']>=0,'rounding')
    scores=list(read_lines(run/'results.jsonl'))
    targets=panels[g]['val']
    dev=judge.bucket((row for row in scores if row['split']=='val'),g,'val',judge.DEV,{r['id'] for r in targets})
    questions=[dict(id=f'keep-{j:02d}') for j in range(16)]
    keep=judge.bucket((row for row in scores if row['split']=='keep'),g,'keep',judge.DEV,{r['id'] for r in questions})
    require(len(scores)==288,'evaluation count')
    timings={}
    for tag in ['qbase',*order,'activation','restored']:
        a=event('evaluation',arm=tag,val=val(dev,tag,targets),keep=val(keep,tag,questions))
        require(min(a['dev_s'],a['keep_s'])>0 and a['seconds']>=a['dev_s']+a['keep_s'],'evaluation timing')
        if tag=='integer':
            check_install(a['apply'],False)
            require(a['apply']['roots']==last['roots'] and a['apply']['sha']==last['sha'],'installed program')
            matches(a['undo'],a['apply'])
            timing=dict(on=a['apply']['seconds'],off=a['undo']['seconds'],moved=last['movement'],
                        words=last['changed'],nonzero=count)
        else:require(a['apply'] is None and a['undo'] is None,'wrong edit')
        timings[tag]=a['dev_s']
    end=event('done',group=g,roots=roots,others=p['others'])
    require(end['seconds']>lock['seconds'] and next(rows,None) is None,'incomplete')
    return dict(group=g,arms=charges,seconds=end['seconds'],peak=max(z['rss_kib'] for z in logs),
           grad_gap=taps[0]['grad_error'],cache_seconds=cache['seconds'],
           cache_bytes=cache['full_bytes']+cache['extra_bytes'],timing=timing,dev=timings,
           movement=last['movement']/lock['base'],rounding=lock['rounding_error']/lock['ideal'] if lock['ideal'] else None)

if __name__=='__main__':
    print(json.dumps(trace(sys.argv[1],Path(sys.argv[2]),read(sys.argv[3]),read('pins.json')),indent=2))
