#!/usr/bin/env python3
"""Load frozen BITS vocabularies, tokenize all train/eval suites with exact DP, and cache arrays."""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
LITERALS_DIR = HERE.parent
GAMMA_ROOT = LITERALS_DIR.parents[2]
sys.path.insert(0, str(LITERALS_DIR / 'objective-holdout-v1'))
import bits_oh  # noqa: E402

ARMS = ['bpe-K256', 'token-K256', 'bpe-K4096', 'token-K4096', 'closed-K4096']

C_SOURCE = r'''
#include <stdint.h>
#include <stdlib.h>

typedef struct {
    uint16_t len;
    uint16_t sym;
} Edge;

/* Exact shortest-path DP matching bits_oh.parse_tokens:
 * single[b] >= 0 ? single[b] : esc for length-1 edge at every i;
 * multi-byte matches tested in strict ascending entry length order;
 * left-to-right update only on strict `<` (shortest-first tie breaking).
 *
 * Trie layout (256-way flat table): node 0 is root.
 */
int fast_parse_tokens(
    const uint8_t *raw,
    int n,
    const int32_t *single,
    int32_t esc,
    const int32_t *trie_next,   /* num_nodes * 256 ints, -1 if missing */
    const int32_t *trie_sym,    /* num_nodes ints, -1 if non-terminal */
    const int32_t *trie_len,    /* depth / byte length of terminal */
    int max_len,
    int32_t *out_syms           /* capacity >= n */
) {
    int32_t *best = (int32_t *)malloc((size_t)(n + 1) * sizeof(int32_t));
    int32_t *prev_i = (int32_t *)malloc((size_t)(n + 1) * sizeof(int32_t));
    int32_t *prev_sym = (int32_t *)malloc((size_t)(n + 1) * sizeof(int32_t));
    if (!best || !prev_i || !prev_sym) {
        free(best); free(prev_i); free(prev_sym);
        return -1;
    }
    const int32_t big = n + 1;
    for (int i = 0; i <= n; ++i) best[i] = big;
    best[0] = 0;

    for (int i = 0; i < n; ++i) {
        int32_t c = best[i] + 1;
        int32_t s = single[raw[i]];
        int32_t tok1 = (s >= 0) ? s : esc;
        if (c < best[i + 1]) {
            best[i + 1] = c;
            prev_i[i + 1] = i;
            prev_sym[i + 1] = tok1;
        }
        int node = 0;
        int limit = i + max_len;
        if (limit > n) limit = n;
        for (int pos = i; pos < limit; ++pos) {
            node = trie_next[node * 256 + raw[pos]];
            if (node < 0) break;
            int32_t sym = trie_sym[node];
            if (sym >= 0 && trie_len[node] >= 2) {
                int j = pos + 1;
                if (c < best[j]) {
                    best[j] = c;
                    prev_i[j] = i;
                    prev_sym[j] = sym;
                }
            }
        }
    }

    int count = 0;
    int at = n;
    while (at > 0) {
        out_syms[count++] = prev_sym[at];
        at = prev_i[at];
    }
    for (int a = 0, b = count - 1; a < b; ++a, --b) {
        int32_t tmp = out_syms[a];
        out_syms[a] = out_syms[b];
        out_syms[b] = tmp;
    }

    free(best);
    free(prev_i);
    free(prev_sym);
    return count;
}
'''


def _load_c_parser():
    cache_dir = HERE / 'out' / 'cache'
    cache_dir.mkdir(parents=True, exist_ok=True)
    c_path = cache_dir / 'fast_dp.c'
    so_path = cache_dir / 'fast_dp.so'
    c_path.write_text(C_SOURCE)
    if not so_path.exists() or so_path.stat().st_mtime < c_path.stat().st_mtime:
        subprocess.run(['cc', '-O3', '-shared', '-fPIC', str(c_path), '-o', str(so_path)], check=True)
    lib = ctypes.CDLL(str(so_path))
    lib.fast_parse_tokens.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_void_p,
        ctypes.c_int32,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_void_p,
    ]
    lib.fast_parse_tokens.restype = ctypes.c_int
    return lib


