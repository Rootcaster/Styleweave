"""How a hairstyle keeps its movement from one race to the other. Without the game: what it gives is replaced here."""
import struct, unittest
from unittest import mock
import numpy as np
from styleweave import races, swing
A, B = '1401', '0201'


class Mod:
    """A mod with an own skeleton, 187, for race A."""
    version = 3
    def __init__(self, files, est=()):
        self.files = files; self.names = {k: k for k in files}; self.o = dict(Files={k: k for k in files}, Manipulations=[dict(Type='Est', Manipulation=dict(**races.for_penumbra(r), SetId=h, Slot='Hair', Entry=s)) for r, h, s in est])
    def options(self): yield None, self.o
    def read(self, n): return self.files[n]
def physics():
    """One capsule and one chain of one bone, as in the game."""
    word = lambda x: x.encode().ljust(32, b'\xfe'); f = lambda *v: struct.pack(f'<{len(v)}f', *v)
    c = bytes([1, 0, 0, 0, 0]) + b'\xcc' * 3 + word('face') + word('j_kao') + word('j_kao') + f(1, 2, 3, 4, 5, 6, 7); head = bytes([0, 0, 1, 0, 0, 0, 0, 0]) + f(0, -9.8, 0, 0, 0, 0) + bytes(8); at = 72
    s = struct.pack('<I', 1) + head + struct.pack('<8I', 0, 0, at, 0, 0, 0, 0, 0) + struct.pack('<2H', 0, 1) + f(.1, 4, 0, 0, 1, 8, 0, 0) + struct.pack('<3I', 0, 0, at + 48) + word('j_ex_h0186_ke_a') + f(9, .5, .6, .7, 3) + bytes(32); return struct.pack('<4I', 1, 1, 16, 16 + len(c)) + c + s


class Movement(unittest.TestCase):
    def setUp(self):
        self.game = {}; two = np.diag([2., 2, 2, 1])
        for m in (mock.patch.object(races, 'hair_skeletons', lambda: {(r, h): 187 if h == 186 else 10 for r in (A, B) for h in (186, 9)}), mock.patch.object(races, 'matrix', lambda bone, a, b: two), mock.patch.object(races, 'known_bone', lambda b: True), mock.patch.object(swing.sqpack, 'read', self.game.get), mock.patch.object(swing, 'names', lambda b: frozenset(b.decode().split()) if b[:1] == b'j' else frozenset()), mock.patch.object(swing, 'place', lambda b, *a: b + b' placed')): m.start(); self.addCleanup(m.stop)
        for r in (A, B): self.game[swing.bones_file(r, 187)] = b'j_ex_h0187_ke_f'; self.game[swing.bones_file(r, 10)] = b'j_ex_h0010_ke_f'
        self.own = Mod({swing.bones_file(A, 187): b'j_ex_h0186_ke_a', swing.swing_file(A, 187): physics()})
    def test_the_skeleton_of_the_mod_follows(self):
        n, f = swing.find(swing.Skeletons(self.own), ['j_ex_h0186_ke_a'], A, B, 186, 186)
        self.assertEqual(n, 187); self.assertEqual(set(f), {swing.bones_file(B, 187), swing.swing_file(B, 187)}); self.assertTrue(f[swing.bones_file(B, 187)].endswith(b'placed'))
    def test_the_author_already_did_this_race(self):
        both = Mod({**self.own.files, swing.bones_file(B, 187): b'j_ex_h0186_ke_a'}); self.assertEqual(swing.find(swing.Skeletons(both), ['j_ex_h0186_ke_a'], A, B, 186, 186), (187, {}))
    def test_another_number_keeps_the_same_skeleton(self):
        self.assertEqual(swing.find(swing.Skeletons(self.own), ['j_ex_h0186_ke_a'], A, A, 186, 9), (187, {}))
    def test_the_skeleton_chosen_by_the_mod(self):
        self.assertEqual(swing.find(swing.Skeletons(Mod({}, [(A, 186, 10)])), ['j_ex_h0010_ke_f'], A, B, 186, 186), (10, {}))
    def test_the_game_is_enough(self):
        self.assertEqual(swing.find(swing.Skeletons(), ['j_ex_h0187_ke_f'], A, B, 186, 186), (187, {}))
    def test_a_race_without_this_skeleton(self):
        del self.game[swing.bones_file(B, 187)]; n, f = swing.find(swing.Skeletons(), ['j_ex_h0187_ke_f'], A, B, 186, 186); self.assertEqual((n, set(f)), (187, {swing.bones_file(B, 187)}))
    def test_unknown_bones(self): self.assertIsNone(swing.find(swing.Skeletons(), ['j_ex_h0900_ke_f'], A, B, 186, 186))
    def test_lengths_only(self):
        """The lengths double, the angles and the forces stay."""
        a, b = physics(), swing.resize(physics(), A, B); x, y = (np.frombuffer(c[c.index(b'j_ex'):][32:52], '<f4') for c in (a, b)); self.assertEqual(len(a), len(b)); np.testing.assert_allclose(y, x * [2, 1, 1, 1, 1], rtol=1e-6)
        x, y = (np.frombuffer(c[120:148], '<f4') for c in (a, b)); np.testing.assert_allclose(y, x * 2, rtol=1e-6); self.assertEqual(struct.unpack_from('<2f', b, 16 + 132), struct.unpack_from('<2f', a, 16 + 132))
    def test_turns(self):
        for q in np.random.default_rng(1).normal(size=(50, 4)): q /= np.linalg.norm(q); np.testing.assert_allclose(swing._turn(swing._quaternion(swing._turn(q))), swing._turn(q), atol=1e-9)

if __name__ == '__main__': unittest.main()
