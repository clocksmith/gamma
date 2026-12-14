from pathlib import Path
import json

def tally(r):
    return f"{r['items']} / {r['pairs']}"

def show(d):
    print('# Cutoff and contrast audit')
    print('\nEach group has 32 evaluation items in 16 opposite-answer pairs. Entries are correct items / complete pairs. The training cutoffs use 48 fitting items each. A pair-aware variant may additionally use pair membership. Shift uses only the mean training change from the fitted integer program, added to the original logits. These are post hoc controls on public development questions.')
    print('\n| Task | Original | Scalar | Paired | Shift | Rotation | LoRA | Activation |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    for g,t in d.items():
        b=t['fitted']['qbase']
        row=[t['raw']['qbase'],b['scalar']['val'],b['paired']['val'],t['mean']['val'],
            *[t['raw'][a] for a in ('integer','lora','activation')]]
        print('| '+g+' | '+' | '.join(map(tally,row))+' |')
    print('\n## Can a single threshold on the original score match the rotation?')
    print('\nEach frontier lists every undominated pair of counts attainable by moving the cutoff on the **validation set with access to its answers**. This describes a ceiling. The next column gives the smallest number of disagreements with the rotation across every cutoff, using the original scores. Gained and lost count correctly ordered pairs. The last column tests the registered strict simultaneous improvement over both maxima and raw ordering.')
    print('\n| Task | Joint frontier | Min. disagreements | Gained | Lost | Strict |')
    print('|---|---|---:|---:|---:|---|')
    for g,t in d.items():
        a=t['oracle'];z=t['compared']['qbase']
        print(f"| {g} | "+', '.join(f'{i} / {j}' for i,j in a['frontier'])+
              f" | {a['fewest_disagreements']} | {len(z['gained'])} | {len(z['reversed'])} | {t['passes']} |")
    print('\n## What moved within each pair?')
    print('\nEach hybrid uses two questions at once. It is a diagnostic. Common changes only the midpoint of their margins. Contrast changes only half their difference. The percentage is the fraction of squared movement in the common shift. The last two columns attribute the change in correct answers to the two movements, averaging the two orders of insertion. Before and after pairing, an increase in complete pairs can occur with no increase in correctly ordered pairs.')
    print('\n| Task | Fit | Actual | Common | Contrast | Common energy | Common credit | Contrast credit |')
    print('|---|---|---:|---:|---:|---:|---:|---:|')
    for g,t in d.items():
        for a in ('integer','angles','lora'):
            r=t['effects'][a]
            z=r['credit']['items']
            f='undefined' if r['fraction'] is None else f"{100*r['fraction']:.2f}%"
            print(f"| {g} | {a} | "+' | '.join(tally(r['points'][k]) for k in ('actual','common','contrast'))+
                 f" | {f} | {z['common']:+g} | {z['contrast']:+g} |")
    print('\n## All training-only threshold fits')
    print('\n| Task | Method | No extra shift | Scalar | With pairs | Ordered /16 |')
    print('|---|---|---:|---:|---:|---:|')
    for g,t in d.items():
        for a,r in t['fitted'].items():
            print(f"| {g} | {a} | {tally(t['raw'][a])} | {tally(r['scalar']['val'])} | {tally(r['paired']['val'])} | {t['raw'][a]['ordered']} |")

if __name__=='__main__':show(json.loads(Path('receipt.json').read_text()))
