"""Full calls, gains, losses and genuinely new arguments from frozen grades."""
from desks import DESKS,METHODS
from desk_full import alternatives
from desk_report import verified
from recount import read,RAW,require


def report():
    domain,pred=alternatives(verified('desk01',[a+'_'+b for a in DESKS for b in METHODS])[1])
    support=read(RAW/'desk-pieces.json')
    missing={key for key,n,a,b,c in support if c[0]>0}
    no_value={key for key,n,a,b,c in support if c[1]>0}
    near=set.intersection(*pred['near'])
    require(len(missing)==14 and len(no_value)==6 and len(near)==59,'old results')
    scores={}
    print('# Joint selection of an action and typed spans')
    for which,row in zip(('Independent','Linked'),read(RAW/'ranges.json'),strict=True):
        require(row['link']==(0 if which=='Independent' else .5) and len(row['sha'])==64 and
                len(row['rows'])==len(domain)==128 and row['nll'][0]>row['nll'][1],'fit')
        print(f"\n## {which}\n\n{row['bytes']:,} bytes. {row['evaluations']} objective evaluations. Mean fitting loss {row['nll'][0]:.4f} to {row['nll'][1]:.4f}.")
        got={}
        for uid,a,b,v,h in row['rows']:
            require(uid not in got and uid in domain and len(h)==64 and a in (0,1) and 0<=b<=v<=1,'record')
            got[uid]=a,b,v
        action={k for k,(a,b,v) in got.items() if a}
        fields={k for k,(a,b,v) in got.items() if b}
        values={k for k,(a,b,v) in got.items() if v}
        exact=action&fields
        scores[which]=exact
        print('\n| Domain | Cases | Actions | Values | Fields | Exact | Won vs retrieval | Lost | New complete fields | Restored missing values |')
        print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
        for d in (*DESKS,'all'):
            use={k for k,q in domain.items() if d==q or d=='all'}
            groups=[use,action,values,fields,exact,exact-near,near-exact,fields&missing,values&no_value]
            print('|',d,'|',' | '.join(str(len(x&use)) for x in groups),'|')
    a,b=scores.values()
    print(f'\nLinking fixed {len(b-a)} and lost {len(a-b)} relative to independent scoring.')
    print('Consider compression.' if len(b)>=59 and len(b-a)>=len(a-b)+4 else 'Stop before compressing this linked model.')
    print('The linked model clears the observed ten-point gap.' if len(b)>=72 else 'The linked model falls below 72 complete requests.')


if __name__=='__main__':
    report()
