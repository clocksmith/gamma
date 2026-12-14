"""Audit the ten final fit states using no model and no evaluation cases."""
import json,sys,math,hashlib
from pathlib import Path
from statistics import median
from audit_functions import need,read,SITE,facts
from audit_decisions import meters
import vale_packet as op

def packet(data,proof,name):
    size=258096 if name=='rank4' else 4092
    need(len(data)==size==proof['bytes'] and hashlib.sha256(data).hexdigest()==proof['sha'],'packet')
    need(data[-32:]==hashlib.sha256(data[:-32]).digest(),'inner hash')
    magic={'rank4':b'LR12','fwht':b'FW12','q2':b'Q212'}
    if name in magic:need(data[:4]==magic[name],'rank or encode')
    else:
        types=[step.name for step in op.decode(data)]
        need(types==[name if name!='matched' else 'shift']*3,'packet name')


def transition(body):
    a,b=body['entry'],body['leave']
    need(a['states']!=b['states']==SITE and a['packet_bytes']==4092 and b['packet_bytes']==0,'return')
    need(set(a['counts'])==set(b['counts'])=={'11','17','23'},'sites')
    for k,v in a['counts'].items():
        need(v[:2]==[0,0] and v==b['counts'][k] and v[3]>0,'inverse')
    return a['states']


