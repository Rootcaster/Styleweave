"""Light of a skin: some tattoos shine because the mod changes the material, not only the pictures. The transparency of the relief then says where."""
import struct
from . import textures
TYPE = 0x380CAED0; BODY = 0x2BDB45F1; SHINING = 0x72E697CD; COLOUR = 0x38A64362       # kind of skin, its usual value, the one with a light, and the colour of the light


class Material:
    """A .mtrl file cut into pieces: its head (textures, names), keys, constants, samplers."""
    def __init__(self, b):
        _, _, dataset, strings, _, nt, nu, nc, extra = struct.unpack_from('<IHHHHBBBB', b, 0); o = 16 + 4 * (nt + nu + nc) + strings + extra + dataset; self.head = b[:o]; size, k, c, self.samplers, self.flags = struct.unpack_from('<4HI', b, o); o += 12
        self.keys = {a: v for a, v in struct.iter_unpack('<II', b[o:o + 8 * k])}; o += 8 * k; at = list(struct.iter_unpack('<IHH', b[o:o + 8 * c])); o += 8 * c; self.samplers_raw = b[o:o + 12 * self.samplers]; o += 12 * self.samplers; self.constants = {a: b[o + p:o + p + n] for a, p, n in at}; self.rest = b[o + size:]
    def write(self):
        values = b''; table = b''
        for a, v in self.constants.items(): table += struct.pack('<IHH', a, len(values), len(v)); values += v
        r = bytearray(self.head + struct.pack('<4HI', len(values), len(self.keys), len(self.constants), self.samplers, self.flags) + b''.join(struct.pack('<II', *x) for x in self.keys.items()) + table + self.samplers_raw + values + self.rest); struct.pack_into('<H', r, 4, len(r)); return bytes(r)


def is_skin(raw):
    try: return textures.material(raw)[0] == 'skin.shpk'
    except (struct.error, IndexError, ValueError): return False
def light(raw):
    """Colour of the light of this material (12 bytes), or None when it does not shine."""
    m = Material(raw); return m.constants.get(COLOUR) if m.keys.get(TYPE) == SHINING else None
def can_shine(raw): return Material(raw).keys.get(TYPE) in (BODY, SHINING)       # not the fur of the Hrothgar: it uses the same place for its patterns
def lit(raw, colour):
    """The material of the new body with this light. All its other settings stay its own: those of another body would change how the whole skin shines."""
    m = Material(raw); m.keys[TYPE] = SHINING; m.constants[COLOUR] = colour; return m.write()
