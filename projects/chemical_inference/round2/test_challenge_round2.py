import json
import math
import unittest

from projects.chemical_inference.round2.challenge_round2 import (
    bulk_identifiability, correlated_count, cottrell_budget, electrode_logit_variation,
    extrapolate_two_points, iid_tv_count, independent_interval, rc_integrated_gain,
    replay_gate_a_report, replay_gpu_log,
)


class Round2ChallengeTests(unittest.TestCase):
    def test_cottrell_cannot_consume_more_than_sealed_inventory(self):
        short = cottrell_budget(50,7e-10,1e-6,100)
        long = cottrell_budget(50,7e-10,10e-6,100)
        self.assertFalse(short["requires_replenishment_or_regeneration"])
        self.assertTrue(long["requires_replenishment_or_regeneration"])
        self.assertEqual(long["sealed_one_pass_electrons_upper"], 100)
        self.assertAlmostEqual(long["semi_infinite_crosses_inventory_s"], math.pi*2.5e-15/2.8e-9)

    def test_step_endpoint_is_not_average_gain(self):
        endpoint, integrated = rc_integrated_gain(2e-6,2e-6)
        self.assertAlmostEqual(endpoint, 1-1/math.e)
        self.assertAlmostEqual(integrated, 1/math.e)
        self.assertAlmostEqual(rc_integrated_gain(1e-12,1e-3)[1], 5e-10)

    def test_common_bath_shift_requires_equal_slopes(self):
        logits = (-3,0,3)
        stable = electrode_logit_variation(logits,(0,0,0),(0.5,)*3,0.0257,0.3)
        self.assertAlmostEqual(stable["tv"], 0)
        varied = electrode_logit_variation(logits,(0.001,-0.001,0),(0.4,0.5,0.6),0.0257,0.3)
        self.assertGreater(varied["tv"], 0.01)
        self.assertLessEqual(varied["tv"], varied["tv_uniform_upper"])

    def test_bulk_observable_and_correlation(self):
        r = bulk_identifiability()
        self.assertEqual(r["moments_a"], r["moments_b"])
        self.assertEqual(r["tv"], 1)
        self.assertGreater(iid_tv_count(256,0.02,0.05), iid_tv_count(64,0.02,0.05))
        self.assertAlmostEqual(correlated_count(1024,64,1), 16)
        self.assertAlmostEqual(correlated_count(1024,64,0), 1024)

    def test_same_gpu_anchors_allow_different_crossovers(self):
        for curvature in (-0.0001,0,0.0001):
            self.assertAlmostEqual(extrapolate_two_points(96,0.35,128,0.47,96,curvature), 0.35)
            self.assertAlmostEqual(extrapolate_two_points(96,0.35,128,0.47,128,curvature), 0.47)
        lower = extrapolate_two_points(96,0.35,128,0.47,256,-0.0001)
        upper = extrapolate_two_points(96,0.35,128,0.47,256,0.0001)
        self.assertGreater(upper/lower,60)

    def test_gate_a_replay_rechecks_fidelity_and_compliance(self):
        row = {"fp16_reference_distribution":[0.5,0.5],
               "expected_forward_event_distribution":[0.5,0.5],
               "kl_fp16_to_expected":0, "tv_fp16_to_expected":0,
               "exceeds_cell_voltage_limit":True, "negative_net_channels":1}
        def report():
            return json.dumps({"rows":[row]}).encode()
        self.assertEqual(replay_gate_a_report(report())["conditional_fidelity"],1)
        self.assertEqual(replay_gate_a_report(report())["compliant_fidelity"],0)
        row["tv_fp16_to_expected"] = 0.1
        with self.assertRaisesRegex(ValueError,"do not reproduce"):
            replay_gate_a_report(report())

    def test_replay_no_hit_cutoff_and_duplicate_row(self):
        self.assertEqual(independent_interval(0,3072)[0],0)
        self.assertEqual(independent_interval(3072,3072)[1],1)
        header = {"record":"run"}
        row = {"n":96,"k":64,"family":"signed","sampler":"gibbs","case_seed":7,
               "case_sha256":"a"*64, "first_hit_sweeps": [16], "verified_hits":1,
               "independent_starts": 20, "verified_unique_targets": 1, "sweeps":128,
               "cuda_event_s":0.4}
        def log(rows):
            return ("\n".join(json.dumps(x) for x in rows)).encode()
        self.assertEqual(replay_gpu_log(log((header,row)))["groups"][0]["hits"],1)
        with self.assertRaisesRegex(ValueError,"repeated"):
            replay_gpu_log(log((header,row,row)))


if __name__ == "__main__":
    unittest.main()
