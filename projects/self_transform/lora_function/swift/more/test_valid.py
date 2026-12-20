import json
from pathlib import Path
import tempfile
import unittest

import valid


class Valid(unittest.TestCase):
    def make(self, live, reread, ids=('a', 'b', 'c'), flipped=()):
        d = Path(tempfile.mkdtemp())
        (d/'live').mkdir()
        (d/'rivals').mkdir()
        (d/'live'/'checks.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in live))
        (d/'rivals'/'checks.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in reread))
        for push in ('19.95', '19.0'):
            (d/'rivals'/f'push-{push}.jsonl').write_text(''.join(json.dumps(dict(id=i, opening_flip=(push, i) in flipped)) + '\n' for i in ids))
        (d/'settings.json').write_text(json.dumps(dict(caps=[133, 60], pushes=[19.95, 19.0])))
        (d/'requests.jsonl').write_text(''.join(json.dumps(dict(id=i)) + '\n' for i in ids))
        return valid.check(d, d/'settings.json', d/'requests.jsonl')[0]

    def test_counts_only_when_every_check_matches(self):
        live = [dict(rival='cap-133', same=3, of=3), dict(rival='push-19.95', same=3, of=3)]
        reread = [dict(id=i, same=True, gap=1e-5) for i in 'abc']
        self.assertTrue(self.make(live, reread))
        self.assertFalse(self.make([live[0], dict(rival='push-19.95', same=2, of=3)], reread))
        self.assertFalse(self.make([live[0], dict(rival='push-3', same=3, of=3)], reread), 'a different setting was run live')
        # A push that skips a thought somewhere is dropped, and the next push must have run live in its place.
        drop = (('19.95', 'b'),)
        self.assertFalse(self.make([live[0], dict(rival='push-19.95', same=2, of=3)], reread, flipped=drop), 'the next push did not run live')
        self.assertTrue(self.make([live[0], dict(rival='push-19.0', same=3, of=3)], reread, flipped=drop))
        self.assertFalse(self.make([live[0], dict(rival='push-19.0', same=2, of=3)], reread, flipped=drop))
        # If every push skips a thought somewhere, only the cap runs live.
        self.assertTrue(self.make(live[:1], reread, flipped=drop + (('19.0', 'a'),)))
        self.assertFalse(self.make(live[:1], reread), 'one live setting missing')
        self.assertFalse(self.make(live, reread[:2]), 'a question not read again')
        self.assertFalse(self.make(live, reread[:2] + reread[:1]), 'a question read twice and one missed')
        self.assertFalse(self.make(live, reread[:2] + [dict(id='c', same=False, gap=.4)]))
        self.assertFalse(self.make(live, reread[:2] + [dict(id='d', same=True, gap=0)]), 'an id that is not a question')


if __name__ == '__main__':
    unittest.main()
