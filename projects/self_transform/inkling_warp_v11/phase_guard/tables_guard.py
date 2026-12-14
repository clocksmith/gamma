"""Render the five group comparisons without using the training environment."""
from pathlib import Path
from guard_judge import NAMES,RUN,Q,lines,read

def main():
    root=Path('observed')
    v=read(root/'verdict.json')
    t=lines(root/'progress.jsonl')
    print('# Does restoring known inputs preserve unrelated answers?')
    print('\nThe real turn preserves the row Gram matrix of the input factor. The scale column gives the largest retained fraction of every training response. Numbers in the error columns are absolute YES minus NO margin differences. The short and near arms match the original responses on fitting inputs by construction before float conversion. The extra Q16 rounding can change them.')
    print('\n| Group | Rank of constraints | Fraction | Near fit | Near guard | Merged fit | Merged guard |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for g in NAMES:
        proof=read(root/g/'design.json')['proof']
        r=v['details'][g]['response']
        errors=' | '.join(f"{r[a][s]['error']:.5g}" for a in ('near','near_q16') for s in ('fit','keep'))
        print(f"| {g} | {proof['rank']} | {proof['kept']:.7f} | {errors} |")
    print('\n## Policy decisions and two separate retention panels')
    print('\nPolicies have 48 fitting and 32 development examples each. The same 16 prompts per policy enter the protection conditions, with no labels. The next 32 never enter any correction. Each last column counts losses of previously correct answers, even if other mistakes were fixed. Bypass uses the task instruction. It incurs an explicit switch.')
    for g in NAMES:
        print('\n###',g)
        print('\n| Method | Fitted | Dev | Ordered /16 | Pairs /16 | Protected /16 | Lost | Further /32 | Lost |')
        print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
        panels=v['scores'][g]
        for a in (*RUN,'bypass'):
            f,d,h,r=(panels[s][a] for s in ('fit','val','keep','more'))
            print(f"| {a} | {f['correct']} | {d['correct']} | {d['ordered']} | {d['pairs']} | {h['correct']} | {len(h['lost'])} | {r['correct']} | {len(r['lost'])} |")
    print('\n## Registered decisions')
    print('\n| Correction | Preserves policy comparison and protected prompts | Also transfers |')
    print('|---|---|---|')
    for a,x in v['protected'].items():
        print(f"| {a} | {x} | {v['transfer'][a]} |")
    print(f"\nThe binding rotation criterion returned **{v['binding_win']}**. The numerical criterion returned **{v['numerical_pass']}**. Maximum replay error was {v['replay_max']:.6g} with {v['replay_disagreements']} changed answers. {v['grid_merges']} new integer merges were reversed, in addition to the five earlier rotations.")
    print('\n## Execution')
    print(f"\nOne process took {v['seconds']:.2f} seconds with a peak RSS of {v['peak_rss_kib']:,} KiB. Each new rank-four adapter uses 86,016 bytes. QR01 uses 448. The existing quantized query base uses 14,155,776 bytes, 6,144 bytes of scales and a 28,311,552-byte computation view. The view always reflects the current edit. These numbers exclude other projections and temporary arrays.")
    checks=[x for x in t if x['event']=='capture']
    steps=[x for x in t if x['event']=='eval']
    print(f"\nInitial full forwards took {sum(x['forward_s'] for x in checks):.2f} seconds. The five closed-form corrections across all policies took {sum(x['fit_s'] for x in t if x['event']=='correction'):.2f} seconds. Cached suffix evaluation took {sum(p['suffix_s'] for x in steps for p in x['profiles'].values()):.2f} seconds. Further full comparisons took {sum(p['replay_s'] for x in steps for p in x['profiles'].values()):.2f} seconds. The final full logit replay, initialization and I/O also count toward the process total.")
    print('\n| Integer step across five groups | Count | Check and decode (s) | Preflight (s) | Commit (s) | Verify (s) |')
    print('|---|---:|---:|---:|---:|---:|')
    for k in ('apply','undo'):
        x=[r[k] for r in steps if r['arm'] in Q]
        vals=' | '.join(f"{sum(a[key+'_s'] for a in x):.4f}" for key in ('precheck','preflight','write','verify'))
        print(f'| {k} | {len(x)} | {vals} |')
    print('\nThe step ledger covers the three new merged rank-four variants only. It includes independent accumulation and hashing. This is a correctness run, with one loading per adapter, no randomized timing repetitions and no claim of a switching-speed win.')

if __name__=='__main__':main()
