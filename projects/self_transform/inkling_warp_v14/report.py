"""Recalculate tables from the public development receipts. CPU model and private data unnecessary."""
from collections import defaultdict
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
from statistics import mean, median
from struct import Struct

HERE = Path(__file__).resolve().parent
R = HERE/'receipts'
REFERENCE = 'db5164e8ccda3779561ba5ad76cc63f262c00b8a346c5c282b3c816ffe896a3b'
PROBES = '1d71fc86783e4a2802809948aee26ff880505c4f451467cbce625623786b307d'
SITES = [i for i in range(96) if i%4!=3]
LABELS = ['wave','q2','vera','real','rank1','columns','fixed','canonical']


def require(test, what):
    if not test:
        raise ValueError(what)


def read(label):
    return list(map(json.loads,(R/(label+'.jsonl')).read_text().splitlines()))


def select(data, event, **pairs):
    return [r for r in data if r['event']==event and all(r[k]==v for k,v in pairs.items())]


def single(*args,**kw):
    r, = select(*args,**kw)
    return r


def checksums():
    for lock in sorted(HERE.glob('*.sha256')):
        # These three manifest files describe the separate generated data and service directories.
        if lock.name in ('TASKS.sha256','SERVICE.sha256','BUILD.sha256'):
            continue
        for line in lock.read_text().splitlines():
            expected,name=line.split()
            require(sha256((HERE/name).read_bytes()).hexdigest()==expected, name)


def screen():
    data = list(map(json.loads,(HERE/'screen.jsonl').read_text().splitlines()))
    require(sha256((HERE/'screen.py').read_bytes()).hexdigest()==single(data,'code')['script'],'screen code')
    for row in select(data,'score'):
        require(isclose(row['objective'],row['ce']+row['drift']**2,rel_tol=1e-5),'screen objective')
    rejects = select(data,'reject')
    require(len(rejects)==2 and all(r['peak']>=2 and r['unchanged'] for r in rejects),'range check')
    records = select(data,'score') + rejects
    arms = defaultdict(lambda: defaultdict(list))
    for r in records:
        tag = r['arm'] + (str(r['bits']) if r['arm']=='wave_post' else '')
        arms[tag][r['site']].append(r)
    require(len(arms)==8 and len(records)==48,'screen count')
    print('## Synthetic test on L11\n')
    print('Mean classification loss plus squared retention drift. A refused fit receives no score. Lower is better.\n')
    print('| Method | Key | Router |\n|---|---:|---:|')
    for arm,groups in arms.items():
        cols = []
        for site in ('self_attn.k_proj.linear.weight','mlp.gate.weight'):
            group=groups[site]
            require(sorted(x['seed'] for x in group)==[10,11,12], 'synthetic seeds')
            vals=[r['objective'] for r in group if r['event']=='score']
            cols.append(f'{mean(vals):.4f}' if len(vals)==3 else f'{3-len(vals)} refused')
        print('|',arm,'|',*cols[:1],'|',cols[1],'|')


