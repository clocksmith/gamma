"""Ceilings conditional on actual predicted actions and on the role dictionary."""
from recount import read,RAW
from trials_report import grades
import sys


def report(labels):
    assert __debug__
    r=read(RAW/'eligible-paths.json')
    names={c for c,n,x in r if x}
    all_ids={c for c,n,x in r}
    assert len(r)==len(all_ids)==128 and all(0<n<=48 and ok in (0,1) for c,n,ok in r)
    print('# Which actions can still lead to a correct call?\n')
    print(f'{len(names)}/128 reference paths accepted. Maximum {max(n for c,n,x in r)} tokens including termination, limit 48.')
    print('The known role dictionary limits the available paths. Reaching 90 percent needs at least 116 correct calls.\n')
    print('| Method | Exact | Impossible label | Other action errors | Feasible with action fixed | Required field fixes | Spare allowed errors |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for label in labels:
        logs,result=grades(label)
        for m,x in result.items():
            choices={q['case']for q in x['items']if q['action']}
            done={q['case']for q in x['items']if q['exact']}
            left=names&choices
            assert done<=left and {q['case']for q in x['items']}==all_ids
            remaining=116-len(done)
            print('|',m,'|',len(done),'|',len(all_ids-names),'|',len(names-choices),'|',len(left),'|',
                  (remaining if len(left)>=116 else 'Needs better actions'),'|',len(left)-116,'|')
    print('\nMissing names take precedence over action errors. A negative spare count is a shortfall even with perfect fields on the remaining actions.')


if __name__=='__main__':
    report(sys.argv[1:])
