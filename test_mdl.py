import struct, unittest
import numpy as np
from styleweave import mdl


def model():
    P = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)], float); W = np.ones((4, 1))
    return mdl.write([mdl.new_mesh('/a.mtrl', P, [(0, 1, 2), (1, 3, 2)], P[:, :2], ['j_kosi'], W), mdl.new_mesh('/b.mtrl', P + 2, [(0, 1, 2)], P[:, :2], ['j_kosi'], W)])


class Reading(unittest.TestCase):
    def test_addresses_of_the_file_header(self):
        """Some mods hold two addresses for the same data, 12 to 17 bytes apart: the one of the header is right, as in the game."""
        b = bytearray(model()); good, _ = mdl.read(b); n = struct.unpack_from('<H', b, 12)[0]; _, p = mdl._strings(b, 0x44 + n * 136); mh = struct.unpack_from(mdl.MH, b, p); at = p + 56 + mh[12] * 32 + struct.calcsize('<2H2f8H6I'); v, i = struct.unpack_from('<2I', b, at)
        self.assertEqual((v, i), (struct.unpack_from('<I', b, 16)[0], struct.unpack_from('<I', b, 28)[0]))
        struct.pack_into('<2I', b, at, v - 12, i - 12); read, _ = mdl.read(b)
        for a, c in zip(good, read): np.testing.assert_array_equal(a.tris, c.tris); np.testing.assert_array_equal(a.P, c.P)

    def test_header_without_addresses(self):
        b = bytearray(model()); good, _ = mdl.read(b); struct.pack_into('<6I', b, 16, *[0] * 6); read, _ = mdl.read(b)
        for a, c in zip(good, read): np.testing.assert_array_equal(a.tris, c.tris)


if __name__ == '__main__': unittest.main()
