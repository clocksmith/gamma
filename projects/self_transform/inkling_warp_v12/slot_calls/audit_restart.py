"""Recount the two chronological segments of the interrupted rank run.
Only orchestration, clock and restart checks differ from audit_rank.recount.
Use the frozen per-task, event, identity and admission rules verbatim.
"""
import json,sys
from datetime import datetime
from audit_rank import (HERE,ARMS,RANKS,ROOT,SITE,PROBE,RESERVE,read,loads,require,
                        opening,fields,development,first,pin,fit,diagnostic,generation,
                        outcomes,decide,compare,sha)


def read_pins(folder):
    lines=(HERE/'FROZEN_FITS.sha256').read_text().splitlines()
    expected={f'slot-ranks/r{r}{suffix}' for r in RANKS for suffix in ('.bin','-fit.json')}
    expected.update({'slot-ranks/opening.json','slot-ranks/initial.json'})
    require(len(lines)==14,'pins')
    for line in lines:
        digest,name=line.split()
        require(name in expected and sha((folder/name.split('/')[1]).read_bytes())==digest,'commitment')
        expected.remove(name)
    require(not expected,'all fits')
    require(sha((folder/'call-log.jsonl').read_bytes())==
            '587d362598d67cc620e462243abdfad1c6ecd8816cd7cbe83ab9f54bd6e21d39','first log')
    require(sha((folder/'interrupted-retention.json').read_bytes())==
            '93e76b6a2807f6198ccccc9bee54c9bf8300b4d624ba2d372cd5f7c547ec1ce9','first probes')
    return len(lines)


