"""Export the prespecified fitting-only trigger and exact starts. No validation input."""
from pathlib import Path
import json,math
import independent

def evidence(train,ref,trace):
    states=independent.evaluate(train,ref)['continued']
    def change(k):
        return math.fsum(states['0'][a][k]-states['3'][a][k] for a in train)/len(train)
    total=change('loss')
    shared=change('shared')
    starters={}
    for event in trace:
        if event['event']=='init' and event['arm']=='continued':
            t=event['task']
            if t in starters:raise ValueError('repeated initialization')
            uid={r['id'] for r in train[t]}
            rows={r['id']:r['margin'] for r in ref if r['id'] in uid and
                  r['step']==0 and r['arm']=='continued'}
            if rows.keys()!=uid:raise ValueError('incomplete start')
            starters[t]=dict(sha=event['sha'],scores=rows)
    if starters.keys()!=train.keys():raise ValueError('incomplete arms')
    return dict(eligible=total>0 and 2*shared>total,total=total,common=shared,inputs=starters)

def main():
    t=independent.decode(Path('train.json').read_text())
    ref=list(independent.read_rows(Path('reference_fits.jsonl')))
    trace=independent.read_rows(Path('reference_trace.jsonl'))
    status=evidence(t,ref,trace)
    print(json.dumps(status,indent=2,allow_nan=False,sort_keys=True))
    if not status['eligible']:raise SystemExit('closed: insufficient contribution')
if __name__=='__main__':main()
