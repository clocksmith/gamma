"""A matching opening and return cannot substitute for the admitted prior reader."""
from copy import deepcopy
from recount import baselines,check


def test():
    base=baselines()
    check(*base)
    for positions in ((0,),(1,),(2,),(1,2)):
        for key in ('sha','raw_sha','yes','no','top'):
            edited=deepcopy(base)
            for i in positions:
                if key in ('sha','raw_sha'):
                    edited[i][key]='f'*64
                else:
                    edited[i][key][0]+=1
            try:
                check(*edited)
            except ValueError:
                continue
            raise ValueError(('accepted changed scores',positions,key))
    print('Rejected twenty altered baselines, including identical changes at entry and exit.')


if __name__=='__main__':test()