def recount(folder,arrays=False):
    """Walk the entire chronological log. A partial sweep can never pass a gate."""
    ix,plan,panels,veto = development()
    dev = panels['dev']
    events = [loads(s) for s in (folder/'call-log.jsonl').read_bytes().splitlines()]
    stamps = [v['when'] for v in events[1:]]
    require(stamps==sorted(stamps),'log chronology')
    stream = iter(events)
    def expect(kind,**more):
        e = next(stream)
        fields(e,dict(event=kind,**more),'event '+kind)
        return e
    loaded = expect('loaded',threads=6)
    op = read(folder/'opening.json')
    base_probes = opening(op,ix)
    expect('opened',root=SITE)
    initial = read(folder/'initial.json')
    first(initial,plan)
    for v in initial['batches']:
        expect('gradient',**v)
    # Integer dictionary keys are sorted numerically in the original event.
    whole = {int(k):dict(v,captured={int(j):p for j,p in v['captured'].items()})
             for k,v in initial['energy'].items()}
    expect('seeded',seconds=initial['seconds'],loss=initial['original_nll'],hash=pin(whole))
    final = {}
    for r in RANKS:
        name = 'r'+str(r)
        expect('fit-start',arm=name)
        z = fit(folder,r,plan,initial,arrays)
        for v in z['steps']:
            expect('update',arm=name,**v)
        final[name] = z
        expect('frozen',arm=name,seconds=z['seconds'],**z['packet'])
    frozen = expect('all-frozen')
    require(frozen['seconds']>=op['elapsed']+initial['seconds']+sum(q['seconds'] for q in final.values()),'freeze time')
    require(next(stream,None) is None,'training worker emitted extra events')
    restored = [loads(s) for s in (folder/'decode-log.jsonl').read_bytes().splitlines()]
    second = [v['when'] for v in restored[1:]]
    require(second==sorted(second) and frozen['when']<=second[0],'restart chronology')
    stream = iter(restored)
    expect('loaded',threads=6,mapped=loaded['mapped'],version=loaded['version'])
    op2 = read(folder/'reopened.json')
    require(opening(op2,ix)==base_probes and op['parity']['checks']==op2['parity']['checks'],'parity on restart')
    expect('opened',root=SITE)
    resume = expect('restored-fits')
    require(resume['seconds']>=op2['elapsed'],'setup time')
    early = read(folder/'interrupted-retention.json')
    later = read(folder/'base-retention.json')
    def outcome_signature(v):return {k:x for k,x in v.items() if k!='s'}
    require(outcome_signature(early)==outcome_signature(later),'changed base')
    pins=read_pins(folder)
    runs,items = {},{}
    for name in ARMS:
        a = {}
        if name in final:
            z = final[name]
            tr = diagnostic(folder,name,plan,panels['fit'])
            for j in (0,7,15,23,31):
                expect('training-check',arm=name,batch=j)
            expect('train-result',arm=name,targets=tr['complete'],hits=tr['hit'],nll=tr['nll'],seconds=tr['time_s'])
            a = dict(fit_loss=tr['nll'],fit_hits=tr['hit'],fit_whole=tr['complete'],fit_s=z['seconds']+initial['seconds'],
                     packet=z['packet']['bytes'],payload=z['active'],check_s=tr['time_s'],
                     rank={k:v['effective'] for k,v in z['end'].items()})
        gen,score = generation(folder,name,plan,dev)
        clear,ret = outcomes(folder,name,base_probes)
        bb = gen['batches']
        for j,b in enumerate(bb):
            expect('calls',arm=name,batch=j,seconds=b['seconds'],tokens=b['emitted'],sha=b['output_ids'])
        expect('generated',arm=name,sha=gen['sha'],seconds=gen['seconds'])
        expect('cleared',arm=name,root=SITE,s=clear['seconds'])
        items[name] = score['results']
        runs[name] = dict(**a,**score['metrics'],retention=ret,seconds=gen['seconds'],load_s=clear['load'],
                retrieval_s=clear['retrieval_s'],prefill_s=sum(v['prefill_s'] for v in bb),
                decode_s=sum(v['decode_s'] for v in bb),input_tokens=sum(v['prefix'] for v in bb),
                nodes=sum(v['nodes'] for v in bb),generated=gen['tokens'],groups=len(bb),
                max_history=max(v['cache_bytes'] for v in bb))
    closeout = read(folder/'closing.json')
    fields(closeout,dict(full=ROOT,probe=PROBE,root=SITE),'full checkpoint or final logits')
    end = expect('complete',whole=ROOT,root=SITE)
    require(next(stream,None) is None and end['s']>=closeout['elapsed'] and
            closeout['peak']<=end['rss'] and max(e['rss'] for e in restored[1:])==end['rss'],'completion')
    gate = decide(runs,veto['strongest'])
    denominator = compare(items['r4'],items['r32'],dev)
    require(gate['net']==denominator['win']-denominator['loss'],'paired gap')
    challenger = max(veto['arms'],key=lambda x:veto['arms'][x]['exact'])
    ext = read(HERE/'outside'/(challenger+'-score.json'))['results']
    against = {k:compare(values,items['r32'],dev) for k,values in {**items,challenger:ext}.items() if k!='r32'}
    wall=(datetime.fromisoformat(end['when'])-datetime.fromisoformat(frozen['when'])).total_seconds()
    require(wall+1>=closeout['elapsed'],'wall interval')
    peak=max(v['rss'] for v in events[1:])
    detail=dict(fit_events=len(events),eval_events=len(restored),first_through_fit_s=frozen['seconds'],
                second_s=closeout['elapsed'],observed_fit_peak_kib=peak,generation_peak_kib=closeout['peak'],
                fit_pins=pins,from_freeze_s=wall,first_probes_s=early['s'],restored_base_s=later['s'])
    return dict(decision=gate,paired=against,external=challenger,arms=runs,events=len(events)+len(restored),
        seconds=frozen['seconds']+wall,processes=detail,
        mapped=loaded['mapped'],peak_kib=max(peak,end['rss']),initial_s=initial['seconds'],initial_loss=initial['original_nll'],
        fit_hits=sum(v['hits'] for v in initial['batches']),initial={k:v['captured'] for k,v in initial['energy'].items()},
        max_cache_error=max(e for q in op['parity']['checks'] for e in q['error']),
        fresh_hash=RESERVE,whole=ROOT,sites=SITE,probes=PROBE)


if __name__=='__main__':
    result = recount(HERE/'slot-ranks','--arrays' in sys.argv[1:])
    print(json.dumps(result,indent=1,sort_keys=True,allow_nan=False))
