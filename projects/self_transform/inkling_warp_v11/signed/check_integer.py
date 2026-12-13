"""Check the execution trace separately from the independent decision score."""
import math,hashlib,statistics,sys,json,struct
from collections import Counter
from pathlib import Path
from batches import GROUPS,ARMS,SITES
from score_duel import decode,read_lines
from score_signed import INT8

Q16=['cee4f01dbf7c62633aa26a1784b45be273148e83dad9cb7e40e18bd04c5c537f',
     '54c40975603b20ce5abf9e4cfe6c5dd18c0246018c1c2d813f76f28a52edc752']
def raw(path):return decode(Path(path).read_text())
def lines(path):return list(read_lines(Path(path)))
def sha(blob):return hashlib.sha256(blob).hexdigest()

def packet_hash(out,arm,expected):
    blob=(out/(arm+'.bin')).read_bytes()
    assert len(blob)==expected
    ident,v,shift,s1,s2,h,w,n,k,seed,l=struct.unpack_from('<4sBBBBHHHHQQ',blob)
    assert (v,s1,s2,h,w,n,l)==(1,17,23,2304,3072,4096,len(blob)-64)
    if arm in INT8:assert (ident,k,shift,seed,l)==(b'I801',4,22,0,43040)
    else:assert (ident,k*4,shift,seed)==(b'WH01',l,6,0x4bde51c39112d787)
    assert hashlib.sha256(b'Inkling v11 Q16 row code add\x00'+b''.join(map(bytes.fromhex,Q16))+blob[:-32]).digest()==blob[-32:]
    return sha(blob)
def record_check(group,size,root=Path('runs'),ref=Path('reference')):
    key=f'{group}-{size}'
    out=root/key
    primary=size==512
    arm='walsh'+str(size)
    packet=packet_hash(out,arm,size)
    trace=lines(root/(key+'.trace.jsonl'))
    fit=lines(out/'post.jsonl')
    val=lines(out/'eval.jsonl')
    stay=lines(out/'retention.jsonl')
    assert all(r['group']==group and math.isfinite(r['margin']) for r in fit+val+stay)
    refs=ref/'runs'
    gold={r['id']:r['gold'] for r in raw('retain.json')}
    assert len(gold)==16 and all(gold[r['id']]==r['gold'] for r in stay)
    assert Counter(r['arm'] for r in fit)=={arm:48}
    extra=[arm,*INT8] if primary else [arm]
    assert Counter(r['arm'] for r in val)=={a:32 for a in extra}
    assert Counter(r['arm'] for r in stay)=={a:16 for a in ([*extra,'q16',*ARMS] if primary else extra)}
    events=iter(trace)
    def event(e,**fields):
        row=next(events)
        assert row['event']==e and all(row[k]==v for k,v in fields.items()),(e,row['event'])
        return row
    event('loaded',threads=6)
    ready=event('ready',codes=Q16,scales_bytes=18432,codes_bytes=28311552,view_bytes=56623104)
    data=event('trainer',group=group,size=size,base_view=ready['view_sha'])
    starts=event('initial')
    earlier=next(r for r in lines(refs/(group+'.trace.jsonl')) if r['event']=='basis')
    assert starts['margins']==earlier['scores'] and starts['cache_bytes']==earlier['cache_bytes']
    steps=[]
    k=(size-64)//4
    training=raw('panels.json')[group]['fit']
    assert len(training)==48
    for i in range(25):
        step=event('update',arm=arm,step=i,parameter_bytes=k*16,optimizer_bytes=2*k*16+8)
        if not i:assert starts['margins']==step['scores']
        assert math.isclose(step['lr_ratio'],(1+math.cos(math.pi*i/25))/2,abs_tol=1e-12)
        assert all(math.isfinite(a) and a>=0 for a in step['grad_norm']+step['value_norm'])
        for j,s in enumerate(SITES):
            assert step['value_norm'][j]<=.1*data['code_rms'][str(s)]+1.e-6
        loss=[]
        for sc,row in zip(step['scores'],training,strict=True):
            x=sc if row['gold']=='NO' else -sc
            loss.append(max(x,0)+math.log1p(math.exp(-abs(x))))
        assert abs(math.fsum(loss)/48-step['loss'])<1e-10
        assert 0<step['backward_s']<step['seconds'] and 0<step['encode_commit_s']<step['seconds']
        steps.append(step)
    assert steps[-1]['packet']==packet
    end=event('fit',arm=arm,sha=packet,bytes=size)
    assert end['undo']['codes']==Q16 and end['undo']['compute']==ready['view_sha']
    assert end['prepare_s']>=sum(r['seconds'] for r in steps)
    lock=event('locked',group=group,size=size,sha=packet)
    base=event('base')
    expected=lines(refs/group/'results.jsonl')
    assert [r['margin'] for r in expected if r['arm']=='q16']==base['values']
    if primary:assert [r['margin'] for r in stay if r['arm']=='q16']==base['retention']
    tests={}
    for name in extra:
        if name in INT8:
            target=packet_hash(out,name,43104)
            conversion=event('conversion',arm=INT8[name],sha=target)
        else:target=packet
        record=event('tested',arm=name,sha=target)
        add,rem=record['install'],record['inverse']
        if name==arm:assert add['codes']==end['roots']
        assert rem['codes']==Q16 and rem['compute']==ready['view_sha']
        assert len(add['codes'])==len(add['compute'])==2
        assert all(d['changed']>0 for d in record['displacement'].values())
        tests[name]={key:record[key] for key in ('bytes','dev_s','stay_s','displacement')}
        tests[name].update(install_s=add['seconds'],undo_s=rem['seconds'])
        if name in INT8:tests[name]['conversion']=conversion
        for q in (add,rem):
            assert q['seconds']>=q['apply_s']+q['code_hash_s']+q['view_check_s']>0
    event('replay',values=base['values'],retention=base['retention'])
    done=event('done',group=group,size=size,roots=Q16)
    assert done['seconds']>lock['seconds'] and next(events,None) is None
    return dict(group=group,size=size,peak_kib=max(r['rss_kib'] for r in trace),
                wall_s=done['seconds'],cache_bytes=starts['cache_bytes'],train_s=end['prepare_s'],
                median_update_s=statistics.median(s['seconds'] for s in steps),
                backward_s=sum(s['backward_s'] for s in steps),encode_commit_s=sum(s['encode_commit_s'] for s in steps),
                fit_rescore_s=end['final_s'],tests=tests,base_dev_s=base['dev_s'],base_stay_s=base['stay_s'],
                replay_val=len(base['values']),replay_other=len(base['retention']))