class FastVocab:
    def __init__(self, name, entries, lib=None):
        self.name = name
        self.dictionary = bits_oh.Dictionary(entries)
        self.entries = self.dictionary.entries
        self.n = self.dictionary.n
        self.ESC = self.dictionary.ESC
        self.EOF = self.dictionary.EOF
        self.vocab_size = self.n + 2
        self._lib = lib or _load_c_parser()

        self._single_arr = np.array(self.dictionary.single, dtype=np.int32)
        nodes = [[-1] * 256]
        syms = [-1]
        lens = [0]
        for idx, entry in enumerate(self.entries):
            if len(entry) < 2:
                continue
            cur = 0
            for b in entry:
                nxt = nodes[cur][b]
                if nxt < 0:
                    nxt = len(nodes)
                    nodes[cur][b] = nxt
                    nodes.append([-1] * 256)
                    syms.append(-1)
                    lens.append(lens[cur] + 1)
                cur = nxt
            syms[cur] = idx
        self._trie_next = np.array(nodes, dtype=np.int32).reshape(-1)
        self._trie_sym = np.array(syms, dtype=np.int32)
        self._trie_len = np.array(lens, dtype=np.int32)
        self._max_len = max((len(e) for e in self.entries), default=1)

    def encode_bytes(self, raw: bytes) -> np.ndarray:
        n = len(raw)
        if n == 0:
            return np.empty(0, dtype=np.int32)
        raw_buf = (ctypes.c_uint8 * n).from_buffer_copy(raw)
        out = np.empty(n, dtype=np.int32)
        count = self._lib.fast_parse_tokens(
            raw_buf,
            n,
            self._single_arr.ctypes.data,
            int(self.ESC),
            self._trie_next.ctypes.data,
            self._trie_sym.ctypes.data,
            self._trie_len.ctypes.data,
            int(self._max_len),
            out.ctypes.data,
        )
        if count < 0:
            raise MemoryError('fast_parse_tokens failed')
        return out[:count].copy()

    def decode_ids(self, ids) -> tuple[bytes, int]:
        out = bytearray()
        esc_count = 0
        for sym in ids:
            s = int(sym)
            if s == self.EOF:
                break
            if s == self.ESC:
                out.extend(b'?')
                esc_count += 1
            elif 0 <= s < self.n:
                out.extend(self.entries[s])
            else:
                raise ValueError(f'Invalid symbol id {s}')
        return bytes(out), esc_count


def load_arm_entries(arm: str) -> list[bytes]:
    if arm in ('bpe-K256', 'token-K256', 'bpe-K4096', 'token-K4096'):
        boh_path = LITERALS_DIR / 'objective-holdout-v1' / 'frozen' / f'{arm}.boh'
        entries, _, _ = bits_oh.parse_header(boh_path.read_bytes())
        return entries
    if arm == 'closed-K4096':
        cd = json.loads((LITERALS_DIR / 'closure-holdout-v1' / 'frozen' / 'dictionaries.json').read_text())
        return [bytes.fromhex(h) for h in cd['dictionaries']['closed-K4096']]
    raise ValueError(f'Unknown arm: {arm}')


def _load_manifest_files(manifest_path: Path, base_dir: Path) -> list[tuple[str, bytes]]:
    data = json.loads(manifest_path.read_text())
    out = []
    for row in data['files']:
        p = base_dir / row['path']
        out.append((row['path'], p.read_bytes()))
    return out


def _load_dir_files(root_dir: Path) -> list[tuple[str, bytes]]:
    files = sorted(p for p in root_dir.rglob('*') if p.is_file() and not p.name.startswith('.'))
    return [(str(p.relative_to(root_dir)), p.read_bytes()) for p in files]


