"""Materials and textures, read to display the garments in their real colours. Dyes, skin and special effects are not reproduced."""
import io, re, struct
import numpy as np
SHADERS = ('character.shpk', 'characterlegacy.shpk')
NORMAL, MASK, DIFFUSE, INDEX = 0x0C5EC1F1, 0x8A4E82B6, 0x115306BE, 0x565F8FD8
DDS = {0x3420: (b'DXT1', 0, 8), 0x3430: (b'DXT3', 0, 16), 0x3431: (b'DXT5', 0, 16), 0x6120: (b'DX10', 80, 8), 0x6230: (b'DX10', 83, 16), 0x6432: (b'DX10', 98, 16)}


def decode(data, limit=2048):
    """A .tex file as an RGBA array, at most limit pixels wide when it contains smaller versions, or None if the format is unknown."""
    kind, w, h = struct.unpack_from('<IHH', data, 4); mips = max(struct.unpack_from('<H', data, 14)[0] & 0x7f, 1); starts = struct.unpack_from('<13I', data, 28); m = 0
    while m + 1 < min(mips, 13) and max(w, h) >> m > limit: m += 1
    size = lambda k: (DDS[kind][2] * ((max(w >> k, 1) + 3) // 4) * ((max(h >> k, 1) + 3) // 4) if kind in DDS else max(w >> k, 1) * max(h >> k, 1) * (1 if kind == 0x1130 else 4)); start = starts[m]
    if start + size(m) > len(data): start = 80 + sum(size(k) for k in range(m))       # some mods announce wrong places: the versions simply follow each other
    w, h = max(w >> m, 1), max(h >> m, 1); raw = data[start:]
    if kind in (0x1450, 0x1451): a = np.frombuffer(raw, np.uint8, w * h * 4).reshape(h, w, 4)[..., [2, 1, 0, 3]].copy(); a[..., 3] |= 255 * (kind == 0x1451); return a
    if kind == 0x1130: a = np.frombuffer(raw, np.uint8, w * h).reshape(h, w, 1); return np.concatenate([a, a, a, np.full_like(a, 255)], 2)
    if kind not in DDS: return None
    from PIL import Image
    code, dxgi, block = DDS[kind]; n = ((w + 3) // 4) * ((h + 3) // 4) * block; b = b'DDS ' + struct.pack('<7I', 124, 0x81007, h, w, n, 0, 1) + bytes(44) + struct.pack('<II4s5I', 32, 4, code, 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0) + (struct.pack('<5I', dxgi, 3, 0, 1, 0) if dxgi else b'')
    return np.asarray(Image.open(io.BytesIO(b + raw[:n])).convert('RGBA'))


def material(data):
    """Shader, colour table (32 rows of 32 values, or None) and textures {sampler: path} of a .mtrl file."""
    _, _, dataset, strings, shader, nt, nu, nc, extra = struct.unpack_from('<IHHHHBBBB', data, 0); o = 16; at = [struct.unpack_from('<H', data, o + 4 * i)[0] for i in range(nt)]; o += 4 * (nt + nu + nc); s = data[o:o + strings]; name = lambda p: s[p:s.index(b'\0', p)].decode('utf-8', 'replace').lower()
    o += strings + extra; table = np.frombuffer(data, '<f2', 1024, o).reshape(32, 32).astype(float) if dataset >= 2048 else None; o += dataset; _, keys, constants, samplers = struct.unpack_from('<4H', data, o); o += 12 + 8 * keys + 8 * constants; r = {}
    for i in range(samplers):
        id, _, k = struct.unpack_from('<IIB', data, o + 12 * i)
        if k < nt: r[id] = name(at[k])
    return name(shader), table, r


SIZE = 1024
def _fit(a, n=SIZE, exact=False):
    """Same picture, n x n. exact: keep the original values (an index must never be averaged)."""
    if a.shape[:2] == (n, n): return a
    if exact: return a[(np.arange(n) * a.shape[0] // n)[:, None], np.arange(n) * a.shape[1] // n]
    from PIL import Image
    return np.asarray(Image.fromarray(a).resize((n, n), Image.BILINEAR))


class Texture:
    """Pictures of one material, ready to display. colour: RGB as seen on screen and opacity. relief: normal X and Y, roughness. one_sided: the game does not draw the back of the fabric."""
    def __init__(self, colour, relief, see_through, one_sided): self.colour, self.relief, self.see_through, self.one_sided = colour, relief, see_through, one_sided


def compose(b, get):
    """Texture of a material (bytes of the .mtrl), or None. get: bytes of the picture at this path."""
    if not b: return None
    flags = b[material_flags(b)]; shader, table, maps = material(b)
    if shader not in SHADERS: return None
    def picture(kind, exact=False):
        d = maps.get(kind) and get(maps[kind]); a = decode(d, 4096 if exact else SIZE) if d else None; return None if a is None else _fit(a, exact=exact)
    normal, mask, diffuse, index = picture(NORMAL), picture(MASK), picture(DIFFUSE), picture(INDEX, True); c = np.ones((SIZE, SIZE, 3), 'f4'); rough = np.full((SIZE, SIZE), .6, 'f4')
    if diffuse is None and (table is None or index is None): return None
    if diffuse is not None: c *= (diffuse[..., :3] / np.float32(255)) ** 2.2
    if table is not None and index is not None:       # red: pair of rows of the colour table, green: mix of the two rows
        pair = np.round(index[..., 0] / 17).astype(int); t = (index[..., 1] / np.float32(255))[..., None]; rgb = np.clip(table[:, :3], 0, 1).astype('f4'); c *= t * rgb[2 * pair] + (1 - t) * rgb[2 * pair + 1]
    if mask is not None and shader == 'character.shpk': c *= (mask[..., 2] / np.float32(255))[..., None]; rough = mask[..., 1] / np.float32(255)
    alpha = np.full((SIZE, SIZE), 255, 'u1') if normal is None else normal[..., 2]; relief = np.full((SIZE, SIZE, 4), 128, 'u1')
    if normal is not None: relief[..., :2] = normal[..., :2]
    relief[..., 2] = np.clip(rough * 255, 0, 255); return Texture(np.dstack([(np.clip(c, 0, 1) ** (1 / 2.2) * 255).round().astype('u1'), alpha]), relief, bool(flags & 0x10), bool(flags & 1))


def material_flags(data):
    """Position of the byte that holds the display options of a material."""
    _, _, dataset, strings, _, nt, nu, nc, extra = struct.unpack_from('<IHHHHBBBB', data, 0); return 16 + 4 * (nt + nu + nc) + strings + extra + dataset + 8


def normal_map(data):
    """Path of the normal map of a material whose shader is known, otherwise None."""
    shader, _, maps = material(data); return maps.get(NORMAL) if shader in SHADERS else None
