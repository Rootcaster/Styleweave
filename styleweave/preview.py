"""What the 3D views show: a head of the game with its hairstyle or its makeup, or a plain dummy in underwear with its tattoo. The points are placed so that every race fills the view in the same way."""
from functools import lru_cache
import numpy as np
from PIL import Image
from . import dye, geo, hair, makeup, mdl, races, retouch, skin, sqpack, textures
from .renderer import RenderItem
DUMMY = 186, 176, 168; CLOTH = .30, .32, .36; IRIS = .24, .38, .46; HAIR = 128, 92, 66; SECOND = 205, 74, 120; SIDE = 1024
PALETTES = (
    ('chestnut', 'Chestnut', (128, 92, 66), (205, 74, 120)),
    ('black', 'Jet black', (30, 30, 34), (190, 58, 72)),
    ('blonde', 'Blonde', (218, 192, 132), (120, 82, 54)),
    ('white', 'Snow white', (236, 236, 240), (96, 150, 220)),
    ('silver', 'Silver & violet', (175, 180, 192), (156, 92, 205)),
)
_COLOURS = {k: (h, s) for k, _, h, s in PALETTES}
_flat = lambda n=4: np.full((n, n, 4), (128, 128, 200, 255), 'u1')


def _picture(a, limit=SIDE):
    h, w = a.shape[:2]; k = max(h, w) / limit; return a if k <= 1 else np.asarray(Image.fromarray(a).resize((round(w / k), round(h / k)), Image.BOX))
def _opaque(a): a = _picture(np.asarray(a)).copy(); a[..., 3] = 255; return textures.Texture(a, _flat(), False, False)
def _item(m, colour, texture=None, T=None): return RenderItem(m.P, m.tris if T is None else T, geo.normals_of(m.P, m.tris, geo.weld_vertices(m.P)), colour, UV=np.mod(m.UV, 1.0000001) if texture else None, texture=texture)


def _placed(items, centre, height):
    """The same size on the screen for every race."""
    for i in items: i.P = (i.P - centre) / height
    return items


# ---------- head
@lru_cache(64)
def _bare(r, f): return textures.decode(sqpack.read(makeup.paths(r, f)['base']))
def _usual(m):
    """Triangles that every character shows: not the marks, scars and scales that the player switches on."""
    k = np.ones(len(m.tris), bool)
    for a, n, names in m.subs:
        if any(x.startswith('atr_fv') or x == 'atr_lod' for x in names): k[a:a + n] = False
    return m.tris[k]
def head(r, f, base=None):
    """base: RGBA array of its skin, the one of the game by default."""
    flesh, iris = races.face(r, f); t = _opaque(_bare(r, f) if base is None else base); return [_item(m, (1, 1, 1), t, T=_usual(m)) for m in flesh] + [_item(m, IRIS) for m in iris]
@lru_cache(None)
def _head_size(r):
    P = np.concatenate([m.P for m in races.face(r, races.face_numbers(r)[0])[0]]); eyes = np.concatenate([m.P for m in races.face(r, races.face_numbers(r)[0])[1]])[:, 1].mean(); top = P[:, 1].max(); return np.array([0, eyes, P[:, 2].mean()]), max(top - eyes, .05) * 2


