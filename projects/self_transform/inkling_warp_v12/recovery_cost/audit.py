"""Fixed-output, fixed-field, worst-case source coding with known displacement."""
import json,itertools,math,sys
from collections import Counter
from pathlib import Path

def need(x):
    if not x:raise ValueError('conditional code')

def bits(count):
    need(count>=1)
    return (count-1).bit_length()

def code(hist):
    count=math.prod(pow(multiplicity,frequency) for multiplicity,frequency in hist.items())
    minimum=bits(count)
    per_word=sum(bits(m)*n for m,n in hist.items())
    need((minimum==per_word==0) or (0<minimum<=per_word and per_word<1.293*minimum))
    return minimum,per_word

def small():
    need([bits(x) for x in [1,2,3,4,5,16,17]]==[0,1,2,2,3,4,5])
    for seq in ([1,1,1],[1,3,5,7,9],[2,4,8],[5,5,5],[17,2,3,5]):
        ids=set()
        for values in itertools.product(*(range(q) for q in seq)):
            x=0
            for n,v in zip(seq,values,strict=True):x=x*n+v
            ids.add(x)
            for n,v in reversed(list(zip(seq,values))):
                x,r=divmod(x,n)
                need(v==r)
            need(x==0)
        need(ids==set(range(math.prod(seq))) and code(Counter(seq))[0]==bits(len(ids)))

def replay(record,reference):
    small()
    need(record['checked']==1820784 and record['alphabet']==32514 and record['non_singleton']==1391842)
    sites=reference['sites']
    states=set(sites['11'])
    need(set(record['sites'])==set(sites)=={'11','17','23'} and len(states)==15)
    result={}
    for mode in ('bf16','fp16'):
        summary=result[mode]={}
        for state in sorted(states):
            total=Counter()
            stored=0
            separate=0
            for s,v in record['sites'].items():
                need(set(v)==states)
                actual=v[state][mode]
                target=sites[s][state][mode]
                need(actual['output']==target['ordinary'])
                freq={int(k):x for k,x in actual['multiplicities'].items()}
                need(min(freq)==1 and max(freq)==target['biggest_cell']<=32514 and
                     all(type(n) is int and n>0 for n in freq.values()) and
                     sum(freq.values())==2304*3072 and sum(freq.values())-freq[1]==target['ambiguous'])
                optimum,packed=code(freq)
                need(packed==target['idx_bits'] and target['side_B']==(packed+7)//8+8)
                total.update(freq)
                stored+=target['side_B']
                separate+=optimum
            b,e=code(total)
            need(0<=separate-b<=2)
            summary[state]=dict(optimal_bits=b,optimal_B=(b+7)//8,per_site_bits=separate,
                packed_bits=e,packed_framed_B=stored,excess_bits=e-b,ratio=round(e/b,6),
                percent_of_weight_bytes=round(100*stored/(2304*3072*6),6))
    return result

if __name__=='__main__':
    here=Path(__file__).resolve().parent
    check=lambda p:json.loads((here/p).read_bytes())
    print(json.dumps(replay(check('sizes.json'),check('../narrow_merge/direct.json')),sort_keys=True,indent=1))
