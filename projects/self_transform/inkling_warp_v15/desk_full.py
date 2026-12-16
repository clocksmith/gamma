"""Include the additional prefix-only baselines without changing the frozen 41-arm table."""
import sys
from answer_bits_report import panel
from desks import DESKS,METHODS
from desk_report import verified
from desk_pairs import sources,outcomes
from recount import require


def alternatives(g):
    table,methods=sources(g)
    for k,a,b,s,r in panel():
        require(k not in methods and a|b<=table.keys(),'scope')
        for d in r['outputs']:
            require(all(table[q[0]]==d['desk'] for q in d['records']),'desk')
        methods[k]=a,b
    require(len(methods)==57,'coverage')
    return table,methods


def report(label):
    _,g=verified(label,[d+'_'+m for d in DESKS for m in METHODS])
    t,m=alternatives(g)
    print('# Coverage after adding the 16 output-free controls\n')
    print('57 sets of predictions, scored alone and recombined in 3,249 ordered pairs. '
          'All best choices use development answers in hindsight. A combination can require two runs.\n')
    print('| Domain | n | Best single | Best pair | Action source | Field source | Any one | Any pair | No action | No fields | Neither |')
    print('|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|')
    solved=[]
    for d in (*DESKS,'all'):
        r=outcomes(t,m,d)
        require(r['n']==r['any_pair']+r['missing_action']+r['missing_fields']-r['missing_both'],'identity')
        keys=('n','one','pair','action','fields','any_one','any_pair','missing_action','missing_fields','missing_both')
        print('|',d,'|',' | '.join(str(r[k]) for k in keys),'|')
        if d!='all' and 5*r['pair']>=4*r['n']:solved.append(d)
    print(f"\nDomains covered at 80% with one fixed pair per domain: {len(solved)}/6.")
    print('Stop quality.' if r['pair']>=116 else 'Ten points of headroom remain.')
    print('Stop selection.' if len(solved)>=5 else 'At least two domains remain open.')


if __name__=='__main__':
    report(sys.argv[1])
