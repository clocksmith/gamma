import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np
import ridge as r


def fixture(sign=1, fail=False, audit_target=1, basis=None):
    # Two coordinates read out the same internal output with a controllable sign.
    # The last input fixes row scale and is inactive at the query.
    w = np.zeros((8, 8))
    w[:, -1] = 16384
    model = r.Lattice(w)
    seen = []

    def forward(prefix, weights):
        seen.append(prefix)
        if fail and len(seen) == 7:
            raise RuntimeError("simulated failure")
        k = np.ones(8)
        k[-1] = 0
        val = sign * (weights @ k)[0] - 5
        return k, np.array([0, val])

    def head(i):
        return np.eye(8)[0] * i

    cases = [r.Example((i,), 1) for i in range(3)] + [r.Example((3,), audit_target)]
    try:
        packet, rows, calls, scores = r.audit(model, cases, forward, head, basis)
    finally:
        if r.digest(model.q, model.scale) != model.base or model.active:
            raise AssertionError("drift on exception")
    return packet, rows, calls, scores, seen


def programs():
    w = np.zeros((2304, 3072), np.float32)
    w[:, 0] = 1
    m = r.Lattice(w)
    atoms = [(i, 2 * i, (1 + i % 4) * 256) for i in range(72)]
    a = r.encode(w.shape, m.base, atoms)
    b = r.encode(w.shape, m.base, [(i, 2 * i, -512) for i in range(72)])
    return m, a, b


def sparse_case():
    # Sparse success at (0,0) disperses into 256 small Walsh coefficients.
    w = np.zeros((16, 16))
    w[:, -1] = 16384
    model = r.Lattice(w)

    def forward(prefix, weights):
        return np.eye(16)[0], np.array([60, weights[0, 0]])

    packet, rows, calls, _ = r.audit(
        model,
        [r.Example((i,), 1) for i in range(4)],
        forward,
        lambda i: np.eye(16)[0] * i,
    )
    return packet, rows, calls


def receipt():
    m, a, b = programs()
    states = {"base": m.base.hex()}
    for tag, p, on in [
        ("A", a, True),
        ("AB", b, True),
        ("AB-A", a, False),
        ("AB-A-B", b, False),
        ("B", b, True),
        ("BA", a, True),
        ("BA-B", b, False),
        ("BA-B-A", a, False),
    ]:
        states[tag] = m.switch(p, on)
    cases = {}
    for name, sign in [("aligned", 1), ("reversed", -1)]:
        p, rows, calls, _, _ = fixture(sign)
        cases[name] = dict(bytes=len(p), calls=calls, rows=rows)
    p, rows, calls = sparse_case()
    cases["compression_loss"] = dict(bytes=len(p), calls=calls, rows=rows)
    return dict(
        scope="CPU synthetic controls only, no Inkling weights or queries",
        geometry=list(m.q.shape),
        packet_bytes=[len(a), len(b)],
        packets=[hashlib.sha256(p).hexdigest() for p in (a, b)],
        digests=states,
        proxies=cases,
    )


