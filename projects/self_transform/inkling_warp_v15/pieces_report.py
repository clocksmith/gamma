"""Count oracle recoverability at three levels. No features, case text or model."""
from desks import DESKS,METHODS
from desk_report import verified
from desk_full import alternatives
from recount import RAW,read,require


def report():
    arms=[d+'_'+m for d in DESKS for m in METHODS]
    domain,methods=alternatives(verified('desk01',arms)[1])
    rows=read(RAW/'desk-pieces.json')
    require([r[0] for r in rows]==sorted(domain),'requests')
    print('# What could perfect selection repair?')
    print('\nAll choices here use the answers. Each bound requires an available action.')
    for i,family in enumerate(('Three prompts','54 predictors without generation','All 57 methods')):
        use=[m for m in methods if i==2 or (m in METHODS)==(i==0)]
        actions=set.union(*(methods[m][0] for m in use))
        full=set.union(*(methods[m][1] for m in use))
        print(f'\n## {family}\n')
        print('| Domain | Cases | Action | Whole list | Intact fields | Added | Any names | Added | Missing pairs | Missing values |')
        print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
        passed=[0,0,0]
        for d in (*DESKS,'all'):
            x={k for k,v in domain.items() if d=='all' or d==v}
            a=x&actions
            b=a&full
            pairs=set()
            values=set()
            mp=mv=0
            for k,n,*r in rows:
                if k not in x:continue
                require(1<=n<=4 and len(r)==3 and all(0<=v<=p<=n for p,v in r),'fields')
                require(all(z<=x and z<=y for x,y,z in zip(*r,strict=True)),'union')
                p,v=r[i]
                require(k not in full or p==0,'matching list')
                mp+=p
                mv+=v
                if not p:pairs.add(k)
                if not v:values.add(k)
            c=a&pairs
            e=a&values
            require(b<=c<=e<=a,'relaxations')
            if d!='all':
                for j,s in enumerate((b,c,e)):passed[j]+=int(len(s)*5>=4*len(x))
            elif i==2:
                require(len(b)==102 and len(full)==103,'original')
                printrow=(len(c)-len(b),len(e)-len(c),len(x-pairs),len(x-values))
            print(f'| {d} | {len(x)} | {len(a)} | {len(b)} | {len(c)} | {len(c-b)} | {len(e)} | {len(e-c)} | {mp} | {mv} |')
        print(f'\nDomains reaching 80% with whole lists, intact fields and free renaming respectively: {passed[0]}, {passed[1]}, {passed[2]}.')
    p,v,h,t=printrow
    print(f'\nAll sources together lack an intact field on {h} requests. On {t}, at least one value itself is unavailable.')
    print('Compare practical assembly.' if p>=13 else 'Prioritize new extraction.')
    print('The relaxed bound falls short of five domains.' if passed[2]<5 else 'This is only a ceiling. No real selection quality follows.')


if __name__=='__main__':
    report()
