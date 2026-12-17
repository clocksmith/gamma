"""One ledger. Keep different measurement boundaries separate and never fill a missing cost with zero."""
from pathlib import Path
from itertools import combinations
from collections import Counter
from math import isfinite
from zipfile import ZipFile
import json
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from chronology import order,digest,packed
from score import score,read
from paired import read_arm,compare


def sensitivity(deltas):
    # Sensitivity to dropping a single job, plus an exact descriptive sign-flip tally.
    # Signs are hypothetical. Fixed development jobs are not fresh random samples.
    assert len(deltas)==20 and all(-8<=d<=8 for d in deltas)
    observed=sum(deltas)
    histogram={0:1}
    for delta in deltas:
        both=Counter()
        for val,n in histogram.items():
            both[val+delta]+=n
            both[val-delta]+=n
        histogram=both
    assert sum(histogram.values())==2**20
    return dict(without_one_min=observed-max(deltas),without_one_max=observed-min(deltas),
           signs_as_extreme=sum(n for val,n in histogram.items() if abs(val)>=abs(observed)),
           signs_total=2**20)


def report(root,truth_path,arms):
    assert digest(truth_path.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    ids=[k for _,_,k in order()]
    after=ids[320:]
    truth=read(truth_path)
    assert len(set(ids))==480 and set(after)==set(truth)
    sources={}
    def ref(s):
        p=root/s
        sources[s]=digest(p.read_bytes())
        return p
    def audit(s):
        with ZipFile(ref(s)) as z:
            assert digest(z.read('events.jsonl'))+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
            assert z.read('status').strip()==b'0' and z.read('health').strip()==b'ok'
            return json.loads(z.read('audit.json'))
    methods={}
    decisions={}
    feedback=None
    def add(name,answers,method,**costs):
        assert name not in methods
        if set(answers)==set(after):
            # Score validates the complete index and consumes only the final eight rounds.
            predictions={k:'00' for k in ids[:320]}|answers
        else:
            assert set(answers)==set(ids)
            predictions=answers
        d=score(truth,{name:predictions})['arms'][name]
        assert d['n']==160
        decisions[name]=predictions
        counts={k:d[k] for k in ['first','second','joint']}
        record=dict(later=counts,jobs=d['jobs'],measurement=method,cost=costs,answers=[predictions[k] for k in after])
        if set(answers)==set(ids) and method in ('online','online-with-replay','text-only','secondary-replay','secondary-live'):
            earned=sum(answers[k]==y for k,y in zip(ids[:320],feedback,strict=True))
            record.update(before=earned,all_correct=earned+d['joint'])
        for key,value in costs.items():
            if isinstance(value,(int,float)):assert isfinite(value) and value>=0,key
        methods[name]=record

    for arm in ['plain','cache','retrieve']:
        ref('receipts/queues/'+arm+'.zip')
        data,m,f=read_arm(root/'receipts/queues',arm)
        if feedback is None:feedback=f
        assert f==feedback
        time=m['time']
        def stream():
            return dict(earlier_ms=time['feedback']['total_ms']['total'],
                later_ms=time['final']['total_ms']['total'],
                median_later_ms=time['final']['total_ms']['median'],
                p95_later_ms=time['final']['total_ms']['p95'],
                worker_ms=m['stream']['elapsed'],restore_and_check_ms=m['stream']['recovery'],
                tracked_gpu=m['stream']['peak_device'],snapshots=time['final']['observed_host']['max'],
                peak_snapshots=m['stream']['max_snapshot_bytes'],peak_rss=m['stream']['sampled_rss'],
                warm_restore_ms=time['final']['restore_ms']['median'],setup_ms=m['stream']['boot_ms'],
                feedback_storage_ms=m['stream']['feedback_ms'],root_ms=m['stream']['thread_ms'],
                observed_bytes=m['stream']['observation_bytes'],repeat_ms=m['stream']['repeats_ms'])
        add(arm,data['base'],'online',**stream())
        c=methods[arm]
        assert (c['before'],c['later']['joint'])==tuple(m['phases']['base'][k]['joint'] for k in ['feedback','final'])
        if arm=='plain':catalog={k:v['bytes']for k,v in m['stream']['catalog'].items()}
        if arm=='cache':cache=data
        if 'readers' in arms:
            for k in sorted(catalog):
                label=arm+'_reader_'+k
                add(label,data[k],'secondary-live' if arm=='plain' else 'secondary-replay',
                    parent=arm,reader_total_bytes=catalog[k])
                assert methods[label]['later']['joint']==m['phases'][k]['final']['joint']
                assert methods[label]['before']==m['phases'][k]['feedback']['joint']
        if 'files' in arms:
            with ZipFile(root/'receipts/queues'/(arm+'.zip')) as z:
                decisions_from_teacher=json.loads(z.read('replay/predictions.json'))
                stored=json.loads(z.read('replay/grade.json'))
                audit_row=json.loads(z.read('replay/report.json'))
            assert audit_row['initial_row']==audit_row['restored_row']
            assert set(stored['outcomes'])==set(decisions_from_teacher)
            for k,series in decisions_from_teacher.items():
                if k=='base':
                    assert all(series[i]==data['base'][i] for i in after)
                    continue
                x=stored['outcomes'][k]
                label=arm+'_row_'+k
                filename={} if k=='unrounded'else dict(catalog_bytes=x['bytes'],
                    host_measurement_ns=x['host_wall_ns']['sum'],
                    host_phase_ns={a:c['sum'] for a,c in x['components_ns'].items()})
                add(label,{i:series[i]for i in after},'compiled-replay',parent=arm,
                    all_formats_ns=stored['host_ns'],**filename)
                assert methods[label]['later']=={t:x[t] for t in ('first','second','joint')}
    if 'text' in arms:
        for group in ['text','neutral']:
            src='receipts/text/'+group
            ns=read(ref(src+'-ns.json'))
            scores=read(ref(src+'-scores.json'))['arms']
            for k,series in read(ref(src+'-predictions.json')).items():
                label=group+'_'+k
                add(label,series,'text-only',all_methods_first_ns=sum(ns[i] for i in ids[:320]),
                    all_methods_later_ns=sum(ns[i]for i in after))
                assert methods[label]['later']['joint']==scores[k]['joint']
    timing=read(ref('receipts/ordinary/timing.json'))
    ordinary=read(ref('receipts/ordinary/ledger.json'))
    rules=read(ref('receipts/ordinary/predictions.json'))['rule']
    add('application',rules,'outside-author',prepare_ms=timing['elapsed_seconds']*1e3,
        source_bytes=timing['source_bytes'],load_ms=ordinary['code_load_ns']/1e6,
        later_ms=ordinary['final_ns']/1e6,median_later_ms=ordinary['final_median_ns']/1e6,
        p95_later_ms=ordinary['final_p95_ns']/1e6,peak_rss=ordinary['peak_rss_native'])
    direct=audit('resident/direct-history.zip')
    assert direct['matched']['predicted']==500 and direct['attempts']==500
    def from_trace(direct,method,key,cache):
        add(method,cache[key],'online',earlier_ms=sum(direct['all_in_per_job_ms'].values()),
            extra_teaching_ms=sum(direct['adaptation_subset_ms'].values()),
            later_ms=direct['request']['ms'],median_later_ms=direct['request']['median'],
            p95_later_ms=direct['request']['p95'],worker_ms=direct['elapsed'],
            snapshots=direct['after_learning']['bufferBytes'],peak_snapshots=direct['peaks']['bufferBytes'],
            tracked_gpu=direct['peak_device'],peak_rss=direct['rss'],restore_and_check_ms=direct['removal_ms'],
            portable_bytes=direct['storage']['bytes']+(0 if key=='base' else direct['corrector_bytes']),
            created_all_paths=direct['storage']['bytes']+direct['corrector_bytes'],
            feedback_storage_ms=direct['feedback']['ms'],observed_bytes=direct['original_samples_bytes'],
            rehydrate_one_ms=direct['cold']['ms'],warm_restore_ms=direct['warm_load']['median'],
            setup_ms=direct['setup'],root_ms=direct['thread_ms'],repeat_ms=direct['repeat_ms'])
        assert methods[method]['later']==direct['scores']['cache' if key=='base' else key]
    for key,method in [('base','direct'),('small','corrected')]:
        from_trace(direct,method,key,cache)
    if 'pool' in arms:
        pooled=read(ref('pool/votes.json'))
        ctl=read(ref('pool/verify.json'))
        scores=read(ref('pool/grade.json'))
        runtime=read(ref('pool/cost.json'))
        assert pooled['private']==cache['small']
        assert scores['prediction_hash']==digest(packed(pooled))
        # The separate removal check pinned the private full score trace including raw margins.
        assert ctl['prediction_hash']=='ed5962132d58dd3986b7823ee4c23c869dcff7a8a286062a8f525e6ecb2d58b8'
        assert len(runtime['ns'])==480
        for k in ['confidence','common','joint']:
            name='pooled_'+k
            add(name,pooled[k],'online-with-replay',parent='corrected',
                replay_combined_all_readers_ms=sum(runtime['ns'])/1e6,
                replay_combined_later_ms=sum(runtime['ns'][320:])/1e6,
                replay_scratch=runtime['named_scratch_bytes'],replay_vector_bytes=runtime['parsed_reader_vector_bytes'],
                removal_check_ms=ctl['ns']/1e6)
            d=methods[name]
            assert d['before']==scores['scores'][k]['learning'] and d['later']['joint']==scores['scores'][k]['later']
    if 'selective' in arms:
        path='surprise/selective-full.zip'
        m=audit(path)
        with ZipFile(root/path) as z:
            seq=list(map(json.loads,z.read('events.jsonl').splitlines()))
        assert m['attempts']==500 and m['history']==direct['history'] and m['late']==160
        votes=[x for x in seq if x['event']=='predicted' and not x['repeat']]
        assert all(x['i']==i for i,x in enumerate(votes))
        for k,out,name in [('base','base','selective'),('small','prediction','selective_corrected')]:
            answers={i:x['proposed']['small'][out] for i,x in zip(ids,votes,strict=True)}
            from_trace(m,name,k,{k:answers})
            assert methods[name]['before']==m['feedback_exact' if k=='base' else 'adjusted_feedback_exact']
    large=audit('giant/larger-160.zip')
    for arm in ('plain','examples'):
        cost=large['cost']
        time=cost['arms'][arm]['wall']
        add('larger_'+arm,large['replies'][arm],'shared-larger',later_ms=time['total']/1e6,
            median_later_ms=time['median']/1e6,p95_later_ms=time['p95']/1e6,
            combined_worker_ms=cost['duration_ns']/1e6,combined_tracked_gpu=cost['device_peak'],
            combined_process_rss=cost['server_peak_rss'])
    mixed=read(ref('consult/sweep.json'))
    assert mixed['first_best']==1.5
    c=read(ref('consult/fallback-cost.json'))
    add('hindsight',mixed['later_guesses'],'tried-ten',
        rule_prepare_ms=timing['elapsed_seconds']*1000,code_later_ms=c['total_ns']/1e6)
    assert len(set(arms))==len(arms)
    for arm in arms:
        if arm in ('pool','selective','readers','files','text'):continue
        if arm in ('plain-fits','cache-fits'):
            mode=arm.split('-')[0]
            evidence=read(ref('down/summary-'+mode+'.json'))
            counts=evidence[mode]
            a=audit('down/trace-'+mode+'.zip')
            assert a==counts['physical']
            all_replies=read(ref('down/replay-'+mode+'-one.json'))
            assert set(all_replies)==set(counts['scores'])
            for kind,w in counts['scores'].items():
                replay=all_replies[kind]
                assert replay['pin']==counts['manifest']
                pred={case:row['answer'] for case,row in replay['answers'].items()}
                name=mode+'_'+kind
                add(name,pred,'trained-projection-on-trace',parent=mode,adapter_bytes_per_job=w['bytes_per_job'],
                    approval_bytes_six_fits=counts['allow_bytes'],fit_ns=w['train_total_ns'],
                    peak_train_ns=w['peak_train_ns'],host_replay_ns=w['host_replay_ns'],
                    measurement_ms=a['elapsed_ms'],measurement_later_ms=a['later_ms'],
                    measurement_feedback_ms=a['feedback_ms'],measurement_early_service_ms=a['first_16_ms'],
                    measurement_tokens=a['observed_tokens'],measurement_extra_branches_ms=a['instrumented_other_branch_ms'],
                    measurement_bytes=a['observed_bytes'],tracked_gpu=a['tracked_gpu'],peak_rss=a['rss'],
                    restore_and_check_ms=a['recovery_ms'])
                assert methods[name]['later']=={k:w[k] for k in ('first','second','joint')}
            continue
        assert arm in ('own','short','note')
        q=audit('notes/'+arm+'-full.zip')
        assert q['requests']==160 and q['repeat']==20
        c={}
        if arm=='note':
            pen=audit('notes/writer-full.zip')
            c=dict(note_writing_ms=pen['total_ms'],separate_teacher_worker_ms=pen['elapsed_ms'],
                   note_bytes=pen['stored_bytes'])
        add(arm,q['answers'],'known-feedback',later_ms=q['requests_ms']['total'],
            median_later_ms=q['requests_ms']['median'],p95_later_ms=q['requests_ms']['p95'],
            first_per_job_ms=q['cold_ms']['median'],median_after_first_ms=q['warm_ms']['median'],
            build_included_ms=q['activation_ms']['total'],worker_ms=q['total_ms'],
            prefix_tokens=q['cold_input'],snapshots=q['last_snapshot']['bufferBytes'],
            tracked_gpu=q['device_peak'],peak_rss=q['sampled_rss'],restore_and_check_ms=q['recovery_ms'],**c)
        assert q['quality']['joint']==methods[arm]['later']['joint']
    contrasts={}
    for u,v in combinations(sorted(decisions),2):
        r=compare(decisions[u],decisions[v],truth)
        assert r['gain']==methods[v]['later']['joint']-methods[u]['later']['joint']
        contrasts[u+' -> '+v]={k:r[k] for k in ('gained','lost','up','down','tied','either','both_wrong','job_net')}
        contrasts[u+' -> '+v].update(sensitivity(list(r['job_net'].values())))
    assert all(len(m['answers'])==160 for m in methods.values())
    return dict(inputs=sources,truth=digest(truth_path.read_bytes()),order=after,methods=methods,contrasts=contrasts)


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    result=report(ROOT,Path(sys.argv[1]),sys.argv[3:])
    with Path(sys.argv[2]).open('xb') as out:out.write(packed(result))
    for k,d in result['methods'].items():
        c=d['cost']
        print(k,d.get('before','--'),d['later']['joint'],d.get('all_correct','--'),
              round(c['later_ms']/1000,4) if 'later_ms' in c else '--',c.get('snapshots','--'))
