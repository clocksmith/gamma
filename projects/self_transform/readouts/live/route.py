"""A fixed-size local queue. The caller controls permission and owns any external action."""
from http.client import HTTPException

from common import check, clock
from policy import adopt, apply, checked_peer, features, gate

METHODS = ('A', 'F0', 'FC')


def schedule():
    for i in range(3):
        for arm in METHODS[i:] + METHODS[:i]:
            yield i, arm


def run_round(arm, rows, model, infer, permit, ask, record):
    check(arm in METHODS, 'unknown router')
    check(len(rows) == len({r['id'] for r in rows}) == 20, 'expected 20 distinct items')
    outcomes = []
    start = clock()
    for row in rows:
        t = clock()
        local = infer(row, arm == 'FC')
        after = clock()
        g = local['gap']
        check(('C' in local) == (arm == 'FC'), 'unrequested readout')
        k = gate(arm)
        data = {} if arm == 'A' else {k: features(local, k)}
        score = -abs(g) if arm == 'A' else apply(model['ask'][k], data[k])
        vote = int(g > 0)
        outcomes.append(dict(id=row['id'], local=vote, final=vote, score=score, x=data,
            gap=g, prompt=local['prompt_sha'], tokens=local['tokens'], render_ns=local['render_ns'],
            inference_ns=after-t, read_ns=local['read_ns'], predict_ns=clock()-after,
            selected=False, attempted=False, readout=local.get('C')))
    ready = clock()
    selection = sorted(range(20), key=lambda j: (-outcomes[j]['score'], outcomes[j]['id']))[:5]
    for i in selection:
        outcomes[i]['selected'] = True
    # Persist intended requests before making the first call, in original arrival order.
    before = clock()
    record('planned', [dict(id=r['id'], selected=r['selected'], local=r['local'], score=r['score'])
                       for r in outcomes])
    written = clock()
    for source, item in zip(rows, outcomes, strict=True):
        if not item['selected']:
            item.pop('x', None)
            continue
        if not permit(source):
            item.update(denied=True)
            item.pop('x', None)
            continue
        item['attempted'] = True
        record('attempt', item['id'])
        sent = clock()
        try:
            reply = ask(source)
            check(reply['id'] == source['id'], 'reply identity')
            checked_peer(reply)
        except (HTTPException, OSError, ValueError, KeyError, IndexError, TypeError) as error:
            item.update(call_ns=clock()-sent, error=type(error).__name__)
            item.pop('x', None)
            continue
        got = clock()
        accept = True if arm == 'A' else bool(adopt(model, item, reply, gate(arm)))
        item.pop('x', None)
        if accept:
            item['final'] = reply['vote']
        item.update(call_ns=got-sent, adopted=accept, helper=reply, adopt_ns=clock()-got)
    end = clock()
    return dict(rows=outcomes, batch_ns=end-start, ready_ns=ready-start, rank_ns=before-ready,
                plan_write_ns=written-before, serving_ns=end-written)
