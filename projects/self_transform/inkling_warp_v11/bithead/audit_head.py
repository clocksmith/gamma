"""No model or training dependencies. Verify endpoint choices, transitions, and fresh-state replays."""
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct
import sys

from route_score import decode,evaluate,read_predictions,require


def data(p):
    return decode(Path(p).read_text())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def size(a):
    if a in ('BF01','binary','uncentered_sign'):
        return 18496
    if a=='ridge':
        return 64+64*2305*4
    if a=='nearest':
        return 64+512*2304*4+512
    if a=='tfidf':
        return None
    if a.startswith('tied'):
        return int(a[4:])
    if a in ('half4','byte8','four15'):
        return dict(half4=19008,byte8=19072,four15=17944)[a]
    return 64+4*(2304+64)*int(''.join(i for i in a if i.isdigit()))


def audit(folder,log):
    folder=Path(folder)
    records=list(read_predictions(Path(log)))
    def event(tag):
        return [x for x in records if x['event']==tag]
    def only(tag):
        one,=event(tag)
        return one
    lock=data(folder/'locked.json')
    panel=data('panel.json')
    roster=data('roster.json')
    raw=list(read_predictions(folder/'predictions.jsonl'))
    score=evaluate(panel,roster,raw)
    loading=only('loaded')
    first=lock['base_head']
    require(loading['base_bytes']==200058*2304*2 and loading['threads']==6,'head or threads')
    require(loading['root']==first==only('finished')['root']==only('live_replay')['all_rows'],'head SHA')
    require(only('locked')['sha256']==sha((folder/'locked.json').read_bytes()),'choices')
    require(len(event('packing_check'))==3 and all(r['matched'] and r['max_logit_gap']<=.10
                                                for r in event('packing_check')),'prefix parity')
    arms=set(roster['arms'])
    choices=arms-{'base'}
    require(set(lock['records'])==set(lock['chosen'])==choices,'arm mismatch')
    require(len(event('candidate'))==4*len(choices),'wrong number of candidates')
    candidates={(q['arm'],q['option']):q for q in event('candidate')}
    choice_times={}
    step=0
    for a,options in lock['records'].items():
        require([v['config'] for v in options]==list(range(4)),'options')
        k=lock['chosen'][a]
        require(max(range(4),key=lambda j:options[j]['select'])==k,'selection drift')
        choice_times[a]=sum(z['preparation_s']+z['selection_s'] for z in options)
        for j,z in enumerate(options):
            c=candidates[a,j]
            require(z['fit']==c['fit'] and z['select']==c['selection'] and z['bytes']==c['nbytes'],'score')
            require(0<=z['fit']<=512 and 0<=z['select']<=256 and c['seconds']<=300,'cap')
            require(size(a) in (None,z['bytes']),'budget')
            if a.startswith(('adam','warm','byte','four','half')):
                h=z['train_history']
                require([i for i,_,_ in h]==list(range(0,151,10)),'missing Adam steps')
                require(all(math.isfinite(v) and v>=0 and 0<=m<=512 for _,v,m in h),'history')
                step+=150
        payload=(folder/(a+'.bin')).read_bytes()
        require(sha(payload)==options[k]['sha256'] and len(payload)==options[k]['bytes'],'artifact')
        if a!='tfidf':
            require(payload[32:64].hex()==sha(payload[:32]+payload[64:]),'envelope')
        if a.startswith(('BF01','tied','uncentered')):
            g=(len(payload)-64)//8
            pin=hashlib.sha256(b'Inkling-2-Mini/lm_head.weight/BF16/'+bytes.fromhex(first)+
                               bytes(panel['token_ids'])).digest()[:20]
            require(struct.unpack('<4sBBHHH20s',payload[:32])==(b'BF01',1,0,64,2304,g,pin),'bad binding')

    features={(x['part'],x['repeat']):x for x in event('features')}
    expected=[('fit',False),('select',False),('retain',False),('assess',False),
              ('retain',True),('assess',True)]
    require(list(features)==expected and len(event('features'))==6,'feature order')
    require(records.index(only('locked')) < min(records.index(r) for r in event('packed')
                                               if r['part'] in ('assess','retain')),'early evaluation')
    for key,row in features.items():
        layout=data('layout.json')[key[0]]
        batches=[q for q in event('packed') if (q['part'],q['repeat'])==key]
        require([(q['n'],q['nodes']) for q in batches]==[(q['n'],q['nodes']) for q in layout],'layout')
        require(row['n']==sum(b['n'] for b in layout) and row['bytes']==row['n']*2304*4,'features')
        if key[1]:
            require(row['sha']==features[key[0],False]['sha'],'fresh state')

    times=data(folder/'timings.json')
    require(set(times)==arms and len(event('readout'))==len(arms),'missing arm')
    stats={r['arm']:r for r in event('readout')}
    before=only('unrestricted')
    require(before['sha']==only('finished')['retention_sha'],'retention replay')
    for row in raw:
        arm=row['arm']
        values=times[arm]
        require(sha(bytes(row['predicted']))==stats[arm]['prediction_sha'],'predictions drift')
        require(stats[arm]['bytes']==values['payload_bytes'],'bytes')
        if 'retention' in values:
            z=values['retention']
            require(z['required']==before['required'] and len(z['tokens'])==16,'probe targets')
            require(sum(a==b for a,b in zip(z['tokens'],z['required']))==z['correct'],'retention scores')
            require(z['changed']==sum(a!=b for a,b in zip(z['tokens'],before['tokens'])),'change count')
        if 'apply' in values:
            require(values['undo']['digest']==only('component_pins')['sha']['0'],'roundtrip')

    require(times['BF01']['score_sha']==only('live_replay')['sha'],'live replay scores')
    pins=only('component_pins')
    require(pins['invalid']['count']==4 and len(set(pins['sha'].values()))==8,'negative checks')
    require(times['BF01']['apply']['digest']==pins['sha']['7']==only('live_replay')['add']['digest'],'program')
    require(pins['sha']['0']==only('live_replay')['undo']['digest'],'last restore')
    roots=pins['sha']
    transitions=data(folder/'transitions.json')
    require(len(transitions)==100,'transition count')
    def path(rows,target,refs):
        end=0
        for q,j in zip(rows,target,strict=True):
            require(q['initial']==end and q['final']==j and q['digest']==refs[str(j)],'state')
            require(q['preflight_ns']+q['write_ns']+q['check_ns']==q['total_ns']>0,'clock')
            end=j
        require(end==0,'not empty')
    path(transitions,[1,3,7,6,4,0,7,3,1,0]*10,roots)
    overlapping=only('overlap')
    require(overlapping['sha']['0']==roots['0'],'initial overlap')
    path(overlapping['transitions'],[1,3,7,6,4,0],overlapping['sha'])
    ns=[z['elapsed_ns'] for z in transitions]
    require(all(z['elapsed_ns']>=z['total_ns'] for z in transitions) and
            max(ns)==only('verification')['maximum_ns'],'switch timings')
    summary={}
    for key in ('elapsed_ns','preflight_ns','write_ns','check_ns'):
        elapsed=sorted(z[key] for z in transitions)
        summary[key]=dict(median=statistics.median(elapsed),p90=elapsed[89],maximum=elapsed[-1])
    retention=times['BF01']['retention']
    return dict(development_only=True,full_head=first,accuracy_gate=score['quality_gate'],
                retention_pass=retention['changed']==0 and retention['correct']>=before['correct'],
                exact_replay=True,transitions=summary,under_20_ms=sum(n<20000000 for n in ns),
                warm_replay_s=only('live_replay')['installed_s'],max_rss_kib=max(x['rss_kib'] for x in records),
                base_check_s=loading['pin_s'],model_load_s=loading['checkpoint_read_s'],
                total_s=only('finished')['seconds'],fit_selection_hidden_s=sum(features[k,False]['seconds']
                                                for k in ('fit','select')),
                assessment_hidden_s=features['assess',False]['seconds'],task_choice_seconds=choice_times,
                actual_adam_updates=9*4*150,updates_including_repacked_variants=step)


if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,indent=2,allow_nan=False))