def schedule(rows,ref,arm,objective):
    eta=1.5 if arm in op.ARMS else .002
    need(len(rows)==len(ref)==24,'updates')
    for j,(r,b) in enumerate(zip(rows,ref,strict=True)):
        need(all(r[p]==b[p] for p in ('step','epoch','ids','n','nodes')) and r['step']==j and r['epoch']==1+j//8,'scope')
        need(math.isclose(r['lr'],eta*.5*(1+math.cos(math.pi*j/24))),'rate')
        d=r['terms']
        if objective=='B2':cost=.5*d['ordinary']+.25*(d['split']+d['rank'])
        else:
            n=sum(1+int(int(key.split('-')[-1])%4 in (0,2)) for key in r['ids'])
            need(n==d['splits'],'splits')
            cost=(r['n']*d['ordinary']+31*n*d['split'])/(r['n']+31*n)
        need(abs(r['loss']-cost)<1e-5 and math.isfinite(r['grad']) and r['s']>0,'loss')
        if arm in op.ARMS:need(min(r['install_ns'],r['return_ns'])>0,'transaction')
    for e in range(3):
        need(sorted(y for r in rows[8*e:8*e+8] for y in r['ids'])==[f'B-FIT-{j:02d}' for j in range(16)],'exposure')


def audit(folder,prior,gold_path):
    ref=prior/'decisions-run'
    method='B2' if read(prior/'decision-verdict.json')['admitted'] else 'weighted'
    a=read(folder/'opening.json')
    b=read(folder/'closing.json')
    original=read(ref/'opening.json')
    need(a['full']==b['whole']==original['full'] and a['root']==b['root']==SITE,'source')
    need(a['method']==method and a['exposures']==64,'enrollment')
    need(a['facts']['raw_sha']==b['facts']['raw_sha']==original['facts']['raw_sha'],'pre/post')
    need(facts(a,read(gold_path))==facts(original,read(gold_path)),'retention')
    seed=read(folder/'initial.json')
    old=read(ref/'initial.json')
    need(all(seed[k]==old[k] for k in ('sha','inputs','initial')),'start')
    for k in ('11','17','23'):
        need(all(math.isclose(x,y,rel_tol=1e-5) for x,y in zip(seed['energy'][k]['singular'],
             old['energy'][k]['singular'],strict=True)),'SVD')
    baseline=read(ref/'fit.json')
    seq=[json.loads(x) for x in (folder.parent/'missing-log.jsonl').read_text().splitlines()]
    need(seq[0]['event']=='loaded' and seq[-1]['event']=='closed' and seq[-1]['root']==SITE,'chronology')
    candidates=['rank4','q2','fwht',*op.ARMS]
    need([r['arm'] for r in seq if r['event'] in ('reuse','fit','disqualified')]==candidates,'arms')
    images={}
    rows={}
    failed=[]
    movement={}
    registry={}
    for arm in candidates:
        if (folder/(arm+'-failed.json')).exists():
            need(arm in op.ARMS and any(r['event']=='disqualified' and r['arm']==arm for r in seq),'rejection')
            failed.append(arm)
            continue
        info=read(folder/(arm+'-fit.json'))
        data=(folder/(arm+'.bin')).read_bytes()
        packet(data,info['packet'],arm)
        registry[arm]=info['packet']
        need(info['arm']==arm and info['objective']==method,'criterion')
        schedule(info['steps'],baseline['steps'],arm,method)
        reuse=(method=='B2' and arm=='rank4')
        need(info['reuse']==reuse,'B2')
        if reuse:
            need(info['steps']==baseline['steps'] and info['measured']==read(ref/'revised.json') and
                 data==(ref/'rank4.bin').read_bytes() and math.isclose(info['work']+old['seconds'],baseline['s']),'B2 source')
        else:
            updates=[p for p in seq if p['event']=='update' and p['arm']==arm]
            for r,l in zip(info['steps'],updates,strict=True):
                need(all(l[k]==v for k,v in r.items()),'log')
            records=[r for r in seq if r.get('arm')==arm]
            need(records[-2]['event']=='frozen' and records[-2]['sha']==info['packet']['sha'] and
                 records[-1]['event']=='fit','frozen')
        details=info['checks']
        rows[arm]=dict(**meters(info['measured']),bytes=len(data),seconds=info['work']+(old if reuse else seed)['seconds'])
        if arm in op.ARMS:
            images[arm]=transition(details)
            for k,d in info['movement'].items():
                need(details['expected'][k]==[d['sha'],d['skipped']] and
                     d['moved']==details['entry']['counts'][k][3] and d['energy']>0 and
                     math.isclose(d['norm'],math.sqrt(d['energy'])/2**23),'weight energy')
                need(d['skipped']==details['start'][k]['excluded']==details['entry']['counts'][k][2],'skips')
            rows[arm].update(norm=math.sqrt(sum(x['energy'] for x in info['movement'].values()))/2**23,
                changed=sum(x['moved'] for x in info['movement'].values()))
        else:need(details['live_bytes']==(258048 if arm=='rank4' else 64512),'factor bytes')
    if 'both' not in failed and 'shift' not in failed:
        controls=read(folder/'controls.json')
        movement=controls['movement']
        need(set(controls['controls'])==set(op.DROPS)|{'matched'},'ablations')
        for name,rec in controls['controls'].items():
            blob=(folder/(name+'.bin')).read_bytes()
            packet(blob,rec['packet'],name)
            registry[name]=rec['packet']
            images[name]=transition(rec)
            if name!='matched':
                need(blob==op.remove((folder/'both.bin').read_bytes(),name),'deletion')
                continue
            for level,scaled in zip(op.decode((folder/'shift.bin').read_bytes()),op.decode(blob),strict=True):
                k=str(level.site)
                f=movement[k]
                need(level.values[:384]==scaled.values[:384] and scaled.shift==f['power'],'row sign')
                num,den=f['numerator'],f['denominator']
                for c,h in zip(level.values[384:],scaled.values[384:],strict=True):
                    x=c-256 if c>127 else c
                    need(h==((1 if x>=0 else -1)*min(127,(2*abs(x)*num+den)//(2*den)))%256,'scale')
                target=read(folder/'both-fit.json')['movement'][k]['energy']
                need(f['target']==target and math.isclose(f['ratio'],math.sqrt(f['energy']/target))
                     and f['matched']==(abs(f['ratio']-1)<=.05),'matching')
    return dict(method=method,states=images,packets=registry,fits=rows,rejected=failed,matched=movement,whole=b['whole'],
                probe=b['facts']['raw_sha'],root=SITE,seconds=b['elapsed_s'],peak=b['peak'],initial=seed['seconds'])


if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
