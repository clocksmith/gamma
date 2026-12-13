"""Make the full development report and a portable viewer of the actual paired decisions."""
import hashlib,json
from pathlib import Path
from recount import read,GROUPS,ALL,PRIMARY,AUX

LABELS={'solo-S2':'Exactly two','binding-S2':'Exactly two · binding','solo-S4':'Amendment parity',
        'binding-S4':'Amendment parity · binding','binding-S1':'Disagreement · binding',
        'svd_lora':'Recurrent SVD LoRA','plain_lora':'Recurrent standard LoRA',
        'fixed_one':'Fixed-output rank one','rank_four':'Output LoRA','lora':'Query LoRA',
        'walsh512':'WH01 · 512 B','coupling':'CS01 · 448 B','integer':'QR01 · 448 B',
        'q16':'Base','qbase':'Query grid base','icl4':'Four examples','icl8':'Eight examples',
        'facts':'Separate questions','focused':'Focused question','role_contrast':'Role contrast',
        'angles':'Real rotation','activation':'Activation equivalent',
        'walsh1024':'WH01 · 1,024 B','walsh2048':'WH01 · 2,048 B',
        'translation':'CS01 translation','placebo':'CS01 random mask',
        'int8_plain':'Standard LoRA · int8','int8_svd':'SVD LoRA · int8'}

def verdict(c):
    return 'win' if c['beats_fitted_set'] else ('weak reference' if c['leads'] else 'no')

def cell(x):return f"{x['correct']} / {x['ordered']} / {x['complete_pairs']}"

def report(data):
    print('# Do the integer programs beat trained LoRA on decisions?\n')
    print('Public development comparison on two retired panels. A group has 32 questions in 16 contrast pairs. The methods share the same 48 fitting examples per group. Only a strictly positive margin gives YES. No validation input or label is used to fit intercepts.\n')
    print('**A local win** needs strictly more correct items and more complete pairs at the unadjusted program endpoint. Every reference receives its raw and training-adjusted cutoff. The two reference maxima can come from different methods. A fitted comparison requires a rank-four reference that reached loss below 0.35 and ordered at least 22 of 24 training pairs. A lead over an entirely underfit rank-four set is marked weak. A tie fails.\n')
    print('WH01 uses both recurrent references. CS01 adds the two terminal references. QR01 has a different starting query grid and uses a LoRA fitted to that same query site. The final comparison gives all five adapters both cutoffs. This is a diagnostic across different training algorithms and starting representations. Neither comparison establishes generalization or a better deployment.\n')
    print('| Group | Program | Items / pairs | Applicable lead | Result | All five lead | Result | Newly broken |')
    print('|---|---|---:|---:|---|---:|---|---:|')
    for g in GROUPS:
        d=data[g]
        for a in PRIMARY:
            m=d['scores'][a]
            z=d['comparisons'][a]
            line=[LABELS[g],LABELS[a],f"{m['correct']} / {m['complete_pairs']}"]
            for k in ('applicable','all'):
                b=z[k]
                line.extend([f"{b['item_lead']:+d} / {b['pair_lead']:+d}",verdict(b)])
            print('|',' | '.join(line+[str(len(z['broken']))]),'|')
    print('\nNewly broken counts compare the 16 unrelated decision probes with the original Q16 base. For QR01 the comparison also includes its paired query grid and takes the union of newly broken cases.\n')
    print('## Decisions and complete contrasts\n')
    print('Cells give correct items / correctly ordered pairs / pairs with both decisions correct. Dashes mean the control does not apply to that panel. Adjusted means adding the single offset from the method’s own 48 fitting scores and the known balanced training prevalence.\n')
    print('| Method | '+' | '.join(LABELS[g] for g in GROUPS)+' |')
    print('|---|'+'---:|'*5)
    for method in ('q16','qbase','icl4','icl8','facts','role_contrast','focused',
                   *ALL,*PRIMARY,*AUX,'angles','activation'):
        for end in (('','_offset') if method in (*ALL,'q16','qbase') else ('',)):
            row=[LABELS[method]+(' adjusted' if end else '')]
            for g in GROUPS:
                m=data[g]['scores'].get(method+end)
                row.append(cell(m) if m else '—')
            print('| '+' | '.join(row)+' |')
    print('\n## Fit and retention\n')
    print('Cells give training loss, correctly ordered fitting pairs out of 24, and correct unrelated decisions out of 16. Offsets are disabled.\n')
    print('| Method | '+' | '.join(LABELS[g] for g in GROUPS)+' |')
    print('|---|'+'---:|'*5)
    for a in (*ALL,*PRIMARY):
        row=[LABELS[a]]
        for d in [data[g] for g in GROUPS]:
            ft=d['fit'][a]
            row.append(f"{ft['bce']:.3f} · {ft['ordered']} · {d['retention'][a]['correct']}")
        print('| '+' | '.join(row)+' |')
    print('\n## Limit on choosing a single primary endpoint\n')
    print('The choices below clear the two-count lead over all five adapters including a fitted rank-four reference. This uses hindsight and ignores retention. It describes the available outcomes even if a dispatcher knew all scores. It cannot establish learnability or rule out other programs, combinations or per-input decisions.\n')
    for g in GROUPS:
        f=data[g]['winning_choices']
        print('* '+LABELS[g]+' — '+(', '.join(LABELS[a] for a in f) if f else 'none'))
    print('\nSee [raw counts and individual differences](recount.json) and the [frozen comparison](PLAN.md). The application, training and memory receipts are in the [recurrent](../duel/), [Walsh](../signed/), [output](../coupling/) and [query](../query/) studies. Separately trained competitors have different exposure to matrix derivatives, costs and degrees of freedom. Converting existing float factors to int8 adds no independent training evidence.')

def viewer(payload,panels,template,digest):
    content={'names':LABELS,'groups':GROUPS,'programs':list(PRIMARY),'references':ALL,
             'data':{},'sha':digest}
    for g,d in payload.items():
        row={k:d[k] for k in ('fit','scores','retention','comparisons')}
        row.update(text=panels[g]['val'],rule=panels[g]['rule'])
        row['margins']={k:d['margins'][k] for k in (*PRIMARY,*ALL,'q16','qbase')}
        content['data'][g]=row
    encoded=json.dumps(content,separators=(',',':'),ensure_ascii=True,allow_nan=False)
    return template.replace('@@DATA@@',encoded.replace('<','\\u003c').replace('&','\\u0026'))

if __name__=='__main__':
    import sys
    obj=read(Path('recount.json'))
    assert obj['development_only'] and not (obj['blind_open'] or obj['proof_of_superiority'])
    data=obj['groups']
    if len(sys.argv)==1:report(data)
    else:
        assert sys.argv[1:]==['--html']
        print(viewer(data,read(Path('../duel/panels.json')),Path('viewer.html.in').read_text(),
              hashlib.sha256(Path('recount.json').read_bytes()).hexdigest()),end='')
