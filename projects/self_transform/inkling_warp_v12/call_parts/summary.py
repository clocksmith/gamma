"""Matched complete calls and precise overlaps. Outputs are counts, never retrained."""
from explain import HERE,ARMS,ERRORS,load,need


def emit(v):
    whole=v['paired']['all']
    print('# Where did rank four and rank 32 disagree?\n')
    print(f"Rank 32 alone was correct on {whole['win']} requests. Rank four alone was correct on "
          f"{whole['loss']}. Both completed {whole['both']}, and both failed on {whole['neither']}. "
          f"The difference on the 128 development calls is {whole['net']:+d}. "
          "Only a full call including stop counts. No reserved request is used.\n")
    print('|Error on the losing side|Rank 32 alone right|Rank four alone right|Net|')
    print('|---|---:|---:|---:|')
    for k in ERRORS:
        a,b=whole['gained'][k],whole['lost'][k]
        print('|'+k.replace('+',' + ')+f'|{a}|{b}|{a-b:+d}|')
    print('\nAn unfinished or invalid call is charged once. The seven remaining rows separate action, '
          'ordered field names and ordered values. A different argument count changes both lists. '
          'The values-only row requires agreement on the correct action and every field name and position.\n')
    q=v['strata']
    groups=['all','new','seen','one','many']
    print('|Procedure|All|New values|Seen values|One field|Several fields|Outside action|Outside arguments|')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    print('|Requests|'+'|'.join(str(q[k]['base']['n']) for k in groups)+'|128|128|')
    for method in ARMS:
        counts='|'.join(str(q[k][method]['exact']) for k in groups)
        x=q['all'][method]
        print(f"|{method}|{counts}|{x['common_action']}|{x['common_fields']}|")
    print('\nNew means at least one value string absent from the 256 fitting calls. The two final columns '
          'pair each arm’s success on one part with the previously best outside method’s success on the '
          'other. They are intersections of outcomes on existing calls. They do not test forcing a prefix, '
          'recomputing the remaining tokens or satisfying the generation limit after a splice.\n')
    drops=list(v['drop_scenario'].values())
    print('## Distribution of changes\n')
    print(f"Leaving out any one scenario gives a net difference between {min(drops):+d} and {max(drops):+d} "
          "calls. The omitted panels have different sizes. This sensitivity check supplies no confidence interval.\n")
    for field in ('scenario','action'):
        print('|'+field.title()+'|Requests|Both|Neither|Rank 32 alone|Rank four alone|Net|')
        print('|---|---:|---:|---:|---:|---:|---:|')
        for k,row in v[field].items():
            print(f"|{k}|{row['n']}|{row['both']}|{row['neither']}|{row['win']}|{row['loss']}|{row['net']:+d}|")
        print()
    print('See the [analysis rule](PLAN.md), [rank test](../slot_calls/RANKS.md) and '
          '[input credits](../slot_calls/PLAN.md). The gate is unchanged.')


if __name__=='__main__':emit(load(HERE/'decomposition.json'))
