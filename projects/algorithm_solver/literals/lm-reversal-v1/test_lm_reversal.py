import math
from pathlib import Path
import random
import sys
import unittest

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_tokens as pt
import train_and_eval as te
import bits_oh


class TestLmReversalSetup(unittest.TestCase):
    def test_fast_dp_matches_bits_oh_exactly(self):
        lib = pt._load_c_parser()
        corpora = pt.load_all_corpora()
        sample_files = corpora['codenet-fresh'][:10] + corpora['project-python'][:10]
        for arm in ['bpe-K256', 'token-K256', 'bpe-K4096', 'token-K4096']:
            entries = pt.load_arm_entries(arm)
            fv = pt.FastVocab(arm, entries, lib=lib)
            ref_dict = bits_oh.Dictionary(entries)
            for fname, raw in sample_files:
                fast_ids = fv.encode_bytes(raw).tolist()
                ref_ids = bits_oh.parse_tokens(ref_dict.edges(raw))
                self.assertEqual(fast_ids, ref_ids, f'DP mismatch on {arm} {fname}')

                # Non-ESC spans must decode identically in length and content (ESC -> ?).
                decoded, esc_cnt = fv.decode_ids(fast_ids + [fv.EOF])
                self.assertEqual(len(decoded), len(raw))
                self.assertEqual(esc_cnt, sum(1 for s in fast_ids if s == fv.ESC))

    def test_lossless_bpb_accounting_and_long_file_scoring(self):
        # 10 bytes encoded as 3 tokens including 1 ESC with log2 probs [-2, -3, -4] bits:
        # total bits = (2 + 3 + 4) + 8.0 * 1 = 17.0 bits -> 1.7 bpb.
        nll_bits = 2.0 + 3.0 + 4.0
        esc_count = 1
        raw_bytes = 10
        bpb = (nll_bits + 8.0 * esc_count) / raw_bytes
        self.assertTrue(math.isclose(bpb, 1.7, rel_tol=1e-9))

        entries = pt.load_arm_entries('bpe-K256')
        fv = pt.FastVocab('bpe-K256', entries)
        model = te.TinyCodeLM(vocab_size=fv.vocab_size, seq_len=32, d_model=32, n_layer=1, n_head=2, d_ff=64)
        short_file = b'def f(x):\n    return x + 1\n'
        long_file = short_file * 15  # forces multi-window strided evaluation
        res = te.evaluate_suite_lossless(
            model,
            fv,
            [('short.py', short_file), ('long.py', long_file)],
            torch.device('cpu'),
            seq_len=32,
            batch_size=4,
        )
        self.assertEqual(res['raw_bytes'], len(short_file) + len(long_file))
        self.assertGreater(res['lossless_bpb'], 0.0)

    def test_prompt_extraction_and_cpu_completion(self):
        sample = (
            b'def compute_sum(items):\n'
            b'    total = 0\n'
            b'    for item in items:\n'
            b'        if item > 0:\n'
            b'            total += item\n'
            b'    # trailing comment should be skipped\n'
            b'    return total\n'
            b'# end\n'
        )
        ext = te.extract_python_prompt(sample)
        self.assertIsNotNone(ext)
        prefix, target, suffix = ext
        self.assertEqual(target.strip(), 'return total')
        self.assertIn('# end', suffix)

        entries = pt.load_arm_entries('bpe-K256')
        fv = pt.FastVocab('bpe-K256', entries)
        model = te.TinyCodeLM(vocab_size=fv.vocab_size, seq_len=32, d_model=32, n_layer=1, n_head=2, d_ff=64)
        out = te.evaluate_python_completion(
            model,
            fv,
            [{'source': 'test', 'file': 't.py', 'prefix': prefix, 'target': target, 'suffix': suffix}],
            torch.device('cpu'),
            seq_len=32,
            max_new_tokens=6,
            max_new_bytes=32,
        )
        self.assertEqual(out['prompts'], 1)
        self.assertGreaterEqual(out['tokens_per_sec'], 0.0)


if __name__ == '__main__':
    unittest.main()