def switches():
    data = read('switches')
    base,final = single(data,'ready'),single(data,'integrity')
    require(base['original']==final['restored'] and base['bf16']==final['bf16'],'integrity')
    require(base['manifest_words']==24*(3072+1024*2+128)*2304==290193408 and
            base['live']==4*base['manifest_words'] and base['bundle']==15944,'size')
    require({(r['cause'],r['site'],r['mutated_bytes']) for r in select(data,'refusal')}==
            {('overflow',95,0),('nonfinite',95,0)},'refusals')
    order=['BC','','BA','']+['A','AB','ABC','BC','B','BA','BAC','D','DA','']*10
    history={'':base['original']}
    changes=select(data,'switch')
    last=''
    for i,(s,next_) in enumerate(zip(changes,order,strict=True)):
        require(s['index']==i and s['old']==last and s['new']==next_ and
                s['sha']==history.setdefault(next_,s['sha']) and s['verified_ms']>=s['ms']>0,'switch')
        last=next_
    require(history['AB']!=history['BA'] and len(history)==len(set(history.values())),'collapsed stack')
    for arm in select(data,'single'):
        require(arm['active']==history[arm['arm']] if arm['arm'] in history
                else arm['active']!=base['original'],'single')
    changes=changes[4:]
    peels=[s for s in changes if s['old']=='ABC' and s['new']=='BC']
    require(len(peels)==10 and all(s['n']==5 for s in peels) and len(changes)==100,'peels')
    require((final['total'],final['measured'],final['peels'])==(len(order),len(changes),len(peels)) and
            final['median_ms']==median(s['ms'] for s in changes) and
            final['worst_ms']==max(s['ms'] for s in changes) and
            final['worst_verified_ms']==max(s['verified_ms'] for s in changes),'timing summary')
    counts=single(data,'single',arm='A')['timings'][0]
    require((counts['eligible']+counts['skipped'])*2==base['manifest_words'],'grid')
    print('\n## Switching on 96 sites\n')
    print(f"The {base['manifest_words']:,} words use {base['live']//2:,} bytes at BF16 and {base['live']:,} "
          f"bytes in the active FP32 representation. Packet A skipped {counts['skipped']:,} pairs. "
          "The same 100 switches supply both sets of times. Full readback hashes the active FP32 buffer. "
          "The ten removals are a subset of those switches.\n")
    print('P90 uses the sample at rank ⌈0.90n⌉ with ranks starting at one. Times are milliseconds.\n')
    print('| Changes | Median | P90 | Max | With SHA median | With SHA P90 | With SHA max |\n'
          '|---|---:|---:|---:|---:|---:|---:|')
    def p90(values):
        ordered=sorted(values)
        return ordered[(9*len(ordered)-1)//10]
    for group,name in ((changes,'All 100'),(peels,'10 ABC to BC changes')):
        times=[f'{f(q[k] for q in group):.2f}' for k in ('ms','verified_ms') for f in (median,p90,max)]
        print('|',name,'|',' | '.join(times),'|')
    return base


def check_packet(path, arm, digest, inactive):
    """Check framing and the 96 stored gains without importing the model or the encoder."""
    data=path.read_bytes()
    modes={'wave':1,'real':2,'rank1':3,'q2':4,'vera':5}
    alignment={'canonical':1,'columns':2}.get(arm,0)
    require(len(data)==15944 and data[:8]==b'ST14'+bytes((1,modes.get(arm,1),alignment,0)) and
            sha256(data).hexdigest()==digest and sha256(data[:-32]).digest()==data[-32:],'binary packet')
    records=list(Struct('<qBIH').iter_unpack(data[8+14464:-32]))
    require(len(records)==96 and [i for i,r in enumerate(records) if not r[0]]==inactive,'inactive gains')
    require(all(abs(scale)<=8589934590 and 2<=shift<=13 and sigma>0 and stride==1
                for scale,shift,sigma,stride in records),'site fields')


def fits():
    data=read('fits')
    require(len(select(data,'selected'))==33,'family count')
    selected=defaultdict(list)
    for q in select(data,'selected'):
        scores=select(data,'epoch',family=q['family'],arm=q['arm'])
        require([x['epoch'] for x in scores]==[6,12,18] and
                min(x['error'] for x in scores)==q['mean'] and len(q['errors'])==24 and
                isclose(mean(q['errors']),q['mean']),'selection')
        selected[q['arm']].append(q)
    print('\n## Conditional responses to the teacher inputs\n')
    print('Squared error divided by teacher response energy, then averaged over sites. Zero update scores 1. '
          'Validation selected checkpoints, so these diagnostics are optimistic.\n')
    print('| Arm | Q | K | V | All | Per-site wins over wave |')
    print('|---|---:|---:|---:|---:|---:|')
    ids=LABELS+['structured','entries','gaussian']
    for arm in ids:
        v = sorted(selected[arm],key=lambda r:r['family'])
        require([r['family'] for r in v]==[0,1,2],'families')
        errors = [q['mean'] for q in v]
        count = sum(a<b for q in v for a,b in zip(q['errors'],
                    single(data,'selected',arm='wave',family=q['family'])['errors'],strict=True))
        print('|',arm,'|',' | '.join(f'{x:.6f}' for x in errors+[mean(errors)]),'|',count if arm!='wave' else '—','|')
    packets=select(data,'packet')
    require(len(packets)==8 and {q['arm'] for q in packets}==set(LABELS) and
            all(q['size']==15944 and not q['zero_gain'] for q in packets),'packet count')
    for q in packets:
        check_packet(HERE/'packets'/(q['arm']+'.bin'),q['arm'],q['digest'],list(range(3,96,4)))
    return {q['arm']:q['digest'] for q in packets}


def checked_decode(row):
    data=json.loads((R/(row['arm']+'.score.json')).read_text())
    require(row['sha']==data['sha256']['predictions'],'prediction hash')
    refs={line.split()[1]:line.split()[0] for line in (HERE/'TASKS.sha256').read_text().splitlines()}
    for key in ('prompts','keys'):
        require(data['sha256'][key]==refs['dev-'+key+'.json'],'input hash')
    for file in ('score.py','translate.py','semantics.py'):
        path=(HERE if file=='score.py' else HERE.parent/'inkling_warp_v12/languages')/file
        require(sha256(path.read_bytes()).hexdigest()==data['sha256'][file],file)
    items=data['items']
    require(data['grid_size']==324 and row['count']==len(items)==16,'coverage')
    for item in items.values():
        for form in ('native','alternate'):
            require(item['pass_'+form]==(item[form+'_grid']==324 and item[form+'_grammar']
                                          and item['ended']), 'grading')
    for k,v in data['totals'].items():
        require(v==(len(items) if k=='cases' else sum(q[k] for q in items.values())),k)
    require(row['tokens']==data['totals']['tokens'],'emission count')
    return data


def projection(row):
    """Cosine to the teacher over all response entries, one direction per site.

    Stored statistics come from FP32 reductions. Reconstruct inner products
    before averaging, since the target size differs between sites.
    """
    result = []
    for site, err in zip(row['sites'], row['errors'], strict=True):
        power = site['target_power_ratio']
        require(power > 0, 'zero response')
        cosine = (1 + power - err) / (2 * power**0.5)
        require(abs(cosine) <= 1.00001 and cosine**2 >= 1-err-1e-5, 'projection')
        result.append(cosine)
    return result


def generation(switch,packets):
    files=[read(n) for n in ('reference','contest','coverage')]
    ref,contest,coverage=files
    for events in files:
        opened=single(events,'open')
        require(opened['model']==REFERENCE and opened['logits']==PROBES,'open')
        require(any(q['model']==REFERENCE for q in select(events,'restored')) and
                all(q['sha']==PROBES for q in select(events,'restored')), 'close')
    captures=select(ref,'target')
    require(len(captures)==144 and {(q['split'],q['site']) for q in captures}==
            {(split,i) for split in ['train','validation'] for i in SITES},'capture')
    for q in captures:
        require(q['rows']==(96 if q['split']=='train' else 24)*(3 if 6<=q['site']//4<18 else 1)
                and q['energy']>0, 'teacher paths')
    require(single(contest,'panel')['kernel']==switch['library'],'kernel')
    require([q['arm'] for q in select(contest,'opening')]==LABELS,'order')
    require(single(coverage,'active',arm='zero')['sha']==PROBES,'zero')
    recovered=select(coverage,'recovered_teacher')
    require(len(recovered)==4 and all(q['sha']==single(ref,'active',arm='teacher')['sha']
                                     for q in recovered),'teacher restoration')
    require(single(coverage,'mask',arm='qkv')['active_bytes']+
            single(coverage,'mask',arm='rest')['active_bytes']==single(ref,'teacher')['size'],'mask coverage')
    for arm, parts in {'qkv': (72,0,False), 'rest': (0,72,True),
                       'attention': (72,72,False), 'zero': (0,0,False)}.items():
        mask=single(coverage,'mask',arm=arm)
        require((mask['qkv'],mask['other_attention'],mask['experts_and_head'])==parts,'mask components')
    print('\n## Full generation on the development prompts\n')
    print('Every native success terminated in 96 tokens or fewer and passed all 324 input pairs. '
          'The translator is tried only when the native parser rejects the answer. '
          'Changed counts compare text hashes against base. The unedited model is the reference for factual checks. '
          'Four examples changed only the task context. Elapsed times include prefill and decoding.\n')
    print('| Method | Native /16 | With translator /16 | Changed /16 | Kept /15 | Tokens | Seconds |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    controls=checked_decode(single(ref,'decode',arm='base'))['items']
    for data in files:
        for row in select(data,'decode'):
            arm=row['arm']
            score=checked_decode(row)
            require(score['items'].keys()==controls.keys() and
                    all(v['sha_prompt']==controls[k]['sha_prompt'] for k,v in score['items'].items()),'prompt')
            changes=sum(v['sha_text']!=controls[k]['sha_text'] for k,v in score['items'].items())
            kept='15' if arm=='base' else '—'
            if arm not in ('base','shots'):
                active=single(data,'active',arm=arm)
                kept=active['kept']
                require(kept+len(active['lost'])==15,'facts')
            totals=score['totals']
            print(f"| {arm} | {totals['pass_native']} | {totals['pass_alternate']} | {changes} | "
                  f"{kept} | {row['tokens']} | {row['seconds']:.1f} |")
    require(checked_decode(single(ref,'decode',arm='shots'))['totals']['pass_native']==16,'reserve gate')
    whole = checked_decode(single(ref,'decode',arm='teacher'))['items']
    rest = checked_decode(single(coverage,'decode',arm='rest'))['items']
    changed = sorted(k for k,row in whole.items() if row['sha_text']!=rest[k]['sha_text'])
    for key in ('pass_native', 'pass_alternate'):
        require(all(v[key]==rest[k][key] for k,v in whole.items()),'teacher and complement outcomes')
    print(f'\nRemoving all 72 Q/K/V updates changed {len(changed)} of 16 texts '
          f'({", ".join(changed)}). Every pass and failure was preserved. '
          'All attention updates together exclude both the expert and vocabulary updates. '
          'This comparison cannot separate those last two contributions.')
    print('\n## Effects of reloading the packets\n')
    print('Error is measured after installation on the same validation inputs. The top-four column is the '
          'mean fraction of the response change in the first four singular directions on 64 common probe rows. '
          'This does not give the full rank of the weight change. Times exclude separate hash checks. '
          'VeRA regenerates its bases and removes the hook on exit.\n')
    print('| Arm | Error | Top four | Install ms | Undo ms | Active factual logit RMS change |')
    print('|---|---:|---:|---:|---:|---:|')
    for arm in LABELS:
        opened=single(contest,'opening',arm=arm)
        end=single(contest,'closed',arm=arm)
        require(opened['packet']==packets[arm] and opened['bytes']==15944 and
                opened['initial']==end['original']==switch['original'],'link')
        single(contest,'restored',arm=arm)
        active=single(contest,'active',arm=arm)
        r=single(contest,'response',arm=arm)
        require([q['site'] for q in r['sites']]==SITES and len(r['errors'])==72 and
                isclose(mean(r['errors']),r['mean']),'response')
        top=mean(q['top4'] for q in r['sites'])
        print(f"| {arm} | {r['mean']:.6f} | {top:.2%} | {active['install']['ms']:.1f} | "
              f"{end['undo']['ms']:.1f} | {active['rms']:.4f} |")
    raw=single(contest,'response',arm='wave')['sites']
    print('\nThe raw wave has the following results by projection.\n')
    for f,label in enumerate(['queries','keys','values']):
        per=raw[f::3]
        bounds={q['rank_upper'] for q in per}
        print(f"* {label.capitalize()} have {len({q['probe'] for q in per})} distinct probe hashes "
              f"and a rank ceiling of {max(bounds):,} from zero factors.")
    print('\nThe validation probe panel occupied '
          f"{single(contest,'panel')['diagnostic_bytes']:,} bytes. VeRA used "
          f"{single(contest,'active',arm='vera')['install']['extra']:,} bytes for expanded bases and coefficients. "
          f"The peak resident size over the sequential run was "
          f"{max(q['process_high_water_kib'] for q in select(contest,'closed')):,} KiB. "
          "This last figure includes the model and diagnostics. It cannot isolate individual arms.")
    print('\n## How much could rescaling one response recover?\n')
    print('This is a post hoc calculation on four validation requests. For each of 72 matrices, '
          'flatten the installed response change R and teacher change T. The log gives '
          'p = ‖R‖²/‖T‖² and e = ‖R−T‖²/‖T‖². The cosine is (1+p−e)/(2√p). '
          'The best possible error reduction among real multiples of R is the squared cosine. '
          'This grants access to the target at every site. It holds response directions fixed, '
          'ignores rounding in a hypothetical multiplier and makes no prediction about generation. '
          'Entries are reconstructed from FP32 summaries and averaged equally across matrices.\n')
    print('| Arm | Mean cosine | Fitted reduction | Best rescaling | Additional points |')
    print('|---|---:|---:|---:|---:|')
    for arm in LABELS:
        row=single(contest,'response',arm=arm)
        direction=projection(row)
        best=mean(c*c for c in direction)
        fitted=1-row['mean']
        print(f'| {arm} | {mean(direction):.4f} | {fitted:.2%} | {best:.2%} | {100*(best-fitted):.3f} |')


def repeats():
    data=read('stability')
    single(data,'complete')
    require(single(data,'kernel')['sha']==single(read('switches'),'ready')['library'],'stability kernel')
    print('\n## Local repeatability\n')
    print('The same four validation cases select the checkpoint for each fit. '
          'Only initialization and minibatch order vary. Smaller errors are better.\n')
    print('| Method | 1407 | 1408 | 1409 | 1410 | 1411 | Mean | Wins over wave |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    check_count=0
    deviations={}
    for method in ('wave','real','structured','entries','gaussian','vera'):
        values=[]
        for seed in range(1407,1412):
            rows=select(data,'repeat',seed=seed,arm=method)
            require(sorted(q['family'] for q in rows)==[0,1,2] and
                    all(len(q['errors'])==24 and isclose(q['average'],mean(q['errors'])) for q in rows),'repeat')
            check_count+=sum(q['c_checked'] for q in rows)
            values.append(mean(q['average'] for q in rows))
            if seed==1407 and method in ('wave','real','vera'):
                orig=single(read('contest'),'response',arm=method)['errors']
                pairs={q['family']:q['errors'] for q in rows}
                gap=max(abs(value-pairs[i%3][i//3]) for i,value in enumerate(orig))
                require(gap<2.e-7 if method=='vera' else gap==0,'local and installed comparison')
                deviations[method]=gap
        if method=='wave':
            anchor=values
        wins=sum(a<b for a,b in zip(values,anchor,strict=True))
        print('|',method,'|',' | '.join(f'{x:.6f}' for x in values+[mean(values)]),'|',wins if method!='wave' else '—','|')
    require(check_count==6,'C parity')
    print('\nAt seed 1407 the errors from the two rounded lifts agreed with their installed '
          'versions at all 72 sites. For VeRA the local run uses the contribution directly. The installed '
          'run adds it to the original output before subtracting that output. The largest observed error '
          f"difference was {deviations['vera']:.3g}.\n")
    print('\nMean validation energy in the leading four singular directions of the teacher response at each site.\n')
    for f,label in enumerate(['Queries','Keys','Values']):
        spectrum=single(data,'target_rank',family=f)['top4']
        require(len(spectrum)==24 and all(0<=x<=1.000001 for x in spectrum),'spectrum')
        print(f'* {label} average {mean(spectrum):.2%}.')


def calls():
    data=read('vocabulary')
    sites=single(data,'sites')
    require(sites['indices']==[29,53,62,94,59] and sites['backup_bytes']==38928384 and
            single(data,'complete')['original']==sites['sha'],'call rollback')
    require(single(data,'restored',arm='vocabulary')['model']==REFERENCE and
            all(r['sha']==PROBES for r in select(data,'restored')),'call model')
    scores=json.loads((R/'calls.json').read_text())
    old=scores['archive']
    require(old==json.loads((R/'st13c-regrade.json').read_text())['archive'],'call origin')
    passed={a:set(q['passed']) for a,q in old['arms'].items()}
    a,b=passed['lora_r4_2b'],passed['lora_r32_fp32']
    require((old['both'],old['only4'],old['only32'],old['neither'],old['oracle'])==
            (len(a&b),len(a-b),len(b-a),128-len(a|b),len(set.union(*passed.values()))),'paired archive')
    print('\n## Earlier four-task development run\n')
    print(f"On 128 requests the two ranks both succeeded on {len(a&b)}. Rank 4 alone succeeded on "
          f"{len(a-b)} and rank 32 alone on {len(b-a)}. Both missed {128-len(a|b)}. The union of the "
          f"five archived sets of correct answers has {old['oracle']} elements. "
          "This counts complete outputs and never combines fragments of different answers.\n")
    print('\n## Vocabulary intervention on the original 32 development calls\n')
    print(f"The {old['names']} intents and {old['slots']} slots come from fitting answers. "
          f"The slot list covers every needed name on {old['slot_coverage']} of the 32 requests. "
          'Original repeats the same prompt in new batches. '
          'Values must be in order. Suffix counts require the exact sequence of argument names and values. '
          'Whole calls include the intent as well. Ended counts outputs that emitted the stop token. '
          'The original call grader checks the stripped string.\n')
    print('| Model | List | Valid intent | Right intent | Values | Suffix | Whole | Ended |')
    print('|---|---|---:|---:|---:|---:|---:|---:|')
    require(set(scores['replay'])=={'base','lora_r4_2b','lora_r32_fp32'} and len(select(data,'result'))==12,'arms')
    for arm,views in scores['replay'].items():
        require(single(data,'active',arm=arm)['sha']==old['arms'][arm]['model_effect'],'active intervention')
        single(data,'restored',arm=arm)
        original=set(views['original']['rows']['exact'])
        for label in ('original','intents','slots','both'):
            q=views[label]
            result=single(data,'result',arm=arm,condition=label)
            batches=select(data,'batch',arm=arm,condition=label)
            require(result['sha']==q['digest'] and result['count']==32 and
                    [t['start'] for t in batches]==[0,8,16,24] and
                    [t['nodes'] for t in batches]==single(data,'prompts',condition=label)['nodes'],'call predictions')
            r=q['rows']
            require(all(len(set(r[k]))==len(r[k])==v and set(r[k])<=set(range(32))
                        for k,v in q['counts'].items()) and
                    set(r['exact'])==set(r['intent'])&set(r['suffix']) and
                    sorted(set(r['exact'])-original)==q['gained'] and
                    sorted(original-set(r['exact']))==q['lost'],'call counts')
            print('|',arm,'|',label,'|',' | '.join(str(len(r[f])) for f in ('valid','intent','values','suffix','exact')),'|',q['ended'],'|')
    print('\nNumber of original-prompt token streams differing from the archived generation.\n')
    for arm,views in scores['replay'].items():
        print(f"* {arm} had {len(views['original']['changed_tokens_cases'])} changed streams.")
    sets={arm:set(q['both']['rows']['exact']) for arm,q in scores['replay'].items()}
    either=set().union(*(q['rows']['exact'] for c in scores['replay'].values() for q in c.values()))
    print('\nPaired outcomes with both lists on the same requests.\n')
    print('| Adapter | Both | Base only | Adapter only | Neither |\n|---|---:|---:|---:|---:|')
    for arm in ('lora_r4_2b','lora_r32_fp32'):
        a,b=sets['base'],sets[arm]
        print(f'| {arm} | {len(a&b)} | {len(a-b)} | {len(b-a)} | {32-len(a|b)} |')
    print(f'\nOf 32 requests, {32-len(either)} failed under all 12 combinations of model and vocabulary.')
    print('\nRank-32 factual losses by site. Only means that one update was present. '
          'Omit means that only that update was removed.\n')
    print('| Site | Only | Omit |\n|---|---|---|')
    for j,title in enumerate(['L7 key','L13 key','L15 value','L23 value','L14 router']):
        states=[]
        for mode in ('only','omit'):
            q=single(data,'attribution',site=j,mode=mode)
            require(q['active']==[k for k in range(5) if (k==j)==(mode=='only')],'subset')
            states.append(', '.join(q['lost']) or 'none')
        print('|',title,'|',' | '.join(states),'|')


def direct(packets):
    data=read('direct')
    enrolled=['wave','q2','real','rank1','vera']
    require(single(data,'complete')['arms']==enrolled,'direct arms')
    root=single(read('switches'),'ready')['original']
    require(single(data,'kernel')['sha']==single(read('switches'),'ready')['library'],'direct binary')
    print('\n## Direct task updates across 96 sites\n')
    print('The two validation losses correspond to the first and second passes over training. '
          'The minimum selects the packet. No factual answer was used for selection.\n')
    print('| Arm | Loss 8 | Loss 16 | Selected | Nonzero gains | Native /16 | With translator /16 | Kept /15 |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    baseline=checked_decode(single(read('reference'),'decode',arm='base'))['items']
    translated={k for k,b in baseline.items() if b['pass_alternate']}
    outcomes={}
    for arm in enrolled:
        require(single(data,'start',arm=arm)['parent']==packets[arm],'transfer initialization')
        updates=select(data,'update',arm=arm)
        require([r['step'] for r in updates]==list(range(1,17)) and
                all(r['original']==root and r['gradient']>0 for r in updates),'updates')
        vals=select(data,'validation',arm=arm)
        pick=single(data,'selected',arm=arm)
        require([v['step'] for v in vals]==[8,16] and
                (pick['loss'],pick['step'],pick['packet'])==min((q['loss'],q['step'],q['packet']) for q in vals),
                'validation selection')
        require(pick['bytes']==15944 and all(q['original']==root for q in vals),'direct evidence')
        file=HERE/'task_packets'/(arm+'.bin')
        check_packet(file,arm,pick['packet'],pick['zero_gain'])
        result=single(data,'decode',arm=arm)
        evaluation=checked_decode(dict(result,arm='direct_'+arm))
        score=evaluation['totals']
        items=outcomes[arm]=evaluation['items']
        require(items.keys()==baseline.keys() and
                all(v['sha_prompt']==baseline[k]['sha_prompt'] for k,v in items.items()),'direct inputs')
        active=single(data,'active',arm=arm)
        require(active['packet']==pick['packet'] and active['kept']+len(active['lost'])==15,'direct activation')
        require(single(data,'closed',arm=arm)['original']==root,'direct return')
        restored=single(data,'restored',arm=arm)
        require(restored['sha']==PROBES and restored['model']==REFERENCE,'direct closure')
        print(f"| {arm} | {vals[0]['loss']:.4f} | {vals[1]['loss']:.4f} | {pick['step']} | "
              f"{96-len(pick['zero_gain'])} | {score['pass_native']} | {score['pass_alternate']} | {active['kept']} |")
    a,b=outcomes['wave'],outcomes['real']
    different=sum(a[k]['sha_text']!=b[k]['sha_text'] for k in a)
    print(f'\nThe sine and clipped linear edits differed on {different} output texts. '
          f"Native success differed on {sum(a[k]['pass_native']!=b[k]['pass_native'] for k in a)} requests. "
          f"Success with translation differed on {sum(a[k]['pass_alternate']!=b[k]['pass_alternate'] for k in a)}.")
    print('\nPaired against the unedited model with the translator. Names refer to development IDs. '
          'New native solutions must also have defeated this outside control. '
          'Gained and lost count solutions with translation available on both sides.\n')
    print('| Arm | Native passes | New native passes | Gained | Lost |\n|---|---|---|---:|---:|')
    def names(items):
        return ', '.join(sorted(items)) or 'none'
    for arm,rows in outcomes.items():
        native={k for k,v in rows.items() if v['pass_native']}
        alternate={k for k,v in rows.items() if v['pass_alternate']}
        print(f'| {arm} | {names(native)} | {names(native-translated)} | '
              f'{len(alternate-translated)} | {len(translated-alternate)} |')
    teacher=checked_decode(single(read('reference'),'decode',arm='teacher'))['items']
    first={k for k,v in outcomes['rank1'].items() if v['pass_native']}
    second={k for k,v in teacher.items() if v['pass_native']}
    require(teacher.keys()==outcomes['rank1'].keys() and
            all(row['sha_prompt']==teacher[k]['sha_prompt'] for k,row in outcomes['rank1'].items()),
            'specialist prompt mismatch')
    print(f'\nThe rank-one edit and public specialist passed {len(first & second)} native requests '
          f'in common. Only rank one passed {names(first-second)} in this pair. '
          f'Only the specialist passed {names(second-first)}. '
          f'Their texts were identical on '
          f'{sum(q["sha_text"]==teacher[k]["sha_text"] for k,q in outcomes["rank1"].items())} requests.')
    print('\nDirect run costs on six CPU threads. Update times cover the 16 recorded training steps. '
          'Decode includes prefill. Install and removal exclude separate checks. None is a matched '
          'lifecycle measurement. All five methods shared one process.\n')
    print('| Arm | Training steps (s) | Install (ms) | Generation (s) | Remove (ms) |')
    print('|---|---:|---:|---:|---:|')
    for arm in enrolled:
        duration=sum(q['seconds'] for q in select(data,'update',arm=arm))
        install=single(data,'active',arm=arm)['install']
        undo=single(data,'closed',arm=arm)['undo']
        decode=single(data,'decode',arm=arm)
        print(f"| {arm} | {duration:.1f} | {install['ms']:.1f} | {decode['seconds']:.1f} | {undo['ms']:.1f} |")
    print(f"\nThe highest recorded resident size across training steps was "
          f"{max(q['peak_kib'] for q in select(data,'update')):,} KiB. During evaluation the VeRA arm used "
          f"{single(data,'active',arm='vera')['install']['extra']:,} extra bytes in expanded factors and gates.")


def replay():
    data=read('replay')
    resident=single(data,'open')
    require(resident['model']==REFERENCE and resident['logits']==PROBES,'replay base')
    require(single(data,'complete')['count']==2,'replay count')
    start=single(data,'start')
    inputs=single(data,'inputs')
    state=single(read('switches'),'ready')
    require(start['fp32']==state['original'] and start['bf16']==state['bf16'] and
            inputs['library']==state['library'],'fresh runtime')
    print('\n## Fresh process with saved packets\n')
    print('The same 16 development inputs were replayed without the teacher or training state. '
          'Compare complete prediction-file hashes and the hashes of generated token IDs in each batch. '
          'Include the active probe logits, base logits after removal and whole-model checks.\n')
    print('| Arm | Identical predictions | Identical token batches | Factual logits | Baseline restored |')
    print('|---|---|---:|---|---|')
    for arm in ('base','wave','rank1'):
        old=read('reference' if arm=='base' else 'direct')
        current=single(data,'decode',arm=arm)
        require(current['sha']==single(old,'decode',arm=arm)['sha'],'replay predictions')
        batches=select(data,'batch',arm=arm)
        original=select(old,'batch',arm=arm)
        require(sum(q['n'] for q in batches)==16 and
                all(v[k]==w[k] for v,w in zip(batches,original,strict=True)
                    for k in ('output_ids','first_logits','n','index','emitted')),'replay batch')
        if arm!='base':
            require(single(old,'selected',arm=arm)['packet']==inputs['packets'][arm],'replay packet')
            require(single(old,'active',arm=arm)['sha']==single(data,'active',arm=arm)['sha'],'replay logits')
            end=single(data,'closed',arm=arm)
            require(all(end[k]==start[k] for k in ('bf16','fp32')),'replay sites')
        restored=single(data,'restored',arm=arm)
        require(restored['model']==REFERENCE and restored['sha']==PROBES,'replay close')
        print(f"| {arm} | {current['count']} | {len(batches)} | exact | yes |")


def main():
    checksums()
    print('# ST14 | Tables reconstructed from receipts\n')
    print('Four examples reached 16/16 on development. A comparison that must beat prompting cannot qualify on this set. '
          'The [direct fits](#direct-task-updates-across-96-sites) show which edits learned complete answers. '
          'The [fresh process](#fresh-process-with-saved-packets) checked reproducibility.\n')
    screen()
    switch=switches()
    packets=fits()
    generation(switch,packets)
    repeats()
    calls()
    direct(packets)
    replay()


if __name__=='__main__':
    main()
