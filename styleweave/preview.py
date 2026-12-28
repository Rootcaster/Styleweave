"""What the 3D views show: a head of the game with its hairstyle or its makeup, or a plain dummy in underwear with its tattoo. The points are placed so that every race fills the view in the same way."""
from functools import lru_cache
import numpy as np
from PIL import Image
from . import geo, hair, makeup, mdl, mod, races, skin, sqpack, textures
from .renderer import RenderItem
DUMMY = 186, 176, 168; CLOTH = .30, .32, .36; IRIS = .24, .38, .46; HAIR = 128, 92, 66; SIDE = 1024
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


def _strands(read, mat):
    """Colour and holes of the strands. read: content of a file of the mod or of the game."""
    k = hair.MATERIAL.match(mat); raw = read(f'chara/human/c{k[1]}/obj/hair/h{k[2]}/material/v0001{mat}' if k else mat)
    if not raw: return None
    maps = textures.material(raw)[2]; n = maps.get(textures.NORMAL) and read(maps[textures.NORMAL])
    if not n: return None
    n = _picture(np.asarray(textures.decode(n, SIDE))); a = np.empty_like(n); a[..., :3] = HAIR; light = .8 + .4 * (n[..., 1:2] / 255.); a[..., :3] = np.clip(a[..., :3] * light, 0, 255); a[..., 3] = n[..., 3]; relief = np.full_like(n, 128); relief[..., :2] = n[..., :2]; relief[..., 2] = 120; return textures.Texture(a, relief, False, False)


def hairstyle(m, h, file, a, b, length=None):
    """Hairstyle h of race a on race b (a: as the mod made it). m: the mod."""
    raw, wanted = (m.read(file), []) if a == b else hair.convert(m.read(file), a, b, h, None, length)[:2]; back = {new: old for new, old in wanted}; first = {}
    for _, _, k, n in m.files(): first.setdefault(k, n)
    def read(p): p = p.lower(); p = back.get(p, p); return m.read(first[p]) if p in first else sqpack.read(p)
    items = head(b, races.face_numbers(b)[0])
    for x in mdl.read(raw)[0]:
        if x.vc: t = _strands(read, x.mat); items.append(_item(x, tuple(c / 255 for c in HAIR), t))
    c, s = _head_size(b); return _placed(items, c - [0, .28 * s, 0], s * 1.8)


# ---------- makeup
def face(m, file, a, b, whole=False, strength=1., side=1):
    """Makeup of face a = (race, number) on face b."""
    new = m.face(file, *a, 'base', side, 2048); new = np.asarray(textures.decode(new, 2048)) if isinstance(new, bytes) else new; base = new if a == b else makeup.convert(new, *a, *b, 'base', whole, strength); c, s = _head_size(b[0]); return _placed(head(*b, base), c, s * 1.3)


# ---------- tattoo
def _dummy(race, drawn):
    """The dummy with this skin, drawn on its own plan."""
    flesh, clothes = skin.figure(race); q = skin.mannequin(race); P = q['P']; t = _opaque(drawn); items = [RenderItem(P, q['T'], geo.normals_of(P, q['T'], geo.weld_vertices(P)), (1, 1, 1), UV=q['UV'], texture=t)] + [_item(m, CLOTH) for m in clothes]; high = max(m.P[:, 1].max() for m in flesh); return _placed(items, np.array([0, high * .5, 0]), high * 1.12)


def tattoo(m, file, a, b, bodies, whole=False, strength=1., side=1):
    """Tattoo of skin a = (body, who) as it is on skin b. What is shown went through the texture that the pack will contain. The skin itself stays plain."""
    new = _picture(np.asarray(textures.decode(m.read(file)))); race = RACE[b]; plain = np.full((1024, 1024, 4), (*DUMMY, 255), 'u1')
    old, only = bare(bodies, a, new)
    if a != b: own = _bares(bodies, *b)[0]; new = skin.convert(new, old, own, bodies.plan(a[0], b[0], side), 'base', whole, strength, None if whole else only); old, only = (own, None) if not whole else bare(bodies, b, new)
    return _dummy(race, skin.convert(new, old, plain, bodies.plan(b[0], '@' + race), 'base', only=only))
def _bares(bodies, name, who):
    """Known skins of a body, at the size of the previews."""
    kept = bodies.__dict__.setdefault('small', {})
    if (name, who) not in kept: kept[name, who] = [_picture(c) for *_, c in bodies.skins(name, who, 'base')]
    return kept[name, who]
def bare(bodies, a, new):
    """The known skin on which this texture was drawn, or a plain one, and where something may be drawn."""
    l = _bares(bodies, *a); return skin.base_of(new, l, 'base') if l else (np.broadcast_to(np.median(new[::8, ::8].reshape(-1, 4), 0), new.shape).astype('u1'), None)


# Race whose dummy stands for a skin.
_WHO = {('w', skin.WOMEN[0]): '0201', ('w', 'Highlander'): '0401', ('w', 'Raen'): '1401', ('w', 'Xaela'): '1401', ('w', 'Hrothgar'): '1601', ('w', 'Viera'): '1801', ('m', skin.MEN[0]): '0101', ('m', 'Highlander'): '0301', ('m', 'Raen'): '1301', ('m', 'Xaela'): '1301', ('m', 'Viera'): '1701', ('m', 'Roegadyn'): '0901', ('m', 'Hrothgar'): '1501'}
RACE = {(n, w): r if 'Lalafell' in l else _WHO['w' if races.woman(r) else 'm', w] for n, (r, _, _, l) in skin.BODIES.items() for w in l}
