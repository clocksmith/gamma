"""Create an accessible reference table without mixing offline and device timings."""
from pathlib import Path
from collections import Counter
import json,sys

RAW=('alone','together','set','plain','retrieve')
STYLES={'alone':'Separate histories','together':'Two answers in order','set':'One set answer','plain':'No prompt examples','retrieve':'Four retrieved examples'}
KINDS={'calibrated':'Confidence calibration','terminal':'Final state','states8':'Six states, int8',
       'states32':'Six states, FP32','change8':'State differences, int8','change32':'State differences, FP32',
       'nearest':'Individual lessons','lora1':'Output LoRA 1','lora2':'Output LoRA 2',
       'lora3':'Output LoRA 3','lora4':'Output LoRA 4'}


def load(src):
    return json.loads(src.read_bytes())


def desc(name):
    if name=='code':return 'Application code'
    if name in STYLES:return STYLES[name]
    if name.startswith('larger-'):return 'Qwen 35B, '+STYLES[name[7:]].lower()
    if name.startswith('code-if-unsure-'):return 'Code fallback, '+STYLES[name[15:]].lower()
    root,kind=name.split('-')
    return STYLES[root]+' · '+KINDS[kind]


def order():
    yield from RAW
    yield 'code'
    for p in ['larger-','code-if-unsure-']:
        yield from [p+s for s in RAW]
    for s in (RAW[3],RAW[0],RAW[2],RAW[4]):
        for k in KINDS:
            if k.startswith('lora')and ((s=='alone'and k[-1]in '34')or (s!='alone' and k[-1]=='2')):continue
            yield s+'-'+k


