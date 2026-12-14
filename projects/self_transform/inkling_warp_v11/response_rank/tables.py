from pathlib import Path
from replay_rank import read

def fmt(x):
    return str(x[0]) if x[0]==x[1] else f'{x[0]}–{x[1]}'
def render(z):
    print('# Necessary and sufficient total real ranks\n')
    print('Four new sites per release. A 4-bit rank component occupies 2,688 bytes before metadata. With 87,040 bytes the comparator can buy 32 at most. The real oracle here gets arbitrary precision and sees the measurement inputs. The two methods supply separate error limits. Each control was chosen with knowledge of its own transfer errors. A smaller required rank means a less demanding target.\n')
    print('The weight and response columns give individual lower bounds. Joint is a lower–upper interval, or the exact minimum if both ends meet. The rounded column gives only a necessary rank before rounding. A value no larger than 32 in that column leaves the rounded competitor unresolved.\n')
    print('| Release | Method | Weight | Response | Joint | Rounded ≥ |')
    print('|---|---|---:|---:|---:|---:|')
    for row in z['records']:
        for name,kind in ((z['choice'],'selected'),(row['comparison'],'control')):
            q=row[kind]
            print(f"| {row['repo']} | {name} | {q['weight_only']} | {q['response_only']} | {fmt(q['real'])} | {q['required_if_rounded']} |")
    print('\n| Method | Exact minima | Exclude 32 | Feasible at 32 | Exclude 32 with rounding |')
    print('|---|---:|---:|---:|---:|')
    for tag,r in z['summary'].items():
        print(f"| {tag} | {r['minimum_known']} | {r['excludes_32']} | {r['feasible_32']} | {r['excludes_32_rounded']} |")
    print('\n## Achievable allocations and stronger assumptions\n')
    print('For each upper witness, these ranks suffice at layers 5, 12, 15 and 21 respectively. The original published rank supplies a trivial fallback per layer. Bounds use a continuous ideal response with no change to the observed inputs. Achievability of an exact real rank does not show a four-bit realization, or that unobserved activations would follow that response.\n')
    print('| Release | Method | L5 | L12 | L15 | L21 | Cost of the calculation for both methods (s) |')
    print('|---|---|---:|---:|---:|---:|---:|')
    root=Path('measured')
    repeat=calc=proof=0.
    for r in z['records']:
        j=r['index']
        d=read(root/f'{j:02d}-bounds.json')
        proof+=d['proof_s']
        for site in (5,12,15,21):
            a=read(root/f'{j:02d}-{site}.json')
            repeat+=a['refit_s']
            calc+=a['full_s']-a['refit_s']
        for i,name in enumerate((d['winner'],d['control'])):
            alloc=d['result'][name]['real']['allocation']
            cost='–' if i else f"{d['proof_s']:.2f}"
            print(f"| {r['repo']} | {name} | "+' | '.join(map(str,alloc))+f' | {cost} |')
    m=read(root/'timing.json')
    print(f"\nTotal {m['elapsed_s']:.1f} seconds, including {m['setup_s']:.1f} for startup, {m['source_s']:.1f} for pinned data, {repeat:.1f} for re-fitting, {calc:.1f} for exact energies and {proof:.1f} for rank calculations. Peak worker RSS was {m['peak_rss']:,} in native units ({m['platform']}, bytes on macOS). The independent replay is separate. No model calls beyond the earlier activation study.")
if __name__=='__main__':render(read('verdict.json'))
