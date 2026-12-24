"""The whole reading at the plan's size on made-up answers. Does it pass when it should not? usage: null.py [DRAWS [WORDS IN A CASE'S NAME]]. The answers come from test_g1.py."""
import sys
import tempfile

import read_g1
from test_g1 import locked, two

DRAWS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
for name, how in {'nothing in the states': dict(hard=.5), 'only the database matters': dict(hard=2., place=1., scores=0.), 'the words say as much as the states': dict(hard=.5, topic=1., scores=.2), 'a weak sign in the states': dict(hard=.5, inside=.06), 'a clear sign': dict(hard=.5, inside=.1)}.items():
    if not all(w in name for w in sys.argv[2:]):
        continue
    seen = []
    for seed in range(DRAWS):
        with tempfile.TemporaryDirectory() as root:
            dev, new = two(root, 2*seed, 2*seed + 1, databases=36, queries=17, **how)
            seen.append((read_g1.stage('development', [dev]), locked(dev, new)))
    print(name)
    for n, stage in enumerate(('development', 'fresh')):
        got = [s[n] for s in seen]
        mean = lambda f: round(sum(map(f, got))/DRAWS, 3)
        print(f'  {stage:12s} leads', [g['verdict']['lead'] for g in got], 'passes', sum(g['verdict']['passed'] for g in got), 'of', DRAWS, 'AUC new', mean(lambda g: g['beside']['auc']['new']),
              'rival', mean(lambda g: g['beside']['auc'][g['verdict']['rival_is']]), '| new databases: leads', [g['new_databases']['lead'] for g in got], flush=True)
