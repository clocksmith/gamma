"""Exploratory only. Apply the prespecified staged formatter to every single-call arm."""
from evaluate_combo import read,validate
import re,json

def recount():
    replies,_,_=validate(['c2.jsonl'])
    stats={}
    for arm in ('base','joint','rewrite','prompted','lora'):
        raw,correct,changed=set(),set(),[]
        for r in read('gold.json'):
            k=r['id']
            text=replies[k,arm]['text'].strip()
            numbers=re.findall('[0-9]+',text)
            formatted=(json.dumps(f'bytes={numbers[0]}-{numbers[1]}') if len(numbers)>=2 else text)
            if formatted!=text:changed.append(k)
            if text==r['expected']:raw.add(k)
            if formatted==r['expected']:correct.add(k)
        stats[arm]=dict(raw=len(raw),after=len(correct),changed=changed,
                        fixes=sorted(correct-raw),losses=sorted(raw-correct),
                        same_as_joint=sorted(correct)==read('combo.json')['correct_ids']['joint'])
    return stats

if __name__=='__main__':
    print(json.dumps(recount(),indent=2))
