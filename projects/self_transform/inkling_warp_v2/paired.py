"""Per-record attribution independent of the aggregate exact counts."""
import json
from pathlib import Path
from audit import load, rows

def paired():
    score=load('score')
    cases=score.read_cases('fresh/cases.json')
    pred=score.read_predictions('fresh/predictions.jsonl',cases)
    result={}
    for task in score.TASKS:
        by_arm={a:{k:score.primary(pred[task,a,k],target)
                    for k,target in cases[task].items()} for a in score.ARMS}
        def correct(arm,metric):
            return {k for k,r in by_arm[arm].items() if r[metric]}
        def diff(metric,ref):
            return score.compare(correct('trajectory',metric),correct(ref,metric))
        fixed=set(diff('exact','base')['corrections'])
        result[task]=dict(
            correct_digits_before=sorted(fixed & correct('base','ordered_endpoints')),
            missing_digits_before=sorted(fixed - correct('base','ordered_endpoints')),
            endpoints_vs_base=diff('ordered_endpoints','base'),
            endpoints_vs_lora=diff('ordered_endpoints','lora'))
    return result

if __name__=='__main__':
    print(json.dumps(paired(),indent=2))
