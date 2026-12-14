"""Present unpooled development outcomes. Never choose an initializer by validation."""
from pathlib import Path
import json,hashlib
from score_duel import decode,controls,ADAPTERS
from batches import GROUPS

def load(path):return decode(Path(path).read_text())
def cell(d):return ' / '.join(str(d[k]) for k in ('correct','ordered','complete_pairs'))
def present(report,receipts):
    assert report['scope']=='development_only' and report['blind_locked'] and not report['holdout_qualified']
    results=report['groups']
    tasks=['solo-S2','binding-S2','solo-S4','binding-S4','binding-S1']
    assert tuple(tasks)==GROUPS and set(results)==set(tasks)
    print('# Two rank-four adapters per development group\n')
    print('The two original panels failed enrollment. This separate retrospective comparison uses every individually eligible policy in each. Solo presents one subject. Binding asks about either of two subjects. S1 tests disagreement, S2 exactly two consequences and S4 effective amendment parity. All results are constrained YES/NO decisions.\n')
    print('## Fitting\n')
    print('Each setting received all 48 examples and 25 full-data updates. The initial loss uses the setting’s own initial factors. Fit requires loss below 0.35 and at least 22 of 24 correctly ordered pairs at the last update.\n')
    print('| Group | Rank four | Initial loss | Final loss | Items / 48 | Ordered / 24 | Pairs / 24 | Fit | Below 0.30 |')
    print('|---|---|---:|---:|---:|---:|---:|---|---|')
    mark=lambda x:'yes' if x else 'no'
    for g in tasks:
        for a in ADAPTERS:
            z=results[g]['fit'][a]['25']
            r=receipts[g]['arms'][a]
            assert all(z[x]==r[y] for x,y in [('ordered','ordered'),('correct','correct'),('complete_pairs','complete')])
            assert abs(z['bce']-r['fit_loss'])<1e-10
            print(f"| {g} | {a} | {r['init_loss']:.5f} | {z['bce']:.5f} | {z['correct']} | {z['ordered']} | {z['complete_pairs']} | {mark(results[g]['qualification'][a]['training_pass'])} | {mark(z['bce']<.30)} |")
    print('\n## Validation\n')
    print('Each cell gives correct items / strictly ordered pairs / pairs with both decisions correct, out of 32 / 16 / 16. Offsets use only the 48 fitting scores for that method and the known label balance. No checkpoint choice. An empty cell means a control was absent on that panel.\n')
    print('| Method | '+' | '.join(tasks)+' |')
    print('|---|'+'---:|'*len(tasks))
    for a in ('fp16','q16','q16_offset','icl4','icl8','ridge','contrast','facts','role_ridge','role_contrast','focused',*ADAPTERS,*(a+'_offset' for a in ADAPTERS)):
        values=[results[g]['validation'] for g in tasks]
        print('|',a,'|',' | '.join(cell(z[a]) if a in z else '' for z in values),'|')
    print('\nEach row below uses the raw endpoint. Ordered gain compares to Q16. Pair gain compares to the stronger unedited oracle cutoff. Item gain compares to the best of four examples, eight examples or Q16 with its fitting offset. Last two gains compare to the strongest untrained control for that metric, including lexical fits and extra questions when available. Positive gains can have different reference methods.\n')
    print('| Group | Setting | Ordered gain | Pair gain | Item gain | All pair gain | All item gain | Signal | Stronger |')
    print('|---|---|---:|---:|---:|---:|---:|---|---|')
    for g in tasks:
        for a in ADAPTERS:
            z=results[g]['qualification'][a]
            v=z['gains']
            gains=' | '.join(f'{v[x]:+d}' for x in ('ordered_vs_q16','complete_vs_base_ceiling','correct_vs_offset_icl','complete_vs_untrained','correct_vs_untrained'))
            print('|',g,'|',a,'|',gains,'|',mark(z['development_signal']),'|',mark(z['stronger_control']),'|')
    print('\n## Resources\n')
    print('One production-shape CPU process per group. The two methods share a cached prefix. Each arm stores 172,032 bytes of factors and 344,080 bytes of Adam state excluding the current gradients. The initialization column combines the shared prefix, one full gradient and the two SVDs, used to initialize the SVD arm. The parity check is timed separately. Each arm time includes its end-of-training rescore. RSS includes mapped weights. Validation times cover one pass in the recorded order.\n')
    print('| Group | Init s | Parity s | SVD fit s | Plain fit s | Q16 val s | SVD val s | Plain val s | All s | Cache MiB | Peak GiB |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for g in tasks:
        r=receipts[g]
        values=[r['shared_gradient_cache_and_svd_s'],r['first_check_s'],*(r['arms'][a]['fit_s'] for a in ADAPTERS),
                *(r['validation_s'][a] for a in ('q16',*ADAPTERS)),r['wall_s'],r['cache_bytes']/2**20,r['peak_kib']/2**20]
        print('|',g,'|',' | '.join(f'{x:.2f}' for x in values),'|')
    print('\nThe original and smaller batches differed by at most %.8g in fitting margin and changed %d initial decisions. All unedited validation margins replayed exactly. The independent verdict lists corrected and broken records for every method. No evidence of improvement on fresh tasks is available from these groups.'%(max(r['fold_diff'] for r in receipts.values()),sum(r['fold_changed'] for r in receipts.values())))
if __name__=='__main__':
    present(load('verdict.json'),{g:load(Path('runs')/(g+'.receipt.json')) for g in GROUPS})
