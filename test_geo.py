import unittest
from unittest.mock import patch
import numpy as np
from styleweave import geo


class Nearest(unittest.TestCase):
    def test_dense_fabric_is_shared_out(self):
        """Few pairs at once on a very dense fabric, and the same points found."""
        r = np.random.default_rng(3); P = np.r_[r.normal(0, .01, (4000, 3)), r.uniform(-.2, .2, (500, 3))]; Q = np.r_[r.normal(0, .02, (2000, 3)), r.uniform(-.3, .3, (300, 3))]; allow = lambda i, j: (i + j) % 3 > 0
        whole = geo.Grid(P, .05).closest(Q, allow); g = geo.Grid(P, .05); most = lambda q: max((int(n.sum()) for _, _, n in g._columns(q)), default=0)
        self.assertGreater(most(Q[:1500]), 200_000)
        with patch.object(geo, 'PAIRS', 50_000):
            shared = geo.Grid(P, .05).closest(Q, allow); self.assertLess(max(most(Q[s]) for s in g._shares(Q)), 50_000 + len(P))
        for a, b in zip(whole, shared): np.testing.assert_array_equal(a, b)
        for n in (0, 1, 1500, 1501): self.assertEqual([i for s in g._shares(Q[:n]) for i in range(s.start, s.stop)], list(range(n)))


if __name__ == '__main__': unittest.main()
