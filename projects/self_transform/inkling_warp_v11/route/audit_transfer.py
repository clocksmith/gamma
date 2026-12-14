"""Replay all numerical and identity checks in the second execution, after predictions have been written."""
import hashlib
from pathlib import Path
import statistics
import sys
import json

from route_score import decode,read_predictions,require


def data(name):
    return decode(Path(name).read_text())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def timing_summary(rows):
    out={}
    for label in ['write_ns','preflight_ns','verification_ns','total_ns']:
        ns=sorted(z[label] for z in rows)
        out[label]=dict(n=len(ns),median=statistics.median(ns),p90=ns[89],maximum=ns[-1])
    return out


def audit(dest,comparison):
    dest=Path(dest)
    comparison=Path(comparison)
    base=list(read_predictions(comparison/'trace.jsonl'))
    raw=list(read_predictions(dest/'trace.jsonl'))
    runs=dest/'runs'
    def single(name):
        z,=[q for q in raw if q['event']==name]
        return z
    def fingerprints(events):
        return [(q['part'],q['block'],q['nodes'],q['sha']) for q in events
                if q['event']=='packed' and not q['repeat']]
    def features(events):
        return {(q['part'],q['repeat']):q for q in events if q['event']=='features'}
    require(fingerprints(base)==fingerprints(raw) and len(fingerprints(base))>0,'different batches')
    f=features(raw)
    a=features(base)
    require(len(f)==6 and all(q['sha']==a[k]['sha'] for k,q in f.items()),'mismatched features')
    require(all(f[p,True]['sha']==f[p,False]['sha'] for p in ['retain','assess']),'not replayed')
    require(raw.index(single('frozen'))<min(raw.index(q) for q in raw if q['event']=='packed'
                                          and q['part'] in ('assess','retain')),'fit isolation')
    ref=data(comparison/'audit.json')
    final=single('final')
    require(single('loaded')['threads']==6 and
            single('loaded')['root']==final['sha']==ref['full_head'],'model changed')
    frozen=data(runs/'frozen.json')
    require(sha((runs/'frozen.json').read_bytes())==single('frozen')['sha'],'selection')
    require(len([q for q in raw if q['event']=='setting'])==8 and
            set(frozen)=={'fit','uncorrected'},'wrong candidates')
    report=single('checks')['measurements']
    pins=single('site')['pins']
    base_top=single('site')['base']
    require(pins['base']==single('site')['rejected_at']==data(dest/'initial.json')['initial'],'wrong base')
    require(base_top['sha']==final['retention']==data(comparison/'runs/timings.json')['base']['retention']['sha'],
            'full vocabulary')
    require(report['fit']['sha']==final['logits'] and final['added']['sha']==pins['fit'] and
            final['inverse']['sha']==pins['base'],'live model check')
    times={}
    predictions=list(read_predictions(runs/'predictions.jsonl'))
    require(len(predictions)==3,'wrong predictions')
    for row in predictions:
        name={'FQ01':'fit','FQ_raw':'uncorrected','E8':'external'}[row['arm']]
        require(report[name]['predict']==sha(bytes(row['predicted'])),'prediction mismatch')
    for name,opts in frozen.items():
        trials=opts['choices']
        require([q['lam'] for q in trials]==[.03,.3,3.,30.],'changed fit grid')
        k=max(range(4),key=lambda j:trials[j]['select'])
        require(opts['selected']==k and opts['sha256']==trials[k]['packet'],'changed choice')
        for t in trials:
            a,b,c=t['objective']
            require(a>0 and t['ridge']>=0 and a>=b*(1.-2.e-11) and b>=c*(1.-2.e-11)
                    and c>=t['ridge']*(1.-2.e-11) and t['total_s']<=300,'objective')
        payload=(runs/(name+'.bin')).read_bytes()
        require(len(payload)==18496 and sha(payload)==opts['sha256'] and
                sha(payload[:32]+payload[64:])==payload[32:64].hex(),'specialist bytes')
        require(report[name]['install']['sha']==pins[name] and report[name]['restore']['sha']==pins['base'],
                'switch')
        ret=report[name]['retention']
        require(len(ret['tokens'])==len(base_top['tokens'])==16 and
                sum(a!=b for a,b in zip(ret['tokens'],base_top['tokens']))==ret['changed'],'retention')
        times[name]=sum(q['total_s'] for q in trials)
    seq=data(runs/'transitions.json')
    require(len(seq)==100,'100 transitions required')
    start='base'
    for q,end in zip(seq,['fit','uncorrected','fit','base','uncorrected','base','fit','uncorrected','fit','base']*10,
                     strict=True):
        require(q['origin']==start and q['destination']==end and q['sha']==pins[end],'bad state')
        require(q['preflight_ns']+q['write_ns']+q['verification_ns']==q['total_ns']>0,'timer')
        start=end
    require(start=='base','unrestored')
    live=report['fit']['retention']
    return dict(restored=final['sha'],perfect_replay=True,peak_rss_kib=max(r['rss_kib'] for r in raw),
                retention_pass=(live['changed']==0 and live['correct']>=base_top['correct']),
                blocks_matched=len(fingerprints(raw)),total_s=final['total_s'],preparation_s=times,
                train_hidden_s=f['fit',False]['seconds']+f['select',False]['seconds'],
                assessment_hidden_s=f['assess',False]['seconds'],live_s=final['cold_s'],
                switches=timing_summary(seq),under20=sum(q['total_ns']<20_000_000 for q in seq),
                readout=report)


if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,allow_nan=False,indent=2))
