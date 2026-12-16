"""Diagnostic only. Can single-visit responses predict the observed paired responses?"""
from math import sqrt
from pulse_report import PROGRAMS, RAW, require, json


def report():
    events = list(map(json.loads, (RAW/'pulse01.jsonl').read_text().splitlines()))
    print('# Can the two balanced responses be predicted by adding single responses?\n')
    print('Relative error is the length of the prediction error divided by the observed logit '
          'change. Cosine compares predicted and observed directions. Top changes count first '
          'token decisions against untreated coding prompts and losses on previously correct facts.\n')
    print('| Direction | Inputs | Schedule | Relative error | Cosine | Changed choices |')
    print('|---|---|---|---:|---:|---:|')
    for row in events:
        if row['event'] != 'geometry':
            continue
        arm, group, g = row['arm'], row['scope'], row['gram']
        for i, coefficients in enumerate(([1, -1, 0], [1, -2, 1]), 3):
            norm = sqrt(sum(x*x for x in coefficients))
            weights = [x/norm for x in coefficients]
            square = sum(u*v*g[j][k] for j,u in enumerate(weights) for k,v in enumerate(weights))
            product = sum(u*g[j][i] for j,u in enumerate(weights))
            actual = g[i][i]
            require(min(square, actual) > 0 and product**2 <= square*actual*(1+1e-9), 'response')
            relative = sqrt(max(0., 1 + (square-2*product)/actual))
            cosine = product/sqrt(actual*square)
            q, = [x for x in events if x['event']=='response' and x['arm']==arm and x['mode']==PROGRAMS[i]]
            change = f"{15-q['kept']}/15" if group == 'facts' else f"{q['changed']}/16"
            print(f'| {arm} | {group} | {PROGRAMS[i]} | {relative:.4f} | {cosine:+.4f} | {change} |')


if __name__ == '__main__':
    report()
