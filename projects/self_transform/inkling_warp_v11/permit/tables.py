"""Build the development table without any selection or threshold search."""
import json
from pathlib import Path
r=json.loads(Path('verdict.json').read_text())
print('# Admission audit on two named applicants\n')
print('Each contrast holds the report fixed and asks about one applicant at a time. '
      'The first two columns count correct decisions and pairs with both decisions correct. '
      'The two subsequent columns count correctly ordered pairs and the best possible '
      'completion count after an increasing threshold adjustment. The hindsight cutoff '
      'is unavailable at inference.\n')
print('| Method | Correct /32 | Complete /16 | Ordered /16 | Ceiling /16 | Inferences | Tokens | Unique nodes | Model s |')
print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
names={'fp16':'Half precision at the two sites','q16':'Quantized','q16_intercept':'Quantized + offset',
       'icl4':'Four demonstrations','icl8':'Eight demonstrations','ridge':'Lexical ridge',
       'contrast':'Paired lexical ridge','role_ridge':'Role tags + ridge','role_contrast':'Role tags + paired ridge',
       'focused':'Role tags + Inkling','two':'Read grant and majority','four':'Read grant and each vote'}
for arm,name in names.items():
    v=r['arms'][arm] if arm in r['arms'] else r['readers'][arm]
    t=r['costs'].get('q16' if arm=='q16_intercept' else arm)
    costs='0 | 0 | 0 | 0' if t is None else f"{t['cases']} | {t['tokens']:,} | {t['nodes']:,} | {t['forward_ns']/1e9:.2f}"
    print(f"| {name} | {v['correct']} | {v['complete_pairs']} | {v.get('ordered','–')} | {v.get('increasing_ceiling','–')} | {costs} |")
fit=r['costs']['fit']
print(f"\nThe fitting-only intercept {r['q16_intercept']:+.4f} uses another {fit['cases']} calls "
      f"({fit['tokens']:,} tokens and {fit['forward_ns']/1e9:.2f} model seconds). "
      'These are CPU forward times on batches sharing common prefixes. They exclude tokenization, '
      'packing, textual normalization and lexical fitting. Zero calls for a lexical control means '
      'zero calls to Inkling. A direct rule on known facts would achieve 32/32.\n')
for k,name in [('two','Two questions'),('four','Four questions')]:
    q=r['readers'][k]
    details=', '.join(f'{n} {v}/32' for n,v in q['component_correct'].items())
    print(f"**{name}** read all required facts on {q['all_right']}/32 reports. "
          f"Reader errors cancelled on {q['cancelled']} additional decisions. Individual answers were {details}.\n")
print('The single-task enrollment conditions **%s**. The two previous panels remain retired. '
      'This diagnostic cannot open confirmation.'%('passed' if r['passed'] else 'failed'))
