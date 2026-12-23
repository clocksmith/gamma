"""make.py pairs a draw's files by hash and never writes over one. The seeds here are public and used for nothing else."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class Make(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def make(self, seed, requests='requests.jsonl', key='key.json'):
        return subprocess.run([sys.executable, '-B', 'make.py', str(seed), '2', self.folder/requests, self.folder/key], cwd=HERE, capture_output=True, text=True)

    def hashes(self):
        return {p.name: sha256(p.read_bytes()).hexdigest() for p in self.folder.iterdir()}

    def test_the_pair_names_both_files(self):
        self.assertEqual(self.make(111).returncode, 0)
        found = self.hashes()
        self.assertEqual(json.loads((self.folder/'draw.json').read_text()), dict(requests=found['requests.jsonl'], key=found['key.json']))

    def test_a_second_draw_leaves_the_first_alone(self):
        self.make(111)
        before = self.hashes()
        for names in ((), ('other.jsonl', 'key.json'), ('requests.jsonl', 'other.json'), ('other.jsonl', 'other.json')):
            again = self.make(222, *names)
            self.assertIn('FileExistsError', again.stderr)
            self.assertEqual(self.hashes(), before)

    def test_two_outputs_with_one_name_are_refused(self):
        self.assertNotEqual(self.make(111, 'same', 'same').returncode, 0)
        self.assertEqual(self.hashes(), {})


if __name__ == '__main__':
    unittest.main()