def load_all_corpora() -> dict[str, list[tuple[str, bytes]]]:
    oh_dir = LITERALS_DIR / 'objective-holdout-v1'
    ch_dir = LITERALS_DIR / 'closure-holdout-v1'
    sc_dir = LITERALS_DIR / 'scaling-v1'
    return {
        'catalogue-train': _load_manifest_files(sc_dir / 'sets' / 'catalogue-train.json', GAMMA_ROOT),
        'catalogue-dev': _load_manifest_files(sc_dir / 'sets' / 'catalogue-dev.json', GAMMA_ROOT),
        'catalogue-test': _load_manifest_files(sc_dir / 'sets' / 'catalogue-test.json', GAMMA_ROOT),
        'codenet-fresh': _load_dir_files(oh_dir / 'corpus' / 'codenet-fresh'),
        'project-express': _load_dir_files(oh_dir / 'corpus' / 'project'),
        'codenet-fresh2': _load_dir_files(ch_dir / 'corpus' / 'codenet-fresh2'),
        'project-python': _load_dir_files(ch_dir / 'corpus' / 'project-python'),
        'project-javascript': _load_dir_files(ch_dir / 'corpus' / 'project-javascript'),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--arms', default=','.join(ARMS))
    args = p.parse_args()
    arms = [a.strip() for a in args.arms.split(',') if a.strip()]

    lib = _load_c_parser()
    corpora = load_all_corpora()
    cache_dir = HERE / 'out' / 'cache'
    cache_dir.mkdir(parents=True, exist_ok=True)

    parity = {'corpora': {}, 'arms': {}}
    for cname, files in corpora.items():
        parity['corpora'][cname] = {
            'files': len(files),
            'raw_bytes': sum(len(b) for _, b in files),
        }

    for arm in arms:
        entries = load_arm_entries(arm)
        vocab = FastVocab(arm, entries, lib=lib)
        arm_dir = cache_dir / arm
        arm_dir.mkdir(parents=True, exist_ok=True)
        arm_stats = {'vocab_size': vocab.vocab_size, 'n_entries': vocab.n, 'ESC': vocab.ESC, 'EOF': vocab.EOF, 'suites': {}}
        for cname, files in corpora.items():
            parts = []
            toks_no_eof = 0
            escs = 0
            raw_bytes = 0
            for _, raw in files:
                arr = vocab.encode_bytes(raw)
                toks_no_eof += int(len(arr))
                escs += int(np.sum(arr == vocab.ESC))
                raw_bytes += len(raw)
                parts.append(arr)
                parts.append(np.array([vocab.EOF], dtype=np.int32))
            stream = np.concatenate(parts).astype(np.uint16 if vocab.vocab_size < 65535 else np.int32)
            np.save(arm_dir / f'{cname}.npy', stream)
            arm_stats['suites'][cname] = {
                'tokens_no_eof': toks_no_eof,
                'tokens_with_eof': int(len(stream)),
                'esc_count': escs,
                'raw_bytes': raw_bytes,
                'tokens_per_byte': round(toks_no_eof / raw_bytes, 6),
            }
        parity['arms'][arm] = arm_stats

    # Compute exact reversal deltas vs matched-budget BPE.
    comparisons = {}
    for k, bpe_arm, tok_arm in [('K256', 'bpe-K256', 'token-K256'), ('K4096', 'bpe-K4096', 'token-K4096')]:
        if bpe_arm in parity['arms'] and tok_arm in parity['arms']:
            comp = {}
            for cname in corpora:
                tb = parity['arms'][bpe_arm]['suites'][cname]['tokens_no_eof']
                tt = parity['arms'][tok_arm]['suites'][cname]['tokens_no_eof']
                comp[cname] = {
                    'bpe_tokens': tb,
                    'token_tokens': tt,
                    'pct_vs_bpe': round(100.0 * (tt - tb) / tb, 2),
                }
            comparisons[k] = comp
    parity['token_vs_bpe_comparisons'] = comparisons

    (HERE / 'out' / 'token_parity.json').write_text(json.dumps(parity, indent=2) + '\n')
    print(json.dumps(comparisons, indent=2))


if __name__ == '__main__':
    main()
