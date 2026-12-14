"""No model imports. Check compact representations, arm isolation, independent arithmetic and verdict."""
from __future__ import annotations
import sys,hashlib,json,math,struct
from pathlib import Path
from audit_functions import read,need,goals,facts,SITE

ADAPTER={'block':b'BK12','sparse':b'SP12','seed':b'FD12'}
SMALL={'translation':(0,0,24),'phase':(0,1,24),'waves':(0,2,24),'combined':(0,3,24),
       'real':(0,4,24),'wide':(0,0,48),'cross':(1,3,24)}
FULL={'adjacent':0,'halves':1,'heads':2}
DROP={'minus-phase':2,'minus-waves':1,'minus-both':0}
TRAIN=(*ADAPTER,*SMALL,*FULL)
HEADER=bytes.fromhex('ddc09c8c476cdecd')


def sha(x):return hashlib.sha256(x).digest()


def parse(d,label):
    p=(d/(label+'.bin')).read_bytes()
    need(len(p)==492 and sha(p[:-32])==p[-32:] and p[8:16]==HEADER,'integrity')
    if label in ADAPTER:
        need(p[:8]==ADAPTER[label]+b'\x01\x01\x03\x00','adapter')
        for i in range(16,460,148):
            for off in (i,i+(98 if label=='block' else 74)):
                sc,=struct.unpack_from('<e',p,off)
                need(math.isfinite(sc) and sc>0,'scale')
                if label=='sparse':
                    items=int.from_bytes(p[off+2:off+74],'little')
                    for j in range(48):
                        need(items&63<(64 if off==i else 48) and (items>>6)&63!=32,'sparse packet')
                        items>>=12
                if label=='seed':need(128 not in p[off+2:off+74],'seeded')
    else:
        baseline=(d/'combined.bin').read_bytes() if label in DROP else None
        for i,site in enumerate([11,17,23]):
            offset=16+i*148
            chunk=p[offset:offset+148]
            if label in FULL:
                need(p[:8]==b'CL12\x01\x03\0\0' and chunk[:4]==bytes((site,12+FULL[label],2,0)),'planes')
            else:
                axis,mode,n=SMALL[label] if label in SMALL else (0,DROP[label],24)
                need(p[:8]==b'MG12\x01\x03\xec\x01' and chunk[:4]==bytes((site,axis,mode,n)),'sibling')
                need(128 not in chunk[4:],'coefficient')
                if n==24:
                    enabled={0:{3,4},1:{0,3,4},2:{1,2,3,4}}.get(mode,set(range(5)))
                    need(all(not v or j%5 in enabled for j,v in enumerate(chunk[28:])),'disabled term')
                    if baseline:
                        orig=baseline[offset:offset+148]
                        need(chunk[4:28]==orig[4:28] and chunk[28:]==bytes(x if j%5 in enabled else 0
                           for j,x in enumerate(orig[28:])),'change exceeded ablation')
    return sha(p).hex()


def check(folder,data,large):
    meta=read(data/'functions.json')
    ref=read(large/'closing.json')
    probes=read(data/'retain.json')
    o=read(folder/'opening.json')
    initial=read(folder/'initial.json')
    z=read(folder/'closing.json')
    need(o['threads']==6 and o['full']==z['whole']==ref['whole'] and z['root']==o['root']==SITE,'full return')
    need(o['facts']['sha']==z['facts']['sha']==ref['facts']['sha'],'logit return')
    need(initial['sha']==read(large/'initial.json')['sha'] and initial['inputs']==280,'support')
    need(initial['head']['relative']<1.e-4 and all(
         initial['taps'][k]['calls']==n and initial['taps'][k]['relative']<1.e-4
         for k,n in [('11',3),('17',3),('23',1)]),'gradient')
    raw=facts(o,probes)
    outcomes={}
    for tag in ('base',*TRAIN,*DROP):
        if (folder/(tag+'-failed.json')).exists() or tag in DROP and (folder/'combined-failed.json').exists():
            need(tag not in ('base',*ADAPTER),'unexpected failure')
            outcomes[tag]=dict(failed=True)
            continue
        report=read(folder/(tag+'.json'))
        need(report['arm']==tag and report['root']==SITE,'arm and hash')
        test=facts(report,probes)
        lost=[p['id'] for p,a,b in zip(probes,raw,test,strict=True) if a and not b]
        judged=goals(tag,report,read(folder/(tag+'-scored.json')),meta['dev']['base'])
        obs=report['work']
        judged.update(n=len(judged['correct']),lost=lost,facts=sum(test),
            emitted=obs['emitted'],cache=obs['cache_bytes'],seconds=obs['seconds'])
        outcomes[tag]=judged
        if tag=='base':
            judged['repeated']=obs['output_ids']==read(large/'base.json')['work']['output_ids']
            continue
        digest=parse(folder,tag)
        action=report['action']
        judged.update(bytes=492,install_s=action['attach_s'],undo_s=action['detach_s'],active=action['live'])
        if tag not in ADAPTER:
            on=action['install']
            need(action['live']==0 and on['packet_bytes']==492 and action['undo']['states']==SITE,'deploy')
            need(all(x[:2]==[0,0] for x in on['counts'].values()),'bounds')
            judged.update(workspace=on['packed_workspace'],words=sum(x[3] for x in on['counts'].values()))
        else:need(action['live']==64512 and 'install' not in action,'adapter workspace')
        if tag in DROP:continue
        rec=read(folder/(tag+'-fit.json'))
        need(rec['packet']=={'bytes':492,'sha':digest},'trained file')
        check=rec['checks']
        if tag not in ADAPTER:
            need(check['leave']['states']==SITE and check['entry']['states']==on['states'],'train/test')
            for k,(image,skip) in check['expected'].items():
                need(len(image)==64 and check['entry']['counts'][k][:3]==[0,0,skip],'deployment')
        else:need(check['sha']==digest and check['expanded']==64512,'adapter')
        fit=rec['fit']
        need(len(rec['steps'])==24 and fit['n']==initial['inputs'] and
             fit['hits']==sum(t['hits'] for t in fit['batches']),'fit size')
        need(abs(fit['loss']-sum(t['n']*t['loss'] for t in fit['batches'])/fit['n'])<1.e-8,'fit objective')
        for j,r in enumerate(rec['steps']):
            e=1+j//8
            name=meta['order'][e][j%8]
            need(r['ids']==[name] and r['epoch']==e and j==r['step'] and
                 r['n']==meta['train'][name]['target'] and math.isfinite(r['grad']) and math.isfinite(r['loss']),'fit order')
        judged.update(training_s=initial['seconds']+rec['total_s'],fit=fit['hits'],loss=fit['loss'])
    best=outcomes['combined']
    def ahead(labels):
        return not best.get('failed') and all(not outcomes[s].get('failed') and
                    best['n']>=outcomes[s]['n']+2 for s in labels)
    passes=bool(best.get('n',0)>=7 and not best.get('lost') and ahead((*ADAPTER,'translation','wide','real')))
    dual=passes and ahead(('phase','waves',*DROP))
    return dict(passes=passes,both=dual,arms=outcomes,elapsed=z['elapsed_s'],max_kib=z['peak'],
                full=z['whole'],sites=SITE)


if __name__=='__main__':
    print(json.dumps(check(*map(Path,sys.argv[1:])),indent=1,sort_keys=True,allow_nan=False))
