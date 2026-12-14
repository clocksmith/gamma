"""Exact centered-map norms and conservative lower bounds. Pure integer replay from a histogram summary."""
from fractions import Fraction
from math import isqrt


def floor_ratio_sqrt(z,places=10):
    scale=10**places
    return Fraction(isqrt(z.numerator*scale**2//z.denominator),scale)


def ceil_ratio_sqrt(z):
    lower=floor_ratio_sqrt(z)
    return lower+(0 if lower**2==z else Fraction(1,10**10))


def bounds(base_error,fold_error):
    # One row of the target disappears on subtracting the common component.
    target=Fraction(63*2304,16**2)
    before=ceil_ratio_sqrt(base_error/target)
    after=ceil_ratio_sqrt(fold_error/target)
    lower={str(r):max(Fraction(0),floor_ratio_sqrt(Fraction(63-r,63))-before)
           for r in [0,1,4,8,15,16,32,48,63]}
    return dict(base_norm_upper=float(before),fold_error_upper=float(after),
                guaranteed_relative_error={r:float(q) for r,q in lower.items()},
                target_norm_squared=str(target),
                criterion_pass=after<Fraction(12,100) and lower['8']>Fraction(1,2))


def check(summary):
    measured=summary['exact']
    before=Fraction(int(measured['base_num']),64*2**266)
    after=Fraction(int(measured['deviation_num']),64*2**34)
    if before<=0 or after<=0:
        raise ValueError('unexpected degenerate map')
    if bounds(before,after)!=summary['bounds']:
        raise ValueError('algebra failed')
    if (summary['initial']!=summary['inverse']['sha'] or
            summary['active']['sha']==summary['initial'] or
            summary['reference']!=summary['active']['sha']):
        raise ValueError('state mismatch')
    return summary['bounds']


if __name__=='__main__':
    import sys,json
    print(json.dumps(check(json.load(open(sys.argv[1]))),sort_keys=True))
