"""Summarize two distinct registered CPU schedules without pooling trials."""
import json
from pathlib import Path
BASE=Path(__file__).resolve().parent

def table(titles,rows):
    print('\n| '+' | '.join(titles)+' |')
    print('|'+'|'.join(['---']+['---:']*(len(titles)-1))+'|')
    for row in rows:
        assert len(row)==len(titles)
        print('| '+' | '.join(f'{x:.3f}' if type(x) is float else str(x) for x in row)+' |')


def row(name, v, admission, entry, exit_ms):
    t,p=v['changes'],v['oldest']
    assert t['n']==100 and p['n']==10
    return [name,t['under20'],t['median_ms'],t['p99_ms'],t['max_ms'],p['median_ms'],p['max_ms'],
            admission,entry,exit_ms]


def report(full,mixed):
    print('# Changing three attention matrices on six CPU threads\n')
    print('Jupiter used an AMD Ryzen AI Max+ 395, six OpenMP threads and 16 AVX-512 lanes. '
          'Other work continued on the host. Every row represents one run of 100 verified changes. '
          'An oldest removal from ABC to BC uses five operations. Times are milliseconds. '
          'The 20 ms ceiling applies to every change in both orders. Register, enter from BF16 and return to BF16 are separate.')
    head=['Run','Under 20','Median','p99','Max','BC median','BC max','Register','Enter','Return']
    print('\n## Full integer grid\n')
    print('The [earlier representation](../integer_complex/README.md) modifies the low bits of some integer coordinates '
          'for recovery. The external version uses 197,624 bytes. These two versions have different active weight errors.')
    assert [x['mode'] for x in full['runs']]==['inside','side','side','inside']
    table(head,[row(f"{j+1} {d['mode']}",d,d['registration_ms'],d['entry_ms'],d['exit_ms'])
                for j,d in enumerate(full['runs'])])
    print('\n## Recovery in the third heads\n')
    print('The [mixed representation](README.md) uses unedited BF16 coordinates to carry recovery bits. '
          'Both versions expose identical effective weights. The index takes 131,396 bytes. '
          'The isolated index timing includes extra hash inputs. Only the [later model test](../head_service/AMENDMENT.md) '
          'matches those lengths.')
    order=[(j+1,m,d['methods'][m]) for j,d in enumerate(mixed['orders'])
           for m in (('masked','index') if j==0 else ('index','masked'))]
    table(head,[row(f'{j} {k}',d,d['admission'],d['entry'],d['exit']) for j,k,d in order])
    print('\n## Direct product cost\n')
    print(f"Both readers agreed on all {mixed['cpu']['equal_products']} products. "
          f"The largest relative error against FP64 was {max(x['worst'] for x in mixed['cpu']['modes'].values()):.3g}. "
          "Each time is a median across 24 site and state combinations after taking the median of three calls. "
          "Ratios are medians of paired masked times divided by index times. Below one favors masking.")
    table(['Order','Batch','Masked ms','Index ms','Ratio'],
          [[j+1,n,q['methods']['masked']['dot_ms'][n],q['methods']['index']['dot_ms'][n],q['paired_ratio'][n]]
           for j,q in enumerate(mixed['orders']) for n in ('1','8','32','128')])
    print('\n## Where time went\n')
    print('These are additional instrumented passes, excluded from the 20 ms decision. '
          'Mean and slowest refer to workers within a move, followed by medians across moves. '
          'Updates and leaf hashes overlap across threads. The tree column includes metadata. '
          'Cached assumes the index stays intact between endpoint checks. Its setup and final recheck are listed separately.')
    prof=[]
    for j,k,d in order:
        for name in (['profile','trusted'] if k=='index' else ['profile']):
            p=d[name]
            title=f"{j} "+('cached' if name=='trusted' else k)
            prof.append([title]+[p[n] for n in ('end','pool','coordinates_avg','coordinates_max','leaves_avg',
              'leaves_max','tree','peel_end','peel_coordinates_max','peel_leaves_max')]+[p['cache_ns']/1e6,p['check_ns']/1e6])
    table(['Run','Wall','Workers','Update mean','Update slowest','Leaf mean','Leaf slowest','Tree',
           'BC wall','BC update slowest','BC leaf slowest','Setup','Recheck'],prof)
    print('\nSee the [timing protocol](CLOCK.md), [full-grid measurements](../integer_complex/measured.json) '
          'and [mixed measurements](measured.json). These are matrix and switching tests. They cannot measure total generation time.')


if __name__=='__main__':
    report(json.loads((BASE/'../integer_complex/measured.json').read_bytes())['clock'],
           json.loads((BASE/'measured.json').read_bytes()))