def _strands(read, mat, c=dye.OWN, hair_rgb=HAIR, second_rgb=SECOND):
    """Colour and holes of the strands. c: amount of second colour, see dye.py. read: content of a file of the mod or of the game."""
    k = hair.MATERIAL.match(mat); raw = read(f'chara/human/c{k[1]}/obj/hair/h{k[2]}/material/v0001{mat}' if k else mat)
    if not raw: return None
    maps = textures.material(raw)[2]; n = maps.get(textures.NORMAL) and read(maps[textures.NORMAL])
    if not n: return None
    n = _picture(np.asarray(textures.decode(n, SIDE))); a = np.empty_like(n); much = dye.level(n[..., 2:3], c) / 255. if dye.of_hair(raw) else 0; a[..., :3] = np.add(hair_rgb, 0) * (1 - much) + np.add(second_rgb, 0) * much
    mask = maps.get(textures.MASK) and read(maps[textures.MASK]); mask = _picture(np.asarray(textures.decode(mask, SIDE))) if mask else None
    light = .45 + .9 * (mask[..., 3:] / 255.) if mask is not None and mask.shape == n.shape else .8 + .4 * (n[..., 1:2] / 255.)
    a[..., :3] = np.clip(a[..., :3] * light, 0, 255); a[..., 3] = n[..., 3]; relief = np.full_like(n, 128); relief[..., :2] = n[..., :2]; relief[..., 2] = 120; return textures.Texture(a, relief, False, False)


def place(kind, t):
    """(point in the middle, height) of the preview of this target: a point of the view times the height, plus the middle, is a point of the head or of the dummy."""
    if kind == 'tattoo': high = _high(skin.dummy_of(*t)); return np.array([0, high * .5, 0]), high * 1.12
    c, s = _head_size(t if kind == 'hair' else t[0]); return (c - [0, .28 * s, 0], s * 1.8) if kind == 'hair' else (c, s * 1.3)
@lru_cache(None)
def _high(race): return max(m.P[:, 1].max() for m in skin.figure(race)[0])
@lru_cache(None)
def _below(race): return [_item(m, tuple(x / 255 for x in DUMMY)) for m in skin.figure(race)[0]] + [_item(m, CLOTH) for m in skin.figure(race)[1]]
def _named(items, name):
    for i in items: i.name = name
    return items


class Hairstyle:
    """Hairstyle h of race a on race b (a: as the mod made it), above a plain dummy. m: the mod."""
    def __init__(self, m, h, file, a, b, length=None, no_ears=True, colour='strands', swap=False, ears=True, palette='chestnut'):
        if isinstance(colour, tuple): colour, swap = colour
        first = {}
        for _, _, k, n in m.files(): first.setdefault(k, n)
        raw, wanted = (hair.adjust(m.read(file), b, h, length)[0] if length not in (None, 1) else m.read(file), []) if a == b else hair.convert(m.read(file), a, b, h, None, length, no_ears, first, ears=ears)[:2]; back = {new: old for new, old in wanted}
        def read(p): p = p.lower(); p = back.get(p, p); return m.read(first[p]) if p in first else sqpack.read(p)
        self.hair_rgb, second_rgb = _COLOURS.get(palette, (HAIR, SECOND))
        self.b = b; self.meshes = [x for x in mdl.read(raw)[0] if x.vc]; self.colour = colour, swap; self.takes = [dye.of_hair(read(hair.place_of(x.mat, b, h)) or b'') for x in self.meshes]; self.texture = lru_cache(None)(lambda mat, c: _strands(read, mat, c, self.hair_rgb, second_rgb)); self.cloth = None
    def corrected(self, ops):
        """(points, triangles that remain), all meshes together."""
        if self.cloth is None: self.cloth = retouch.Hair([(x.P, x.tris) for x in self.meshes], self.b, np.concatenate([retouch._ear_points(x) if self.b in hair.CATS else np.zeros(x.vc, bool) for x in self.meshes]) if self.meshes else None, [x.UV for x in self.meshes]); self.welds = [geo.weld_vertices(x.P) for x in self.meshes]
        return self.cloth.replay(ops)
    def strands(self, P, kept, touched=()):
        """What is drawn of the hair, one part for each amount of second colour. touched: see retouch.Hair.replay."""
        c, s = place('hair', self.b); r = []
        for x, w, (Q, k), much in zip(self.meshes, self.welds, self.cloth.parts(P, kept), self.cloth.dyed(touched, *self.colour, self.takes)):
            at, N, UV = (Q - c) / s, geo.normals_of(Q, x.tris, w), np.mod(x.UV, 1.0000001)
            for d in np.unique(much[k]).tolist(): t = self.texture(x.mat, d); r.append(RenderItem(at, x.tris[k & (much == d)], N, tuple(v / 255 for v in self.hair_rgb), UV=UV if t else None, texture=t))
        return _named(r, 'hair')
    def items(self, ops=()):
        P, kept = self.corrected(ops); self.state = P, kept, tuple(self.cloth.touched); below = [RenderItem(i.P, i.T, i.N, i.colour) for i in _below(self.b)]; return _named(_placed(head(self.b, races.face_numbers(self.b)[0]) + below, *place('hair', self.b)), 'skin') + self.strands(*self.state)


