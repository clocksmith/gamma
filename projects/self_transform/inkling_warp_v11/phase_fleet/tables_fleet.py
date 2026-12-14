"""Report all active states and every active-to-active or restore transition."""
import assess


def emit(labels,records):
    print()
    print('| '+' | '.join(labels)+' |')
    print('|'+'---|'*len(labels))
    for row in records:
        vals=list(row)
        if len(vals)!=len(labels):raise ValueError('width')
        print('| '+' | '.join(map(str,vals))+' |')


def tag(mask):
    return ''.join(v for k,v in enumerate('ABCD') if mask & (1<<k)) or 'Base'


def main():
    v=assess.grade()
    if v!=assess.read('verdict.json'):raise ValueError('verdict mismatch')
    end=assess.read('archive/conclusion.json')
    print('# Four whole numerical adapters in 144 projections')
    arms=('joint','product','parity')
    states=v['rows']
    print('\nA, B, C and D are releases 1, 2, 6 and 9 in the [pinned roster](../peft_check/pins.json). Each row below is a distinct destination. The joint decoder uses conditional quarter turns. Products use the best independent-contribution decoder by uniform label cost, selected separately by destination and cell shape. All three use the same header rule.')
    print('\n## How many ordinary binary16 weights moved?')
    print('\nSavings include the headers. A positive difference means fewer words changed by the joint decoder at the same maximum one-step displacement. The final column requires at least 1,000,000 fewer changes than **each** alternative on the actual message.')
    emit(['Active','Joint','Product','Parity','Saved vs product','Saved vs parity','Million'],
        ([tag(x['mask']),*(f"{x[k]['moves']:,}" for k in arms),f"{x['saved_product']:+,}",f"{x['saved_parity']:+,}",x['fewer']] for x in states))
    print('\n## Fidelity after the ordinary merge')
    print('\nThe first three columns are sums of squared differences from the conventional binary16 merge. The last four numbers are sums of squared errors to the unrounded target. A pass requires both errors to be no larger than **either** alternative. These comparisons use full precision.')
    emit(['Active','Joint','Product','Parity','Ordinary SSE','Joint SSE','Product SSE','Parity SSE','Both'],
         ([tag(x['mask']),*(f"{x[a]['squared']:.9g}" for a in arms),f"{x['joint']['ordinary_error']:.9g}",
           *(f"{x[a]['error']:.9g}" for a in arms),x['fidelity']] for x in states))
    print('\n## Where the bits went')
    print(f"\nEach deployed state carries {end['length']:,} common library bytes, 4,080 headers of 133 bytes, and the strip-local recovery information below, inside the edited buffer. Recovery bytes include rounding to whole bytes in each strip. Header counts are moved weights. Body counts include all remaining changes. At base the library is external.")
    emit(['Active','Recovery bytes','Joint header','Product header','Parity header','Joint body','Product body','Parity body'],
         ([tag(x['mask']),f"{x['joint']['origin']:,}",*(f"{x[a][part]:,}" for part in ('header','body') for a in arms)] for x in states))
    print('\n## Timing and memory')
    print(f"\nThe separate initial transfers and setup took {end['acquire_s']:.2f} s for the base and {end['library_s']:.2f} s for the four releases. Wall time including these stages was {end['total_s']:.2f} s. These CPU measurements cover one sequential run per arm. The first five timing columns are sums over 20 steps in seconds. The next three columns summarize total transition time in seconds.")
    cols=['read_s','unpack_s','plan_s','preflight_s','commit_s']
    emit(['Decoder','Read','Unpack','Layout','Preflight','Commit','Median','p90','Max'],
        ([a,*(f"{t[k]['total']:.3f}" for k in cols),*(f"{t['total_s'][k]:.3f}" for k in ('median','p90','peak'))]
         for a in arms for t in [v['systems'][a]['timings']]))
    print('\nByte counts are peaks. Combined RSS sums the two high-water marks conservatively on each step. Rank buffer means origin indices and hashes obtained by decoding. Choice tables are encoder scratch. All runs load the full 1,376 bytes for all decoder options.')
    mem=['parent','child','combined','rank_buffer','choice_tables']
    emit(['Decoder','Parent','Reader','Combined','Rank buffer','Choice tables'],
         ([a,*(f"{v['systems'][a]['peak'][k]:,}" for k in mem)] for a in arms))
    data=[[assess.read(f'archive/{i}-{j:02d}.json') for j in range(20)] for i in (1,2,3)]
    print('\nEach entry includes reading the incoming state, decoding, layout calculation, preflight, writing, comparisons and hashing. The final three columns list seconds.')
    emit(['Step','From','To','Joint','Product','Parity'],
        ([j+1,tag(x['old']),tag(x['new']),*(f"{z[j]['total_s']:.3f}" for z in data)] for j,x in enumerate(data[0])))
    print('\n## Predeclared checks')
    emit(['Check','Result'],[
        ('Every intermediate state, each exit and each complete path',v['pass_paths']),
        ('Prior comparison over sixteen label shifts',v['convention_test']),
        ('Million fewer movements in every state',v['pass_message']),
        ('Both squared errors in every state',v['pass_fidelity'])])
    print('\nAll statements concern numerical installation. Exact undo returns the initial binary16 words. Agreement on the cast to BF16 is a check against the ordinary binary16 merge. No task answers were scored by this test.')


if __name__=='__main__':main()
