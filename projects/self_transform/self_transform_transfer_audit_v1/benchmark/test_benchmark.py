"""Checks for the retrospective transfer-audit benchmark.

Run: python3 -m unittest test_benchmark  (from this directory, with the Gamma root two levels up from projects/)
"""
import hashlib
import json
import unittest
from pathlib import Path

import build_benchmark as bb

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT / '.work'


def load(name):
    return json.loads((HERE / name).read_text())


class RetrospectiveBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = load('retrospective-v1.manifest.json')
        cls.dev = load('retrospective-v1.dev.json')
        cls.heldout = load('retrospective-v1.heldout.json')
        cls.groups = {g['id']: g for g in cls.dev['groups'] + cls.heldout['groups']}
        cls.items = cls.dev['items'] + cls.heldout['items']

    def test_sources_are_the_pinned_receipts(self):
        for name, digest in self.manifest['sources'].items():
            self.assertEqual(hashlib.sha256((WORK / name).read_bytes()).hexdigest(), digest, name)

    def test_replays_match_and_are_not_double_counted(self):
        self.assertTrue(self.manifest['replayChecks'])
        self.assertTrue(all(self.manifest['replayChecks'].values()))
        studies = {g['study'] for g in self.groups.values()}
        self.assertEqual(len(studies), len(bb.STUDIES))

    def test_files_match_manifest_and_rebuild_identically(self):
        before = {s: self.manifest[f'{s}File']['sha256'] for s in ('dev', 'heldout')}
        for s, digest in before.items():
            self.assertEqual(hashlib.sha256((HERE / f'retrospective-v1.{s}.json').read_bytes()).hexdigest(), digest)
        manifest, groups, items = bb.build(ROOT)
        rebuilt = {'schema': manifest['schema'], 'split': 'dev', 'groups': [g for g in groups if g['split'] == 'dev'],
                   'items': [i for i in items if i['split'] == 'dev']}
        text = json.dumps(rebuilt, indent=1, sort_keys=True) + '\n'
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), before['dev'])

    def test_whole_lineage_groups_are_split_never_seeds(self):
        dev_groups = {g['id'] for g in self.dev['groups']}
        held_groups = {g['id'] for g in self.heldout['groups']}
        self.assertFalse(dev_groups & held_groups)
        self.assertTrue(held_groups)
        self.assertTrue(all(g.startswith('self_transform_secant_regen_v1/') for g in held_groups))
        for item in self.items:
            self.assertEqual(self.groups[item['group']]['split'], item['split'])
        # No (study, seed) appears on both sides.
        dev_seeds = {(g['study'], r['seed']) for g in self.dev['groups'] for r in g['records']}
        held_seeds = {(g['study'], r['seed']) for g in self.heldout['groups'] for r in g['records']}
        self.assertFalse(dev_seeds & held_seeds)

    def test_audit_view_contains_only_what_was_known_at_decision_time(self):
        for item in self.items:
            group = self.groups[item['group']]
            order = group['stages'][item['stage']]['order']
            visible = bb.visible_records(group, item)
            for r in visible:
                o = group['stages'][r['stage']]['order']
                self.assertTrue(o < order or (o == order and r['generation'] < item['generationsVisible']), item['id'])
            within = item['outcomes']['withinCycle']
            if within:
                self.assertGreaterEqual(within['generation'], item['generationsVisible'], item['id'])
                hidden = {(r['seed'], r['arm']) for r in visible if r['stage'] == item['stage'] and r['generation'] == within['generation']}
                self.assertFalse(hidden, item['id'])
            nxt = item['outcomes']['nextCycle']
            if nxt and nxt.get('available'):
                self.assertGreater(group['stages'][nxt['stage']]['order'], order, item['id'])
                self.assertFalse([r for r in visible if r['stage'] == nxt['stage']], item['id'])

    def test_reserved_confirmation_seeds_are_fresh(self):
        span = self.manifest['derivedSeedSpan']
        archived = {r['seed'] for g in self.groups.values() for r in g['records']}
        probe = set(self.manifest['exploratoryProbeSeeds'])
        reserved = self.manifest['reservedConfirmationSeeds']
        used = archived | probe | set(range(951000, 974001, 1000))
        for seed in reserved:
            for other in used:
                self.assertGreater(abs(seed - other), span, (seed, other))

    def test_labels_match_the_studies_own_analyses(self):
        conf = json.loads((WORK / 'secant-regen-confirmation-01.analysis.json').read_text())['families']
        crossed = json.loads((WORK / 'secant-regen-crossed-audit-01.analysis.json').read_text())['families']
        by_id = {i['id']: i for i in self.items}
        for family in ('twisted_huber_valley', 'anisotropic_gated_mlp'):
            for state, gate, contrast in (('reset', 'proposerChainReset', 'proposerUnderReset'),
                                          ('retain', 'proposerChainRetain', 'proposerUnderRetain')):
                base = f'self_transform_secant_regen_v1/{family}/confirmation/secant_qn_no_rollback/{state}'
                within = by_id[f'{base}/g1']['outcomes']['withinCycle']['summary']
                expected = conf[family]['gates'][gate]['summary']
                self.assertEqual((within['wins'], within['n']), (expected['wins'], expected['n']), base)
                self.assertAlmostEqual(within['median'], expected['median'], places=12)
                nxt = by_id[f'{base}/g4']['outcomes']['nextCycle']['summary']
                expected = crossed[family]['contrasts'][contrast]
                self.assertEqual((nxt['wins'], nxt['n']), (expected['wins'], expected['n']), base)
                self.assertAlmostEqual(nxt['median'], expected['median'], places=12)


if __name__ == '__main__':
    unittest.main()