# ---------- makeup
class Face:
    """Makeup of face a = (race, number) on face b."""
    def __init__(self, m, file, a, b, whole=False, strength=1., side=1): new = m.face(file, *a, 'base', side, 2048); new = np.asarray(textures.decode(new, 2048)) if isinstance(new, bytes) else new; self.b = b; self.done = new if a == b else makeup.convert(new, *a, *b, 'base', whole, strength)
    def items(self, ops=()):
        moved = retouch.slide(retouch.face(*self.b), ops); base = self.done if moved is None else retouch.redraw(self.done, np.asarray(_bare(*self.b)), moved); l = _placed(head(*self.b, base), *place('makeup', self.b))
        for i in l: i.name = 'skin' if i.texture is None else 'drawing'
        return l


# ---------- tattoo
def _dummy(race, drawn):
    """The dummy with this skin, drawn on its own plan."""
    flesh, clothes = skin.figure(race); q = skin.mannequin(race); P = q['P']; t = _opaque(drawn); items = [RenderItem(P, q['T'], geo.normals_of(P, q['T'], geo.weld_vertices(P)), (1, 1, 1), UV=q['UV'], texture=t)] + [_item(m, CLOTH) for m in clothes]; high = max(m.P[:, 1].max() for m in flesh); return _placed(items, np.array([0, high * .5, 0]), high * 1.12)


class Tattoo:
    """Tattoo of skin a = (body, who) as it is on skin b. What is shown went through the texture that the pack will contain. The skin itself stays plain."""
    def __init__(self, m, file, a, b, bodies, whole=False, strength=1., side=1):
        new = _picture(np.asarray(textures.decode(m.read(file)))); self.b, self.side, self.bodies, self.race = b, side, bodies, skin.dummy_of(*b); old, only = bare(bodies, a, new)
        if a != b: self.own = own = _bares(bodies, *b)[0]; new = skin.convert(new, old, own, bodies.plan(a[0], b[0], side), 'base', whole, strength, None if whole else only); old, only = (own, None) if not whole else bare(bodies, b, new)
        self.done, self.old, self.only = new, old, only
    def items(self, ops=()):
        new = self.done
        if ops: new = retouch.redraw(new, self.own, retouch.slide(retouch.on_dummy(self.bodies, *self.b, self.race), ops, side=self.side))
        l = _dummy(self.race, skin.convert(new, self.old, np.full((1024, 1024, 4), (*DUMMY, 255), 'u1'), self.bodies.plan(self.b[0], '@' + self.race), 'base', only=self.only))
        for n, i in enumerate(l): i.name = 'skin' if n else 'drawing'
        return l
def _bares(bodies, name, who):
    """Known skins of a body, at the size of the previews."""
    kept = bodies.__dict__.setdefault('small', {})
    if (name, who) not in kept: kept[name, who] = [_picture(c) for *_, c in bodies.skins(name, who, 'base')]
    return kept[name, who]
def bare(bodies, a, new):
    """The known skin on which this texture was drawn, or a plain one, and where something may be drawn."""
    l = _bares(bodies, *a); return skin.base_of(new, l, 'base') if l else (np.broadcast_to(np.median(new[::8, ::8].reshape(-1, 4), 0), new.shape).astype('u1'), None)
