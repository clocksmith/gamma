"""Recompute the best byte totals and exactly what the parity bounds still exclude."""
from pathlib import Path
from math import isfinite,isclose
import sys,json
from collections import Counter

def need(ok,msg):
    if not ok:raise ValueError(msg)
def strict(items):
    out=dict(items)
    need(len(out)==len(items),'duplicate')
    return out
def read(path):return json.loads(Path(path).read_bytes(),object_pairs_hook=strict)
def sha(h):return len(h)==64 and all(a in '0123456789abcdef' for a in h)
def finite(t):return isfinite(t) and t>=0


def channel(tab,ks):
    need([(v['kind'],v['scope']) for v in tab]==[(k,g) for k in ks for g in range(3)],'field roster')
    for v in tab:need(v['bytes']>=5 and finite(v['seconds']) and sha(v['sha']),'record')
    m=min(tab,key=lambda q:q['bytes'])
    return [m['kind'],m['scope']],m['bytes']


def report(folder):
    config=read(folder/'inputs.json');end=read(folder/'end.json')
    bank=Path('../native_library')
    input_=read(bank/'measured/input.json')
    parity=read('../phase_capacity/result.json')
    prior=read(bank/'verdict.json')
    n=input_['volume']//2
    need(parity['pairmax']==n==311427072 and prior['tests']['exact'],'tested library')
    approaches=['raw','DEFLATE','DEFLATE_planes','XZ','XZ_planes']
    if config['zstd']:approaches+=['Zstd','Zstd_planes']
    raw=best=general=original=total_s=0
    choices=[]
    allocated=0
    for i,old in zip((1,2,6),input_['source'],strict=True):
        v=read(folder/f'{i}.json')
        need(v['input_sha']==v['output_sha']==old['factor_hash'] and
             v['index']==old['index']==i and sha(v['body_sha']),'array')
        need((v['parts'],v['width'])=={1:(40,4),2:(192,4),6:(240,2)}[i]
           and v['width']*v['words']==old['source_bytes'],'layout')
        b=v['records']
        need([t['method'] for t in b['general']]==approaches and
             [t['bytes'] for t in b['general'][:5]]==[x['size'] for x in old['stats']],'previous repertoire')
        for t in b['general']:
            need(t['bytes']>0 and sha(t['sha']) and finite(t['prepare_s']) and finite(t['return_s']),'simple')
        h,ns=channel(b['high'],range(7))
        if i==6:
            need(b['low']==[],'spurious low bits')
            l,nb=[255,255],0
        else:l,nb=channel(b['low'],range(8,11))
        f=b['fields']
        need(f['high']==h and f['low']==l and f['bytes']==12+ns+nb and sha(f['sha'])
             and finite(f['decode_and_compare_s']),'adaptive coding')
        sizes=[t['bytes'] for t in b['general']]+[f['bytes']]
        selected=min(sizes)
        j=sizes.index(selected)
        k=7 if j==len(approaches) else j
        need(v['selected']==k and v['framed']==46+selected and
             (k==7 or b['general'][k]['bytes']==selected),'selection')
        need(all(map(finite,b['entropy'].values())) and all(finite(v[x+'_s']) for x in
               ['read','verify','selection','elapsed']),'numeric')
        need(isclose(v['elapsed_s'],v['read_s']+v['selection_s']+v['verify_s'],abs_tol=1e-6),'time')
        need(0<v['self_rss']<=end['self_rss'] and 0<v['child_rss']<=end['child_rss'],'peak')
        choices.append(dict(release=i,method='arithmetic' if k==7 else approaches[k],
                  size=selected,simple=min(sizes[:-1]),accumulator=f['bytes'],
                  high=h,low=l,entropy=b['entropy']['high_word']+b['entropy']['low_word']))
        total_s+=v['elapsed_s']
        raw+=v['words']*v['width']
        best+=selected
        general+=min(sizes[:-1])
        original+=old['bytes']
        allocated+=v['framed']
    peak=end['self_rss']+end['child_rss']
    need(raw==68616192 and original==prior['code']==parity['body'] and allocated==best+138 and
       end['elapsed_s']<3600 and total_s<=end['elapsed_s'] and peak<3*2**30,'work')
    limits={}
    for name,d in parity['alphabet'].items():
        limits[name]=max([0]+[a for a,_,_,_,nbytes,_ in d['values'] if nbytes<best])
    states=[]
    for z in prior['reports']['3']['moves']:
        k=z['new']
        if not k or any(w['mask']==k for w in states):continue
        a=z['metrics']
        x=parity['active'][str(k)]
        need(a['pairs']==x['pairs'] and a['rank_bytes']==x['tape'],'same frames')
        room=x['available']-x['frames']-x['tape']
        states.append(dict(mask=k,available=room,three_slack=room-allocated,
            phase_slack=a['capacity']-a['rank_bytes']-allocated,
            two_slack=a['pairs']//4-x['frames']-x['tape']-allocated))
    need(len(states)==7,'masks')
    sites=[]
    for j in range(10):
        v=read(bank/f'measured/3-{j}.json')
        if v['new']==0:continue
        cursor=missed=0
        deficits={}
        for site in v['proof']:
            m=site['metrics']
            n=m['raw_words']
            pay=((cursor+n)*allocated)//input_['volume']-(cursor*allocated)//input_['volume']
            cursor+=n
            room=m['pairs']//3*4//8-133*m['strips']-m['rank_bytes']
            if pay>room:
                deficits[site['site']]=pay-room
                missed+=pay-room
        need(cursor==input_['volume'],'coverage')
        sites.append(dict(step=j,mask=v['new'],missing=missed,failures=len(deficits),sites=deficits))
    return dict(raw=raw,old=original,best=best,general=general,framed=allocated,choices=choices,
       bound3=parity['three'],rules=limits,states=states,sites=sites,requires_test=not any(t['missing'] for t in sites),
       elapsed=end['elapsed_s'],peak=peak)


if __name__=='__main__':print(json.dumps(report(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
