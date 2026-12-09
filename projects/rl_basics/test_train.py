import unittest

import torch
from train import advantages, grpo_loss

class Math(unittest.TestCase):
    def test_mixed_group(self):
        a = advantages(torch.tensor([1., 0., 0., 0., 1., 0., 0., 0.]))
        torch.testing.assert_close(a.mean(), torch.tensor(0.))
        torch.testing.assert_close(a.square().mean(), torch.tensor(1.))
        self.assertGreater(a[0], 0)
        self.assertLess(a[1], 0)

    def test_constant_group(self):
        for r in (0., 1.):
            torch.testing.assert_close(advantages(torch.full((8,), r)), torch.zeros(8))

    def test_gradient_direction(self):
        for sign in (-1., 1.):
            x = torch.tensor([0.], requires_grad=True)
            loss, kl = grpo_loss(x, x.detach(), x.detach(), sign, 0.02)
            loss.backward()
            torch.testing.assert_close(x.grad, torch.tensor([-sign]))
            self.assertEqual(float(kl.detach()), 0)

    def test_clipped_ratio(self):
        for ratio, adv, expected in [(1.5, 1., -1.2), (0.5, -1., 0.8)]:
            x = torch.tensor([ratio]).log().requires_grad_()
            loss, _ = grpo_loss(x, torch.zeros(1), x.detach(), adv, 0)
            loss.backward()
            self.assertAlmostEqual(float(loss.detach()), expected, places=6)
            torch.testing.assert_close(x.grad, torch.zeros(1))

    def test_kl_drives_policy_toward_reference(self):
        for v in (-0.5, 0.5):
            x = torch.tensor([v], requires_grad=True)
            loss, kl = grpo_loss(x, x.detach(), torch.zeros(1), 0, .02)
            loss.backward()
            self.assertGreater(float(kl.detach()), 0)
            self.assertGreater(x.grad.item() * v, 0)