def stack(root):
    logs=lines(root/'stack.trace.jsonl')
    assert [e['event'] for e in logs]==['loaded','ready','stack']+12*['transition']+['combined']
    assert logs[1]['codes']==Q16
    assert logs[2]['sha']==[packet_hash(root/(g+'-512'),'walsh512',512) for g in GROUPS[:3]]
    assert logs[2]['values']==logs[-1]['values'] and logs[-1]['roots']==Q16
    states={'base':(Q16,logs[1]['view_sha'])}
    active=set()
    for op,d in zip([1,2,3,-1,-2,-3,3,2,1,-3,-2,-1],logs[3:-1],strict=True):
        assert d['op']==op
        if op>0:active.add(op)
        else:active.remove(-op)
        tag=''.join(map(str,sorted(active))) or 'base'
        hashes=d['codes'],d['compute']
        assert d['active']==tag and states.setdefault(tag,hashes)==hashes
    assert len(states)==len(set(tuple(x[0]) for x in states.values()))==6
    return dict(transitions=12,states=sorted(states),start=states['base'],wall_s=logs[-1]['seconds'])
def collect(root,out,ref):
    costs=[]
    predictions=[];keep=[]
    for size in (512,1024,2048):
        for g in GROUPS:
            key=f'{g}-{size}'
            here=root/key
            row=record_check(g,size,root,ref)
            assert row==raw(root/(key+'.receipt.json'))
            costs.append(row)
            predictions+=lines(here/'post.jsonl')+lines(here/'eval.jsonl')
            keep+=lines(here/'retention.jsonl')
    for name,records in [('predictions',predictions),('retention',keep)]:
        with (out/(name+'.jsonl')).open('x') as f:
            for r in records:print(json.dumps(r,allow_nan=False),file=f)
    return dict(stack=stack(root),costs=costs)
if __name__=='__main__':
    if sys.argv[1]=='all':res=collect(*map(Path,sys.argv[2:]))
    elif sys.argv[1]=='stack':res=stack(Path('runs'))
    else:res=record_check(sys.argv[1],int(sys.argv[2]))
    print(json.dumps(res,indent=2,allow_nan=False))