class TestRidge(unittest.TestCase):
    def test_causal_audit(self):
        p, rows, calls, _, seen = fixture()
        self.assertEqual(seen, [(0,), (1,), (2,)] + [(3,)] * 5)
        self.assertEqual(
            calls, ["fit"] * 3 + ["base", "float", "q16", "packet", "opposite"]
        )
        self.assertEqual(
            [v["correct"] for v in rows.values()], [False, True, True, True, False]
        )
        self.assertEqual(p, fixture(audit_target=0)[0])
        self.assertEqual(p, fixture(sign=-1)[0])
        neg = fixture(sign=-1)[1]
        self.assertLess(neg["packet"]["margin"], neg["base"]["margin"])
        self.assertTrue(neg["opposite"]["correct"])

    def test_rollback_on_failure(self):
        with self.assertRaises(RuntimeError):
            fixture(fail=True)

    def test_dense_wins_packet_fails(self):
        packet, rows, _ = sparse_case()
        self.assertEqual(len(packet), 506)
        self.assertTrue(rows["float"]["correct"])
        self.assertTrue(rows["q16"]["correct"])
        self.assertFalse(rows["packet"]["correct"])

    def test_packet_new_process(self):
        m = r.Lattice(np.eye(4))
        packet = r.encode(m.q.shape, m.base, [(1, 2, -1024)])
        expected = m.switch(packet, True)
        code = """import ridge as r, numpy as np, sys
m=r.Lattice(np.eye(4))
p=bytes.fromhex(sys.argv[1])
print(m.switch(p,True),m.switch(p,False))"""
        out = subprocess.check_output(
            [sys.executable, "-B", "-c", code, packet.hex()],
            cwd=Path(__file__).resolve().parent,
            text=True,
        )
        self.assertEqual(out.strip(), expected + " " + m.base.hex())

    def test_shape_stack_and_receipt(self):
        log = receipt()
        self.assertEqual(log["packet_bytes"], [506, 506])
        d = log["digests"]
        self.assertEqual(len(set(d.values())), 4)
        for x, y in [
            ("AB", "BA"),
            ("AB-A", "B"),
            ("BA-B", "A"),
            ("AB-A-B", "base"),
            ("BA-B-A", "base"),
        ]:
            self.assertEqual(d[x], d[y])
        self.assertEqual(
            log, json.loads(Path(__file__).with_name("qualification.json").read_text())
        )

    def test_ridge_and_spectrum(self):
        rng = np.random.default_rng(12)
        x = rng.normal(size=(3, 11))
        y = rng.normal(size=(3, 7))
        left, k = r.ridge(x, y, np.ones(7))
        target = y / np.linalg.norm(y, axis=1, keepdims=True) * 8 * np.sqrt(77)
        np.testing.assert_allclose((k @ k.T + 0.1 * np.eye(3)) @ left, target)
        scores = r.spectrum((left, k))
        restored = r.walsh(r.walsh(scores).T).T
        np.testing.assert_allclose(restored[:7, :11], left.T @ k, atol=1e-10)
        m = r.Lattice(np.zeros((7, 11)))
        p = r.compile_packet(m, scores)
        self.assertTrue(r.decode(p, m.q.shape, m.base))
        m.switch(p, True)
        raw = np.zeros(scores.shape, np.int32)
        for i, j, v in r.decode(p, m.q.shape, m.base):
            raw[i, j] = v
        raw_delta = r.walsh(r.walsh(raw).T).T[:7, :11]
        np.testing.assert_array_equal(
            m.q, np.sign(raw_delta) * np.floor(abs(raw_delta) / 256 + 0.5)
        )
        m.switch(p, False)

    def test_full_size_fit_and_decode(self):
        m, _, _ = programs()
        # Synthetic rank-one signal with energy in low Walsh columns.
        f = r.ridge(np.ones((3, 3072)), np.ones((3, 2304)), m.scale)
        scores = r.spectrum(f)
        packet = r.compile_packet(m, scores)
        self.assertLessEqual(len(packet), 512)
        self.assertNotEqual(m.switch(packet, True), m.base.hex())
        self.assertTrue(np.all(m.q[:, 1:] > 0))
        self.assertEqual(m.switch(packet, False), m.base.hex())

    def test_bounds_and_rounding(self):
        m = r.Lattice(np.eye(32))

        def enc(values):
            return r.encode(
                m.q.shape, m.base, [(0, i, v) for i, v in enumerate(values)]
            )

        with self.assertRaises(ValueError):
            enc([32767] * 17)
        with self.assertRaises(ValueError):
            r.compile_packet(m, np.zeros((32, 32)), [(-1, 0)])
        a = enc([128])
        b = enc([128, 127])
        m.switch(a, True)
        self.assertEqual(m.q[0, 0], 16385)
        m.switch(b, True)
        m.switch(a, False)
        self.assertEqual(m.q[0, 0], 16385)
        m.switch(b, False)
        self.assertEqual(m.q[0, 0], 16384)

    def test_bad_supports_rejected_before_call(self):
        def forbidden(*args):
            self.fail("invalid support dispatched")

        for n in (3, 4, 5):
            with self.assertRaises(ValueError):
                r.audit(
                    r.Lattice(np.eye(4)), [r.Example((0,), 1)] * n, forbidden, forbidden
                )

    def test_fork(self):
        _, _, _, scores, _ = fixture()
        frozen = r.Basis().advance(np.eye(8))
        self.assertEqual(frozen.payload(), r.Basis().advance(np.eye(8)).payload())
        evolved = frozen.advance(scores)
        self.assertNotEqual(frozen, evolved)
        self.assertLessEqual(len(evolved.payload()), 288)
        self.assertEqual(fixture(basis=frozen)[0], fixture(basis=frozen)[0])
        self.assertNotEqual(fixture(basis=frozen)[0], fixture(basis=evolved)[0])

    def test_empty_and_bad_fit(self):
        with self.assertRaises(ValueError):
            r.ridge([[0, 0]], [[1]], [1])
        with self.assertRaises(ValueError):
            r.quantize([[np.nan]])
        left, k = r.ridge(np.ones((3, 4)), np.zeros((3, 4)), np.ones(4))
        self.assertFalse(np.any(left))
        m = r.Lattice(np.zeros((4, 4)))
        packet = r.compile_packet(m, r.spectrum((left, k)))
        self.assertEqual(m.switch(packet, True), m.base.hex())
        m.switch(packet, False)

    def test_invalid_packets_and_state(self):
        m = r.Lattice(np.eye(4))

        def encode(atoms):
            return r.encode(m.q.shape, m.base, atoms)

        p = encode([(0, 0, 128)])
        for atoms in [
            [(4, 0, 1)],
            [(0, 0, 3), (0, 0, 4)],
            [(1, 2, 3), (0, 0, 1)],
            [(0, 0, -32768)],
            [(1, 1, 0)],
        ]:
            with self.assertRaises(ValueError):
                encode(atoms)
        for invalid in [
            p[:-1],
            p + b"x",
            p[:14] + b"X" + p[15:],
            r.encode(m.q.shape, b"x" * 32, []),
        ]:
            with self.assertRaises(ValueError):
                m.switch(invalid, True)
        with self.assertRaises(ValueError):
            m.switch(p, False)
        m.check()
        m.switch(p, True)
        with self.assertRaises(ValueError):
            m.switch(p, True)
        m.switch(encode([(1, 0, 2)]), True)
        with self.assertRaises(ValueError):
            m.switch(encode([(2, 0, 2)]), True)
        m.scale[0] *= 2
        with self.assertRaises(ValueError):
            m.switch(p, False)


if __name__ == "__main__":
    unittest.main()