def render(source):
    report=load(source/'results.json')
    sheet=load(source/'predictions.json')
    fallback=load(source/'fallback.json')
    meta=sheet['ledger']
    later=report['later']
    names=list(order())
    assert len(set(names))==len(names)==len(later)==55 and set(names)==set(later)
    diff=later['alone']['differ']['total']
    rows=[]
    emit=rows.append
    emit('# Two independent projects on one piece of work\n')
    emit(f'**The projects required different answers on {diff} of the 160 later items.** A single answer copied to both projects could get at most {160-diff} complete requests right. An error on either side loses the pair. Each method had access to the same confirmations, except the deliberately unadapted controls.\n')
    emit('## Accuracy on the same requests\n')
    emit('“During” counts both answers before the user supplied feedback on each of 320 earlier requests. An em dash indicates that an arm had no such predictions. The project columns show individual answers out of 160. The final column counts job families with more, the same or fewer correct pairs than separate histories. No method selection on these scores is evidence on new tasks.\n')
    emit(f'| Method | During /320 | A | B | Same /{160-diff} | Different /{diff} | Exact /160 | Invalid | Jobs + / = / − |')
    emit('| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    for n in names:
        s=later[n]
        assert s['differ']['total']==diff
        e=report['early'][n]['exact'] if n in report['early'] else '—'
        group=' / '.join(map(str,s['against_separate']['all']['jobs']))
        emit(f"| {desc(n)} | {e} | {s['A']} | {s['B']} | {s['agree']['exact']} | {s['differ']['exact']} | {s['exact']} | {s['invalid']} | {group} |")
    emit('\n## Device work on Jupiter\n')
    emit('The worker includes model loading, both bank checks, 3,000 tokens of local conversation, 320 teaching and 160 later requests, repeats, recovery and cleanup. The no-history control has no approved role files to remove. The other histories test two removals. Median and p95 refer to individual later requests. Timing includes measurement, including recording internal vectors. Peak GPU allocations and CPU history buffers cover different objects on a unified-memory host. They are not additive measures of total RAM.\n')
    emit('| Source | All s | Through teaching s | Later s | Median s | p95 s | Checks and removal s | Longest confirmations for one family s | Lesson B | History after teaching B | Peak GPU B |')
    emit('| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    for n in RAW:
        v=meta[n]
        nums=[v['worker_ms'],v['setup_and_early_ms'],v['later_ms'],v['late']['median'],v['late']['p95'],v['checks_and_removal_ms'],v['longest_confirmation_sum']]
        emit(f"| {desc(n)} | "+' | '.join(f'{t/1000:.3f}'for t in nums)+f" | {v['approved_bytes']:,} | {v['host_after_feedback']:,} | {v['gpu_peak']:,} |")
    emit('\n## Restoring histories and removing a project\n')
    emit('Each request using separate histories restores two snapshots. The other histories restore one. The next two columns report the two selective removals with verification time shown separately. In each removal the test opens only the surviving project on an item already observed. It compares that project with the original independent run. The no-example source has no saved project history to remove.\n')
    emit('| Source | Restores | Median ms | p95 ms | Remove B in p01 | Remove A in p02 |')
    emit('| --- | ---: | ---: | ---: | --- | --- |')
    for n in RAW:
        v=meta[n]
        t=v['transfer']
        m=v['surviving']
        assert t['n']==(320 if n=='alone'else 160)
        assert [(r[0],r[1])for r in m]==([]if n=='plain'else [('p01',0),('p02',1)])
        text=[f"{ms/1000:.3f} s, {k} tokens reread, {check/1000:.3f} s check"for _,_,ms,k,check in m]
        cells=' | '.join(text or ['—','—'])
        emit(f"| {desc(n)} | {t['n']} | {t['median']:.3f} | {t['p95']:.3f} | {cells} |")
    emit('\n## Additional host work for each adjustment\n')
    emit('Each row requires the source model run above. It adds a separate host replay on the Mac. Fitting includes earlier file reads, answers and updates. Later use reopens the selected files on each request. Extra recheck time covers one-role application on the recorded observations. The process start and shared loading overhead, host RSS and all per-item records are available in [the ledger](predictions.json). These are separate clocks. Adding host measurements to GPU times does not establish integrated latency.\n')
    emit('“Single” requires a role-specific file on an observation that did not depend on the other project’s labels. A four-way decision file applies to a pair and cannot be separated. A readout on paired examples needs a new history after removing a project. Adaptation includes the original confirmation plus the learned file update. Training state counts the stored inputs needed to resume the current fitting method. It can be discarded when a file is final.\n')
    emit('| Source and adjustment | Train s | Use s | Recheck s | Max adaptation per family s | Files B | Largest B | Training state B | Single |')
    emit('| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |')
    for n in names[16:]:
        v=meta[n]
        vals=' | '.join(f"{v[x]/1000:.4f}"for x in ('extra_train_ms','extra_use_ms','extra_check_ms','update_peak_ms'))
        emit(f"| {desc(n)} | {vals} | {v['files']:,} | {v['largest']:,} | {v['retained_teaching_bytes']:,} | {'Yes' if v['isolated'] else 'No'} |")
    emit('\n## Larger reference on the same device\n')
    q=sheet['larger_cost']
    emit(f"The larger peer ran only the 160 later requests. One interleaved process handled all six prompts per item in {q['duration_ns']/1e9:.2f} seconds. Setup took {q['setup_ns']/1e9:.2f} s. The two checkpoint checks took {(q['check_before_ns']+q['check_after_ns'])/1e9:.2f} s. Peak observed allocation was {q['device_peak']:,} B. This peer did not process the teaching loop or undergo the same chat recovery. Prompt reuse between arms was possible. Each separate comparison uses both project calls.\n")
    emit('| Form | Calls | Total service s | Median service s | p95 s | Invalid |')
    emit('| --- | ---: | ---: | ---: | ---: | ---: |')
    for k,v in q['arms'].items():
        t=v['wall']
        emit(f"| {STYLES.get(k, 'Project '+k)} | {t['count']} | {t['total']/1e9:.3f} | {t['median']/1e9:.3f} | {t['p95']/1e9:.3f} | {v['malformed']} |")
    emit('\n## Ordinary code\n')
    c=meta['code']
    later_ms=sum(c['measured_ns']['per_item'][320:])/1e6
    emit(f"The program took {c['preparation_s']:.3f} s to write and test. It occupies {c['source_bytes']:,} source bytes. Running it on the later requests took {later_ms:.2f} ms of measured local Mac processor work. Import and validation took {c['measured_ns']['import_and_validation']/1e6:.2f} ms. No local-memory or compute claim covers the remote coding session. The 320 known teaching answers have no online score for this competitor.\n")
    emit('The fallback also requires all original model work. The CPU evaluation computes the code result for every later item. These times are separate from the device run. The final column checks only the combined code preparation and approval total. Code-assisted methods still need individual preparation measurements to establish the 60-second limit for each job.\n')
    emit('| Source | Delegated /320 | Selection ms | Over 1,200 s pooled |')
    emit('| --- | ---: | ---: | :---: |')
    for k,v in fallback['ledger'].items():
        emit(f"| {STYLES[v['raw']]} | {v['delegated']} | {v['selection_ns']/1e6:.3f} | {'Yes' if v['exceeds_pooled_confirmation_budget'] else 'No'} |")
    return '\n'.join(rows)+'\n'


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    text=render(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x')as f:f.write(text)
